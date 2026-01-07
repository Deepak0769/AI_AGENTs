"""
Enhanced AI Manager using Google Gemini as the primary LLM
Supports integration with Gemini models for better performance
"""
from typing import List, Dict, Any, Optional, Union
import logging
from app.config import settings

# Try to import Google Generative AI
HAS_GEMINI = True
try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
except Exception:
    HAS_GEMINI = False
    logger = logging.getLogger(__name__)
    logger.warning("google-generativeai not installed. Install with: pip install google-generativeai")

# Try to import LangChain dependencies for FAISS support
HAS_LANGCHAIN = True
try:
    from langchain_core.documents import Document
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
except Exception:
    HAS_LANGCHAIN = False
    # Define minimal placeholders to keep module importable
    class Document:  # type: ignore
        def __init__(self, page_content=''):
            self.page_content = page_content

    class HuggingFaceEmbeddings:  # type: ignore
        def __init__(self, model_name: str = None):
            self.model_name = model_name
        def embed_documents(self, texts: List[str]):
            return [[0.0] * 384 for _ in texts]
        def embed_query(self, text: str):
            return [0.0] * 384

    class FAISS:  # type: ignore
        def __init__(self, embeddings=None):
            self._docs = []
        @classmethod
        def from_texts(cls, texts, embeddings):
            inst = cls(embeddings)
            inst._docs = [Document(t) for t in texts]
            return inst
        def add_texts(self, texts: List[str]):
            self._docs.extend([Document(t) for t in texts])
        def similarity_search(self, query: str, k: int = 4):
            return self._docs[:k]
        def save_local(self, path: str):
            pass
        @classmethod
        def load_local(cls, path: str, embeddings, allow_dangerous_deserialization: bool = False):
            return cls(embeddings)

logger = logging.getLogger(__name__)


class GeminiLLM:
    """Wrapper for Google Gemini API that mimics LangChain's .invoke interface"""

    def __init__(self, model_name: str, api_key: str, *, max_tokens: int, temperature: float):
        if not HAS_GEMINI:
            raise RuntimeError("google-generativeai not available. Install with: pip install google-generativeai")
        
        self.model_name = model_name
        genai.configure(api_key=api_key)
        
        self.generation_config = GenerationConfig(
            max_output_tokens=max_tokens,
            temperature=temperature,
        )
        
        self.model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=self.generation_config,
        )

    def invoke(self, prompt: str) -> str:
        try:
            response = self.model.generate_content(prompt)
            if response.text:
                return response.text.strip()
            return ""
            
        except Exception as e:
            logger.error(f"Gemini generation failed for {self.model_name}: {str(e)}")
            raise RuntimeError(f"Failed to generate text: {str(e)}")
    
    async def ainvoke(self, prompt: str) -> str:
        return self.invoke(prompt)



class EnhancedAIManager:
    """Manager for enhanced AI operations using Google Gemini as primary LLM"""
    
    def __init__(self,
                 text_gen_model: Optional[str] = None,
                 embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        """
        Initialize Enhanced AI manager with Gemini
        
        Args:
            text_gen_model: Name of the Gemini model to use (default: gemini-1.5-flash)
            embedding_model: Name of the embedding model (default: all-MiniLM-L6-v2)
        """
        self.text_gen_model = text_gen_model or settings.GEMINI_MODEL or "gemini-1.5-flash"
        self.embedding_model = embedding_model
        self.llm = None
        self.embeddings = None
        self.vector_store = None
        self._initialize_models()
    
    def _initialize_models(self):
        """Initialize Gemini text generation and embedding models"""
        
        # Fallback LLM for when Gemini is unavailable
        class _FallbackLLM:
            def invoke(self, prompt: str) -> str:
                return f"[fallback-llm] {prompt[:200]}"
            async def ainvoke(self, prompt: str) -> str:
                return self.invoke(prompt)
        
        if settings.DEV_MODE or not HAS_LANGCHAIN:
            logger.warning("DEV_MODE or missing dependencies — using lightweight fallbacks for EnhancedAIManager")
            self.llm = _FallbackLLM()
            try:
                self.embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
            except Exception:
                self.embeddings = None
            self.vector_store = None
            return

        self.vector_store = None
        llm_initialized = False

        # Try to initialize Gemini
        if settings.GOOGLE_API_KEY and HAS_GEMINI:
            try:
                logger.info(f"Initializing Gemini LLM: {self.text_gen_model}")
                self.llm = GeminiLLM(
                    model_name=self.text_gen_model,
                    api_key=settings.GOOGLE_API_KEY,
                    max_tokens=settings.GEMINI_MAX_TOKENS,
                    temperature=settings.GEMINI_TEMPERATURE,
                )
                llm_initialized = True
                logger.info(f"Successfully initialized Gemini: {self.text_gen_model}")
            except Exception as gemini_err:
                logger.error(f"Failed to initialize Gemini model {self.text_gen_model}: {gemini_err}")

        # If Gemini failed, use fallback
        if not llm_initialized:
            error_msg = (
                "Failed to initialize Gemini LLM. "
                "Please check your GOOGLE_API_KEY and ensure google-generativeai is installed. "
                "Using fallback LLM."
            )
            logger.warning(error_msg)
            self.llm = _FallbackLLM()

        # Initialize embeddings (using HuggingFace sentence-transformers for compatibility)
        try:
            logger.info(f"Loading embedding model: {self.embedding_model}")
            import warnings
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=DeprecationWarning)
                self.embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
            logger.info("Successfully initialized embeddings")
        except Exception as embed_err:
            logger.error(f"Error initializing embedding model: {embed_err}")
            self.embeddings = None

        if llm_initialized:
            logger.info("EnhancedAIManager Gemini LLM ready")
        else:
            logger.warning("EnhancedAIManager using fallback LLM")
    
    def get_llm(self):
        """Get the initialized LLM"""
        return self.llm
    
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
                self.vector_store = FAISS.from_texts(documents, self.embeddings)
                logger.info(f"Initialized FAISS vector store with {len(documents)} documents")
            else:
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
        if settings.DEV_MODE or not self.vector_store:
            logger.warning("Vector store not initialized, returning empty results")
            return []
        
        try:
            results = self.vector_store.similarity_search(query, k=k)
            logger.info(f"Found {len(results)} similar documents for query: {query}")
            return results
        except Exception as e:
            logger.error(f"Error performing similarity search: {e}")
            return []


class SpecializedAIManager:
    """Manager for specialized AI operations using agent-specific models"""
    
    def __init__(self):
        """Initialize specialized models for different agents"""
        self.models = {}
        self._initialize_specialized_models()
    
    def _initialize_specialized_models(self):
        """Initialize specialized models for different agents"""
        if settings.DEV_MODE:
            logger.info("DEV_MODE is enabled: using lightweight fallbacks for specialized models")
            return
        try:
            # Music Agent - Emotion detection
            logger.info("Loading emotion detection model for Music Agent")
            self.models["music_emotion"] = pipeline(
                "text-classification",
                model="j-hartmann/emotion-english-distilroberta-base",
                truncation=True,
                max_length=512
            )
            
            # Mood Agent - Sentiment analysis
            logger.info("Loading sentiment analysis model for Mood Agent")
            self.models["mood_sentiment"] = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                truncation=True,
                max_length=512
            )
            
            # Travel Agent - Named entity recognition
            logger.info("Loading NER model for Travel Agent")
            self.models["travel_ner"] = pipeline(
                "ner",
                model="dslim/bert-base-NER",
                aggregation_strategy="simple",
                truncation=True,
                max_length=512
            )
            
            logger.info("Successfully initialized specialized AI models")
        except Exception as e:
            logger.error(f"Error initializing specialized AI models: {e}")
            # Continue without specialized models if they fail to load
            pass
    
    def get_music_mood(self, text: str) -> Dict[str, Any]:
        """Analyze mood for music recommendations"""
        try:
            if "music_emotion" in self.models:
                results = self.models["music_emotion"](text)
                # Return the top result
                return results[0] if results else {"label": "neutral", "score": 0.5}
            else:
                # Fallback to keyword-based approach
                return self._fallback_music_mood(text)
        except Exception as e:
            logger.error(f"Error in music mood analysis: {e}")
            return {"label": "neutral", "score": 0.5}
    
    def _fallback_music_mood(self, text: str) -> Dict[str, Any]:
        """Fallback method for music mood analysis using keywords"""
        text_lower = text.lower()
        mood_keywords = {
            "happy": ["happy", "joyful", "excited", "cheerful", "upbeat", "energetic"],
            "sad": ["sad", "depressed", "down", "melancholy", "blue", "gloomy"],
            "calm": ["calm", "peaceful", "chill", "relaxed", "serene", "tranquil"],
            "energetic": ["pumped", "hyped", "energetic", "motivated", "active", "workout"],
            "romantic": ["love", "romantic", "date", "intimate", "passionate", "tender"],
        }
        
        for mood, keywords in mood_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return {"label": mood, "score": 0.8}
        
        return {"label": "neutral", "score": 0.5}
    
    def get_sentiment(self, text: str, agent_type: str = "general") -> Dict[str, Any]:
        """Get sentiment analysis based on agent type"""
        try:
            if agent_type == "mood" and "mood_sentiment" in self.models:
                results = self.models["mood_sentiment"](text)
                return results[0] if results else {"label": "NEUTRAL", "score": 0.5}
            else:
                # Fallback to general sentiment analysis
                return self._fallback_sentiment(text)
        except Exception as e:
            logger.error(f"Error in sentiment analysis: {e}")
            return {"label": "NEUTRAL", "score": 0.5}
    
    def _fallback_sentiment(self, text: str) -> Dict[str, Any]:
        """Fallback method for sentiment analysis using keywords"""
        text_lower = text.lower()
        positive_words = ["good", "great", "excellent", "amazing", "wonderful", "fantastic", "love", "like"]
        negative_words = ["bad", "terrible", "awful", "horrible", "hate", "dislike", "worst", "annoying"]
        
        pos_count = sum(1 for word in positive_words if word in text_lower)
        neg_count = sum(1 for word in negative_words if word in text_lower)
        
        if pos_count > neg_count:
            return {"label": "POSITIVE", "score": min(0.9, 0.5 + (pos_count * 0.1))}
        elif neg_count > pos_count:
            return {"label": "NEGATIVE", "score": min(0.9, 0.5 + (neg_count * 0.1))}
        else:
            return {"label": "NEUTRAL", "score": 0.5}
    
    def extract_entities(self, text: str, entity_type: str = "travel") -> List[Dict[str, Any]]:
        """Extract entities from text based on type"""
        try:
            if entity_type == "travel" and "travel_ner" in self.models:
                results = self.models["travel_ner"](text)
                return results
            else:
                # Fallback to regex-based extraction
                return self._fallback_entity_extraction(text, entity_type)
        except Exception as e:
            logger.error(f"Error in entity extraction: {e}")
            return []
    
    def _fallback_entity_extraction(self, text: str, entity_type: str) -> List[Dict[str, Any]]:
        """Fallback method for entity extraction using regex"""
        import re
        entities = []
        
        if entity_type == "travel":
            # Extract potential locations (capitalized words that might be cities/countries)
            locations = re.findall(r'\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)*\b', text)
            for loc in locations:
                if len(loc) > 2:  # Filter out single letters
                    entities.append({
                        "entity_group": "LOCATION",
                        "word": loc,
                        "start": text.find(loc),
                        "end": text.find(loc) + len(loc),
                        "score": 0.8
                    })
        
        return entities


# Global instances
enhanced_ai_manager = EnhancedAIManager()
specialized_ai_manager = SpecializedAIManager()