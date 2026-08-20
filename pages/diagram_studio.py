"""Diagram Studio page — upload SVG/image diagrams, edit via draw.io, commit to KB.

Workflow:
  1. Upload a Gliffy SVG, PNG, JPG, or PDF diagram.
  2. The app parses/converts it to mxGraph XML (svg_parser or vision_converter).
  3. The draw.io iframe opens pre-populated with the extracted graph.
  4. User corrects node labels / edges in draw.io.
  5. "Save to KB" commits the edited graph to DiagramGraphStore.

The JS bridge (assets/diagram_studio.js) handles postMessage communication
with the draw.io embed iframe.
"""

from __future__ import annotations

import base64
import json
import tempfile
import threading
import traceback
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import dash
import dash_bootstrap_components as dbc
from dash import Input, Output, State, callback_context, dcc, html

from models.diagrams.drawio_serializer import drawio_xml_to_graph, graph_to_drawio_xml
from models.diagrams.entity_registry import get_registry
from models.diagrams.graph_store import get_graph_store
from models.diagrams.svg_parser import parse_svg
from utilities.customlogger import logger

# ---------------------------------------------------------------------------
# Background conversion state
# ---------------------------------------------------------------------------
_CONV_STATE: Dict[str, Dict[str, Any]] = {}
_CONV_LOCK = threading.Lock()

# Persistent uploads directory
_UPLOADS_DIR = Path(__file__).parent.parent / "chromadb" / "diagrams" / "uploads"
_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Accepted file types
_ACCEPT = ".svg,.png,.jpg,.jpeg,.pdf"

# draw.io embed URL — proto=json for postMessage API
_DRAWIO_URL = (
    "https://embed.diagrams.net"
    "?embed=1&spin=1&proto=json&saveAndExit=1&noSaveBtn=0"
    "&modified=unsavedChanges&libraries=0"
)


# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------

def _card(children, **kwargs):
    return dbc.Card(
        dbc.CardBody(children, className="p-3"),
        className="mb-3 shadow-sm",
        **kwargs,
    )


def _diagram_card(entry: Dict) -> html.Div:
    diagram_id = entry.get("diagram_id", "")
    name = entry.get("name", "unknown")
    nodes = entry.get("nodes_total", 0)
    edges = entry.get("edges_total", 0)
    source = entry.get("source", "")
    return html.Div(
        [
            html.Div(
                [
                    html.Span(name, className="fw-semibold text-truncate",
                              style={"maxWidth": "160px", "display": "inline-block"}),
                    html.Small(
                        f"{nodes}N · {edges}E · {source}",
                        className="text-muted ms-2",
                    ),
                ],
                className="d-flex align-items-center justify-content-between flex-wrap",
            ),
        ],
        id={"type": "ds-diagram-card", "id": diagram_id},
        className="ds-diagram-card p-2 mb-1 rounded cursor-pointer",
        style={"border": "1px solid #e2e8f0", "cursor": "pointer"},
        n_clicks=0,
    )


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

layout = html.Div(
    [
        # Stores
        dcc.Store(id="ds-pending-xml",    data=None),
        dcc.Store(id="ds-pending-title",  data=None),  # original filename → draw.io title
        dcc.Store(id="ds-send-ack",       data=None),
        dcc.Store(id="ds-send-title-ack", data=None),
        dcc.Store(id="ds-current-diagram", data={}),
        dcc.Store(id="ds-committed-list",  data=[]),
        dcc.Store(id="ds-resolve-clusters", data=[]),

        # Hidden textarea receives XML from draw.io via JS
        dcc.Textarea(id="ds-drawio-output", value="", style={"display": "none"}),

        # Conversion polling interval
        dcc.Interval(id="ds-conv-interval", interval=800, n_intervals=0, disabled=True),

        # ---- Flex layout: narrow sidebar | wide editor ----------------------
        html.Div(
            [
                # ---- Sidebar (220 px fixed) ----------------------------------
                html.Div(
                    [
                        html.H5("Diagram Studio",
                                className="fw-bold mb-3",
                                style={"color": "#1e3a5f", "fontSize": "1rem"}),

                        # Upload zone
                        dcc.Upload(
                            id="ds-upload",
                            children=html.Div([
                                html.Span("↑", style={"fontSize": "20px"}),
                                html.Br(),
                                html.Small("Drop SVG, PNG, JPG or PDF",
                                           className="text-muted"),
                            ], className="text-center py-2"),
                            accept=_ACCEPT,
                            multiple=True,
                            style={
                                "border": "2px dashed #93c5fd",
                                "borderRadius": "8px",
                                "cursor": "pointer",
                                "background": "#eff6ff",
                            },
                            className="mb-1",
                        ),
                        html.Div(id="ds-upload-status",
                                 className="small text-muted mb-3",
                                 style={"minHeight": "18px"}),

                        # Save to KB
                        dbc.Button(
                            "Save to KB",
                            id="ds-save-btn",
                            color="primary",
                            size="sm",
                            className="w-100 mb-1",
                            disabled=True,
                        ),
                        html.Div(id="ds-save-status",
                                 className="small text-muted mb-3",
                                 style={"minHeight": "18px"}),

                        html.Hr(className="my-2"),

                        html.H6("Committed Diagrams",
                                className="fw-semibold mb-2 text-secondary",
                                style={"fontSize": "0.75rem", "textTransform": "uppercase",
                                       "letterSpacing": "0.05em"}),
                        html.Div(
                            id="ds-diagram-cards",
                            style={"overflowY": "auto", "flex": "1"},
                        ),
                    ],
                    style={
                        "width": "220px",
                        "minWidth": "220px",
                        "display": "flex",
                        "flexDirection": "column",
                        "paddingRight": "14px",
                        "borderRight": "1px solid #e2e8f0",
                        "height": "100%",
                    },
                ),

                # ---- Editor (fills remaining width) -------------------------
                html.Div(
                    [
                        dbc.Tabs(
                            [
                                dbc.Tab(
                                    label="Editor",
                                    tab_id="ds-tab-editor",
                                    children=[
                                        html.Iframe(
                                            id="ds-drawio-iframe",
                                            src=_DRAWIO_URL,
                                            style={
                                                "width": "100%",
                                                "height": "calc(100vh - 185px)",
                                                "border": "1px solid #e2e8f0",
                                                "borderRadius": "0 0 8px 8px",
                                                "display": "block",
                                            },
                                        ),
                                    ],
                                ),
                                dbc.Tab(
                                    label="Entity Aliases",
                                    tab_id="ds-tab-aliases",
                                    children=[
                                        html.P(
                                            "Raw labels from the current diagram mapped to canonical names.",
                                            className="text-muted small mt-3",
                                        ),
                                        html.Div(id="ds-aliases-table"),
                                    ],
                                ),
                                dbc.Tab(
                                    label="Resolve Entities",
                                    tab_id="ds-tab-resolve",
                                    children=[
                                        html.P(
                                            "Run batch entity resolution to merge inconsistent "
                                            "application names across all committed diagrams.",
                                            className="text-muted small mt-3",
                                        ),
                                        dbc.Button(
                                            "Run Entity Resolution",
                                            id="ds-resolve-btn",
                                            color="secondary",
                                            size="sm",
                                            className="mb-3",
                                        ),
                                        html.Div(id="ds-resolve-status"),
                                        html.Div(id="ds-resolve-groups"),
                                        dbc.Button(
                                            "Apply Accepted Merges",
                                            id="ds-resolve-apply-btn",
                                            color="success",
                                            size="sm",
                                            className="mt-2",
                                            style={"display": "none"},
                                        ),
                                    ],
                                ),
                            ],
                            id="ds-view-tabs",
                            active_tab="ds-tab-editor",
                        ),
                    ],
                    style={
                        "flex": "1",
                        "minWidth": 0,
                        "paddingLeft": "14px",
                    },
                ),
            ],
            style={
                "display": "flex",
                "alignItems": "flex-start",
                "height": "calc(100vh - 110px)",
            },
        ),
    ],
    className="p-3",
    style={"overflow": "hidden"},
)


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------

def register_callbacks(app):

    # ---- Clientside: push diagram title to JS bridge (set BEFORE xml) ------
    app.clientside_callback(
        """
        function(title) {
            if (title && window._dsDiagramStudio) {
                window._dsDiagramStudio.setPendingTitle(title);
            }
            return window.dash_clientside.no_update;
        }
        """,
        Output("ds-send-title-ack", "data"),
        Input("ds-pending-title", "data"),
        prevent_initial_call=True,
    )

    # ---- Clientside: send pending XML to draw.io iframe -------------------
    app.clientside_callback(
        """
        function(xml) {
            if (!xml) return window.dash_clientside.no_update;
            if (window._dsDiagramStudio) {
                window._dsDiagramStudio.setPendingXml(xml);
            }
            return window.dash_clientside.no_update;
        }
        """,
        Output("ds-send-ack", "data"),
        Input("ds-pending-xml", "data"),
        prevent_initial_call=True,
    )

    # ---- Upload: parse file, convert, store XML ---------------------------
    @app.callback(
        Output("ds-pending-xml",   "data"),
        Output("ds-pending-title", "data"),
        Output("ds-upload-status", "children"),
        Output("ds-current-diagram", "data"),
        Output("ds-save-btn", "disabled"),
        Output("ds-conv-interval", "disabled"),
        Input("ds-upload", "contents"),
        State("ds-upload", "filename"),
        prevent_initial_call=True,
    )
    def on_upload(contents, filename):
        if not contents or not filename:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, True, True

        # multi=True: Dash passes lists when >1 file is dropped; normalise to list
        if isinstance(contents, list):
            # Bulk SVG-only path: auto-commit all files without editor review
            if len(contents) > 1:
                results = []
                for c, fn in zip(contents, filename):
                    if Path(fn).suffix.lower() != ".svg":
                        results.append(f"⚠ {fn}: only SVG supported for bulk upload")
                        continue
                    try:
                        _, b64 = c.split(",", 1)
                        raw = base64.b64decode(b64)
                        fid = uuid.uuid4().hex[:10]
                        sp = _UPLOADS_DIR / f"{fid}.svg"
                        sp.write_bytes(raw)
                        g = parse_svg(sp)
                        if not g.get("nodes"):
                            results.append(f"⚠ {fn}: no nodes found")
                            continue
                        stats = get_graph_store().add_diagram(
                            diagram_id=fid,
                            nodes=g["nodes"],
                            edges=g["edges"],
                            diagram_name=fn,
                        )
                        results.append(
                            f"✓ {fn}: {stats['nodes_added']}N {stats['edges_added']}E added"
                        )
                    except Exception as exc:
                        results.append(f"✗ {fn}: {exc}")
                gs = get_graph_store().stats()
                status = (
                    html.Div([
                        html.Div(f"Bulk import: {len(contents)} files",
                                 className="fw-semibold"),
                        html.Div(f"Graph: {gs['nodes']} nodes · {gs['edges']} edges",
                                 className="text-muted"),
                        html.Details([
                            html.Summary("File results"),
                            html.Ul([html.Li(r, style={"fontSize": "11px"}) for r in results]),
                        ], className="mt-1"),
                    ])
                )
                return dash.no_update, dash.no_update, status, dash.no_update, True, True
            # Single file in list — unwrap
            contents, filename = contents[0], filename[0]

        ext = Path(filename).suffix.lower()
        # Title shown inside draw.io and pre-fills the export filename
        title = Path(filename).stem + ".svg"

        try:
            header, b64 = contents.split(",", 1)
            raw_bytes = base64.b64decode(b64)
        except Exception as exc:
            return None, None, f"Upload error: {exc}", {}, True, True

        # Save to uploads dir
        file_id = uuid.uuid4().hex[:10]
        save_path = _UPLOADS_DIR / f"{file_id}{ext}"
        save_path.write_bytes(raw_bytes)

        if ext == ".svg":
            try:
                graph = parse_svg(save_path)
                xml = graph_to_drawio_xml(graph["nodes"], graph["edges"])
                diagram_data = {
                    "diagram_id": file_id,
                    "name": filename,
                    "source": graph.get("source", "gliffy"),
                    "graph": graph,
                    "file_path": str(save_path),
                }
                return xml, title, f"Parsed {len(graph['nodes'])} nodes from {filename}", diagram_data, False, True
            except Exception as exc:
                logger.error("SVG parse error: %s", exc)
                return None, None, f"Parse error: {exc}", {}, True, True

        elif ext in (".png", ".jpg", ".jpeg", ".pdf"):
            # Vision conversion is slow — kick off in background, poll via interval
            def _run_conversion(fid: str, path: Path, fname: str, ttl: str) -> None:
                import time
                from models.diagrams.vision_converter import convert_image_to_graph
                try:
                    start = time.time()
                    with _CONV_LOCK:
                        _CONV_STATE[fid] = {"status": "running", "name": fname, "step": "Starting…", "pct": 0, "elapsed": 0}

                    def _progress_cb(step: str, pct: int) -> None:
                        with _CONV_LOCK:
                            _CONV_STATE[fid]["step"] = step
                            _CONV_STATE[fid]["pct"] = pct
                            _CONV_STATE[fid]["elapsed"] = int(time.time() - start)

                    result = convert_image_to_graph(path, progress_callback=_progress_cb)
                    if result.get("error"):
                        raise RuntimeError(result["error"])
                    xml = graph_to_drawio_xml(result["nodes"], result["edges"])
                    with _CONV_LOCK:
                        _CONV_STATE[fid] = {
                            "status": "done",
                            "xml": xml,
                            "graph": result,
                            "name": fname,
                            "title": ttl,
                        }
                except Exception as exc:
                    with _CONV_LOCK:
                        _CONV_STATE[fid] = {"status": "error", "error": str(exc), "name": fname}

            t = threading.Thread(
                target=_run_conversion, args=(file_id, save_path, filename, title), daemon=True
            )
            t.start()

            diagram_data = {
                "diagram_id": file_id,
                "name": filename,
                "source": "vision",
                "graph": None,
                "file_path": str(save_path),
                "pending": True,
            }
            return None, None, f"Converting {filename} with GPT-4V…", diagram_data, True, False

        else:
            return None, None, f"Unsupported file type: {ext}", {}, True, True

    # ---- Poll vision conversion progress ----------------------------------
    @app.callback(
        Output("ds-pending-xml",   "data", allow_duplicate=True),
        Output("ds-pending-title", "data", allow_duplicate=True),
        Output("ds-upload-status", "children", allow_duplicate=True),
        Output("ds-current-diagram", "data", allow_duplicate=True),
        Output("ds-save-btn", "disabled", allow_duplicate=True),
        Output("ds-conv-interval", "disabled", allow_duplicate=True),
        Input("ds-conv-interval", "n_intervals"),
        State("ds-current-diagram", "data"),
        prevent_initial_call=True,
    )
    def poll_conversion(_, diagram_data):
        if not diagram_data or not diagram_data.get("pending"):
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, True

        fid = diagram_data.get("diagram_id")
        with _CONV_LOCK:
            state = _CONV_STATE.get(fid) or {}

        if state.get("status") == "running":
            pct = state.get("pct", 0)
            step = state.get("step", "Converting…")
            elapsed = state.get("elapsed", 0)
            elapsed_str = f"{elapsed}s" if elapsed < 60 else f"{elapsed // 60}m {elapsed % 60}s"
            progress_ui = html.Div([
                dbc.Progress(
                    value=pct,
                    max=100,
                    striped=True,
                    animated=True,
                    color="info",
                    style={"height": "8px"},
                    className="mb-1",
                ),
                html.Div(
                    [
                        html.Span(step, className="text-muted", style={"fontSize": "0.7rem"}),
                        html.Span(f" · {elapsed_str}", className="text-muted", style={"fontSize": "0.7rem"}),
                    ],
                    className="d-flex justify-content-between",
                ),
            ])
            return dash.no_update, dash.no_update, progress_ui, dash.no_update, True, False

        if state.get("status") == "done":
            updated = {**diagram_data, "pending": False, "graph": state.get("graph")}
            nodes = len((state.get("graph") or {}).get("nodes") or [])
            title = state.get("title") or (Path(diagram_data.get("name", "diagram")).stem + ".svg")
            return state["xml"], title, f"Converted {nodes} nodes from {diagram_data.get('name')}", updated, False, True

        if state.get("status") == "error":
            return None, None, f"Conversion failed: {state.get('error')}", {}, True, True

        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, True, False

    # ---- Save to KB: read draw.io output, commit to graph store -----------
    @app.callback(
        Output("ds-save-status", "children"),
        Output("ds-committed-list", "data"),
        Input("ds-save-btn", "n_clicks"),
        State("ds-drawio-output", "value"),
        State("ds-current-diagram", "data"),
        State("ds-committed-list", "data"),
        prevent_initial_call=True,
    )
    def save_to_kb(n_clicks, drawio_xml, diagram_data, committed):
        if not n_clicks or not diagram_data:
            return dash.no_update, dash.no_update

        xml_to_parse = drawio_xml or ""
        graph = {}

        if xml_to_parse.strip().startswith("<"):
            graph = drawio_xml_to_graph(xml_to_parse)
        elif diagram_data.get("graph"):
            graph = diagram_data["graph"]

        nodes = graph.get("nodes") or []
        edges = graph.get("edges") or []

        if not nodes:
            return "No nodes found — edit the diagram or check conversion.", dash.no_update

        diagram_id = diagram_data.get("diagram_id") or uuid.uuid4().hex[:10]
        name = diagram_data.get("name", "unknown")

        try:
            stats = get_graph_store().add_diagram(
                diagram_id=diagram_id,
                nodes=nodes,
                edges=edges,
                diagram_name=name,
            )
        except Exception as exc:
            logger.error("DiagramGraphStore.add_diagram failed: %s\n%s", exc, traceback.format_exc())
            return f"Save failed: {exc}", dash.no_update

        entry = {
            "diagram_id": diagram_id,
            "name": name,
            "source": diagram_data.get("source", ""),
            "nodes_total": stats.get("nodes_added", len(nodes)),
            "edges_total": stats.get("edges_added", len(edges)),
        }
        # Deduplicate by diagram_id
        updated = [c for c in (committed or []) if c["diagram_id"] != diagram_id]
        updated.insert(0, entry)

        msg = (
            f"Saved: {stats.get('nodes_added', 0)} new nodes, "
            f"{stats.get('edges_added', 0)} new edges. "
            f"Graph total: {stats.get('total_nodes', 0)} nodes, {stats.get('total_edges', 0)} edges."
        )
        return msg, updated

    # ---- Render diagram cards ---------------------------------------------
    @app.callback(
        Output("ds-diagram-cards", "children"),
        Input("ds-committed-list", "data"),
    )
    def render_diagram_cards(committed):
        if not committed:
            return html.Small("No diagrams committed yet.", className="text-muted")
        return [_diagram_card(e) for e in committed]

    # ---- Entity aliases table for current diagram -------------------------
    @app.callback(
        Output("ds-aliases-table", "children"),
        Input("ds-current-diagram", "data"),
        Input("ds-view-tabs", "active_tab"),
    )
    def render_aliases_table(diagram_data, active_tab):
        if active_tab != "ds-tab-aliases" or not diagram_data:
            return dash.no_update

        graph = diagram_data.get("graph") or {}
        nodes = graph.get("nodes") or []
        if not nodes:
            return html.Small("Upload a diagram first.", className="text-muted")

        registry = get_registry()
        rows = []
        for n in nodes:
            raw = (n.get("label") or "").strip()
            if not raw:
                continue
            canonical = registry.resolve(raw) or raw
            rows.append(
                html.Tr([
                    html.Td(raw, className="small"),
                    html.Td("→", className="text-muted px-2"),
                    html.Td(canonical, className="small fw-semibold"),
                ])
            )

        if not rows:
            return html.Small("No nodes with labels.", className="text-muted")

        return dbc.Table(
            [
                html.Thead(html.Tr([
                    html.Th("Raw Label", className="small"),
                    html.Th(""),
                    html.Th("Canonical Name", className="small"),
                ])),
                html.Tbody(rows),
            ],
            size="sm",
            hover=True,
            striped=True,
            className="mt-2",
        )

    # ---- Entity resolution: run batch resolver ----------------------------
    @app.callback(
        Output("ds-resolve-status", "children"),
        Output("ds-resolve-clusters", "data"),
        Output("ds-resolve-groups", "children"),
        Output("ds-resolve-apply-btn", "style"),
        Input("ds-resolve-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def run_entity_resolution(_):
        try:
            from models.diagrams.entity_resolver import BatchEntityResolver
            resolver = BatchEntityResolver()
            clusters = resolver.find_conflict_clusters()
        except Exception as exc:
            return f"Resolution failed: {exc}", [], html.Div(), {"display": "none"}

        if not clusters:
            return "No naming conflicts found across committed diagrams.", [], html.Div(), {"display": "none"}

        # Render conflict groups
        group_cards = []
        for i, cluster in enumerate(clusters):
            group_cards.append(
                dbc.Card(
                    dbc.CardBody([
                        html.Small(f"Group {i + 1} — {len(cluster['group'])} variants:",
                                   className="text-muted"),
                        html.Ul([html.Li(lbl, className="small") for lbl in cluster["group"]], className="mb-1"),
                        dbc.InputGroup([
                            dbc.InputGroupText("Canonical:", className="small"),
                            dbc.Input(
                                id={"type": "ds-canonical-input", "index": i},
                                value=cluster.get("suggested") or cluster["group"][0],
                                size="sm",
                            ),
                        ], size="sm"),
                    ], className="p-2"),
                    className="mb-2",
                )
            )

        msg = f"Found {len(clusters)} conflict groups. Review and accept below."
        return msg, clusters, group_cards, {"display": "inline-block"}

    # ---- Entity resolution: apply accepted merges -------------------------
    @app.callback(
        Output("ds-resolve-status", "children", allow_duplicate=True),
        Output("ds-resolve-groups", "children", allow_duplicate=True),
        Output("ds-resolve-apply-btn", "style", allow_duplicate=True),
        Input("ds-resolve-apply-btn", "n_clicks"),
        State("ds-resolve-clusters", "data"),
        State({"type": "ds-canonical-input", "index": dash.ALL}, "value"),
        prevent_initial_call=True,
    )
    def apply_entity_merges(n_clicks, clusters, canonical_values):
        if not n_clicks or not clusters:
            return dash.no_update, dash.no_update, dash.no_update

        registry = get_registry()
        merged = 0
        for i, cluster in enumerate(clusters):
            if i >= len(canonical_values):
                break
            winner = (canonical_values[i] or "").strip()
            if not winner:
                continue
            registry.merge_canonicals(cluster["group"], winner)
            merged += 1

        # Rebuild graph edges with new canonical names
        try:
            get_graph_store().rebuild_from_registry()
        except Exception as exc:
            logger.warning("rebuild_from_registry failed: %s", exc)

        return f"Applied {merged} merges. Graph re-wired.", html.Div(), {"display": "none"}
