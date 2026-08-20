"""Shared embedding-model factory (HuggingFace / OpenAI / Ollama).

Mirrors ``models.llm_factory`` for the *embedding* side of the stack so a
deployment that cannot reach huggingface.co can run entirely on hosted or
self-hosted models.

Three families of local model exist in this app, and each has its own
switch (all editable at runtime on the /config page):

  ``embeddings.backend``        text embeddings — huggingface | openai | ollama
  ``rerank.backend``            cross-encoder reranker — cross-encoder | none
  ``embeddings.image.enabled``  CLIP image embeddings — on | off

Setting ``DISABLE_HUGGINGFACE=1`` in the environment flips the shipped
defaults for all three to a HuggingFace-free combination, so a client
install needs one env var rather than three settings edits.

Every ``langchain_huggingface`` / ``sentence_transformers`` import in this
module is deliberately *lazy* — on a machine where those packages are not
installed at all, the app still boots as long as the backend isn't
``huggingface``.

**Vectors are not portable across backends.** MiniLM is 384-d,
``text-embedding-3-small`` is 1536-d, ``nomic-embed-text`` is 768-d.
Switching the backend requires re-ingesting every store; ``signature()``
is what callers persist so they can detect the mismatch and say so.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Dict, Optional

from configs import settings_store
from utilities.customlogger import logger

_lock = threading.Lock()
_text_cache: Dict[str, Any] = {}


# --- backend / model resolution ------------------------------------------

def text_backend() -> str:
    return (settings_store.get("embeddings.backend") or "huggingface").lower()


def text_model_name(backend: Optional[str] = None) -> str:
    backend = (backend or text_backend()).lower()
    if backend == "openai":
        return settings_store.get("embeddings.openai.model") or "text-embedding-3-small"
    if backend == "ollama":
        return settings_store.get("embeddings.ollama.model") or "nomic-embed-text"
    return settings_store.get("embeddings.huggingface.model") \
        or "sentence-transformers/all-MiniLM-L6-v2"


def signature() -> str:
    """Stable id for the current text-embedding configuration, e.g.
    ``huggingface:sentence-transformers/all-MiniLM-L6-v2``. Persist this
    alongside a vector store to detect a backend switch later."""
    backend = text_backend()
    return f"{backend}:{text_model_name(backend)}"


def uses_huggingface() -> bool:
    """True when any currently-enabled component needs a HuggingFace model."""
    return (text_backend() == "huggingface"
            or rerank_backend() == "cross-encoder"
            or image_enabled())


# --- text embeddings ------------------------------------------------------

def _build_text_embedder(backend: str, model: str):
    if backend == "openai":
        from langchain_openai import OpenAIEmbeddings
        api_key = settings_store.get("llm.openai.api_key") or ""
        if api_key and not os.environ.get("OPENAI_API_KEY"):
            os.environ["OPENAI_API_KEY"] = api_key
        logger.info(f"Using OpenAI embeddings: model={model}")
        return OpenAIEmbeddings(model=model)

    if backend == "ollama":
        try:
            from langchain_ollama import OllamaEmbeddings
        except ImportError as e:
            raise RuntimeError(
                "embeddings.backend=ollama but `langchain-ollama` is not installed. "
                "Run: pip install langchain-ollama"
            ) from e
        base_url = settings_store.get("embeddings.ollama.base_url") \
            or settings_store.get("llm.ollama.base_url")
        logger.info(f"Using Ollama embeddings: model={model} base_url={base_url}")
        return OllamaEmbeddings(model=model, base_url=base_url)

    try:
        from langchain_huggingface import HuggingFaceEmbeddings
    except ImportError as e:
        raise RuntimeError(
            "embeddings.backend=huggingface but `langchain-huggingface` / "
            "`sentence-transformers` are not installed. Either install them or "
            "switch Settings → Embeddings & Local Models → Text embeddings "
            "to OpenAI or Ollama."
        ) from e
    logger.info(f"Using local HuggingFace embeddings: model={model}")
    return HuggingFaceEmbeddings(model_name=model)


def build_text_embedder(force_backend: Optional[str] = None):
    """Return the embedder for the current settings.

    Instances are cached per signature, so callers can call this on every
    access instead of holding a singleton that goes stale when an operator
    changes the backend on the /config page.

    ``force_backend`` is an explicit override for the legacy
    ``use_gpt_embeddings`` constructor flag.
    """
    backend = (force_backend or text_backend()).lower()
    model = text_model_name(backend)
    key = f"{backend}:{model}"
    cached = _text_cache.get(key)
    if cached is not None:
        return cached
    with _lock:
        if key not in _text_cache:
            _text_cache[key] = _build_text_embedder(backend, model)
        return _text_cache[key]


# --- cross-encoder reranker ----------------------------------------------

def rerank_backend() -> str:
    return (settings_store.get("rerank.backend") or "cross-encoder").lower()


def rerank_available() -> bool:
    """False when the reranker is switched off — retrieval then stops after
    the RRF-fused candidate pool instead of loading a local model."""
    return rerank_backend() not in ("none", "off", "disabled", "")


# --- CLIP image embeddings ------------------------------------------------

def image_enabled() -> bool:
    return bool(settings_store.get("embeddings.image.enabled", True))


def image_model_name() -> str:
    return settings_store.get("embeddings.image.model") \
        or "sentence-transformers/clip-ViT-B-32"


def build_image_embedder():
    """Return a ``CLIPImageEmbedder``, or ``None`` when image embeddings are
    switched off. Callers must handle ``None`` by skipping image ingestion /
    image retrieval rather than failing the whole request."""
    if not image_enabled():
        return None
    from models.kb.image_embedder import CLIPImageEmbedder
    return CLIPImageEmbedder(model_name=image_model_name())


# --- invalidation ---------------------------------------------------------

def invalidate() -> None:
    """Drop cached embedders so the next call rebuilds from current settings.
    Called by ``settings_store.save`` when an ``embeddings.*`` key changed."""
    with _lock:
        _text_cache.clear()
    try:
        from models.kb import image_embedder
        image_embedder.invalidate()
    except Exception:
        pass
