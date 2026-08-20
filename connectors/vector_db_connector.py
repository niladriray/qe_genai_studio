from langchain_chroma import Chroma
from connectors.base_connector import BaseConnector
from models import embeddings_factory
from utilities.customlogger import logger
from typing import Optional


class VectorDBConnector(BaseConnector):
    """
    Connector class for handling operations with a vector database.
    """

    def __init__(self, db_path: str = "vector_db", use_gpt_embeddings: Optional[bool] = None):
        """
        Initialize the connector with the vector database path and embedding configuration.
        :param db_path: Directory to persist the vector database.
        :param use_gpt_embeddings: Legacy override for the embedding backend.
            ``None`` (the default) follows the runtime `embeddings.backend`
            setting; ``True`` forces OpenAI and ``False`` forces the local
            HuggingFace model regardless of settings.
        """
        self.db_path: str = db_path
        self.use_gpt_embeddings: Optional[bool] = use_gpt_embeddings
        self.vector_db: Optional[Chroma] = None

    @property
    def _forced_backend(self) -> Optional[str]:
        if self.use_gpt_embeddings is None:
            return None
        return "openai" if self.use_gpt_embeddings else "huggingface"

    @property
    def embedding_model(self):
        """Resolved on every access so a backend change on the /config page
        takes effect without a restart. `embeddings_factory` caches the
        instance per backend/model, so this is a dict lookup after the first
        call."""
        try:
            return embeddings_factory.build_text_embedder(
                force_backend=self._forced_backend)
        except Exception as e:
            logger.error(f"Failed to initialize embedding model: {str(e)}")
            raise

    def connect(self):
        """
        Connect to the vector database and initialize the collection.
        """
        try:
            self.vector_db = Chroma(
                persist_directory=self.db_path,
                embedding_function=self.embedding_model
            )
            logger.info(f"Connected to vector database at {self.db_path}.")
        except Exception as e:
            logger.error(f"Failed to connect to vector database: {str(e)}")
            raise

    def disconnect(self):
        """
        Disconnect from the vector database.
        """
        if self.vector_db:
            self.vector_db = None
            logger.info("Disconnected from vector database.")

    def execute(self, operation, *args, **kwargs):
        """
        Execute an operation on the vector database.
        :param operation: The operation to perform ('add', 'query', etc.).
        :param args: Positional arguments for the operation.
        :param kwargs: Keyword arguments for the operation.
        """
        if not self.vector_db:
            raise ConnectionError("Vector database is not connected.")

        if operation == "add":
            documents = kwargs.get("documents")
            if documents:
                unique_documents = []
                for doc in documents:
                    # Check for duplicates
                    existing_docs = self.vector_db.similarity_search(doc.page_content, k=1)
                    if existing_docs:
                        similarity_score = existing_docs[0].metadata.get("similarity", 0)
                        if similarity_score > 0.8:
                            logger.info(f"Duplicate document found: {doc.page_content[:30]}...")
                            continue
                    unique_documents.append(doc)

                if unique_documents:
                    self.vector_db.add_documents(unique_documents)
                    logger.info(f"Added {len(unique_documents)} unique documents to the vector database.")
                else:
                    logger.debug("No new documents to add.")
        elif operation == "query":
            query = kwargs.get("query")
            k = kwargs.get("k", 5)

            query_embedding = self._process_query(query)
            # Get the current number of elements in the index, just checks if the db has data or not
            current_index_size = self.vector_db._collection.count()

            # Handle empty database scenario
            if current_index_size == 0:
                logger.warning("Vector database is empty. No results to return.")
                return []

            # Adjust `k` if it exceeds the index size
            if k > current_index_size:
                logger.warning(
                    f"Number of requested results {k} exceeds the index size {current_index_size}. Adjusting `k` to {current_index_size}.")
                k = current_index_size

            # Perform similarity search using embeddings
            try:
                results = self.vector_db.similarity_search_by_vector(query_embedding, k=k)
                logger.debug(f"Retrieved {len(results)} relevant documents.")
                return results
            except Exception as e:
                logger.error(f"Error during similarity search: {e}")
                raise

        elif operation == "delete":
            doc_ids = kwargs.get("doc_ids")
            if not doc_ids or not isinstance(doc_ids, list):
                raise ValueError("`doc_ids` must be a non-empty list of document IDs to delete.")

            try:
                self.vector_db.delete(doc_ids)
                logger.info(f"Successfully deleted {len(doc_ids)} documents from the vector database.")
            except Exception as e:
                logger.error(f"Error deleting documents: {str(e)}")
                raise

        elif operation == "list_all":
            # Return every stored document. Chroma's `.get()` skips the
            # similarity search that "*" would otherwise embed literally.
            try:
                raw = self.vector_db.get(include=["documents", "metadatas"])
            except Exception as e:
                logger.error(f"Error listing documents: {e}")
                raise
            from langchain.schema import Document
            docs = []
            for content, meta in zip(raw.get("documents", []) or [], raw.get("metadatas", []) or []):
                docs.append(Document(page_content=content or "", metadata=meta or {}))
            logger.debug(f"Listed {len(docs)} documents from vector database.")
            return docs

        else:
            raise ValueError(f"Unsupported operation: {operation}")

    def _process_query(self, query):
        """
        Process the query to generate its embedding.
        :param query: The query string, list of strings, or precomputed embedding.
        :return: The embedding vector.
        """
        if isinstance(query, str):
            return self.embedding_model.embed_query(query)
        elif isinstance(query, list) and all(isinstance(x, str) for x in query):
            query_embeddings = [self.embedding_model.embed_query(q) for q in query]
            return [sum(col) / len(col) for col in zip(*query_embeddings)]
        elif isinstance(query, list) and all(isinstance(x, float) for x in query):
            return query
        else:
            raise ValueError("Query must be a string, a list of strings, or a valid embedding (list of floats).")


    def get_collection(self, collection_name: str = "default"):
        """
        Retrieve or create a collection in the vector database.
        :param collection_name: Name of the collection.
        :return: The collection object.
        """
        if not self.vector_db:
            raise RuntimeError("Vector database is not connected. Call `connect()` first.")

        try:
            collection = self.vector_db.get_or_create_collection(name=collection_name)
            logger.info(f"Retrieved or created collection '{collection_name}'.")
            return collection
        except Exception as e:
            logger.error(f"Failed to get or create collection: {str(e)}")
            raise

    def delete_collection(self, docid: list = None):
        self.vector_db.delete(docid)

    def delete_all_documents(self, paskey):
        """
        Delete all documents in the ChromaDB collection.
        """
        if paskey != "delme": return
        if not self.vector_db:
            raise RuntimeError("Vector database is not connected. Call `connect()` first.")
        try:
            # Assuming the vector DB collection has a `delete` method with a wildcard to delete all documents
            collection = self.get_collection()
            collection.delete()
            print("All documents have been deleted from the collection.")
        except Exception as e:
            print(f"Error deleting all documents: {e}")