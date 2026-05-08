"""Highlight nodes in an SVG file by injecting a fill/stroke style.

Takes the path to a committed SVG file (as uploaded to chromadb/diagrams/uploads/)
and a list of canonical node names to highlight.  Returns the modified SVG as a
base64 data URI suitable for an html.Img src attribute.

Highlighting strategy
---------------------
1. Parse the SVG XML.
2. For each <text> element whose content matches a node name, walk up the
   DOM to find its enclosing shape element (<rect>, <ellipse>, <path>, etc.)
   within the same <g> group.
3. Inject a highlight fill and stroke on that shape element.
4. Return the modified SVG as a UTF-8 base64 data URI.

Gliffy SVGs use nested <g> elements, each containing a shape and a <text>.
Generic SVGs may have <text> elements at various levels.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Dict, List, Optional, Set
from xml.etree import ElementTree as ET

_SVG_NS = "http://www.w3.org/2000/svg"

# Highlight colours
_HIGHLIGHT_FILL = "#fef08a"      # yellow
_HIGHLIGHT_STROKE = "#f59e0b"    # amber
_HIGHLIGHT_STROKE_WIDTH = "3"

# Root-node highlight (the starting app)
_ROOT_FILL = "#bfdbfe"           # light blue
_ROOT_STROKE = "#2563eb"         # blue


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _find_enclosing_shape(
    tree: ET.ElementTree,
    text_elem: ET.Element,
) -> Optional[ET.Element]:
    """Walk up the element tree from `text_elem` to find its parent shape."""
    # Build child→parent map
    parent_map: Dict[ET.Element, ET.Element] = {}
    for parent in tree.iter():
        for child in parent:
            parent_map[child] = parent

    elem = parent_map.get(text_elem)
    while elem is not None:
        # Look for a sibling or the group's first shape child
        for child in list(elem):
            tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if tag in ("rect", "ellipse", "circle", "path", "polygon"):
                return child
        elem = parent_map.get(elem)
    return None


def highlight_svg(
    svg_path: str | Path,
    node_names: List[str],
    root_name: Optional[str] = None,
) -> str:
    """Return a base64 data URI of the SVG with named nodes highlighted.

    Args:
        svg_path:   Path to the original SVG file.
        node_names: Canonical application names to highlight (yellow).
        root_name:  The root/changed application (highlighted blue).

    Returns:
        ``"data:image/svg+xml;base64,..."`` string or empty string on failure.
    """
    path = Path(svg_path)
    if not path.exists():
        return ""

    try:
        content = path.read_text(encoding="utf-8", errors="replace")
        # Register SVG namespace to avoid ns0: prefixes
        ET.register_namespace("", _SVG_NS)
        tree = ET.parse(path)
        root_elem = tree.getroot()
    except Exception:
        return ""

    highlight_set: Set[str] = {_normalize(n) for n in node_names}
    root_norm = _normalize(root_name) if root_name else None

    # Collect all text elements and their normalized content
    modified = False
    for text_elem in root_elem.iter():
        tag = text_elem.tag.split("}")[-1] if "}" in text_elem.tag else text_elem.tag
        if tag != "text":
            continue

        text_content = _normalize("".join(text_elem.itertext()))
        if not text_content:
            continue

        is_root = root_norm and text_content == root_norm
        is_highlight = text_content in highlight_set

        if not (is_root or is_highlight):
            # Partial substring match: if any highlight name is a substring
            is_highlight = any(h in text_content or text_content in h for h in highlight_set)

        if not (is_root or is_highlight):
            continue

        # Find the enclosing shape and style it
        shape = _find_enclosing_shape(tree, text_elem)
        if shape is not None:
            if is_root:
                shape.set("fill", _ROOT_FILL)
                shape.set("stroke", _ROOT_STROKE)
                shape.set("stroke-width", _HIGHLIGHT_STROKE_WIDTH)
            else:
                shape.set("fill", _HIGHLIGHT_FILL)
                shape.set("stroke", _HIGHLIGHT_STROKE)
                shape.set("stroke-width", _HIGHLIGHT_STROKE_WIDTH)
            modified = True
        else:
            # Fallback: style the text element itself (less visually clean)
            if is_root:
                text_elem.set("fill", _ROOT_STROKE)
                text_elem.set("font-weight", "bold")
            else:
                text_elem.set("fill", _HIGHLIGHT_STROKE)
                text_elem.set("font-weight", "bold")
            modified = True

    if not modified:
        # No matching nodes found — return original, still as data URI
        pass

    # Serialise back to string
    try:
        svg_bytes = ET.tostring(root_elem, encoding="unicode").encode("utf-8")
    except Exception:
        svg_bytes = content.encode("utf-8")

    b64 = base64.b64encode(svg_bytes).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def highlight_svg_from_graph(
    diagram_id: str,
    node_names: List[str],
    root_name: Optional[str] = None,
) -> str:
    """Convenience wrapper that looks up the SVG file by diagram_id."""
    from pathlib import Path
    uploads_dir = Path(__file__).parent.parent.parent / "chromadb" / "diagrams" / "uploads"

    # Find any file with the diagram_id prefix
    matches = list(uploads_dir.glob(f"{diagram_id}*.svg"))
    if not matches:
        return ""
    return highlight_svg(matches[0], node_names, root_name=root_name)
