"""Convert raster/PDF diagram images to a structured {nodes, edges} graph dict.

Uses GPT-4V (or any vision-capable model configured via settings) to identify
components and connections in a diagram image.  Returns the same schema as
svg_parser.parse_svg() so the draw.io serializer and graph store can consume
both paths identically.

Supported inputs
----------------
  PNG, JPG, JPEG, GIF, BMP, WEBP  — passed to the LLM as a base64 data URI
  PDF                              — first page rendered to PNG via pypdf/Pillow,
                                     then the same vision path is used

Output schema (same as svg_parser)
-----------------------------------
  {
    "nodes": [{"id": str, "label": str, "type": str, "x": float, "y": float,
               "w": float, "h": float}],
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
from typing import Any, Dict, List, Optional, Tuple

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
      "type": "<service|database|queue|ui|external|unknown>",
      "fill_color": "<hex fill color of the shape background, e.g. #dbeafe>",
      "stroke_color": "<hex border/stroke color of the shape, e.g. #3b82f6>",
      "x": 0,
      "y": 0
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
- x, y are rough pixel coordinates (estimate from diagram layout; use 0 if unknown).
- fill_color and stroke_color: read the actual background and border color of each shape from the
  diagram. Use the closest standard hex. If a color is not clearly visible, omit the field.
- Do not invent nodes or edges not visible in the diagram.
"""

_USER_TEMPLATE = (
    "Extract all components (nodes) and connections (edges) from this diagram image. "
    "Return JSON only."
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
        import io
        reader = PdfReader(str(pdf_path))
        if not reader.pages:
            raise ValueError("PDF has no pages")
        page = reader.pages[0]
        # Try to extract an embedded image from the page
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
    # Strip markdown fences if model ignores the instruction
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # Try to find a JSON object anywhere in the response
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if m:
            data = json.loads(m.group())
        else:
            logger.warning("vision_converter: LLM returned non-JSON: %s", raw[:200])
            return [], []

    raw_nodes = data.get("nodes") or []
    raw_edges = data.get("edges") or []

    max_nodes = settings_store.get("diagrams.vision.max_nodes", 50)

    nodes: List[Dict] = []
    for n in raw_nodes[:max_nodes]:
        entry: Dict = {
            "id": str(n.get("id") or uuid.uuid4())[:8],
            "label": (n.get("label") or "").strip(),
            "type": (n.get("type") or "unknown").strip(),
            "x": float(n.get("x") or 0),
            "y": float(n.get("y") or 0),
            "w": 120.0,
            "h": 60.0,
        }
        # Carry through colours extracted from the image so the serializer
        # can reproduce the original visual styling in draw.io.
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
) -> Dict[str, Any]:
    """Extract a {nodes, edges} graph from a diagram image or PDF.

    Args:
        path:    Path to a PNG, JPG, GIF, BMP, WEBP, or PDF file.
        tmp_dir: Directory for temporary files (PDF→PNG conversion).
                 Defaults to the same directory as `path`.

    Returns the standard graph dict with ``"source": "vision"``.
    """
    path = Path(path)
    tmp_dir = tmp_dir or path.parent

    ext = path.suffix.lower()
    if ext == ".pdf":
        png_path = tmp_dir / f"_vision_tmp_{uuid.uuid4().hex[:8]}.png"
        try:
            image_path = _pdf_first_page_to_png(path, png_path)
        except RuntimeError as exc:
            return {
                "nodes": [], "edges": [],
                "source": "vision",
                "filename": path.name,
                "error": str(exc),
            }
    else:
        image_path = path

    try:
        image_data, mime = _encode_image(image_path)
    except Exception as exc:
        return {
            "nodes": [], "edges": [],
            "source": "vision",
            "filename": path.name,
            "error": f"Image encoding failed: {exc}",
        }

    logger.info("vision_converter: calling LLM for %s (%s)", path.name, mime)
    try:
        raw = _call_vision_llm(image_data, mime)
        nodes, edges = _parse_llm_response(raw)
    except Exception as exc:
        logger.error("vision_converter: LLM call failed: %s", exc)
        return {
            "nodes": [], "edges": [],
            "source": "vision",
            "filename": path.name,
            "error": str(exc),
        }
    finally:
        # Clean up temp PNG
        if ext == ".pdf" and png_path.exists():
            try:
                png_path.unlink()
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
