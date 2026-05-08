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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auto_layout(nodes: List[Dict]) -> List[Dict]:
    """Assign grid positions to nodes that all have x=0, y=0."""
    all_zero = all(
        (n.get("x") or 0) == 0 and (n.get("y") or 0) == 0
        for n in nodes
    )
    if not all_zero:
        return nodes
    result = []
    for i, n in enumerate(nodes):
        col = i % _GRID_COLS
        row = i // _GRID_COLS
        result.append({
            **n,
            "x": _GRID_ORIGIN_X + col * _GRID_GAP_X,
            "y": _GRID_ORIGIN_Y + row * _GRID_GAP_Y,
        })
    return result


# ---------------------------------------------------------------------------
# Graph dict → mxGraph XML
# ---------------------------------------------------------------------------

def graph_to_drawio_xml(nodes: List[Dict], edges: List[Dict]) -> str:
    """Convert graph {nodes, edges} to draw.io mxGraph XML string."""
    nodes = _auto_layout(nodes)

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

    # Build id-normalised node map
    id_map: Dict[str, str] = {}  # original id → stable mxCell id

    for n in nodes:
        orig_id = str(n.get("id") or uuid.uuid4())
        cell_id = f"node-{orig_id}"
        id_map[orig_id] = cell_id

        node_type = (n.get("type") or "unknown").lower()
        fill = n.get("fill")
        stroke = n.get("stroke")
        if fill or stroke:
            # Use colors preserved from the source diagram (e.g. Gliffy ShapeStrokeFill)
            fc = fill or "#ffffff"
            sc = stroke or "#000000"
            style = f"rounded=1;whiteSpace=wrap;html=1;fillColor={fc};strokeColor={sc};"
        else:
            style = _NODE_STYLE_MAP.get(node_type, _DEFAULT_NODE_STYLE)
        label = n.get("label") or ""
        x = float(n.get("x") or 0)
        y = float(n.get("y") or 0)
        w = float(n.get("w") or _DEFAULT_W)
        h = float(n.get("h") or _DEFAULT_H)

        cell = ET.SubElement(root_cell, "mxCell",
            id=cell_id,
            value=label,
            style=style,
            parent="1",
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
        }

    for cell_id, c in cell_map.items():
        if c["is_vertex"] and not c["is_edge"]:
            # Infer node type from style
            style = c["style"].lower()
            if "cylinder" in style:
                ntype = "database"
            elif "fillcolor=#d5e8d4" in style or "green" in style:
                ntype = "ui"
            elif "fillcolor=#ffe6cc" in style or "orange" in style:
                ntype = "external"
            elif "fillcolor=#dae8fc" in style or "blue" in style:
                ntype = "service"
            else:
                ntype = "unknown"

            nodes.append({
                "id": cell_id,
                "label": c["label"],
                "type": ntype,
                "x": c["x"],
                "y": c["y"],
                "w": c["w"],
                "h": c["h"],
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
