"""
Embedding Cache Module for CV Recruiter System

Provides persistent caching of OpenAI embeddings keyed by content hash.
When a CV is re-uploaded, its embeddings are loaded from disk instead of
calling the OpenAI API, saving both time and money.

Cache Structure:
  .embedding_cache/
    embeddings/
      <sha256_hash>.npy    # numpy vector files
    metadata.json          # hash -> {model, dimensions, timestamp}
    faiss_stores/
      <store_hash>/        # persisted FAISS indexes
        index.faiss
        index.pkl
"""

import os
import json
import hashlib
import time
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document


class EmbeddingCache:
    """Persistent embedding cache with content-hash based lookup."""

    def __init__(self, cache_dir: str = ".embedding_cache"):
        # Make cache directory in the workspace root, not inside backend/
        if os.environ.get("VERCEL") == "1":
            self.cache_dir = Path("/tmp") / cache_dir
        else:
            # Reorganize path to be in workspace root
            base_dir = Path(__file__).parent.parent
            self.cache_dir = base_dir / cache_dir
            
        self.embeddings_dir = self.cache_dir / "embeddings"
        self.faiss_dir = self.cache_dir / "faiss_stores"
        self.metadata_path = self.cache_dir / "metadata.json"

        # Create directories
        self.embeddings_dir.mkdir(parents=True, exist_ok=True)
        self.faiss_dir.mkdir(parents=True, exist_ok=True)

        # Load metadata
        self._metadata = self._load_metadata()

        # Stats tracking
        self.stats = {"hits": 0, "misses": 0, "api_calls_saved": 0}

    def _load_metadata(self) -> Dict:
        if self.metadata_path.exists():
            try:
                with open(self.metadata_path, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_metadata(self):
        try:
            with open(self.metadata_path, "w") as f:
                json.dump(self._metadata, f, indent=2)
        except Exception as e:
            print(f"  [WARN] Failed to save cache metadata: {e}")

    @staticmethod
    def content_hash(text: str) -> str:
        """Generate SHA-256 hash of text content."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]

    def get_embedding(self, text: str) -> Optional[np.ndarray]:
        """Get cached embedding vector for text, or None if not cached."""
        h = self.content_hash(text)
        vec_path = self.embeddings_dir / f"{h}.npy"
        if vec_path.exists() and h in self._metadata:
            try:
                self.stats["hits"] += 1
                return np.load(vec_path)
            except Exception:
                return None
        self.stats["misses"] += 1
        return None

    def store_embedding(self, text: str, vector: np.ndarray, model: str = "text-embedding-3-small"):
        """Store an embedding vector in the cache."""
        h = self.content_hash(text)
        vec_path = self.embeddings_dir / f"{h}.npy"
        try:
            np.save(vec_path, vector)
            self._metadata[h] = {
                "model": model,
                "dimensions": len(vector),
                "timestamp": time.time(),
            }
            self._save_metadata()
        except Exception as e:
            print(f"  [WARN] Failed to cache embedding: {e}")

    def get_or_embed_batch(
        self,
        texts: List[str],
        embeddings_model: OpenAIEmbeddings,
        model_name: str = "text-embedding-3-small",
        batch_size: int = 100,
    ) -> List[np.ndarray]:
        """Get embeddings for a list of texts, using cache where possible.

        Only texts not in cache are sent to the OpenAI API.
        Results are cached for future use.

        Args:
            texts: List of text strings to embed
            embeddings_model: LangChain OpenAIEmbeddings instance
            model_name: Model name for cache metadata
            batch_size: Max texts per API call

        Returns:
            List of numpy arrays, one per input text
        """
        results = [None] * len(texts)
        uncached_indices = []
        uncached_texts = []

        # Check cache first
        for i, text in enumerate(texts):
            cached = self.get_embedding(text)
            if cached is not None:
                results[i] = cached
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)

        cached_count = len(texts) - len(uncached_texts)
        if cached_count > 0:
            print(f"  [CACHE] {cached_count}/{len(texts)} embeddings loaded from cache")

        # Embed uncached texts in batches
        if uncached_texts:
            print(f"  [API] Embedding {len(uncached_texts)} new texts (batch_size={batch_size})...")
            for batch_start in range(0, len(uncached_texts), batch_size):
                batch_end = min(batch_start + batch_size, len(uncached_texts))
                batch = uncached_texts[batch_start:batch_end]

                try:
                    batch_vectors = embeddings_model.embed_documents(batch)
                    for j, vec in enumerate(batch_vectors):
                        idx = uncached_indices[batch_start + j]
                        vec_np = np.array(vec)
                        results[idx] = vec_np
                        # Cache the new embedding
                        self.store_embedding(batch[j], vec_np, model_name)
                except Exception as e:
                    print(f"  [ERR] Batch embedding failed: {e}")
                    # Fill with zero vectors on failure
                    for j in range(batch_start, batch_end):
                        idx = uncached_indices[j]
                        if results[idx] is None:
                            results[idx] = np.zeros(1536)  # default dimension

            self.stats["api_calls_saved"] += cached_count

        # Report savings
        total = len(texts)
        pct = (cached_count / total * 100) if total > 0 else 0
        print(f"  [CACHE] Summary: {cached_count}/{total} cached ({pct:.0f}% API savings)")

        return results

    def save_faiss_store(self, vectorstore: FAISS, store_key: str):
        """Persist a FAISS vectorstore to disk."""
        store_path = self.faiss_dir / store_key
        store_path.mkdir(parents=True, exist_ok=True)
        try:
            vectorstore.save_local(str(store_path))
            print(f"  [CACHE] FAISS index saved: {store_key}")
        except Exception as e:
            print(f"  [WARN] Failed to save FAISS index: {e}")

    def load_faiss_store(
        self, store_key: str, embeddings_model: OpenAIEmbeddings
    ) -> Optional[FAISS]:
        """Load a persisted FAISS vectorstore from disk."""
        store_path = self.faiss_dir / store_key
        if (store_path / "index.faiss").exists():
            try:
                vs = FAISS.load_local(
                    str(store_path),
                    embeddings_model,
                    allow_dangerous_deserialization=True,
                )
                print(f"  [CACHE] FAISS index loaded: {store_key}")
                return vs
            except Exception as e:
                print(f"  [WARN] Failed to load FAISS index: {e}")
        return None

    def get_stats_summary(self) -> str:
        """Return human-readable cache stats."""
        total = self.stats["hits"] + self.stats["misses"]
        rate = (self.stats["hits"] / total * 100) if total > 0 else 0
        return (
            f"Cache: {self.stats['hits']} hits, {self.stats['misses']} misses "
            f"({rate:.0f}% hit rate)"
        )


# Global singleton instance
_embedding_cache: Optional[EmbeddingCache] = None


def get_embedding_cache() -> EmbeddingCache:
    """Get or create the global EmbeddingCache singleton."""
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = EmbeddingCache()
    return _embedding_cache
