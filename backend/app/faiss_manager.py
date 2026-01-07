"""
FAISS Vector Database Manager for the multi-agent chatbot system
Supports integration with FAISS (free vector database)
"""
from typing import List, Dict, Any, Optional
import logging
from app.config import settings

logger = logging.getLogger(__name__)

# Try to import heavy embedding/FAISS libraries; fall back to lightweight in-memory implementations
HAS_FAISS = True
try:
    from langchain_core.documents import Document
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
except Exception:
    HAS_FAISS = False

    class Document:  # minimal placeholder
        def __init__(self, page_content: str = ""):
            self.page_content = page_content

    class HuggingFaceEmbeddings:  # lightweight placeholder
        def __init__(self, model_name: str = None):
            self.model_name = model_name
        def embed(self, texts: List[str]):
            return [[0.0] * 8 for _ in texts]

    class FAISS:  # simple in-memory vector store placeholder
        def __init__(self, embeddings=None):
            self._docs: List[Document] = []
        @classmethod
        def from_texts(cls, texts, embeddings):
            inst = cls(embeddings)
            inst._docs = [Document(t) for t in texts]
            return inst
        def add_texts(self, texts: List[str]):
            self._docs.extend([Document(t) for t in texts])
        def similarity_search(self, query: str, k: int = 4):
            # naive substring match
            results = [d for d in self._docs if query.lower() in d.page_content.lower()]
            return results[:k]
        def save_local(self, path: str):
            return
        @classmethod
        def load_local(cls, path: str, embeddings, allow_dangerous_deserialization: bool = False):
            return cls(embeddings)


class FAISSManager:
    """Manager for FAISS vector database operations"""
    
    def __init__(self, embedding_model: str = "all-MiniLM-L6-v2"):
        """
        Initialize FAISS manager
        
        Args:
            embedding_model: Name of the embedding model (default: all-MiniLM-L6-v2)
        """
        self.embedding_model = embedding_model
        self.embeddings = None
        self.vector_store = None
        self._initialize_embeddings()
    
    def _initialize_embeddings(self):
        """Initialize embedding model"""
        # Define a lightweight fallback embeddings implementation
        class _FallbackEmbeddings:
            def __init__(self, model_name: str = None):
                self.model_name = model_name
            def embed(self, texts: List[str]):
                # Return fixed-size zero vectors
                return [[0.0] * 8 for _ in texts]

        # Attempt to initialize the real embeddings, but fall back gracefully
        if settings.DEV_MODE:
            logger.info("DEV_MODE: using lightweight embeddings for FAISS manager")
            self.embeddings = _FallbackEmbeddings(model_name=self.embedding_model)
            return
        try:
            logger.info(f"Loading embedding model: {self.embedding_model}")
            # If the imported HuggingFaceEmbeddings exists, try to instantiate it
            self.embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
            logger.info("Successfully initialized embedding model")
        except Exception as e:
            logger.warning(f"Could not initialize HuggingFaceEmbeddings: {e} — falling back to lightweight embeddings")
            self.embeddings = _FallbackEmbeddings(model_name=self.embedding_model)
    
    def get_embeddings(self):
        """Get the initialized embeddings model"""
        return self.embeddings
    
    def initialize_vector_store(self, documents: List[str] = None):
        """
        Initialize FAISS vector store with documents
        
        Args:
            documents: List of documents to add to the vector store
        """
        try:
            if documents:
                # Create FAISS vector store with documents
                self.vector_store = FAISS.from_texts(documents, self.embeddings)
                logger.info(f"Initialized FAISS vector store with {len(documents)} documents")
            else:
                # Create empty FAISS vector store
                self.vector_store = FAISS(self.embeddings)
                logger.info("Initialized empty FAISS vector store")
        except Exception as e:
            logger.error(f"Error initializing FAISS vector store: {e}")
            raise
    
    def add_documents(self, documents: List[str]):
        """
        Add documents to the FAISS vector store
        
        Args:
            documents: List of documents to add
        """
        if not self.vector_store:
            self.initialize_vector_store()
        
        try:
            self.vector_store.add_texts(documents)
            logger.info(f"Added {len(documents)} documents to FAISS vector store")
        except Exception as e:
            logger.error(f"Error adding documents to FAISS vector store: {e}")
            raise
    
    def similarity_search(self, query: str, k: int = 4) -> List[Document]:
        """
        Perform similarity search on the FAISS vector store
        
        Args:
            query: Query string to search for
            k: Number of results to return
            
        Returns:
            List of similar documents
        """
        if settings.DEV_MODE and not self.vector_store:
            # keep lightweight store empty in dev unless explicitly initialized
            return []
        if not self.vector_store:
            logger.warning("Vector store not initialized, returning empty results")
            return []
        
        try:
            results = self.vector_store.similarity_search(query, k=k)
            logger.info(f"Found {len(results)} similar documents for query: {query}")
            return results
        except Exception as e:
            logger.error(f"Error performing similarity search: {e}")
            return []
    
    def save_local(self, path: str):
        """
        Save the FAISS vector store locally
        
        Args:
            path: Path to save the vector store
        """
        if not self.vector_store:
            logger.warning("Vector store not initialized, nothing to save")
            return
        
        try:
            self.vector_store.save_local(path)
            logger.info(f"Saved FAISS vector store to {path}")
        except Exception as e:
            logger.error(f"Error saving FAISS vector store: {e}")
            raise
    
    def load_local(self, path: str):
        """
        Load the FAISS vector store from local storage
        
        Args:
            path: Path to load the vector store from
        """
        try:
            self.vector_store = FAISS.load_local(path, self.embeddings, allow_dangerous_deserialization=True)
            logger.info(f"Loaded FAISS vector store from {path}")
        except Exception as e:
            logger.error(f"Error loading FAISS vector store: {e}")
            raise


# Global instance
faiss_manager = FAISSManager()