"""Builds a context graph (NetworkX) from parsed code and git history."""
import json
import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import networkx as nx

from backend.parser_module.parser import ParsedModule, ParsedFunction, ParsedClass


class ContextGraph:
    """Wraps a NetworkX DiGraph with helper methods for code navigation."""

    def __init__(self):
        self.graph: nx.DiGraph = nx.DiGraph()
        self._function_index: Dict[str, str] = {}  # name -> node_id
        self._file_functions: Dict[str, List[str]] = {}  # file -> [func_ids]

    def add_file_node(self, file_path: str, metadata: Dict[str, Any]):
        node_id = f"file:{file_path}"
        self.graph.add_node(node_id, type="file", file_path=file_path, **metadata)
        if file_path not in self._file_functions:
            self._file_functions[file_path] = []
        return node_id

    def add_function_node(self, func: ParsedFunction) -> str:
        node_id = f"func:{func.full_name}"
        self.graph.add_node(
            node_id,
            type="function",
            name=func.name,
            full_name=func.full_name,
            file_path=func.file_path,
            start_line=func.start_line,
            end_line=func.end_line,
            is_method=func.is_method,
            class_name=func.class_name,
            complexity=func.complexity,
        )
        self._function_index[func.name] = node_id
        self._function_index[func.full_name] = node_id
        if func.file_path not in self._file_functions:
            self._file_functions[func.file_path] = []
        self._file_functions[func.file_path].append(node_id)
        return node_id

    def add_class_node(self, cls: ParsedClass) -> str:
        node_id = f"class:{cls.full_name}"
        self.graph.add_node(
            node_id,
            type="class",
            name=cls.name,
            full_name=cls.full_name,
            file_path=cls.file_path,
            start_line=cls.start_line,
            end_line=cls.end_line,
        )
        return node_id

    def add_commit_node(self, commit_hash: str, metadata: Dict[str, Any]) -> str:
        node_id = f"commit:{commit_hash[:8]}"
        self.graph.add_node(node_id, type="commit", hash=commit_hash, **metadata)
        return node_id

    def add_edge(self, from_id: str, to_id: str, edge_type: str, **attrs):
        if self.graph.has_node(from_id) and self.graph.has_node(to_id):
            self.graph.add_edge(from_id, to_id, type=edge_type, **attrs)

    def get_callers(self, func_name: str) -> List[Dict[str, Any]]:
        """Get all functions that call the given function."""
        node_id = self._function_index.get(func_name)
        if not node_id:
            return []
        callers = []
        for pred in self.graph.predecessors(node_id):
            data = self.graph.nodes[pred]
            if data.get("type") == "function":
                callers.append({"node_id": pred, **data})
        return callers

    def get_callees(self, func_name: str) -> List[Dict[str, Any]]:
        """Get all functions called by the given function."""
        node_id = self._function_index.get(func_name)
        if not node_id:
            return []
        callees = []
        for succ in self.graph.successors(node_id):
            data = self.graph.nodes[succ]
            if data.get("type") == "function":
                callees.append({"node_id": succ, **data})
        return callees

    def get_functions_in_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Get all function nodes for a given file."""
        result = []
        for node_id in self._file_functions.get(file_path, []):
            if self.graph.has_node(node_id):
                result.append({"node_id": node_id, **self.graph.nodes[node_id]})
        return result

    def get_impact(self, func_name: str, depth: int = 3) -> Dict[str, Any]:
        """Get all callers up to depth levels."""
        node_id = self._function_index.get(func_name)
        if not node_id:
            return {"nodes": [], "edges": [], "root": func_name}

        visited = set()
        nodes = []
        edges = []
        queue = [(node_id, 0)]

        while queue:
            current, level = queue.pop(0)
            if current in visited or level > depth:
                continue
            visited.add(current)
            node_data = self.graph.nodes.get(current, {})
            nodes.append({"id": current, "level": level, **node_data})

            for pred in self.graph.predecessors(current):
                edges.append({"source": pred, "target": current, "type": "calls"})
                if pred not in visited:
                    queue.append((pred, level + 1))

        return {"nodes": nodes, "edges": edges, "root": func_name}

    def get_stats(self) -> Dict[str, int]:
        type_counts: Dict[str, int] = {}
        for _, data in self.graph.nodes(data=True):
            t = data.get("type", "unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            **{f"{k}_nodes": v for k, v in type_counts.items()},
        }

    def to_dict(self) -> Dict[str, Any]:
        """Serialize graph to dict for API responses."""
        nodes = []
        for node_id, data in self.graph.nodes(data=True):
            nodes.append({"id": node_id, **data})
        edges = []
        for src, dst, data in self.graph.edges(data=True):
            edges.append({"source": src, "target": dst, **data})
        return {"nodes": nodes, "edges": edges}

    def save(self, path: str):
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path: str) -> "ContextGraph":
        with open(path, "rb") as f:
            return pickle.load(f)


class ContextGraphBuilder:
    """Builds a ContextGraph from parsed modules and git history."""

    def __init__(self):
        self.graph = ContextGraph()

    def build_from_modules(self, modules: List[ParsedModule]) -> ContextGraph:
        """Build graph from list of parsed modules."""
        # First pass: add all nodes
        for module in modules:
            if module.error:
                continue
            self.graph.add_file_node(module.file_path, {
                "module_name": module.module_name,
                "lines": module.lines,
                "num_functions": len(module.functions),
                "num_classes": len(module.classes),
            })

            for cls in module.classes:
                cls_id = self.graph.add_class_node(cls)
                self.graph.add_edge(f"file:{module.file_path}", cls_id, "contains")

            for func in module.functions:
                func_id = self.graph.add_function_node(func)
                self.graph.add_edge(f"file:{module.file_path}", func_id, "contains")
                if func.class_name:
                    cls_id = f"class:{module.module_name}.{func.class_name}"
                    self.graph.add_edge(cls_id, func_id, "has_method")

        # Second pass: build call graph
        for module in modules:
            if module.error:
                continue
            for func in module.functions:
                func_id = f"func:{func.full_name}"
                for called_name in func.calls:
                    # Try to resolve call to a known function
                    callee_id = self.graph._function_index.get(called_name)
                    if callee_id and callee_id != func_id:
                        self.graph.add_edge(func_id, callee_id, "calls")

        # Third pass: import edges
        for module in modules:
            if module.error:
                continue
            for imp in module.imports:
                # Find files that match the import
                imp_module = imp.module.replace(".", "/")
                for other in modules:
                    if other.file_path == module.file_path:
                        continue
                    if imp_module in other.file_path or other.module_name == imp.module:
                        self.graph.add_edge(
                            f"file:{module.file_path}",
                            f"file:{other.file_path}",
                            "imports"
                        )

        return self.graph

    def add_git_history(self, commits: List[Dict[str, Any]]):
        """Add commit nodes and link to files they modified."""
        for commit in commits:
            commit_id = self.graph.add_commit_node(commit["hash"], {
                "message": commit.get("message", "")[:200],
                "author": commit.get("author", ""),
                "date": commit.get("date", ""),
            })
            for changed_file in commit.get("files_changed", []):
                file_id = f"file:{changed_file}"
                if self.graph.graph.has_node(file_id):
                    self.graph.add_edge(commit_id, file_id, "modified")
