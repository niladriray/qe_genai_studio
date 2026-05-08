"""File loaders for Knowledge Base ingestion.

Each loader returns a list of `(text, piece_metadata)` tuples. `piece_metadata`
carries a location hint (page / slide / line_range) that the chunker attaches
to every derived chunk so citations can point back to the source region.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Tuple

TEXT_EXTS  = {".txt", ".md", ".markdown"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
SVG_EXTS   = {".svg"}


MIME_BY_EXT = {
    ".pdf":      "application/pdf",
    ".docx":     "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx":     "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt":      "application/vnd.ms-powerpoint",
    ".txt":      "text/plain",
    ".md":       "text/markdown",
    ".markdown": "text/markdown",
    ".png":      "image/png",
    ".jpg":      "image/jpeg",
    ".jpeg":     "image/jpeg",
    ".gif":      "image/gif",
    ".bmp":      "image/bmp",
    ".webp":     "image/webp",
    ".svg":      "image/svg+xml",
}


def detect_mime(path: str) -> str:
    ext = Path(path).suffix.lower()
    return MIME_BY_EXT.get(ext, "application/octet-stream")


def is_image_mime(mime: str) -> bool:
    # SVG is XML-based; route through the text/loader path, not PIL.
    return mime.startswith("image/") and mime != "image/svg+xml"


def load_pdf(path: str) -> List[Tuple[str, Dict]]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    out: List[Tuple[str, Dict]] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            out.append((text, {"page": i}))
    return out


def load_docx(path: str) -> List[Tuple[str, Dict]]:
    import docx2txt

    text = docx2txt.process(path) or ""
    if not text.strip():
        return []
    return [(text, {})]


def load_pptx(path: str) -> List[Tuple[str, Dict]]:
    from pptx import Presentation

    prs = Presentation(path)
    out: List[Tuple[str, Dict]] = []
    for i, slide in enumerate(prs.slides, start=1):
        parts: List[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    for run in para.runs:
                        if run.text:
                            parts.append(run.text)
            elif hasattr(shape, "text") and shape.text:
                parts.append(shape.text)
        slide_text = "\n".join(parts).strip()
        if slide_text:
            out.append((slide_text, {"slide": i}))
    return out


def load_text(path: str) -> List[Tuple[str, Dict]]:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return []
    return [(text, {})]


def load_svg(path: str, source_filename: str | None = None) -> List[Tuple[str, Dict]]:
    """Load a Gliffy SVG diagram as searchable text and commit it to DiagramGraphStore.

    Each SVG produces two text chunks:
      - "components" chunk: node labels + types (for semantic entity lookup)
      - "integrations" chunk: edge relationships as natural-language sentences

    Also calls DiagramGraphStore.add_diagram() so the graph is queryable for
    impact analysis regardless of whether the SVG was uploaded via Diagram Studio.
    """
    import shutil
    import uuid
    from pathlib import Path as _Path

    try:
        from models.diagrams.svg_parser import parse_svg
        from models.diagrams.graph_store import get_graph_store
    except Exception:
        return []

    try:
        result = parse_svg(path)
    except Exception:
        return []

    nodes = result.get("nodes") or []
    edges = result.get("edges") or []
    # Use the original uploaded filename when available (temp path otherwise)
    diagram_name = source_filename or _Path(path).name

    if not nodes:
        return []

    # Stable diagram_id: derived from original filename so re-uploads of the
    # same file don't create duplicate graph store entries.
    try:
        id_seed = source_filename or str(_Path(path).resolve())
        diagram_id = uuid.uuid5(uuid.NAMESPACE_URL, id_seed).hex[:12]
        uploads_dir = _Path(__file__).parent.parent.parent / "chromadb" / "diagrams" / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        dest = uploads_dir / f"{diagram_id}.svg"
        if not dest.exists():
            shutil.copy2(path, dest)
        get_graph_store().add_diagram(
            diagram_id=diagram_id,
            nodes=nodes,
            edges=edges,
            diagram_name=diagram_name,
        )
    except Exception:
        pass  # graph store failure must not block text indexing

    # Build a node-centric text chunk for semantic search
    _SKIP_TYPES = {"", "unknown", "ShapeStrokeFill", "Shape", "Text", None}
    node_lines = [f"- {n['label']}" + (f" ({n['type']})" if n.get("type") not in _SKIP_TYPES else "")
                  for n in nodes if n.get("label")]
    components_text = (
        f"Diagram: {diagram_name}\n\n"
        f"Components ({len(nodes)}):\n" + "\n".join(node_lines)
    )

    # Build an edge/integration text chunk
    id_to_label = {n["id"]: n["label"] for n in nodes if n.get("label")}
    edge_lines = []
    for e in edges:
        src = id_to_label.get(str(e.get("from_id")), e.get("from_id", "?"))
        tgt = id_to_label.get(str(e.get("to_id")),   e.get("to_id",   "?"))
        lbl = e.get("label", "")
        edge_lines.append(f"- {src} → {tgt}" + (f" [{lbl}]" if lbl else ""))

    integrations_text = (
        f"Diagram: {diagram_name}\n\n"
        f"Integrations ({len(edges)}):\n" + "\n".join(edge_lines)
    )

    out: List[Tuple[str, Dict]] = []
    if components_text.strip():
        out.append((components_text, {"section": "components"}))
    if integrations_text.strip() and edge_lines:
        out.append((integrations_text, {"section": "integrations"}))
    return out


LOADERS: Dict[str, Callable[[str], List[Tuple[str, Dict]]]] = {
    "application/pdf": load_pdf,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": load_docx,
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": load_pptx,
    "text/plain":     load_text,
    "text/markdown":  load_text,
    "image/svg+xml":  load_svg,
}


def load(path: str, mime: str | None = None,
         source_filename: str | None = None) -> Tuple[str, List[Tuple[str, Dict]]]:
    """Dispatch to the right loader. Returns (mime, pieces)."""
    mime = mime or detect_mime(path)
    loader = LOADERS.get(mime)
    if loader is None:
        raise ValueError(f"Unsupported mime type for KB ingestion: {mime}")
    # SVG loader accepts source_filename to record the original name in the graph store
    if mime == "image/svg+xml":
        return mime, loader(path, source_filename=source_filename)
    return mime, loader(path)
