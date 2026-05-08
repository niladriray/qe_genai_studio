"""Bulk-ingest SVG diagram files into the Diagram Knowledge Base.

Run from the project root:

    python bulk_ingest_diagrams.py /path/to/svg/folder

Options:
    --pattern GLOB    Filename glob (default: **/*.svg)
    --dry-run         Parse and validate without writing to the graph store
    --continue-on-error  Skip bad files instead of stopping (default: True)

What it does for each SVG:
  1. Parses Gliffy JSON from the <desc> element (or falls back to generic SVG parse)
  2. Copies the file to chromadb/diagrams/uploads/ so SVG highlighting works later
  3. Commits nodes + edges to DiagramGraphStore (chromadb/diagrams/graph.json)

After ingestion, start the app and use Diagram Studio → Resolve Entities to
merge inconsistent node names across diagrams before running impact queries.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import uuid
from pathlib import Path

# Allow running from the project root without installing the package.
sys.path.insert(0, str(Path(__file__).parent))

from models.diagrams.graph_store import get_graph_store
from models.diagrams.svg_parser import parse_svg
from utilities.customlogger import logger

_UPLOADS_DIR = Path(__file__).parent / "chromadb" / "diagrams" / "uploads"
_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def ingest_file(svg_path: Path, dry_run: bool = False) -> dict:
    """Parse a single SVG and commit it to the graph store.

    Returns a stats dict with keys: diagram_id, name, nodes, edges, status, error.
    """
    file_id = uuid.uuid5(uuid.NAMESPACE_URL, str(svg_path.resolve())).hex[:12]
    name = svg_path.name

    try:
        graph = parse_svg(svg_path)
    except Exception as exc:
        return {"diagram_id": file_id, "name": name, "status": "parse_error", "error": str(exc)}

    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []

    if not nodes:
        return {"diagram_id": file_id, "name": name, "nodes": 0, "edges": 0,
                "status": "skipped", "error": "no nodes extracted"}

    if dry_run:
        return {"diagram_id": file_id, "name": name, "nodes": len(nodes),
                "edges": len(edges), "status": "dry_run"}

    # Copy SVG to uploads dir so SVG highlighting can find it by diagram_id
    dest = _UPLOADS_DIR / f"{file_id}.svg"
    if not dest.exists():
        shutil.copy2(svg_path, dest)

    try:
        stats = get_graph_store().add_diagram(
            diagram_id=file_id,
            nodes=nodes,
            edges=edges,
            diagram_name=name,
        )
        return {
            "diagram_id": file_id,
            "name": name,
            "nodes": stats.get("nodes_added", 0),
            "edges": stats.get("edges_added", 0),
            "total_nodes": stats.get("total_nodes", 0),
            "total_edges": stats.get("total_edges", 0),
            "status": "ok",
        }
    except Exception as exc:
        return {"diagram_id": file_id, "name": name, "status": "store_error", "error": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bulk-ingest SVG diagrams into the Diagram Knowledge Base."
    )
    parser.add_argument("directory", help="Directory to search for SVG files")
    parser.add_argument("--pattern", default="**/*.svg",
                        help="Glob pattern (default: **/*.svg)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Parse only, do not write to the graph store")
    parser.add_argument("--stop-on-error", action="store_true",
                        help="Stop on first failure (default: continue)")
    args = parser.parse_args()

    search_root = Path(args.directory).expanduser().resolve()
    if not search_root.exists():
        print(f"ERROR: directory not found: {search_root}")
        sys.exit(1)

    svg_files = sorted(search_root.glob(args.pattern))
    if not svg_files:
        print(f"No SVG files found under {search_root} matching '{args.pattern}'")
        sys.exit(0)

    mode = "DRY RUN — " if args.dry_run else ""
    print(f"\n{mode}Ingesting {len(svg_files)} SVG file(s) from {search_root}\n")
    print(f"{'File':<50}  {'Status':<12}  {'Nodes':>6}  {'Edges':>6}")
    print("-" * 80)

    ok = skipped = errors = 0
    total_nodes_added = total_edges_added = 0

    for svg_path in svg_files:
        rel = svg_path.relative_to(search_root) if svg_path.is_relative_to(search_root) else svg_path.name
        result = ingest_file(svg_path, dry_run=args.dry_run)

        status = result.get("status", "?")
        n = result.get("nodes", "-")
        e = result.get("edges", "-")
        error = result.get("error", "")

        flag = ""
        if status == "ok":
            ok += 1
            total_nodes_added += int(n)
            total_edges_added += int(e)
        elif status in ("skipped", "dry_run"):
            skipped += 1
            flag = f"  [{error}]" if error else ""
        else:
            errors += 1
            flag = f"  ERROR: {error}"
            if args.stop_on_error:
                print(f"  {str(rel):<50}  {status:<12}  {flag}")
                sys.exit(1)

        print(f"  {str(rel):<50}  {status:<12}  {str(n):>6}  {str(e):>6}{flag}")

    # Final summary
    store = get_graph_store()
    gs = store.stats()
    print("\n" + "=" * 80)
    print(f"  Done.  Processed: {len(svg_files)}  |  "
          f"Ingested: {ok}  |  Skipped: {skipped}  |  Errors: {errors}")
    if not args.dry_run:
        print(f"  New nodes added this run: {total_nodes_added} "
              f"| New edges: {total_edges_added}")
        print(f"  Graph total: {gs['nodes']} nodes, {gs['edges']} edges "
              f"across {gs['diagrams']} diagrams")
    print("=" * 80)
    print()
    if not args.dry_run and ok:
        print("Next step: open Diagram Studio → 'Resolve Entities' tab to merge")
        print("inconsistent application names across diagrams before running impact queries.\n")


if __name__ == "__main__":
    main()
