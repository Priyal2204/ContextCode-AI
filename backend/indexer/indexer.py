"""Repository indexer: walks files, parses, embeds, and stores in ChromaDB."""
import os
import re
import shutil
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class IndexingStatus:
    """Tracks current indexing progress."""
    state: str = "idle"  # idle, cloning, parsing, embedding, done, error
    repo_path: str = ""
    total_files: int = 0
    processed_files: int = 0
    total_functions: int = 0
    total_classes: int = 0
    total_commits: int = 0
    total_chunks: int = 0
    current_file: str = ""
    error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "repo_path": self.repo_path,
            "total_files": self.total_files,
            "processed_files": self.processed_files,
            "total_functions": self.total_functions,
            "total_classes": self.total_classes,
            "total_commits": self.total_commits,
            "total_chunks": self.total_chunks,
            "current_file": self.current_file,
            "error": self.error,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "progress_pct": int((self.processed_files / max(self.total_files, 1)) * 100),
        }


class RepositoryIndexer:
    """Indexes a Git repository for context-aware analysis."""

    def __init__(self):
        self.status = IndexingStatus()
        self._lock = threading.Lock()
        self._index_lock = threading.Lock()  # ensures only one index job runs at a time
        self._graph = None
        self._chroma_collection = None
        self._modules: List[Any] = []
        self._commits: List[Dict] = []
        self._repo_path: str = ""

    def get_status(self) -> IndexingStatus:
        return self.status

    def clone_repo(self, github_url: str, dest: str) -> str:
        """Clone a GitHub repo and return local path."""
        import git
        from backend.config import REPOS_DIR

        repo_name = github_url.rstrip("/").split("/")[-1].replace(".git", "")
        dest_path = os.path.join(REPOS_DIR, repo_name)

        if os.path.exists(dest_path):
            shutil.rmtree(dest_path)

        logger.info(f"Cloning {github_url} to {dest_path}")
        git.Repo.clone_from(github_url, dest_path)
        return dest_path

    def index_repository(self, repo_path: str, background: bool = True):
        """Start indexing in background or foreground."""
        # Mark as parsing under the status lock BEFORE spawning the thread
        # so a second request always sees the in-progress state.
        with self._lock:
            self.status = IndexingStatus(
                state="parsing",
                repo_path=repo_path,
                started_at=datetime.utcnow().isoformat(),
            )
        if background:
            t = threading.Thread(target=self._do_index, args=(repo_path,), daemon=True)
            t.start()
        else:
            self._do_index(repo_path)

    def _do_index(self, repo_path: str):
        """Main indexing pipeline — runs under _index_lock so only one job at a time."""
        from backend.parser_module.parser import CodeParser
        from backend.graph.builder import ContextGraphBuilder
        from backend.config import CHROMA_DIR, EMBEDDING_MODEL, MAX_COMMITS_TO_INDEX

        # If another thread somehow got here first, bail out safely
        if not self._index_lock.acquire(blocking=False):
            logger.warning("Index job already running; skipping duplicate.")
            return

        try:
            # Step 1: Find all Python files
            py_files = self._find_python_files(repo_path)
            with self._lock:
                self.status.total_files = len(py_files)
            logger.info(f"Found {len(py_files)} Python files")

            # Step 2: Parse all files
            parser = CodeParser()
            modules = []
            for i, fp in enumerate(py_files):
                with self._lock:
                    self.status.current_file = os.path.relpath(fp, repo_path)
                    self.status.processed_files = i + 1
                module = parser.parse_file(fp)
                modules.append(module)

            total_funcs = sum(len(m.functions) for m in modules)
            total_cls = sum(len(m.classes) for m in modules)
            with self._lock:
                self.status.total_functions = total_funcs
                self.status.total_classes = total_cls
                self.status.state = "building_graph"

            # Step 3: Build context graph
            builder = ContextGraphBuilder()
            graph = builder.build_from_modules(modules)

            # Step 4: Index git history
            commits = []
            try:
                commits = self._index_git_history(repo_path, MAX_COMMITS_TO_INDEX)
                builder.add_git_history(commits)
            except Exception as e:
                logger.warning(f"Git history indexing failed: {e}")

            with self._lock:
                self.status.total_commits = len(commits)
                self.status.state = "embedding"

            # Step 5: Embed and store in ChromaDB
            chunks_stored = self._embed_and_store(modules, repo_path, CHROMA_DIR, EMBEDDING_MODEL)
            with self._lock:
                self.status.total_chunks = chunks_stored

            self._graph = graph
            self._modules = modules
            self._commits = commits
            self._repo_path = repo_path

            with self._lock:
                self.status.state = "done"
                self.status.finished_at = datetime.utcnow().isoformat()

            logger.info(f"Indexing complete: {total_funcs} functions, {chunks_stored} chunks")

        except Exception as e:
            logger.error(f"Indexing failed: {e}", exc_info=True)
            with self._lock:
                self.status.state = "error"
                self.status.error = str(e)

        finally:
            self._index_lock.release()

    def _find_python_files(self, repo_path: str) -> List[str]:
        """Find all .py files, excluding common non-source dirs."""
        exclude_dirs = {
            ".git", "__pycache__", ".venv", "venv", "env",
            "node_modules", ".tox", "dist", "build", "*.egg-info",
        }
        py_files = []
        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith(".")]
            for f in files:
                if f.endswith(".py"):
                    py_files.append(os.path.join(root, f))
        return py_files

    def _index_git_history(self, repo_path: str, max_commits: int) -> List[Dict]:
        """Extract git history using GitPython."""
        import git
        repo = git.Repo(repo_path)
        commits = []
        for commit in list(repo.iter_commits(max_count=max_commits)):
            try:
                files_changed = []
                if commit.parents:
                    diff = commit.parents[0].diff(commit)
                    files_changed = [d.b_path for d in diff if d.b_path]

                commits.append({
                    "hash": commit.hexsha,
                    "short_hash": commit.hexsha[:8],
                    "message": commit.message.strip()[:300],
                    "author": str(commit.author),
                    "date": commit.committed_datetime.isoformat(),
                    "files_changed": files_changed,
                })
            except Exception:
                pass
        return commits

    def _embed_and_store(
        self, modules: List[Any], repo_path: str,
        chroma_dir: str, model_name: str
    ) -> int:
        """Embed code chunks and store in ChromaDB."""
        try:
            import chromadb
        except ImportError as e:
            logger.error(f"Missing dependency for embeddings: {e}")
            return 0

        # Use the process-level cached embedder (same one the retriever uses)
        from backend.retriever.retriever import _get_cached_embedder
        embedder = _get_cached_embedder(model_name)

        # Initialize ChromaDB
        client = chromadb.PersistentClient(path=chroma_dir)

        # Use repo-specific collection name; delete + recreate for a clean slate
        collection_name = self._make_collection_name(repo_path)
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass
        collection = client.create_collection(
            collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        self._chroma_collection = collection

        chunks = []
        metadatas = []
        ids = []
        chunk_id = 0

        for module in modules:
            if module.error:
                continue

            # Chunk by function
            for func in module.functions:
                if not func.source.strip():
                    continue
                chunk_text = f"Function: {func.full_name}\n{func.source}"
                chunks.append(chunk_text[:2000])  # cap at 2000 chars
                metadatas.append({
                    "type": "function",
                    "name": func.name,
                    "full_name": func.full_name,
                    "file_path": os.path.relpath(func.file_path, repo_path),
                    "start_line": func.start_line,
                    "end_line": func.end_line,
                    "class_name": func.class_name or "",
                })
                ids.append(f"chunk_{chunk_id}")
                chunk_id += 1

            # Chunk by class
            for cls in module.classes:
                if not cls.source.strip():
                    continue
                chunk_text = f"Class: {cls.full_name}\n{cls.source[:500]}"
                chunks.append(chunk_text[:2000])
                metadatas.append({
                    "type": "class",
                    "name": cls.name,
                    "full_name": cls.full_name,
                    "file_path": os.path.relpath(cls.file_path, repo_path),
                    "start_line": cls.start_line,
                    "end_line": cls.end_line,
                    "class_name": "",
                })
                ids.append(f"chunk_{chunk_id}")
                chunk_id += 1

            # Also chunk whole file if small
            if module.lines <= 100 and module.source.strip():
                chunks.append(f"Module: {module.module_name}\n{module.source[:1500]}")
                metadatas.append({
                    "type": "module",
                    "name": module.module_name,
                    "full_name": module.module_name,
                    "file_path": os.path.relpath(module.file_path, repo_path),
                    "start_line": 1,
                    "end_line": module.lines,
                    "class_name": "",
                })
                ids.append(f"chunk_{chunk_id}")
                chunk_id += 1

        if not chunks:
            return 0

        # Batch embed
        batch_size = 64
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            embeddings = embedder.encode(batch, show_progress_bar=False).tolist()
            collection.add(
                documents=batch,
                embeddings=embeddings,
                metadatas=metadatas[i:i + batch_size],
                ids=ids[i:i + batch_size],
            )

        return len(chunks)

    def _make_collection_name(self, repo_path: str) -> str:
        """Create a valid ChromaDB collection name from repo path."""
        name = os.path.basename(repo_path.rstrip("/\\"))
        name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
        return f"repo_{name}"[:63] or "repo_default"

    def get_graph(self):
        return self._graph

    def get_modules(self):
        return self._modules

    def get_commits(self):
        return self._commits

    def get_collection_name(self) -> str:
        if self._repo_path:
            return self._make_collection_name(self._repo_path)
        return "repo_default"


# Global singleton
_indexer_instance: Optional[RepositoryIndexer] = None


def get_indexer() -> RepositoryIndexer:
    global _indexer_instance
    if _indexer_instance is None:
        _indexer_instance = RepositoryIndexer()
    return _indexer_instance
