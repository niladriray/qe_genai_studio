# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the app

The project is a Dash web app (not a CLI). There is no test suite or lint config.

```bash
pip install -r requirements.txt
python app.py            # Starts the Dash dev server (debug=True), default http://127.0.0.1:8050
python main.py           # One-off helper that initializes/cleans the local ChromaDB at ./data/
```

`requirements.txt` is duplicated (the same packages listed twice) and pins `tensorflow` to a local wheel at `file:///Users/niladriray/tensorflow-2.18.0-cp311-cp311-macosx_12_0_arm64.whl` — install on other machines will fail without editing that line. Python 3.11 is the target (cached `.pyc` files exist for 3.10/3.11/3.13; pin to 3.11 to match the tensorflow wheel).

## Architecture

The app is a Dash UI on top of a RAG pipeline that generates software test cases from requirements, backed by a local ChromaDB vector store. It also includes a Knowledge Base chat system and a Diagram Studio for architecture impact analysis.

**Layered structure** (each layer depends only on the layer below it):

1. **`app.py`** — Dash entry point. Defines header/toolbox/footer shell and a `dcc.Location`-driven router. Each page module exposes a `layout` and a `register_callbacks(app)` function that `app.py` calls once at import.
2. **`pages/`** — UI screens: `addcontext`, `generatetestcase`, `browseprompt`, `managedomain`, `knowledge_base` (KB chat + domain stores), `diagram_studio` (draw.io editor + diagram KB), `config`, `metrics`. `toolbox.py` renders the left nav.
3. **`models/`** — Orchestration layer, split into sub-packages:
   - `models/kb/` — `KBService` (ingest with dedup + SVG graph cleanup, chat retrieval), `chat_engine.py`, `loaders.py` (pdf/docx/pptx/txt/md/svg), BM25, cross-encoder, parents store, summarizer, CLIP embedder.
   - `models/diagrams/` — `svg_parser.py` (Gliffy → nodes/edges + colours), `graph_store.py` (NetworkX DiGraph singleton, `chromadb/diagrams/graph.json`), `entity_registry.py` (rapidfuzz canonical-name resolution), `vision_converter.py` (GPT-4V image → graph), `drawio_serializer.py` (graph → mxGraph XML), `impact_analyzer.py` (BFS traversal), `svg_highlighter.py`.
   - `models/retrieval/` — `HybridRetriever` (BM25 + dense + RRF + rerank + MMR), `hyde.py`.
   - `models/test_case_generator.py`, `rag_text.py`, `domain_store.py`, etc. — generate path.
4. **`connectors/`** — `VectorDBConnector` wraps Chroma; embedding backend comes from `models/embeddings_factory.py`.
5. **`tokenizer/`** — `TextTokenizer` (RecursiveCharacterTextSplitter, configurable chunk sizes).
6. **`configs/config.py`** — Static constants. `Config.USE_CASE_TG_SIMILARITY_CHECK = [0.8, "tech", "fmt", "mne"]` drives dedup in `add_test_cases`.
7. **`utilities/customlogger.py`** — Shared `logger`; logs to `logs/app.log`.

**Data flow (generate path):** `pages/generatetestcase.py` → `TestCaseGenerator.generate_test_case(query, metadata)` → `query_similar` → builds context → `ChatOpenAI` → format post-processing → `add_test_cases` re-embeds and persists.

**Data flow (KB ingest):** drop file → background thread → `KBService.ingest_file()` → dedup check (delete old entry if same filename) → `loaders.load(path, mime)` → chunks → MiniLM embed → Chroma + BM25 + parents JSON + per-page/file LLM summaries → `kb_registry.add_file_record()`. For SVG: also calls `DiagramGraphStore.add_diagram()`.

**Data flow (SVG delete):** `KBService.delete_file()` → Chroma + BM25 + parents + upload file + `kb_registry` → for SVG mime type also calls `DiagramGraphStore.remove_diagram(diagram_id)` to prune orphaned graph nodes/edges.

**Persistence:** `./data/` — legacy generate-path ChromaDB; `chromadb/kb/<id>/` — per-KB stores; `chromadb/diagrams/` — graph.json, entity_registry.json, uploads/. All mutate during use; `main.py` cleans the legacy `delme` collection on startup.

## Things to know before editing

- **No-HuggingFace deployments** — three components pull local HF models: text embeddings, the cross-encoder reranker, and CLIP image embeddings. All three are runtime-configurable via `models/embeddings_factory.py` (settings keys `embeddings.backend`, `rerank.backend`, `embeddings.image.enabled`), editable on the /config page. `DISABLE_HUGGINGFACE=1` flips all three defaults to a HF-free combination (OpenAI embeddings, no rerank, no CLIP). Every `langchain_huggingface` / `sentence_transformers` import is lazy, so the app boots with those packages absent. Never import `HuggingFaceEmbeddings` at module scope — go through the factory.
- **Embedding vectors are not portable across backends** (MiniLM 384-d, `text-embedding-3-small` 1536-d, `nomic-embed-text` 768-d). `KBService` records the backend signature in `chromadb/kb/<id>/embedding_signature.json` and logs a loud warning on mismatch; switching backends requires re-ingesting every KB and rebuilding `./data/`.
- **The OpenAI API key lives in `configs/settings.json`, which is gitignored and has never been committed** (verified against every object in the repo database, including unreachable ones). `app.py` calls `settings_store.bootstrap_env()`, which prefers a shell-exported `OPENAI_API_KEY` and falls back to the stored value. Never `git add -f` that file, never paste a key into a tracked file, and don't echo key values into commits, PRs, or logs.
- The `pipelines/` directory exists but is empty — the README mentions `RAGPipeline` but the actual RAG logic lives in `models/rag_text.py` and `models/test_case_generator.py`.
- `__pycache__/` directories and `.DS_Store` files are committed throughout the tree; avoid adding more and don't get distracted by their churn in `git status`.
- `app.py` uses Dash's `app.run_server(debug=True)` (deprecated in Dash 3 in favor of `app.run`) — fine on the pinned `dash==2.18.2`.
- **`DiagramGraphStore` is a module-level singleton** (`models/diagrams/graph_store.get_graph_store()`). All SVG ingestion and KB deletion share one in-memory NetworkX graph, persisted to `chromadb/diagrams/graph.json` after each mutation. Do not instantiate `DiagramGraphStore` directly.
- **KB duplicate-upload dedup** — `KBService.ingest_file()` calls `list_files()` + `delete_file()` before ingesting when a file with the same `source_file` name already exists. The `delete_file()` path for SVG mime type also calls `remove_diagram()` on the graph store.
- **draw.io postMessage bridge** — `assets/diagram_studio.js` maintains `window._dsDiagramStudio` with `setPendingXml()` and `setPendingTitle()`. Clientside Dash callbacks write the diagram title then XML to the iframe via this bridge. The iframe fires `event:'save'` (plain Save) and `event:'export'` (Save & Exit); both paths write the returned XML to a hidden textarea that a Python callback polls.
