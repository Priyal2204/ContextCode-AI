"""Unit tests for the graph builder."""
import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.graph.builder import ContextGraph, ContextGraphBuilder
from backend.parser_module.parser import CodeParser


SAMPLE_A = '''"""Module A."""
def foo():
    return bar()

def bar():
    return 42
'''

SAMPLE_B = '''"""Module B."""
from module_a import foo

def baz():
    return foo()
'''


@pytest.fixture
def two_module_graph(tmp_path):
    (tmp_path / "module_a.py").write_text(SAMPLE_A)
    (tmp_path / "module_b.py").write_text(SAMPLE_B)
    parser = CodeParser()
    modules = [
        parser.parse_file(str(tmp_path / "module_a.py")),
        parser.parse_file(str(tmp_path / "module_b.py")),
    ]
    builder = ContextGraphBuilder()
    graph = builder.build_from_modules(modules)
    return graph


def test_graph_has_file_nodes(two_module_graph):
    g = two_module_graph
    node_types = [d.get("type") for _, d in g.graph.nodes(data=True)]
    assert "file" in node_types


def test_graph_has_function_nodes(two_module_graph):
    g = two_module_graph
    func_nodes = [n for n, d in g.graph.nodes(data=True) if d.get("type") == "function"]
    names = [g.graph.nodes[n].get("name") for n in func_nodes]
    assert "foo" in names
    assert "bar" in names
    assert "baz" in names


def test_graph_call_edges(two_module_graph):
    g = two_module_graph
    # foo calls bar
    callees = g.get_callees("foo")
    callee_names = [c["name"] for c in callees]
    assert "bar" in callee_names


def test_graph_callers(two_module_graph):
    g = two_module_graph
    callers = g.get_callers("bar")
    caller_names = [c["name"] for c in callers]
    assert "foo" in caller_names


def test_graph_stats(two_module_graph):
    stats = two_module_graph.get_stats()
    assert stats["total_nodes"] > 0
    assert stats["function_nodes"] >= 3


def test_graph_to_dict(two_module_graph):
    d = two_module_graph.to_dict()
    assert "nodes" in d
    assert "edges" in d
    assert len(d["nodes"]) > 0


def test_graph_impact(two_module_graph):
    impact = two_module_graph.get_impact("bar", depth=2)
    assert "nodes" in impact
    assert "edges" in impact


def test_graph_functions_in_file(two_module_graph, tmp_path):
    file_a = str(tmp_path / "module_a.py")
    funcs = two_module_graph.get_functions_in_file(file_a)
    names = [f["name"] for f in funcs]
    assert "foo" in names or "bar" in names


def test_context_graph_add_commit():
    g = ContextGraph()
    node_id = g.add_commit_node("abc123def456", {"message": "fix bug", "author": "dev", "date": "2024-01-01"})
    assert g.graph.has_node(node_id)
    assert g.graph.nodes[node_id]["type"] == "commit"
