"""Batch entity resolution across all committed diagrams.

When 200+ diagrams have been ingested with inconsistent application names
(e.g. "PaymentGateway", "Payment GW", "PmtGateway"), this module clusters
raw labels using rapidfuzz similarity and optionally asks the LLM to suggest
a canonical name for each low-confidence cluster.

Usage
-----
    from models.diagrams.entity_resolver import BatchEntityResolver
    resolver = BatchEntityResolver()
    clusters = resolver.find_conflict_clusters()
    # clusters = [{"group": ["PaymentGateway", "Payment GW"], "suggested": "PaymentGateway"}, ...]
    # Then show in UI for human confirmation, then call:
    registry.merge_canonicals(cluster["group"], accepted_canonical)
"""

from __future__ import annotations

import itertools
import json
from typing import Any, Dict, List, Optional, Tuple

from configs import settings_store
from models.diagrams.entity_registry import EntityRegistry, get_registry
from models.diagrams.graph_store import DiagramGraphStore, get_graph_store
from utilities.customlogger import logger


class BatchEntityResolver:
    """Cluster raw node labels and suggest canonical names for each group."""

    def __init__(
        self,
        registry: Optional[EntityRegistry] = None,
        graph_store: Optional[DiagramGraphStore] = None,
    ) -> None:
        self._registry = registry or get_registry()
        self._store = graph_store or get_graph_store()

    # ------------------------------------------------------------------
    # Step 1: collect all raw labels from the graph
    # ------------------------------------------------------------------

    def _all_raw_labels(self) -> List[str]:
        """Return every raw alias and canonical name known to the registry."""
        g = self._store.get_graph()
        labels = set()
        # All node keys are canonical names
        for node in g.nodes:
            labels.add(node)
        # All raw aliases
        for raw in self._registry.get_alias_map():
            labels.add(raw)
        return list(labels)

    # ------------------------------------------------------------------
    # Step 2: cluster by rapidfuzz similarity
    # ------------------------------------------------------------------

    def _cluster_labels(
        self, labels: List[str], threshold: int
    ) -> List[List[str]]:
        """Group labels that are pairwise similar above `threshold`."""
        try:
            from rapidfuzz import fuzz
        except ImportError:
            logger.warning("rapidfuzz not installed; skipping entity clustering")
            return []

        n = len(labels)
        # Union-Find for grouping
        parent = list(range(n))

        def _find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def _union(a, b):
            ra, rb = _find(a), _find(b)
            if ra != rb:
                parent[ra] = rb

        for i, j in itertools.combinations(range(n), 2):
            score = fuzz.WRatio(labels[i], labels[j])
            if score >= threshold:
                _union(i, j)

        # Group by root
        groups: Dict[int, List[str]] = {}
        for i, label in enumerate(labels):
            root = _find(i)
            groups.setdefault(root, []).append(label)

        # Return only groups with > 1 member (actual conflicts)
        return [sorted(group) for group in groups.values() if len(group) > 1]

    # ------------------------------------------------------------------
    # Step 3: suggest canonical names via LLM (optional)
    # ------------------------------------------------------------------

    def _suggest_canonicals_llm(
        self, clusters: List[List[str]]
    ) -> List[Dict[str, Any]]:
        """Ask the LLM to suggest a canonical name for each conflict group."""
        if not settings_store.get("diagrams.entity.llm_resolve", True):
            return [{"group": g, "suggested": g[0]} for g in clusters]

        batch_size = settings_store.get("diagrams.entity.llm_batch_size", 50)
        results: List[Dict[str, Any]] = []

        # Process in batches to respect token limits
        for i in range(0, len(clusters), batch_size):
            batch = clusters[i : i + batch_size]
            batch_results = self._llm_batch(batch)
            results.extend(batch_results)

        return results

    def _llm_batch(self, clusters: List[List[str]]) -> List[Dict[str, Any]]:
        """Call the LLM to canonicalise one batch of clusters."""
        try:
            from models.llm_factory import build_llm
            from langchain_core.messages import HumanMessage, SystemMessage

            cluster_text = "\n".join(
                f"{i + 1}. {json.dumps(group)}" for i, group in enumerate(clusters)
            )
            prompt = (
                "You are resolving inconsistent application/service names from architecture diagrams.\n"
                "Each numbered group below contains variant spellings of the SAME application.\n"
                "For each group, choose the best canonical name (the most formal, complete name).\n"
                "Respond ONLY with a JSON array of strings — one canonical per group, in order.\n"
                "Example: [\"PaymentGateway\", \"OrderService\", \"InventoryDB\"]\n\n"
                f"Groups:\n{cluster_text}"
            )

            llm = build_llm()
            response = llm.invoke([
                SystemMessage(content="You are an application naming canonicalisation tool."),
                HumanMessage(content=prompt),
            ])
            raw = (response.content or "").strip()

            # Strip markdown fences
            import re
            raw = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`")
            suggestions = json.loads(raw)

            results = []
            for j, group in enumerate(clusters):
                suggested = suggestions[j] if j < len(suggestions) else group[0]
                results.append({"group": group, "suggested": str(suggested).strip()})
            return results

        except Exception as exc:
            logger.warning("LLM entity suggestion failed: %s", exc)
            return [{"group": g, "suggested": g[0]} for g in clusters]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def find_conflict_clusters(self) -> List[Dict[str, Any]]:
        """Return conflict clusters with suggested canonical names.

        Each element: {"group": [raw_label, ...], "suggested": canonical_str}
        """
        threshold = settings_store.get("diagrams.entity.fuzzy_threshold", 85)
        labels = self._all_raw_labels()

        if len(labels) < 2:
            return []

        logger.info(
            "BatchEntityResolver: clustering %d labels with threshold %d",
            len(labels), threshold,
        )
        clusters = self._cluster_labels(labels, threshold)
        logger.info("BatchEntityResolver: found %d conflict groups", len(clusters))

        if not clusters:
            return []

        return self._suggest_canonicals_llm(clusters)

    def auto_resolve(self) -> int:
        """Automatically apply high-confidence clusters (score >= threshold + 5).

        Returns the number of groups merged without human review.
        This is suitable for the initial bulk ingest where manual review
        of 200+ diagrams is impractical for obvious abbreviation variants.
        """
        clusters = self.find_conflict_clusters()
        if not clusters:
            return 0

        threshold = settings_store.get("diagrams.entity.fuzzy_threshold", 85)
        high_threshold = min(threshold + 5, 100)

        try:
            from rapidfuzz import fuzz
        except ImportError:
            return 0

        merged = 0
        for cluster in clusters:
            group = cluster["group"]
            suggested = cluster.get("suggested") or group[0]
            # Only auto-merge if all pairs score above high_threshold
            all_high = all(
                fuzz.WRatio(a, b) >= high_threshold
                for a, b in itertools.combinations(group, 2)
            )
            if all_high:
                self._registry.merge_canonicals(group, suggested)
                merged += 1

        if merged:
            self._store.rebuild_from_registry()
            logger.info("BatchEntityResolver.auto_resolve: merged %d groups", merged)

        return merged
