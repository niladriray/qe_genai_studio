"""Canonical application name registry for diagram nodes.

Maintains a persistent mapping from raw node labels (as they appear in SVG
files) to canonical application names.  Canonical names are the
authoritative identity used in the graph store — multiple aliases in
different diagrams all collapse to the same node in the graph.

Resolution strategy
-------------------
1. Exact match (case-insensitive) — fastest, no cost.
2. Fuzzy match via rapidfuzz WRatio — returns the best canonical name
   above `diagrams.entity.fuzzy_threshold` (default 85).
3. No match — caller decides: register a new canonical, or defer to the
   LLM batch resolver in entity_resolver.py.

Storage: `chromadb/diagrams/entity_registry.json`
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from configs import settings_store
from utilities.customlogger import logger

_DIAGRAMS_ROOT = Path(__file__).parent.parent.parent / "chromadb" / "diagrams"
_REGISTRY_FILE = _DIAGRAMS_ROOT / "entity_registry.json"


class EntityRegistry:
    """Thread-safe registry mapping raw labels → canonical app names."""

    def __init__(self, path: Path = _REGISTRY_FILE) -> None:
        self._path = path
        self._lock = threading.Lock()
        # aliases[raw_lower] = canonical_name
        self._aliases: Dict[str, str] = {}
        # canonicals: set of known canonical names (original case)
        self._canonicals: Dict[str, str] = {}  # lower → original case
        self._load()

    def _load(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text())
            self._aliases = data.get("aliases", {})
            self._canonicals = {c.lower(): c for c in data.get("canonicals", [])}
        except Exception as exc:
            logger.warning("EntityRegistry: failed to load %s: %s", self._path, exc)

    def _save(self) -> None:
        try:
            data = {
                "aliases": self._aliases,
                "canonicals": list(self._canonicals.values()),
            }
            self._path.write_text(json.dumps(data, indent=2, sort_keys=True))
        except Exception as exc:
            logger.warning("EntityRegistry: failed to save %s: %s", self._path, exc)

    # ------------------------------------------------------------------
    # Core resolution
    # ------------------------------------------------------------------

    def resolve(self, raw_label: str) -> Optional[str]:
        """Return the canonical name for `raw_label`, or None if unknown.

        Tries exact-match first, then fuzzy match against known canonicals.
        """
        if not raw_label or not raw_label.strip():
            return None
        key = raw_label.strip().lower()

        with self._lock:
            # 1. Exact alias match
            if key in self._aliases:
                return self._aliases[key]

            # 2. Exact canonical match
            if key in self._canonicals:
                return self._canonicals[key]

            # 3. Fuzzy match against all known canonical names
            return self._fuzzy_match(raw_label)

    def _fuzzy_match(self, raw_label: str) -> Optional[str]:
        """Return the best canonical match above threshold, or None."""
        if not self._canonicals:
            return None
        threshold = settings_store.get("diagrams.entity.fuzzy_threshold", 85)
        try:
            from rapidfuzz import process as fuzz_process, fuzz
            choices = list(self._canonicals.values())
            result = fuzz_process.extractOne(
                raw_label, choices, scorer=fuzz.WRatio, score_cutoff=threshold
            )
            if result:
                match, score, _ = result
                logger.debug(
                    "EntityRegistry: fuzzy '%s' → '%s' (score %.0f)",
                    raw_label, match, score,
                )
                return match
        except ImportError:
            logger.warning("rapidfuzz not installed; fuzzy entity matching disabled")
        return None

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register_canonical(self, canonical: str) -> str:
        """Ensure `canonical` exists as a known canonical name. Returns it."""
        with self._lock:
            lower = canonical.strip().lower()
            if lower not in self._canonicals:
                self._canonicals[lower] = canonical.strip()
                self._save()
        return canonical.strip()

    def register_alias(self, raw_label: str, canonical: str) -> None:
        """Map `raw_label` to `canonical`.  Registers canonical if needed."""
        self.register_canonical(canonical)
        key = raw_label.strip().lower()
        with self._lock:
            if self._aliases.get(key) != canonical:
                self._aliases[key] = canonical
                self._save()

    def resolve_or_register(self, raw_label: str) -> str:
        """Resolve to existing canonical or register `raw_label` as its own canonical."""
        resolved = self.resolve(raw_label)
        if resolved:
            return resolved
        return self.register_canonical(raw_label)

    # ------------------------------------------------------------------
    # Batch helpers for entity resolution phase
    # ------------------------------------------------------------------

    def get_all_canonicals(self) -> List[str]:
        with self._lock:
            return list(self._canonicals.values())

    def get_alias_map(self) -> Dict[str, str]:
        """Return a copy of the raw aliases dict."""
        with self._lock:
            return dict(self._aliases)

    def get_unresolved(self, raw_labels: List[str]) -> List[str]:
        """Return labels from `raw_labels` that have no known mapping."""
        return [
            lbl for lbl in raw_labels
            if self.resolve(lbl) is None
        ]

    def merge_canonicals(self, group: List[str], winner: str) -> None:
        """Merge all labels in `group` to point at `winner`."""
        self.register_canonical(winner)
        for label in group:
            self.register_alias(label, winner)

    def all_aliases_for(self, canonical: str) -> List[str]:
        """Return all raw labels that map to `canonical`."""
        with self._lock:
            return [
                raw for raw, canon in self._aliases.items()
                if canon == canonical
            ]

    def rename_canonical(self, old: str, new: str) -> None:
        """Rename a canonical in place (updates all aliases pointing to it)."""
        with self._lock:
            old_lower = old.strip().lower()
            new_stripped = new.strip()
            if old_lower in self._canonicals:
                del self._canonicals[old_lower]
            self._canonicals[new_stripped.lower()] = new_stripped
            for key, val in self._aliases.items():
                if val == old:
                    self._aliases[key] = new_stripped
            self._save()

    def remove_canonical(self, canonical: str) -> None:
        """Remove a canonical and all its aliases."""
        with self._lock:
            lower = canonical.strip().lower()
            self._canonicals.pop(lower, None)
            to_remove = [k for k, v in self._aliases.items() if v == canonical]
            for k in to_remove:
                del self._aliases[k]
            self._save()

    def __len__(self) -> int:
        with self._lock:
            return len(self._canonicals)


# Module-level singleton shared across the app
_registry: Optional[EntityRegistry] = None
_registry_lock = threading.Lock()


def get_registry() -> EntityRegistry:
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = EntityRegistry()
    return _registry
