"""Retrieves relevant context from ChromaDB + graph for a given query."""
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# Module-level cache so the embedding model is loaded once per process
_embedder_cache: Dict[str, Any] = {}


def _get_cached_embedder(model_name: str):
    """Return a cached SentenceTransformer instance, loading it only once."""
    if model_name not in _embedder_cache:
        from sentence_transformers import SentenceTransformer
        logger.info(f"Loading embedding model: {model_name}")
        _embedder_cache[model_name] = SentenceTransformer(model_name)
    return _embedder_cache[model_name]


class ContextRetriever:
    """Retrieves semantically and structurally relevant code context."""

    def __init__(self, chroma_dir: str, collection_name: str, embedding_model: str, graph=None):
        self.chroma_dir = chroma_dir
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self.graph = graph
        self._collection = None
        self._embedder = None
        self._initialized = False

    def _ensure_initialized(self):
        if self._initialized:
            return
        try:
            import chromadb
            client = chromadb.PersistentClient(path=self.chroma_dir)
            self._collection = client.get_or_create_collection(self.collection_name)
            # Reuse a cached embedder to avoid reloading the model on every request
            self._embedder = _get_cached_embedder(self.embedding_model)
            self._initialized = True
        except Exception as e:
            logger.error(f"Failed to initialize retriever: {e}")
            raise

    def retrieve(self, query: str, top_k: int = 8, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Retrieve top-k relevant chunks for a query."""
        try:
            self._ensure_initialized()
        except Exception:
            return []

        try:
            query_embedding = self._embedder.encode([query], show_progress_bar=False).tolist()[0]
            where = filters if filters else None
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, self._collection.count() or 1),
                where=where,
                include=["documents", "metadatas", "distances"],
            )

            chunks = []
            if results["documents"] and results["documents"][0]:
                for doc, meta, dist in zip(
                    results["documents"][0],
                    results["metadatas"][0],
                    results["distances"][0],
                ):
                    chunks.append({
                        "content": doc,
                        "metadata": meta,
                        "score": 1 - dist,  # cosine similarity
                    })
            return chunks
        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            return []

    def retrieve_by_files(self, file_paths: List[str], top_k: int = 10) -> List[Dict[str, Any]]:
        """Retrieve all chunks for specific files."""
        try:
            self._ensure_initialized()
        except Exception:
            return []

        results = []
        for fp in file_paths:
            try:
                fp_norm = fp.replace("\\", "/")
                res = self._collection.query(
                    query_texts=[f"code from {fp_norm}"],
                    n_results=min(top_k, self._collection.count() or 1),
                    where={"file_path": {"$in": [fp, fp_norm]}},
                    include=["documents", "metadatas", "distances"],
                )
                if res["documents"] and res["documents"][0]:
                    for doc, meta, dist in zip(
                        res["documents"][0], res["metadatas"][0], res["distances"][0]
                    ):
                        results.append({"content": doc, "metadata": meta, "score": 1 - dist})
            except Exception:
                pass
        return results

    def retrieve_with_graph_context(
        self, query: str, top_k: int = 8,
        trace_frames: Optional[List[Dict]] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve semantic chunks + graph-augmented context."""
        semantic_chunks = self.retrieve(query, top_k=top_k)

        if self.graph and trace_frames:
            # Get graph context for traced functions
            graph_chunks = []
            for frame in trace_frames[:3]:
                func_name = frame.get("function", "")
                if func_name and func_name != "<module>":
                    callers = self.graph.get_callers(func_name)
                    callees = self.graph.get_callees(func_name)
                    if callers or callees:
                        context_str = f"Graph context for {func_name}:\n"
                        if callers:
                            context_str += f"  Called by: {', '.join(c['name'] for c in callers[:3])}\n"
                        if callees:
                            context_str += f"  Calls: {', '.join(c['name'] for c in callees[:3])}\n"
                        graph_chunks.append({
                            "content": context_str,
                            "metadata": {
                                "type": "graph_context",
                                "name": func_name,
                                "file_path": frame.get("file", ""),
                                "start_line": frame.get("line", 0),
                                "end_line": frame.get("line", 0),
                            },
                            "score": 0.9,
                        })

            # Merge, deduplicate
            all_chunks = graph_chunks + semantic_chunks
            seen = set()
            unique = []
            for chunk in all_chunks:
                key = chunk["metadata"].get("full_name", "") or chunk["content"][:50]
                if key not in seen:
                    seen.add(key)
                    unique.append(chunk)
            return unique[:top_k + 2]

        return semantic_chunks

    def format_context_for_prompt(self, chunks: List[Dict[str, Any]], max_tokens: int = 6000) -> str:
        """Format retrieved chunks into a prompt-ready string."""
        lines = ["## Retrieved Code Context\n"]
        total_chars = 0
        char_limit = max_tokens * 3  # rough chars-to-tokens ratio

        for i, chunk in enumerate(chunks):
            meta = chunk["metadata"]
            fp = meta.get("file_path", "unknown")
            sl = meta.get("start_line", "?")
            el = meta.get("end_line", "?")
            name = meta.get("name", "")
            score = chunk.get("score", 0)

            header = f"### [{i+1}] `{fp}:{sl}-{el}` — {name} (relevance: {score:.2f})\n"
            body = f"```python\n{chunk['content']}\n```\n"
            section = header + body

            if total_chars + len(section) > char_limit:
                # Truncate this chunk
                remaining = char_limit - total_chars - len(header) - 20
                if remaining > 100:
                    body = f"```python\n{chunk['content'][:remaining]}...\n```\n"
                    lines.append(header + body)
                break

            lines.append(section)
            total_chars += len(section)

        return "\n".join(lines)
