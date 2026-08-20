"""Convert raster/PDF diagram images to a structured {nodes, edges} graph dict.

Uses GPT-4V (or any vision-capable model configured via settings) to identify
components and connections in a diagram image.  Returns the same schema as
svg_parser.parse_svg() so the draw.io serializer and graph store can consume
both paths identically.

Large images (either side > diagrams.vision.tile_threshold px) are split into a
2×2 grid of overlapping tiles (3×3 if > 3000 px on a side); each tile is sent
to GPT-4V separately and the results are merged by label-normalisation.  This
prevents the model from glossing over dense regions.

Supported inputs
----------------
  PNG, JPG, JPEG, GIF, BMP, WEBP  — passed to the LLM as a base64 data URI
  PDF                              — first page rendered to PNG via pypdf/Pillow,
                                     then the same vision path is used

Output schema (same as svg_parser)
-----------------------------------
  {
    "nodes": [{"id": str, "label": str, "type": str, "x": float, "y": float,
               "w": float, "h": float, "parent_id": str | None}],
    "edges": [{"id": str, "from_id": str, "to_id": str, "label": str,
               "direction": "directed" | "undirected"}],
    "source": "vision",
    "filename": str,
  }
"""

from __future__ import annotations

import base64
import json
import re
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from configs import settings_store
from utilities.customlogger import logger

# ---------------------------------------------------------------------------
# Extraction prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a diagram-analysis tool that extracts structured graph data from
architecture or integration diagrams.

Return ONLY valid JSON — no markdown fences, no prose.

Schema:
{
  "nodes": [
    {
      "id": "n1",
      "label": "<exact component name>",
      "type": "<service|database|queue|ui|external|container|unknown>",
      "parent_id": "<id of the container/box this node sits inside, or null if top-level>",
      "fill_color": "<hex fill color of the shape body, e.g. #d4f7c5>",
      "stroke_color": "<hex border/outline color of the shape, e.g. #4caf50>",
      "x": 0,
      "y": 0,
      "w": 0,
      "h": 0
    }
  ],
  "edges": [
    {"id": "e1", "from_id": "n1", "to_id": "n2", "label": "<connection label or empty string>",
     "direction": "directed"}
  ]
}

Rules:
- id values must be short unique strings (n1, n2, ... for nodes; e1, e2, ... for edges).
- label must be the exact visible text on the shape, not a paraphrase.
- For arrows: direction is "directed" (has arrowhead) or "undirected" (no arrowhead / bidirectional).
- For bidirectional arrows: create TWO edges — one in each direction.
- Skip decorative shapes with no label.

POSITION AND SIZE (critical for layout):
- x, y: pixel coordinates of the shape's TOP-LEFT corner in the image. Estimate carefully from
  the image. Two shapes side by side must have different x values; stacked shapes must have
  different y values. Never use 0,0 for all shapes — each shape has a unique position.
- w, h: pixel width and height of the shape's bounding box. Estimate from the image.

COLOR (critical for visual fidelity — do NOT default everything to #ffffff):
- fill_color: the BACKGROUND FILL color of the shape body. Look at the interior surface:
    * Green-filled shape → something like #00cc44 or #d4f7c5
    * Dark teal shape → something like #004c4c or #006666
    * White/light shape → #ffffff or #f5f5f5
    * Blue shape → #dae8fc or #1e90ff
  Read the actual rendered color, not the text color.
- stroke_color: the BORDER/OUTLINE color of the shape. Often different from fill.
  For a green-bordered container with white interior: fill=#ffffff, stroke=#4caf50.
- Omit fill_color/stroke_color only if the shape is invisible or purely decorative.

HIERARCHY:
- If a labeled shape visually CONTAINS other shapes inside it, it is a container.
  Assign it type "container". For every shape sitting inside a container, set parent_id
  to that container's id. Top-level shapes must have parent_id set to null.
- Containers are nodes too — give them a label, id, and position.

Do not invent nodes or edges not visible in the diagram.
"""

_USER_TEMPLATE = (
    "Extract all components (nodes) and connections (edges) from this diagram image. "
    "Estimate pixel positions (x, y, w, h) carefully — they must reflect the actual "
    "spatial layout in the image. Return JSON only."
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _encode_image(path: Path) -> Tuple[str, str]:
    """Return (base64_data, mime_type) for an image file."""
    ext = path.suffix.lower()
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".bmp": "image/bmp",
        ".webp": "image/webp",
    }
    mime = mime_map.get(ext, "image/png")
    data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")
    return data, mime


def _pdf_first_page_to_png(pdf_path: Path, out_path: Path) -> Path:
    """Render the first page of a PDF to PNG using pypdf + Pillow."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        if not reader.pages:
            raise ValueError("PDF has no pages")
        page = reader.pages[0]
        images = list(page.images)
        if images:
            img_data = images[0].data
            out_path.write_bytes(img_data)
            return out_path
    except Exception as exc:
        logger.debug("pypdf image extraction failed (%s), trying pdf2image", exc)

    try:
        from pdf2image import convert_from_path
        pages = convert_from_path(str(pdf_path), first_page=1, last_page=1, dpi=150)
        if pages:
            pages[0].save(str(out_path), "PNG")
            return out_path
    except Exception as exc:
        logger.debug("pdf2image failed (%s)", exc)

    raise RuntimeError(
        "Cannot render PDF to image. Install pdf2image + poppler, "
        "or provide the diagram as PNG/JPG."
    )


def _tile_image(
    img_path: Path,
    tmp_dir: Path,
    threshold: int = 1500,
    overlap: float = 0.15,
) -> List[Tuple[Path, int, int]]:
    """Split a large image into overlapping tiles.

    Returns a list of (tile_path, x_offset, y_offset).  If the image is
    within threshold on both sides, returns [(img_path, 0, 0)] — no tiling.
    """
    try:
        from PIL import Image
    except ImportError:
        logger.warning("Pillow not available — skipping tiling")
        return [(img_path, 0, 0)]

    img = Image.open(img_path)
    W, H = img.size

    if W <= threshold and H <= threshold:
        return [(img_path, 0, 0)]

    max_side = max(W, H)
    cols = rows = 3 if max_side > 3000 else 2

    tile_w = W / cols
    tile_h = H / rows
    bleed_x = int(tile_w * overlap)
    bleed_y = int(tile_h * overlap)

    tiles: List[Tuple[Path, int, int]] = []
    tile_idx = 0
    for row in range(rows):
        for col in range(cols):
            x0 = max(0, int(col * tile_w) - bleed_x)
            y0 = max(0, int(row * tile_h) - bleed_y)
            x1 = min(W, int((col + 1) * tile_w) + bleed_x)
            y1 = min(H, int((row + 1) * tile_h) + bleed_y)
            tile = img.crop((x0, y0, x1, y1))
            tile_path = tmp_dir / f"_tile_{tile_idx}.png"
            tile.save(str(tile_path), "PNG")
            # x_offset / y_offset = top-left corner of this tile in the original image
            tiles.append((tile_path, x0, y0))
            tile_idx += 1

    logger.info(
        "vision_converter: tiled %s (%dx%d) into %dx%d grid (%d tiles)",
        img_path.name, W, H, cols, rows, len(tiles),
    )
    return tiles


def _merge_tile_results(
    tile_results: List[Tuple[List[Dict], List[Dict], int, int]],
) -> Tuple[List[Dict], List[Dict]]:
    """Merge nodes/edges from multiple tiles into a single deduplicated graph.

    Each element of tile_results is (nodes, edges, x_offset, y_offset).

    IDs from different tiles can collide (both may produce "n1", "n2"...) so
    the remap is keyed by (tile_index, tile_local_id) — never by id string alone.
    """
    # Pass 1: collect unique nodes; assign stable merge IDs; offset coordinates
    seen_labels: Dict[str, str] = {}    # normalised_label → merge_id ("m1", "m2", ...)
    # (tile_idx, tile_local_id) → merge_id
    id_remap: Dict[Tuple[int, str], str] = {}
    merged_nodes: List[Dict] = []
    merge_counter = 0

    for tile_idx, (nodes, _edges, ox, oy) in enumerate(tile_results):
        for n in nodes:
            label = (n.get("label") or "").strip()
            norm = label.lower()
            tile_id = str(n.get("id") or "")
            if not norm or not tile_id:
                continue

            if norm in seen_labels:
                # Duplicate label across tiles — map this tile's id to the existing merge id
                id_remap[(tile_idx, tile_id)] = seen_labels[norm]
                continue

            merge_counter += 1
            merge_id = f"m{merge_counter}"
            seen_labels[norm] = merge_id
            id_remap[(tile_idx, tile_id)] = merge_id

            n_out = dict(n)
            n_out["id"] = merge_id
            n_out["x"] = float(n.get("x") or 0) + ox
            n_out["y"] = float(n.get("y") or 0) + oy
            # parent_id resolved in pass 2
            merged_nodes.append((tile_idx, n_out))

    # Pass 2: resolve parent_id references using the remap
    resolved_nodes: List[Dict] = []
    for tile_idx, n in merged_nodes:
        raw_parent = n.get("parent_id")
        if raw_parent:
            n["parent_id"] = id_remap.get((tile_idx, str(raw_parent)), raw_parent)
        resolved_nodes.append(n)

    # Pass 3: collect and dedup edges
    seen_edges: Dict[Tuple, None] = {}  # (from_id, to_id, label) → present
    merged_edges: List[Dict] = []

    for tile_idx, (_nodes, edges, _ox, _oy) in enumerate(tile_results):
        for e in edges:
            raw_from = str(e.get("from_id") or "")
            raw_to = str(e.get("to_id") or "")
            from_id = id_remap.get((tile_idx, raw_from), raw_from)
            to_id = id_remap.get((tile_idx, raw_to), raw_to)
            label = (e.get("label") or "").strip()
            key = (from_id, to_id, label)
            if key in seen_edges or not from_id or not to_id:
                continue
            seen_edges[key] = None
            merged_edges.append({
                **e,
                "id": f"me{len(merged_edges)+1}",
                "from_id": from_id,
                "to_id": to_id,
            })

    return resolved_nodes, merged_edges


def _call_vision_llm(image_data: str, mime: str) -> str:
    """Call the configured LLM with a vision-capable payload. Returns raw text."""
    import os
    from openai import OpenAI

    api_key = settings_store.get("llm.openai.api_key") or os.environ.get("OPENAI_API_KEY", "")
    model = settings_store.get("diagrams.vision.model", "gpt-4o")

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{image_data}"},
                    },
                    {"type": "text", "text": _USER_TEMPLATE},
                ],
            },
        ],
        max_tokens=4096,
        temperature=0,
    )
    return response.choices[0].message.content or ""


def _parse_llm_response(raw: str) -> Tuple[List[Dict], List[Dict]]:
    """Extract nodes/edges from LLM JSON response."""
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            logger.warning("vision_converter: LLM returned non-JSON: %s", raw[:200])
            return [], []

    raw_nodes = data.get("nodes") or []
    raw_edges = data.get("edges") or []

    max_nodes = settings_store.get("diagrams.vision.max_nodes", 200)

    nodes: List[Dict] = []
    for n in raw_nodes[:max_nodes]:
        entry: Dict = {
            "id": str(n.get("id") or uuid.uuid4())[:8],
            "label": (n.get("label") or "").strip(),
            "type": (n.get("type") or "unknown").strip(),
            "x": float(n.get("x") or 0),
            "y": float(n.get("y") or 0),
            "w": float(n.get("w") or 0) or 120.0,
            "h": float(n.get("h") or 0) or 60.0,
            "parent_id": n.get("parent_id") or None,
        }
        if n.get("fill_color"):
            entry["fill"] = n["fill_color"]
        if n.get("stroke_color"):
            entry["stroke"] = n["stroke_color"]
        nodes.append(entry)

    edges: List[Dict] = []
    for e in raw_edges:
        edges.append({
            "id": str(e.get("id") or uuid.uuid4())[:8],
            "from_id": str(e.get("from_id") or ""),
            "to_id": str(e.get("to_id") or ""),
            "label": (e.get("label") or "").strip(),
            "direction": e.get("direction", "directed"),
        })

    return nodes, edges


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def convert_image_to_graph(
    path: str | Path,
    tmp_dir: Optional[Path] = None,
    progress_callback: Optional[Callable[[str, int], None]] = None,
) -> Dict[str, Any]:
    """Extract a {nodes, edges} graph from a diagram image or PDF.

    Args:
        path:              Path to a PNG, JPG, GIF, BMP, WEBP, or PDF file.
        tmp_dir:           Directory for temporary files. Defaults to path's parent.
        progress_callback: Optional callable(step_text, pct) called at key stages
                           so callers can show a progress bar.

    Returns the standard graph dict with ``"source": "vision"``.
    Large images are automatically tiled and merged.
    """
    def _progress(step: str, pct: int) -> None:
        if progress_callback:
            try:
                progress_callback(step, pct)
            except Exception:
                pass

    path = Path(path)
    tmp_dir = tmp_dir or path.parent

    # PDF → PNG
    ext = path.suffix.lower()
    pdf_tmp: Optional[Path] = None
    if ext == ".pdf":
        _progress("Rendering PDF to image…", 5)
        pdf_tmp = tmp_dir / f"_vision_tmp_{uuid.uuid4().hex[:8]}.png"
        try:
            image_path = _pdf_first_page_to_png(path, pdf_tmp)
        except RuntimeError as exc:
            return {
                "nodes": [], "edges": [],
                "source": "vision",
                "filename": path.name,
                "error": str(exc),
            }
    else:
        image_path = path

    # Tile detection
    threshold = int(settings_store.get("diagrams.vision.tile_threshold", 1500))
    overlap = float(settings_store.get("diagrams.vision.tile_overlap", 0.15))
    tile_paths_to_clean: List[Path] = []

    try:
        _progress("Detecting tiles…", 8)
        tiles = _tile_image(image_path, tmp_dir, threshold=threshold, overlap=overlap)
        tile_paths_to_clean = [t for t, _, _ in tiles if t != image_path]
        total_tiles = len(tiles)

        if total_tiles > 1:
            _progress(f"Image split into {total_tiles} tiles — analysing each…", 10)
        else:
            _progress("Sending image to GPT-4V…", 10)

        tile_results: List[Tuple[List[Dict], List[Dict], int, int]] = []
        for i, (tile_path, ox, oy) in enumerate(tiles):
            pct = 10 + int((i / total_tiles) * 75)
            step = (
                f"Analysing tile {i + 1} of {total_tiles}…"
                if total_tiles > 1 else
                "Analysing diagram with GPT-4V…"
            )
            _progress(step, pct)
            try:
                image_data, mime = _encode_image(tile_path)
            except Exception as exc:
                logger.warning("vision_converter: encode failed for tile %s: %s", tile_path.name, exc)
                continue
            logger.info(
                "vision_converter: calling LLM for %s tile (%s, offset %d,%d)",
                path.name, tile_path.name, ox, oy,
            )
            try:
                raw = _call_vision_llm(image_data, mime)
                nodes, edges = _parse_llm_response(raw)
                tile_results.append((nodes, edges, ox, oy))
            except Exception as exc:
                logger.error("vision_converter: LLM call failed for tile %s: %s", tile_path.name, exc)

        if not tile_results:
            return {
                "nodes": [], "edges": [],
                "source": "vision",
                "filename": path.name,
                "error": "All LLM calls failed",
            }

        if len(tile_results) > 1:
            _progress(f"Merging results from {len(tile_results)} tiles…", 88)
            nodes, edges = _merge_tile_results(tile_results)
        else:
            nodes, edges = tile_results[0][0], tile_results[0][1]

        _progress("Generating diagram layout…", 95)

    except Exception as exc:
        logger.error("vision_converter: processing failed: %s", exc)
        return {
            "nodes": [], "edges": [],
            "source": "vision",
            "filename": path.name,
            "error": str(exc),
        }
    finally:
        for p in tile_paths_to_clean:
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass
        if pdf_tmp and pdf_tmp.exists():
            try:
                pdf_tmp.unlink()
            except Exception:
                pass

    logger.info(
        "vision_converter: extracted %d nodes, %d edges from %s",
        len(nodes), len(edges), path.name,
    )
    return {
        "nodes": nodes,
        "edges": edges,
        "source": "vision",
        "filename": path.name,
    }
