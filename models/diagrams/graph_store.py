"""DiagramGraphStore — NetworkX-backed directed graph with JSON persistence.

Each uploaded SVG/PNG diagram contributes nodes and edges to a shared
directed graph.  Nodes are keyed by canonical application name (resolved
via EntityRegistry); edges carry integration metadata (label, direction,
source diagrams).

Storage layout
--------------
  chromadb/diagrams/
    graph.json          — serialised NetworkX graph (node + edge attrs)
    entity_registry.json  — managed by EntityRegistry
    uploads/            — source SVG/image files (managed by DiagramService)

Thread safety: all public mutating methods hold _lock.
"""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import networkx as nx

from models.diagrams.entity_registry import EntityRegistry, get_registry
from utilities.customlogger import logger

_DIAGRAMS_ROOT = Path(__file__).parent.parent.parent / "chromadb" / "diagrams"
_GRAPH_FILE = _DIAGRAMS_ROOT / "graph.json"


class DiagramGraphStore:
    """Manages the application-dependency graph built from diagram files.

    Node attributes (stored in NetworkX):
        canonical_name  str   — authoritative app name
        aliases         list  — raw labels that resolved to this node
        type            str   — shape type hint from SVG parser
        diagram_ids     list  — diagrams where this app appears
        description     str   — auto-generated or user-supplied description

    Edge attributes:
        label           str   — e.g. "REST API", "DB", ""
        direction       str   — "directed" | "undirected"
        diagram_ids     list  — diagrams where this edge appears
        edge_id         str   — stable UUID for this logical edge
    """

    def __init__(
        self,
        path: Path = _GRAPH_FILE,
        registry: Optional[EntityRegistry] = None,
    ) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._registry = registry or get_registry()
        self._g: nx.DiGraph = nx.DiGraph()
        self._diagram_nodes: Dict[str, Set[str]] = {}  # diagram_id → {canonical_names}
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text())
            self._g = nx.node_link_graph(data.get("graph", {}), directed=True, multigraph=False, edges="links")
            self._diagram_nodes = {
                k: set(v) for k, v in data.get("diagram_nodes", {}).items()
            }
            logger.info(
                "DiagramGraphStore: loaded %d nodes, %d edges from %s",
                self._g.number_of_nodes(), self._g.number_of_edges(), self._path,
            )
        except Exception as exc:
            logger.warning("DiagramGraphStore: load failed (%s), starting empty", exc)
            self._g = nx.DiGraph()
            self._diagram_nodes = {}

    def _save(self) -> None:
        try:
            data = {
                "graph": nx.node_link_data(self._g, edges="links"),
                "diagram_nodes": {k: list(v) for k, v in self._diagram_nodes.items()},
            }
            self._path.write_text(json.dumps(data, indent=2))
        except Exception as exc:
            logger.warning("DiagramGraphStore: save failed: %s", exc)

    # ------------------------------------------------------------------
    # Diagram ingestion
    # ------------------------------------------------------------------

    def add_diagram(
        self,
        diagram_id: str,
        nodes: List[Dict],
        edges: List[Dict],
        diagram_name: str = "",
    ) -> Dict[str, int]:
        """Merge a parsed diagram's nodes/edges into the global graph.

        Each raw node label is resolved to a canonical name via the registry
        (fuzzy-match or auto-register).  Returns stats dict.

        Args:
            diagram_id:   stable ID for this diagram file
            nodes:        list from svg_parser — {id, label, type, x, y, w, h}
            edges:        list from svg_parser — {id, from_id, to_id, label, direction}
            diagram_name: human-readable filename for display
        """
        with self._lock:
            added_nodes = 0
            added_edges = 0
            node_set: Set[str] = set()

            # Pass 1: build id → canonical map so parent_id references can be resolved
            id_to_canonical: Dict[str, str] = {}
            for n in nodes:
                raw_label = (n.get("label") or "").strip()
                if not raw_label:
                    continue
                canonical = self._registry.resolve_or_register(raw_label)
                id_to_canonical[str(n["id"])] = canonical

            # Pass 2: add/update nodes with parent attribute
            for n in nodes:
                raw_label = (n.get("label") or "").strip()
                if not raw_label:
                    continue
                canonical = id_to_canonical[str(n["id"])]
                node_set.add(canonical)

                # Resolve parent_id (if present) to a canonical name
                raw_parent_id = n.get("parent_id")
                parent_canonical = id_to_canonical.get(str(raw_parent_id)) if raw_parent_id else None

                if canonical not in self._g:
                    self._g.add_node(
                        canonical,
                        canonical_name=canonical,
                        aliases=[raw_label] if raw_label.lower() != canonical.lower() else [],
                        type=n.get("type", "unknown"),
                        diagram_ids=[diagram_id],
                        description="",
                        parent=parent_canonical,
                    )
                    added_nodes += 1
                else:
                    attrs = self._g.nodes[canonical]
                    if diagram_id not in attrs.get("diagram_ids", []):
                        attrs.setdefault("diagram_ids", []).append(diagram_id)
                    alias_list = attrs.setdefault("aliases", [])
                    if raw_label not in alias_list and raw_label.lower() != canonical.lower():
                        alias_list.append(raw_label)
                    # Only set parent if not already recorded
                    if parent_canonical and not attrs.get("parent"):
                        attrs["parent"] = parent_canonical

            for e in edges:
                src_id = e.get("from_id")
                tgt_id = e.get("to_id")
                src_canon = id_to_canonical.get(str(src_id))
                tgt_canon = id_to_canonical.get(str(tgt_id))
                if not src_canon or not tgt_canon or src_canon == tgt_canon:
                    continue

                label = e.get("label") or ""
                direction = e.get("direction", "directed")

                if self._g.has_edge(src_canon, tgt_canon):
                    edata = self._g.edges[src_canon, tgt_canon]
                    if diagram_id not in edata.get("diagram_ids", []):
                        edata.setdefault("diagram_ids", []).append(diagram_id)
                else:
                    self._g.add_edge(
                        src_canon,
                        tgt_canon,
                        edge_id=str(uuid.uuid4())[:8],
                        label=label,
                        direction=direction,
                        diagram_ids=[diagram_id],
                    )
                    added_edges += 1
                    # For undirected intent: add reverse edge too
                    if direction == "undirected" and not self._g.has_edge(tgt_canon, src_canon):
                        self._g.add_edge(
                            tgt_canon,
                            src_canon,
                            edge_id=str(uuid.uuid4())[:8],
                            label=label,
                            direction=direction,
                            diagram_ids=[diagram_id],
                        )

            self._diagram_nodes[diagram_id] = node_set
            self._save()

            return {
                "diagram_id": diagram_id,
                "nodes_added": added_nodes,
                "edges_added": added_edges,
                "total_nodes": self._g.number_of_nodes(),
                "total_edges": self._g.number_of_edges(),
            }

    def remove_diagram(self, diagram_id: str) -> Dict[str, int]:
        """Remove all nodes/edges that originated only from `diagram_id`."""
        with self._lock:
            removed_nodes = 0
            removed_edges = 0

            # Remove diagram_id from edges; delete edges with no remaining diagrams
            for u, v, data in list(self._g.edges(data=True)):
                diags = data.get("diagram_ids", [])
                if diagram_id in diags:
                    diags.remove(diagram_id)
                if not diags:
                    self._g.remove_edge(u, v)
                    removed_edges += 1

            # Remove diagram_id from nodes; delete nodes with no remaining diagrams
            for node in list(self._g.nodes):
                attrs = self._g.nodes[node]
                diags = attrs.get("diagram_ids", [])
                if diagram_id in diags:
                    diags.remove(diagram_id)
                if not diags:
                    self._g.remove_node(node)
                    removed_nodes += 1

            self._diagram_nodes.pop(diagram_id, None)
            self._save()

            return {"nodes_removed": removed_nodes, "edges_removed": removed_edges}

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_graph(self) -> nx.DiGraph:
        """Return the live NetworkX DiGraph (read-only intent)."""
        return self._g

    def get_node(self, canonical: str) -> Optional[Dict[str, Any]]:
        if canonical in self._g:
            return {"name": canonical, **self._g.nodes[canonical]}
        return None

    def find_node(self, query: str) -> Optional[str]:
        """Find a canonical name by exact or fuzzy match against node labels."""
        # Exact match
        if query in self._g:
            return query
        # Registry lookup
        resolved = self._registry.resolve(query)
        if resolved and resolved in self._g:
            return resolved
        # Substring fallback
        q_lower = query.lower()
        for node in self._g.nodes:
            if q_lower in node.lower():
                return node
        return None

    def get_neighbors(
        self, canonical: str, direction: str = "both"
    ) -> List[Dict[str, Any]]:
        """Return direct neighbors with edge metadata.

        direction: "downstream" (out-edges), "upstream" (in-edges), "both"
        """
        if canonical not in self._g:
            return []
        results = []
        if direction in ("downstream", "both"):
            for _, tgt, data in self._g.out_edges(canonical, data=True):
                results.append({"node": tgt, "rel": "downstream", **data})
        if direction in ("upstream", "both"):
            for src, _, data in self._g.in_edges(canonical, data=True):
                results.append({"node": src, "rel": "upstream", **data})
        return results

    def get_children(self, canonical: str) -> List[str]:
        """Return canonical names of all nodes whose parent is `canonical`."""
        return [
            n for n, attrs in self._g.nodes(data=True)
            if attrs.get("parent") == canonical
        ]

    def get_diagrams_for_nodes(self, node_names: List[str]) -> Set[str]:
        """Return diagram IDs that contain ALL of the given node names."""
        if not node_names:
            return set()
        sets = [
            self._diagram_nodes.get(d, set())
            for d in self._diagram_nodes
            if all(n in self._diagram_nodes.get(d, set()) for n in node_names)
        ]
        result: Set[str] = set()
        for d_id, node_set in self._diagram_nodes.items():
            if all(n in node_set for n in node_names):
                result.add(d_id)
        return result

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "nodes": self._g.number_of_nodes(),
                "edges": self._g.number_of_edges(),
                "diagrams": len(self._diagram_nodes),
            }

    def rebuild_from_registry(self) -> None:
        """Re-wire node keys after a bulk entity rename/merge.

        Replaces alias-keyed nodes with their new canonical names.
        """
        with self._lock:
            mapping: Dict[str, str] = {}
            for node in list(self._g.nodes):
                resolved = self._registry.resolve(node)
                if resolved and resolved != node:
                    mapping[node] = resolved
            if mapping:
                nx.relabel_nodes(self._g, mapping, copy=False)
                # Rebuild diagram_nodes index
                for d_id, node_set in self._diagram_nodes.items():
                    self._diagram_nodes[d_id] = {
                        mapping.get(n, n) for n in node_set
                    }
                self._save()
                logger.info(
                    "DiagramGraphStore: relabelled %d nodes after registry update",
                    len(mapping),
                )


# Module-level singleton
_store: Optional[DiagramGraphStore] = None
_store_lock = threading.Lock()


def get_graph_store() -> DiagramGraphStore:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = DiagramGraphStore()
    return _store
