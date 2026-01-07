"""Utility managers for LLM access and FAISS retrieval.

Primary strategy:
1. Use Google Gemini API for text generation
2. Fallback to lightweight stub when Gemini is unavailable
3. Provide lightweight stubs when dependencies are missing so the app still boots.
"""

from typing import List, Dict, Any, Optional
import logging

from app.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Optional heavy dependencies (LangChain, Google Gemini, etc.)
# ---------------------------------------------------------------------------

HAS_LANGCHAIN = True
try:
	from langchain_core.documents import Document
	from langchain_core.embeddings import Embeddings
	from langchain_community.embeddings import HuggingFaceEmbeddings
	from langchain_community.vectorstores import FAISS
except Exception:  # pragma: no cover - optional dependency path
	HAS_LANGCHAIN = False

	class Document:  # type: ignore
		def __init__(self, page_content: str = ""):
			self.page_content = page_content

	class Embeddings:  # type: ignore
		pass

	class HuggingFaceEmbeddings:  # type: ignore
		def __init__(self, model_name: str = None):
			self.model_name = model_name

		def embed_documents(self, texts: List[str]):
			return [[0.0] * 384 for _ in texts]
		
		def embed_query(self, text: str):
			return [0.0] * 384

	class FAISS:  # type: ignore
		def __init__(self, embeddings=None):
			self._docs: List[Document] = []

		@classmethod
		def from_texts(cls, texts: List[str], embeddings):
			inst = cls(embeddings)
			inst._docs = [Document(t) for t in texts]
			return inst

		def add_texts(self, texts: List[str]):
			self._docs.extend(Document(t) for t in texts)

		def similarity_search(self, query: str, k: int = 4) -> List[Document]:
			return self._docs[:k]


HAS_GEMINI = True
try:  # pragma: no cover - optional dependency
	import google.generativeai as genai
	from google.generativeai.types import GenerationConfig
except Exception:
	HAS_GEMINI = False

	class genai:  # type: ignore
		@staticmethod
		def configure(*args, **kwargs):
			pass
		
		class GenerativeModel:  # type: ignore
			def __init__(self, *args, **kwargs):
				pass
			
			def generate_content(self, prompt):
				class _Response:
					text = f"[gemini-stub] {prompt[:100]}"
				return _Response()
	
	class GenerationConfig:  # type: ignore
		def __init__(self, *args, **kwargs):
			pass


# ---------------------------------------------------------------------------
# Helper wrapper around the Google Gemini API
# ---------------------------------------------------------------------------


class GeminiLLM:
	"""Minimal wrapper that mimics LangChain's .invoke interface."""

	def __init__(
		self,
		model_name: str,
		api_key: str,
		*,
		max_tokens: int,
		temperature: float,
	) -> None:
		if not HAS_GEMINI:
			raise RuntimeError("google-generativeai is not installed; cannot use Gemini")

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
			else:
				logger.warning("Gemini returned empty response")
				return ""
				
		except Exception as exc:  # pragma: no cover - network failure path
			logger.error("Gemini generation call failed for %s: %s", self.model_name, exc)
			raise
	
	async def ainvoke(self, prompt: str) -> str:
		return self.invoke(prompt)


# ---------------------------------------------------------------------------
# Gemini manager (general LLM access)
# ---------------------------------------------------------------------------


class GeminiManager:
	"""Uses Google Gemini API for text generation"""

	def __init__(self, model_name: Optional[str] = None) -> None:
		self.model_name = model_name or settings.GEMINI_MODEL or "gemini-1.5-flash"
		self.llm = None
		self._initialize_model()

	def _initialize_model(self) -> None:
		class _FallbackLLM:
			def __init__(self, model_name: Optional[str] = None):
				self.model_name = model_name

			def invoke(self, prompt: str) -> str:
				return f"[gemini-fallback] {prompt[:200]}"
			
			async def ainvoke(self, prompt: str) -> str:
				return self.invoke(prompt)

		gemini_kwargs = {
			"max_tokens": settings.GEMINI_MAX_TOKENS,
			"temperature": settings.GEMINI_TEMPERATURE,
		}

		if settings.GOOGLE_API_KEY and HAS_GEMINI:
			try:
				logger.info("Initializing Gemini model: %s", self.model_name)
				self.llm = GeminiLLM(
					model_name=self.model_name,
					api_key=settings.GOOGLE_API_KEY,
					**gemini_kwargs,
				)
				logger.info("Using Gemini model %s", self.model_name)
				return
			except Exception as exc:  # pragma: no cover - network failure path
				logger.warning("Gemini model failed: %s", exc)

		logger.warning("Could not initialize Gemini; using stub fallback")
		self.llm = _FallbackLLM(self.model_name)

	def get_llm(self):
		return self.llm

	def generate_response(self, prompt: str) -> str:
		"""Generate a response using Gemini."""
		if not self.llm:
			logger.warning("LLM not initialized")
			return ""
		try:
			return self.llm.invoke(prompt)
		except Exception as e:
			logger.error("Error generating response: %s", e)
			return ""


# ---------------------------------------------------------------------------
# FAISS manager for vector storage and retrieval
# ---------------------------------------------------------------------------


class FAISSManager:
	"""Manager for FAISS vector storage (used for chatbot memory)."""

	def __init__(self, index_path: str = "./faiss_index", embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
		self.index_path = index_path
		self.embedding_model = embedding_model
		self.embeddings = None
		self.vector_store = None
		self._initialize()

	def _initialize(self) -> None:
		try:
			logger.info("Loading embedding model: %s", self.embedding_model)
			self.embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
		except Exception as e:
			logger.warning("Could not load embeddings (%s); using placeholder", e)
			self.embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)

		try:
			from pathlib import Path
			if Path(self.index_path).exists():
				logger.info("Loading FAISS index from %s", self.index_path)
				self.vector_store = FAISS.load_local(
					self.index_path,
					self.embeddings,
					allow_dangerous_deserialization=True,
				)
			else:
				logger.info("Creating new FAISS index")
				self.vector_store = FAISS.from_texts(["System initialized"], self.embeddings)
		except Exception as e:
			logger.warning("Could not load/create FAISS index (%s)", e)
			self.vector_store = FAISS.from_texts(["System initialized"], self.embeddings)

	def add_texts(self, texts: List[str]) -> None:
		if self.vector_store:
			self.vector_store.add_texts(texts)

	def similarity_search(self, query: str, k: int = 4) -> List[Document]:
		if self.vector_store:
			return self.vector_store.similarity_search(query, k=k)
		return []

	def save_index(self) -> None:
		if self.vector_store:
			try:
				self.vector_store.save_local(self.index_path)
				logger.info("Saved FAISS index to %s", self.index_path)
			except Exception as e:
				logger.error("Failed to save FAISS index: %s", e)


# Global manager instances
gemini_manager = GeminiManager()
faiss_manager = FAISSManager()

