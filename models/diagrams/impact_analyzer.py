"""Impact analysis engine — BFS traversal of the application dependency graph.

Given a natural-language query like "OrderService is being refactored, what
should be regression tested?", this module:

  1. Resolves the target application name from the query via semantic entity
     lookup (fuzzy match against DiagramGraphStore nodes).
  2. Performs a directed BFS from the resolved node, traversing both in-edges
     (upstream dependents) and out-edges (downstream dependencies).
  3. Returns an ImpactResult with the ordered list of impacted nodes, the
     traversal paths, and the diagram IDs that should be highlighted.

The chat engine calls this when it detects impact-intent keywords in the query
and merges the result into the chat response.
"""

from __future__ import annotations

import collections
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from configs import settings_store
from models.diagrams.entity_registry import get_registry
from models.diagrams.graph_store import DiagramGraphStore, get_graph_store
from utilities.customlogger import logger


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass
class ImpactedNode:
    name: str
    direction: str          # "upstream" | "downstream" | "root"
    depth: int
    path: List[str]         # canonical names from root to this node
    edge_labels: List[str]  # edge labels along the path


@dataclass
class ImpactResult:
    root_node: str
    impacted_nodes: List[ImpactedNode]
    diagram_ids: List[str]   # diagrams that should be highlighted
    max_depth_reached: bool  # True if BFS was capped by max_depth


# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

def _is_impact_query(question: str) -> bool:
    """Return True if the question appears to be an impact-analysis query."""
    kw_setting = settings_store.get(
        "diagrams.impact.intent_keywords",
        "impact,regression,regress,dependent,dependency,dependencies,integrate,"
        "integration,upstream,downstream,affected,change,changing,refactor",
    )
    keywords = [k.strip() for k in kw_setting.split(",") if k.strip()]
    q_lower = question.lower()
    return any(kw in q_lower for kw in keywords)


# ---------------------------------------------------------------------------
# Entity extraction from query
# ---------------------------------------------------------------------------

def _extract_candidate_app(question: str, graph_store: DiagramGraphStore) -> Optional[str]:
    """Try to find the application name being queried about.

    Strategy:
    1. Try every 1-, 2-, and 3-gram in the question against the graph store's
       find_node() (which does exact + registry + substring matching).
    2. Return the first match found, preferring longer token windows.
    """
    tokens = question.replace(",", " ").replace(".", " ").split()
    # Try 3-grams, then 2-grams, then 1-grams
    for window in (3, 2, 1):
        for i in range(len(tokens) - window + 1):
            candidate = " ".join(tokens[i : i + window])
            found = graph_store.find_node(candidate)
            if found:
                return found
    return None


# ---------------------------------------------------------------------------
# BFS traversal
# ---------------------------------------------------------------------------

def _bfs(
    graph_store: DiagramGraphStore,
    root: str,
    max_depth: int,
) -> ImpactResult:
    """BFS in both directions (upstream + downstream) from `root`."""
    import networkx as nx
    g = graph_store.get_graph()

    if root not in g:
        return ImpactResult(
            root_node=root, impacted_nodes=[], diagram_ids=[], max_depth_reached=False
        )

    visited: Set[str] = {root}
    queue: collections.deque = collections.deque()
    # (node, direction, depth, path_so_far, edge_labels_so_far)
    queue.append((root, "root", 0, [root], []))

    impacted: List[ImpactedNode] = []
    max_depth_reached = False

    while queue:
        node, direction, depth, path, edge_labels = queue.popleft()

        if node != root:
            impacted.append(ImpactedNode(
                name=node,
                direction=direction,
                depth=depth,
                path=list(path),
                edge_labels=list(edge_labels),
            ))

        if max_depth > 0 and depth >= max_depth:
            if queue or g.out_edges(node) or g.in_edges(node):
                max_depth_reached = True
            continue

        # Downstream: follow out-edges
        for _, tgt, edata in g.out_edges(node, data=True):
            if tgt not in visited:
                visited.add(tgt)
                el = edata.get("label") or ""
                queue.append((
                    tgt, "downstream", depth + 1,
                    path + [tgt], edge_labels + [el],
                ))

        # Upstream: follow in-edges
        for src, _, edata in g.in_edges(node, data=True):
            if src not in visited:
                visited.add(src)
                el = edata.get("label") or ""
                queue.append((
                    src, "upstream", depth + 1,
                    path + [src], edge_labels + [el],
                ))

    # Find diagrams that contain the root and at least one impacted node
    impacted_names = [n.name for n in impacted]
    relevant_diagrams = graph_store.get_diagrams_for_nodes([root])
    # Also include diagrams containing any impacted node
    for name in impacted_names:
        node_diags = set()
        if name in g.nodes:
            node_diags = set(g.nodes[name].get("diagram_ids") or [])
        relevant_diagrams |= node_diags

    return ImpactResult(
        root_node=root,
        impacted_nodes=impacted,
        diagram_ids=sorted(relevant_diagrams),
        max_depth_reached=max_depth_reached,
    )


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def format_impact_answer(result: ImpactResult, query: str) -> str:
    """Format an ImpactResult as a readable markdown answer section."""
    if not result.impacted_nodes:
        return (
            f"\n\n---\n**Impact Analysis — {result.root_node}**\n\n"
            "No integrated applications found in the diagram graph. "
            "Upload and commit architecture diagrams in Diagram Studio to enable impact analysis."
        )

    upstream = [n for n in result.impacted_nodes if n.direction == "upstream"]
    downstream = [n for n in result.impacted_nodes if n.direction == "downstream"]

    lines = [
        f"\n\n---\n**Impact Analysis — {result.root_node}**",
        "",
        f"Found **{len(result.impacted_nodes)}** integrated applications "
        f"({len(upstream)} upstream, {len(downstream)} downstream).",
        "",
    ]

    def _path_str(n: ImpactedNode) -> str:
        steps = []
        for i in range(len(n.path) - 1):
            el = n.edge_labels[i] if i < len(n.edge_labels) else ""
            arrow = f" —[{el}]→ " if el else " → "
            steps.append(n.path[i] + arrow)
        steps.append(n.path[-1])
        return "".join(steps)

    if downstream:
        lines.append("**Downstream (this change flows TO these apps):**")
        for n in sorted(downstream, key=lambda x: x.depth):
            lines.append(f"- `{n.name}` (depth {n.depth}) · path: {_path_str(n)}")
        lines.append("")

    if upstream:
        lines.append("**Upstream (these apps depend ON the changed app):**")
        for n in sorted(upstream, key=lambda x: x.depth):
            lines.append(f"- `{n.name}` (depth {n.depth}) · path: {_path_str(n)}")
        lines.append("")

    if result.max_depth_reached:
        lines.append("_⚠ Traversal depth limit reached — deeper dependencies may exist._")

    if result.diagram_ids:
        lines.append(
            f"_Relevant diagrams: {', '.join(result.diagram_ids[:5])}"
            + (" …" if len(result.diagram_ids) > 5 else "") + "_"
        )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class ImpactAnalyzer:
    """Resolves entity + traverses graph + returns ImpactResult."""

    def __init__(self, graph_store: Optional[DiagramGraphStore] = None) -> None:
        self._store = graph_store or get_graph_store()

    def analyze(
        self,
        query: str,
        max_depth: int = 0,
    ) -> Optional[ImpactResult]:
        """Return an ImpactResult for `query`, or None if no entity found.

        max_depth=0 means unlimited traversal.
        """
        if not _is_impact_query(query):
            return None

        cfg_depth = int(settings_store.get("diagrams.impact.max_depth", 0) or 0)
        effective_depth = max_depth if max_depth > 0 else cfg_depth

        root = _extract_candidate_app(query, self._store)
        if not root:
            logger.info("ImpactAnalyzer: no entity found in query: %s", query[:80])
            return None

        logger.info("ImpactAnalyzer: traversing from '%s' (max_depth=%d)", root, effective_depth)
        result = _bfs(self._store, root, effective_depth)
        logger.info(
            "ImpactAnalyzer: %d impacted nodes, %d diagrams",
            len(result.impacted_nodes), len(result.diagram_ids),
        )
        return result
