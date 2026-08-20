"""Serialize a {nodes, edges} graph dict to draw.io mxGraph XML.

draw.io's embed API accepts mxGraph XML to load a diagram.  This module
converts the extracted graph (from svg_parser or vision_converter) into that
XML format so the draw.io iframe opens pre-populated for editing.

It also parses draw.io XML back to a {nodes, edges} dict so that edited
diagrams can be committed back to the graph store.

Layout
------
When nodes have no coordinates (x=0, y=0 for all), a simple grid layout
is applied.  Nodes with coordinates preserve their original positions.
"""

from __future__ import annotations

import math
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET


# ---------------------------------------------------------------------------
# Default visual styles
# ---------------------------------------------------------------------------

_NODE_STYLE_MAP = {
    "service":   "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "database":  "shape=cylinder3;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;fontColor=#333333;",
    "queue":     "shape=mxgraph.cisco.computers_and_peripherals.server;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "ui":        "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;",
    "external":  "rounded=1;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d6b656;",
    "unknown":   "rounded=1;whiteSpace=wrap;html=1;",
}
_DEFAULT_NODE_STYLE = _NODE_STYLE_MAP["unknown"]

_EDGE_STYLE = "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;"
_BIDIR_STYLE = _EDGE_STYLE + "endArrow=block;startArrow=block;"

_DEFAULT_W = 120
_DEFAULT_H = 60
_GRID_COLS = 4
_GRID_GAP_X = 180
_GRID_GAP_Y = 120
_GRID_ORIGIN_X = 40
_GRID_ORIGIN_Y = 40
_CONTAINER_PAD = 20    # px padding around children inside a container
_CONTAINER_HEADER = 30 # px height reserved for the container's title bar

# Canvas scaling constants (image coords → draw.io canvas)
_CANVAS_MARGIN = 40
_LEAF_MIN_W = 80        # minimum leaf node width
_LEAF_MAX_W = 220       # maximum leaf node width (containers auto-sized from children)
_LEAF_H_SHORT = 40      # leaf height for labels ≤ 25 chars (single line)
_LEAF_H_LONG = 56       # leaf height for labels > 25 chars (may need two lines)
_MAX_DIAGRAM_PX = 6000  # hard cap on the long side of the resulting canvas

# Hierarchical layout constants (fallback when image has no coordinates)
_HL_LEAF_W = 160
_HL_LEAF_H = 60
_HL_SIBLING_GAP = 30
_HL_TOP_GAP = 80
_HL_ORIGIN_X = 40
_HL_ORIGIN_Y = 40


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _scale_to_canvas(nodes: List[Dict]) -> List[Dict]:
    """Scale image-space coordinates and assign content-based node sizes.

    Two independent operations applied here:

    1. Position scale — compresses GPT-4V pixel coordinates (which faithfully
       reproduce all original whitespace) to a target canvas proportional to
       diagram complexity.  For N nodes: target ≈ N×80 × N×45 px.  This removes
       the large dead zones while preserving relative topology.

    2. Content-based sizing — each leaf node's w,h is derived from its label
       length (8 px/char + 16 px padding), NOT from GPT-4V estimates.  GPT-4V
       sizes are proportional to the source image (often 150–300 px in a 2000 px
       image), which makes nodes huge on the draw.io canvas.  Label-based sizes
       are predictable and compact.  Container nodes get a proportional
       placeholder; _prepare_hierarchy will auto-size them from their children.

    Keeping positions and sizes independent prevents the old overlap bug where
    position compression + minimum-width clamping made nodes wider than their gaps.
    """
    top_level = [n for n in nodes if not n.get("parent_id")]
    has_coords = any(
        (n.get("x") or 0) != 0 or (n.get("y") or 0) != 0
        for n in top_level
    )
    if not has_coords:
        return nodes  # no image coords — hierarchical layout will handle it

    xs = [float(n.get("x") or 0) for n in nodes]
    ys = [float(n.get("y") or 0) for n in nodes]
    ws = [float(n.get("w") or _DEFAULT_W) for n in nodes]
    hs = [float(n.get("h") or _DEFAULT_H) for n in nodes]

    min_x, min_y = min(xs), min(ys)
    range_x = max(x + w for x, w in zip(xs, ws)) - min_x
    range_y = max(y + h for y, h in zip(ys, hs)) - min_y
    if range_x <= 0 or range_y <= 0:
        return nodes

    # Which node IDs are containers (i.e. have at least one child)?
    container_ids: set = {str(n.get("parent_id")) for n in nodes if n.get("parent_id")}

    # Position scale: target canvas grows with diagram complexity so small
    # diagrams aren't over-stretched and large ones stay compact.
    n_nodes = len(nodes)
    target_w = max(1600, min(_MAX_DIAGRAM_PX, n_nodes * 80))
    target_h = max(900,  min(_MAX_DIAGRAM_PX, n_nodes * 45))
    pos_scale = min(target_w / range_x, target_h / range_y)
    pos_scale = max(pos_scale, 0.3)  # floor: never below 30 % of image coords

    result = []
    for n in nodes:
        n_out = dict(n)
        n_out["x"] = _CANVAS_MARGIN + (float(n.get("x") or 0) - min_x) * pos_scale
        n_out["y"] = _CANVAS_MARGIN + (float(n.get("y") or 0) - min_y) * pos_scale

        label = n.get("label") or ""
        n_chars = len(label)
        is_container = str(n.get("id") or "") in container_ids

        if is_container:
            # Proportional placeholder; _prepare_hierarchy overwrites this with
            # the children's bounding box + padding.
            n_out["w"] = max(float(n.get("w") or _DEFAULT_W) * pos_scale, _LEAF_MIN_W)
            n_out["h"] = max(float(n.get("h") or _DEFAULT_H) * pos_scale, _LEAF_H_SHORT)
        else:
            # Content-based: 8 px per char + 16 px horizontal padding, clamped.
            n_out["w"] = max(_LEAF_MIN_W, min(_LEAF_MAX_W, n_chars * 8 + 16))
            n_out["h"] = _LEAF_H_LONG if n_chars > 25 else _LEAF_H_SHORT

        result.append(n_out)
    return result


def _hierarchical_layout(nodes: List[Dict]) -> List[Dict]:
    """Assign clean absolute positions using a recursive tree layout.

    Fallback used only when image coordinates are absent (all zero).
    Called whenever any node has a parent_id.  Ignores GPT-4V's rough pixel
    estimates entirely and computes tight, evenly-spaced positions bottom-up.

    Algorithm:
      1. Compute natural size for each node bottom-up:
           leaf  → (_HL_LEAF_W, _HL_LEAF_H)
           container → wide enough for children side-by-side + padding
      2. Assign positions top-down:
           top-level nodes → left-to-right at y=_HL_ORIGIN_Y
           children        → left-to-right inside parent, below header band
    Returns nodes with updated x, y, w, h (still absolute — _prepare_hierarchy
    will convert children to parent-relative coords afterwards).
    """
    has_hierarchy = any(n.get("parent_id") for n in nodes)
    if not has_hierarchy:
        return nodes

    # Skip if _scale_to_canvas already assigned positions from image coords
    top_level_has_coords = any(
        (n.get("x") or 0) != 0 or (n.get("y") or 0) != 0
        for n in nodes if not n.get("parent_id")
    )
    if top_level_has_coords:
        return nodes

    nodes = [dict(n) for n in nodes]
    by_id: Dict[str, Dict] = {str(n["id"]): n for n in nodes}

    children_of: Dict[str, List[Dict]] = {}
    for n in nodes:
        p = str(n.get("parent_id") or "")
        if p and p in by_id:
            children_of.setdefault(p, []).append(n)

    # --- Pass 1: compute natural (w, h) bottom-up ---
    size_cache: Dict[str, Tuple[float, float]] = {}

    def _natural_size(nid: str) -> Tuple[float, float]:
        if nid in size_cache:
            return size_cache[nid]
        kids = children_of.get(nid, [])
        if not kids:
            s = (_HL_LEAF_W, _HL_LEAF_H)
        else:
            child_sizes = [_natural_size(str(k["id"])) for k in kids]
            total_w = (
                sum(w for w, _ in child_sizes)
                + (len(kids) - 1) * _HL_SIBLING_GAP
                + 2 * _CONTAINER_PAD
            )
            max_h = max(h for _, h in child_sizes)
            total_h = max_h + _CONTAINER_HEADER + 2 * _CONTAINER_PAD
            s = (max(total_w, _HL_LEAF_W), max(total_h, _HL_LEAF_H))
        size_cache[nid] = s
        return s

    for n in nodes:
        _natural_size(str(n["id"]))

    # --- Pass 2: assign absolute positions top-down ---
    def _place(nid: str, abs_x: float, abs_y: float) -> None:
        node = by_id[nid]
        w, h = size_cache[nid]
        node["x"] = abs_x
        node["y"] = abs_y
        node["w"] = w
        node["h"] = h
        kids = children_of.get(nid, [])
        if kids:
            child_x = abs_x + _CONTAINER_PAD
            child_y = abs_y + _CONTAINER_HEADER + _CONTAINER_PAD
            for kid in kids:
                kid_id = str(kid["id"])
                kw, _ = size_cache[kid_id]
                _place(kid_id, child_x, child_y)
                child_x += kw + _HL_SIBLING_GAP

    top_level = [n for n in nodes if not n.get("parent_id") or str(n.get("parent_id")) not in by_id]
    cur_x = float(_HL_ORIGIN_X)
    for n in top_level:
        nid = str(n["id"])
        w, _ = size_cache[nid]
        _place(nid, cur_x, float(_HL_ORIGIN_Y))
        cur_x += w + _HL_TOP_GAP

    return nodes


def _auto_layout(nodes: List[Dict]) -> List[Dict]:
    """Assign grid positions to top-level nodes that all sit at x=0, y=0.

    Only top-level nodes (no parent_id) are placed in the grid; their children
    are positioned later by _prepare_hierarchy.
    """
    top_level = [n for n in nodes if not n.get("parent_id")]
    has_coords = any(
        (n.get("x") or 0) != 0 or (n.get("y") or 0) != 0
        for n in top_level
    )
    if has_coords:
        return nodes  # GPT-4V provided real coords — use them as-is

    by_id = {str(n.get("id") or ""): n for n in nodes}
    updated: Dict[str, Dict] = {}
    for i, n in enumerate(top_level):
        col = i % _GRID_COLS
        row = i // _GRID_COLS
        updated[str(n.get("id") or "")] = {
            **n,
            "x": _GRID_ORIGIN_X + col * _GRID_GAP_X,
            "y": _GRID_ORIGIN_Y + row * _GRID_GAP_Y,
        }
    return [updated.get(str(n.get("id") or ""), n) for n in nodes]


def _prepare_hierarchy(nodes: List[Dict]) -> List[Dict]:
    """Fix container sizing and convert child coordinates to parent-relative.

    Must be called after _auto_layout.  Works bottom-up (deepest containers
    first) so nested containers are correctly sized before their own parent
    uses them for bounding-box calculations.

    Two passes:
      1. Auto-size each container to tightly wrap its children (+padding).
      2. Relativize each child's x,y by subtracting its parent's absolute x,y.
    """
    nodes = [dict(n) for n in nodes]
    by_id: Dict[str, Dict] = {str(n["id"]): n for n in nodes}

    # Map container_id → list of direct child nodes
    children_of: Dict[str, List[Dict]] = {}
    for n in nodes:
        p = str(n.get("parent_id") or "")
        if p and p in by_id:
            children_of.setdefault(p, []).append(n)

    if not children_of:
        return nodes  # flat diagram — nothing to do

    # _depth = number of container-levels below this node.
    # We must process in ASCENDING order: inner containers (depth=1) before
    # outer ones (depth=2) so that PPO's bounding box uses LOB DSP's
    # already-finalised size, not its original scaled size.
    _depth_cache: Dict[str, int] = {}

    def _depth(nid: str) -> int:
        if nid in _depth_cache:
            return _depth_cache[nid]
        kids = children_of.get(nid, [])
        d = 0 if not kids else 1 + max(_depth(str(c["id"])) for c in kids)
        _depth_cache[nid] = d  # noqa: B023 — intentional closure over local dict
        return d

    for cid in sorted(children_of, key=_depth):   # ascending: inner first, outer last
        container = by_id[cid]
        children = children_of[cid]

        # Absolute bounding box of all direct children (using their final sizes)
        min_x = min(float(c.get("x") or 0) for c in children)
        min_y = min(float(c.get("y") or 0) for c in children)
        max_x = max(float(c.get("x") or 0) + float(c.get("w") or _DEFAULT_W) for c in children)
        max_y = max(float(c.get("y") or 0) + float(c.get("h") or _DEFAULT_H) for c in children)

        # Reposition container to fully wrap its children with padding on all sides
        if min_x != 0 or min_y != 0:
            container["x"] = min_x - _CONTAINER_PAD
            container["y"] = min_y - _CONTAINER_PAD - _CONTAINER_HEADER

        container["w"] = (max_x - float(container["x"])) + _CONTAINER_PAD
        container["h"] = (max_y - float(container["y"])) + _CONTAINER_PAD

    # Snapshot absolute positions BEFORE any relativization so that multi-level
    # nesting (grandparent → parent → child) uses the correct absolute parent
    # position, not the already-relativized one.
    abs_pos: Dict[str, Tuple[float, float]] = {
        str(n["id"]): (float(n.get("x") or 0), float(n.get("y") or 0))
        for n in nodes
    }

    for n in nodes:
        p_id = str(n.get("parent_id") or "")
        if p_id and p_id in abs_pos:
            px, py = abs_pos[p_id]
            n["x"] = float(n.get("x") or 0) - px
            n["y"] = float(n.get("y") or 0) - py
            # Keep child below the container's title bar
            if n["y"] < _CONTAINER_HEADER:
                n["y"] = float(_CONTAINER_HEADER) + _CONTAINER_PAD

    return nodes


# ---------------------------------------------------------------------------
# Graph dict → mxGraph XML
# ---------------------------------------------------------------------------

def graph_to_drawio_xml(nodes: List[Dict], edges: List[Dict]) -> str:
    """Convert graph {nodes, edges} to draw.io mxGraph XML string."""
    nodes = _scale_to_canvas(nodes)      # scale image coords to canvas (preserves topology)
    nodes = _hierarchical_layout(nodes)  # clean tree layout fallback when coords absent
    nodes = _auto_layout(nodes)          # flat grid fallback for diagrams with no nesting
    nodes = _prepare_hierarchy(nodes)    # relativize child coords + size containers

    root_elem = ET.Element("mxGraphModel")
    root_elem.set("dx", "1422")
    root_elem.set("dy", "762")
    root_elem.set("grid", "1")
    root_elem.set("gridSize", "10")
    root_elem.set("guides", "1")
    root_elem.set("tooltips", "1")
    root_elem.set("connect", "1")
    root_elem.set("arrows", "1")
    root_elem.set("fold", "1")
    root_elem.set("page", "1")
    root_elem.set("pageScale", "1")
    root_elem.set("pageWidth", "1169")
    root_elem.set("pageHeight", "827")
    root_elem.set("math", "0")
    root_elem.set("shadow", "0")

    root_cell = ET.SubElement(root_elem, "root")
    ET.SubElement(root_cell, "mxCell", id="0")
    ET.SubElement(root_cell, "mxCell", id="1", parent="0")

    # Build id-normalised node map (pass 1)
    id_map: Dict[str, str] = {}  # original id → stable mxCell id
    for n in nodes:
        orig_id = str(n.get("id") or uuid.uuid4())
        id_map[orig_id] = f"node-{orig_id}"

    # Which original IDs are referenced as parent_id by at least one child?
    container_orig_ids = {str(n.get("parent_id")) for n in nodes if n.get("parent_id")}

    # Emit nodes: containers before children so draw.io parent refs resolve correctly
    def _node_sort_key(n: Dict) -> int:
        return 0 if str(n.get("id") or "") in container_orig_ids else 1

    for n in sorted(nodes, key=_node_sort_key):
        orig_id = str(n.get("id") or uuid.uuid4())
        cell_id = id_map[orig_id]

        node_type = (n.get("type") or "unknown").lower()
        is_container = orig_id in container_orig_ids
        fill = n.get("fill")
        stroke = n.get("stroke")

        if is_container:
            # swimlane puts the label in a dedicated header band so it is never
            # obscured by children.  startSize controls the header height.
            fc = (n.get("fill") or "#f5f5f5")
            sc = (n.get("stroke") or "#666666")
            style = (
                f"swimlane;startSize={_CONTAINER_HEADER};"
                f"rounded=1;whiteSpace=wrap;html=1;"
                f"fillColor={fc};strokeColor={sc};"
                f"collapsible=0;"
            )
        else:
            fill = n.get("fill")
            stroke = n.get("stroke")
            if fill or stroke:
                fc = fill or "#ffffff"
                sc = stroke or "#000000"
                base_style = f"rounded=1;whiteSpace=wrap;html=1;fillColor={fc};strokeColor={sc};"
            else:
                base_style = _NODE_STYLE_MAP.get(node_type, _DEFAULT_NODE_STYLE)
            style = base_style

        label = n.get("label") or ""
        x = float(n.get("x") or 0)
        y = float(n.get("y") or 0)
        w = float(n.get("w") or _DEFAULT_W)
        h = float(n.get("h") or _DEFAULT_H)

        # Resolve parent cell: use parent_id if set, else attach to page root "1"
        raw_parent_id = n.get("parent_id")
        parent_cell_id = id_map.get(str(raw_parent_id)) if raw_parent_id else None
        parent_cell_id = parent_cell_id or "1"

        cell = ET.SubElement(root_cell, "mxCell",
            id=cell_id,
            value=label,
            style=style,
            parent=parent_cell_id,
            vertex="1",
        )
        ET.SubElement(cell, "mxGeometry",
            x=str(x), y=str(y), width=str(w), height=str(h),
            attrib={"as": "geometry"},
        )

    for e in edges:
        orig_from = str(e.get("from_id") or "")
        orig_to = str(e.get("to_id") or "")
        src_id = id_map.get(orig_from)
        tgt_id = id_map.get(orig_to)
        if not src_id or not tgt_id:
            continue

        direction = e.get("direction", "directed")
        style = _BIDIR_STYLE if direction == "undirected" else _EDGE_STYLE
        label = e.get("label") or ""
        edge_id = f"edge-{e.get('id') or uuid.uuid4()}"

        cell = ET.SubElement(root_cell, "mxCell",
            id=edge_id,
            value=label,
            style=style,
            parent="1",
            source=src_id,
            target=tgt_id,
            edge="1",
        )
        ET.SubElement(cell, "mxGeometry", attrib={"relative": "1", "as": "geometry"})

    # ---- Legend -------------------------------------------------------
    # Collect unique (fill, stroke) pairs from nodes that carry colour info.
    # Position the legend below the diagram bounding box.
    colored_nodes = [n for n in nodes if n.get("fill")]
    if colored_nodes:
        seen_colors: dict = {}
        for n in colored_nodes:
            key = (n["fill"], n.get("stroke", "#000000"))
            if key not in seen_colors:
                # Use the node label as a category hint; fall back to fill hex.
                seen_colors[key] = key[0]

        # Determine diagram bounding box bottom edge
        max_y = max(
            (float(n.get("y") or 0) + float(n.get("h") or _DEFAULT_H))
            for n in nodes
        )
        legend_x = float(nodes[0].get("x") or _GRID_ORIGIN_X) if nodes else _GRID_ORIGIN_X
        legend_y = max_y + 40
        swatch_w, swatch_h = 20, 20
        col_w = 160
        cols = 3
        row_gap = 30

        # Legend border
        legend_w = col_w * cols + 20
        legend_rows = (len(seen_colors) + cols - 1) // cols
        legend_h = legend_rows * row_gap + 30
        border_cell = ET.SubElement(root_cell, "mxCell",
            id="legend-border",
            value="",
            style="rounded=1;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#cbd5e1;",
            parent="1",
            vertex="1",
        )
        ET.SubElement(border_cell, "mxGeometry",
            x=str(legend_x - 4), y=str(legend_y - 4),
            width=str(legend_w), height=str(legend_h + 8),
            attrib={"as": "geometry"},
        )
        title_cell = ET.SubElement(root_cell, "mxCell",
            id="legend-title",
            value="<b>Component Type</b>",
            style="text;html=1;align=left;verticalAlign=middle;resizable=0;points=[];autosize=1;",
            parent="1",
            vertex="1",
        )
        ET.SubElement(title_cell, "mxGeometry",
            x=str(legend_x), y=str(legend_y),
            width="140", height="20",
            attrib={"as": "geometry"},
        )

        # Attempt to map fill colors to readable category names
        _COLOR_LABELS = {
            "#dbeafe": "Initiator / Gateway",
            "#dcfce7": "Payment Services",
            "#fef9c3": "Network Connectors",
            "#fee2e2": "Risk & Compliance",
            "#f3e8ff": "Settlement",
            "#f0fdf4": "Notification",
            "#dae8fc": "Service",
            "#d5e8d4": "Platform",
            "#ffe6cc": "External",
            "#f5f5f5": "Data",
        }
        for idx, ((fc, sc), _) in enumerate(seen_colors.items()):
            col = idx % cols
            row = idx // cols
            sx = legend_x + col * col_w
            sy = legend_y + 22 + row * row_gap
            swatch_id = f"legend-swatch-{idx}"
            label_id = f"legend-label-{idx}"
            swatch_style = (
                f"rounded=1;whiteSpace=wrap;html=1;"
                f"fillColor={fc};strokeColor={sc};"
            )
            swatch = ET.SubElement(root_cell, "mxCell",
                id=swatch_id, value="",
                style=swatch_style, parent="1", vertex="1",
            )
            ET.SubElement(swatch, "mxGeometry",
                x=str(sx), y=str(sy),
                width=str(swatch_w), height=str(swatch_h),
                attrib={"as": "geometry"},
            )
            cat_label = _COLOR_LABELS.get(fc.lower(), fc)
            lbl = ET.SubElement(root_cell, "mxCell",
                id=label_id,
                value=cat_label,
                style="text;html=1;align=left;verticalAlign=middle;resizable=0;",
                parent="1",
                vertex="1",
            )
            ET.SubElement(lbl, "mxGeometry",
                x=str(sx + swatch_w + 4), y=str(sy),
                width=str(col_w - swatch_w - 8), height=str(swatch_h),
                attrib={"as": "geometry"},
            )

    return ET.tostring(root_elem, encoding="unicode")


# ---------------------------------------------------------------------------
# mxGraph XML → graph dict
# ---------------------------------------------------------------------------

def drawio_xml_to_graph(xml_string: str) -> Dict[str, Any]:
    """Parse draw.io mxGraph XML back to the standard {nodes, edges} dict.

    Used after the user edits a diagram in the draw.io iframe and clicks Save.
    """
    try:
        root_elem = ET.fromstring(xml_string.strip())
    except ET.ParseError as exc:
        return {"nodes": [], "edges": [], "source": "drawio", "error": str(exc)}

    nodes: List[Dict] = []
    edges: List[Dict] = []

    # Collect all mxCell elements
    cells = root_elem.findall(".//mxCell")
    # id → {label, is_node, geo}
    cell_map: Dict[str, Dict] = {}

    for cell in cells:
        cell_id = cell.get("id")
        if cell_id in ("0", "1", None):
            continue
        label = cell.get("value") or ""
        is_vertex = cell.get("vertex") == "1"
        is_edge = cell.get("edge") == "1"

        geo = cell.find("mxGeometry")
        x = float(geo.get("x") or 0) if geo is not None else 0.0
        y = float(geo.get("y") or 0) if geo is not None else 0.0
        w = float(geo.get("width") or _DEFAULT_W) if geo is not None else float(_DEFAULT_W)
        h = float(geo.get("height") or _DEFAULT_H) if geo is not None else float(_DEFAULT_H)

        cell_map[cell_id] = {
            "label": label,
            "is_vertex": is_vertex,
            "is_edge": is_edge,
            "x": x, "y": y, "w": w, "h": h,
            "source": cell.get("source"),
            "target": cell.get("target"),
            "style": cell.get("style") or "",
            "parent_cell": cell.get("parent"),
        }

    for cell_id, c in cell_map.items():
        if c["is_vertex"] and not c["is_edge"]:
            # Infer node type from style
            style = c["style"].lower()
            if "container=1" in style:
                ntype = "container"
            elif "cylinder" in style:
                ntype = "database"
            elif "fillcolor=#d5e8d4" in style or "green" in style:
                ntype = "ui"
            elif "fillcolor=#ffe6cc" in style or "orange" in style:
                ntype = "external"
            elif "fillcolor=#dae8fc" in style or "blue" in style:
                ntype = "service"
            else:
                ntype = "unknown"

            # parent_id: any parent other than the two draw.io root cells ("0", "1")
            raw_parent = c.get("parent_cell")
            parent_id = raw_parent if raw_parent not in ("0", "1", None) else None

            nodes.append({
                "id": cell_id,
                "label": c["label"],
                "type": ntype,
                "x": c["x"],
                "y": c["y"],
                "w": c["w"],
                "h": c["h"],
                "parent_id": parent_id,
            })

        elif c["is_edge"]:
            src = c.get("source")
            tgt = c.get("target")
            if not src or not tgt:
                continue
            style = c["style"].lower()
            direction = "undirected" if "startarrow" in style else "directed"
            edges.append({
                "id": cell_id,
                "from_id": src,
                "to_id": tgt,
                "label": c["label"],
                "direction": direction,
            })

    return {
        "nodes": nodes,
        "edges": edges,
        "source": "drawio",
    }
