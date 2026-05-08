"""Parse SVG diagram files into a structured {nodes, edges} graph dict.

Supports two extraction paths:
  1. Gliffy-exported SVG — decodes the Gliffy JSON embedded in <desc> for
     rich node/edge metadata (positions, labels, connection IDs).
  2. Generic SVG fallback — extracts <text> elements as node labels and
     infers edges from <line>/<polyline>/<path> elements between them.

Both paths return the same schema:
  {
    "nodes": [{"id": str, "label": str, "type": str, "x": float, "y": float,
               "w": float, "h": float}],
    "edges": [{"id": str, "from_id": str, "to_id": str, "label": str,
               "direction": "directed" | "undirected"}]
  }
"""

from __future__ import annotations

import html
import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

# SVG namespace used in most exports
_SVG_NS = "http://www.w3.org/2000/svg"


def _strip_html(raw: str) -> str:
    """Strip HTML tags and decode HTML entities from Gliffy text content."""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    return html.unescape(no_tags).strip()


# ---------------------------------------------------------------------------
# Gliffy JSON path
# ---------------------------------------------------------------------------

def _parse_gliffy_json(data: Dict[str, Any]) -> Tuple[List[Dict], List[Dict]]:
    """Extract nodes and edges from a decoded Gliffy stage JSON dict."""
    stage = data.get("stage", {})
    objects = stage.get("objects", [])

    # Build id → object lookup
    obj_map: Dict[int, Dict] = {}

    def _collect(objs: List[Dict]) -> None:
        for o in objs:
            obj_id = o.get("id")
            if obj_id is not None:
                obj_map[obj_id] = o
            children = o.get("children") or {}
            _collect(children.get("objects") or [])

    _collect(objects)

    nodes: List[Dict] = []
    edges: List[Dict] = []

    for obj_id, obj in obj_map.items():
        graphic = obj.get("graphic") or {}
        gtype = graphic.get("type", "")

        # --- Edge detection -------------------------------------------------
        if gtype == "Line" or "connector" in gtype.lower():
            constraints = obj.get("constraints") or []
            from_node: Optional[int] = None
            to_node: Optional[int] = None
            for c in constraints:
                ctype = c.get("type", "")
                if ctype == "StartPointConstraint":
                    from_node = c.get("StartPointConstraint", {}).get("nodeId")
                elif ctype == "EndPointConstraint":
                    to_node = c.get("EndPointConstraint", {}).get("nodeId")

            # Line label may live in a child Text object
            label = ""
            for child in (obj.get("children") or {}).get("objects") or []:
                cg = child.get("graphic") or {}
                if cg.get("type") == "Text":
                    raw = (cg.get("Text") or {}).get("html") or ""
                    label = _strip_html(raw)
                    break

            line_graphic = graphic.get("Line") or {}
            end_arrow = line_graphic.get("endArrow", 1)
            start_arrow = line_graphic.get("startArrow", 0)
            direction = "directed" if (end_arrow or start_arrow) else "undirected"

            if from_node is not None and to_node is not None:
                edges.append({
                    "id": str(obj_id),
                    "from_id": str(from_node),
                    "to_id": str(to_node),
                    "label": label,
                    "direction": direction,
                })
            continue

        # --- Node detection (shapes with text) -----------------------------
        # Skip pure-text objects at top level (they are children of shapes)
        if gtype == "Text":
            continue

        # Collect label from direct Text graphic or child Text objects
        label = ""
        text_graphic = graphic.get("Text")
        if text_graphic:
            label = _strip_html(text_graphic.get("html") or "")

        if not label:
            for child in (obj.get("children") or {}).get("objects") or []:
                cg = child.get("graphic") or {}
                if cg.get("type") == "Text":
                    raw = (cg.get("Text") or {}).get("html") or ""
                    candidate = _strip_html(raw)
                    if candidate:
                        label = candidate
                        break

        if not label:
            continue  # skip anonymous shapes (backgrounds, decorations)

        # Preserve fill/stroke from ShapeStrokeFill so the serializer can
        # reproduce the original color coding in draw.io.
        ssf = graphic.get("ShapeStrokeFill") or {}
        node_entry: Dict = {
            "id": str(obj_id),
            "label": label,
            "type": gtype,
            "x": float(obj.get("x") or 0),
            "y": float(obj.get("y") or 0),
            "w": float(obj.get("w") or 0),
            "h": float(obj.get("h") or 0),
        }
        if ssf.get("fillColor"):
            node_entry["fill"] = ssf["fillColor"]
        if ssf.get("strokeColor"):
            node_entry["stroke"] = ssf["strokeColor"]
        nodes.append(node_entry)

    return nodes, edges


# ---------------------------------------------------------------------------
# Generic SVG fallback path
# ---------------------------------------------------------------------------

_NS = {"svg": _SVG_NS}


def _ns(tag: str) -> str:
    return f"{{{_SVG_NS}}}{tag}"


def _bbox_center(elem: ET.Element) -> Optional[Tuple[float, float]]:
    """Return (cx, cy) for rect/circle/ellipse elements."""
    tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
    try:
        if tag == "rect":
            x = float(elem.get("x") or 0)
            y = float(elem.get("y") or 0)
            w = float(elem.get("width") or 0)
            h = float(elem.get("height") or 0)
            return x + w / 2, y + h / 2
        elif tag in ("circle", "ellipse"):
            cx = float(elem.get("cx") or elem.get("x") or 0)
            cy = float(elem.get("cy") or elem.get("y") or 0)
            return cx, cy
    except (TypeError, ValueError):
        pass
    return None


def _fallback_parse_svg(root: ET.Element) -> Tuple[List[Dict], List[Dict]]:
    """Extract nodes/edges from plain SVG using geometry heuristics."""
    # Collect all text elements with their approximate positions
    text_items: List[Dict] = []
    for elem in root.iter():
        if elem.tag == _ns("text") or elem.tag == "text":
            label = "".join(elem.itertext()).strip()
            if not label:
                continue
            try:
                x = float(elem.get("x") or elem.get("cx") or 0)
                y = float(elem.get("y") or elem.get("cy") or 0)
            except (TypeError, ValueError):
                x, y = 0.0, 0.0
            text_items.append({"label": label, "x": x, "y": y})

    if not text_items:
        return [], []

    # Each unique text becomes a node; deduplicate by label
    seen: Dict[str, Dict] = {}
    for item in text_items:
        label = item["label"]
        if label not in seen:
            seen[label] = {
                "id": str(uuid.uuid4())[:8],
                "label": label,
                "type": "unknown",
                "x": item["x"],
                "y": item["y"],
                "w": 120.0,
                "h": 60.0,
            }

    nodes = list(seen.values())

    # Infer edges from line/polyline/path elements — map endpoints to nearest node
    label_index = {n["label"]: n for n in nodes}

    def _nearest(x: float, y: float) -> Optional[str]:
        best_id, best_d = None, float("inf")
        for n in nodes:
            d = ((n["x"] - x) ** 2 + (n["y"] - y) ** 2) ** 0.5
            if d < best_d:
                best_d = d
                best_id = n["id"]
        return best_id if best_d < 200 else None  # 200px threshold

    edges: List[Dict] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag not in ("line", "polyline", "path"):
            continue

        x1 = y1 = x2 = y2 = None
        if tag == "line":
            try:
                x1 = float(elem.get("x1") or 0)
                y1 = float(elem.get("y1") or 0)
                x2 = float(elem.get("x2") or 0)
                y2 = float(elem.get("y2") or 0)
            except (TypeError, ValueError):
                continue
        elif tag == "polyline":
            pts_str = elem.get("points") or ""
            pts = [float(v) for v in re.split(r"[,\s]+", pts_str.strip()) if v]
            if len(pts) >= 4:
                x1, y1 = pts[0], pts[1]
                x2, y2 = pts[-2], pts[-1]
        elif tag == "path":
            d = elem.get("d") or ""
            coords = re.findall(r"[-+]?\d*\.?\d+", d)
            if len(coords) >= 4:
                try:
                    x1, y1 = float(coords[0]), float(coords[1])
                    x2, y2 = float(coords[-2]), float(coords[-1])
                except (IndexError, ValueError):
                    continue

        if x1 is None:
            continue

        src = _nearest(x1, y1)
        tgt = _nearest(x2, y2)
        if src and tgt and src != tgt:
            # Check for existing edge to avoid duplicates
            dup = any(
                e["from_id"] == src and e["to_id"] == tgt for e in edges
            )
            if not dup:
                edges.append({
                    "id": str(uuid.uuid4())[:8],
                    "from_id": src,
                    "to_id": tgt,
                    "label": "",
                    "direction": "directed",
                })

    return nodes, edges


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_svg(path: str | Path) -> Dict[str, Any]:
    """Parse a Gliffy-exported or generic SVG file into a graph dict.

    Returns:
        {
          "nodes": [...],
          "edges": [...],
          "source": "gliffy" | "generic",
          "filename": str,
        }
    """
    path = Path(path)
    content = path.read_text(encoding="utf-8", errors="replace")

    # Try Gliffy JSON embedded in <desc>
    root = ET.fromstring(content)
    source = "generic"
    nodes: List[Dict] = []
    edges: List[Dict] = []

    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag == "desc":
            desc_text = (elem.text or "").strip()
            # Gliffy may wrap the JSON in extra whitespace or a comment
            try:
                data = json.loads(desc_text)
                if data.get("contentType") == "application/gliffy+json":
                    nodes, edges = _parse_gliffy_json(data)
                    source = "gliffy"
                    break
            except (json.JSONDecodeError, ValueError):
                pass

    if source != "gliffy":
        nodes, edges = _fallback_parse_svg(root)

    return {
        "nodes": nodes,
        "edges": edges,
        "source": source,
        "filename": path.name,
    }


# Re-export as the canonical public name used in this package
parse_gliffy_svg = parse_svg
