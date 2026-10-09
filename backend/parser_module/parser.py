"""Python AST-based code parser for extracting structure from .py files."""
import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Dict, Any


@dataclass
class ParsedFunction:
    """Represents a parsed function or method."""
    name: str
    full_name: str  # module.class.method or module.function
    file_path: str
    start_line: int
    end_line: int
    docstring: Optional[str]
    args: List[str]
    decorators: List[str]
    calls: List[str]  # functions called within
    is_method: bool
    class_name: Optional[str]
    source: str
    complexity: int = 0


@dataclass
class ParsedClass:
    """Represents a parsed class."""
    name: str
    full_name: str
    file_path: str
    start_line: int
    end_line: int
    docstring: Optional[str]
    base_classes: List[str]
    methods: List[str]
    decorators: List[str]
    source: str


@dataclass
class ParsedImport:
    """Represents an import statement."""
    module: str
    names: List[str]
    alias: Optional[str]
    line: int
    is_from: bool


@dataclass
class ParsedModule:
    """Represents a fully parsed Python module."""
    file_path: str
    module_name: str
    docstring: Optional[str]
    imports: List[ParsedImport]
    functions: List[ParsedFunction]
    classes: List[ParsedClass]
    global_vars: List[str]
    source: str
    lines: int
    error: Optional[str] = None


class FunctionCallVisitor(ast.NodeVisitor):
    """Visits AST nodes to extract function calls."""

    def __init__(self):
        self.calls: List[str] = []

    def visit_Call(self, node: ast.Call):
        try:
            if isinstance(node.func, ast.Name):
                self.calls.append(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                self.calls.append(node.func.attr)
        except Exception:
            pass
        self.generic_visit(node)


class ComplexityVisitor(ast.NodeVisitor):
    """Calculates cyclomatic complexity."""

    def __init__(self):
        self.complexity = 1

    def visit_If(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_While(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        self.complexity += len(node.values) - 1
        self.generic_visit(node)


class CodeParser:
    """Parses Python source files using the AST module."""

    def parse_file(self, file_path: str) -> ParsedModule:
        """Parse a single Python file and return a ParsedModule."""
        path = Path(file_path)
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return ParsedModule(
                file_path=file_path,
                module_name=path.stem,
                docstring=None,
                imports=[],
                functions=[],
                classes=[],
                global_vars=[],
                source="",
                lines=0,
                error=str(e),
            )

        try:
            tree = ast.parse(source, filename=file_path)
        except SyntaxError as e:
            return ParsedModule(
                file_path=file_path,
                module_name=path.stem,
                docstring=None,
                imports=[],
                functions=[],
                classes=[],
                global_vars=[],
                source=source,
                lines=len(source.splitlines()),
                error=f"SyntaxError: {e}",
            )

        lines = source.splitlines()
        module_docstring = ast.get_docstring(tree)
        module_name = path.stem

        imports = self._extract_imports(tree)
        functions = self._extract_functions(tree, file_path, module_name, source, lines)
        classes = self._extract_classes(tree, file_path, module_name, source, lines)
        global_vars = self._extract_globals(tree)

        return ParsedModule(
            file_path=file_path,
            module_name=module_name,
            docstring=module_docstring,
            imports=imports,
            functions=functions,
            classes=classes,
            global_vars=global_vars,
            source=source,
            lines=len(lines),
        )

    def _extract_imports(self, tree: ast.AST) -> List[ParsedImport]:
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(ParsedImport(
                        module=alias.name,
                        names=[alias.name],
                        alias=alias.asname,
                        line=node.lineno,
                        is_from=False,
                    ))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = [alias.name for alias in node.names]
                imports.append(ParsedImport(
                    module=module,
                    names=names,
                    alias=None,
                    line=node.lineno,
                    is_from=True,
                ))
        return imports

    def _get_source_segment(self, source_lines: List[str], start: int, end: int) -> str:
        """Get source code for a line range (1-indexed)."""
        return "\n".join(source_lines[start - 1:end])

    def _extract_functions(
        self, tree: ast.AST, file_path: str, module_name: str,
        source: str, lines: List[str]
    ) -> List[ParsedFunction]:
        functions = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Check if it's a top-level function (not a method)
                func = self._parse_function(node, file_path, module_name, lines, is_method=False)
                functions.append(func)
        return functions

    def _parse_function(
        self, node: ast.FunctionDef, file_path: str, module_name: str,
        lines: List[str], is_method: bool = False, class_name: Optional[str] = None
    ) -> ParsedFunction:
        """Parse a single function/method node."""
        docstring = ast.get_docstring(node)
        args = [arg.arg for arg in node.args.args]
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(dec.attr)

        # Get function calls
        call_visitor = FunctionCallVisitor()
        call_visitor.visit(node)
        calls = list(set(call_visitor.calls))

        # Cyclomatic complexity
        complexity_visitor = ComplexityVisitor()
        complexity_visitor.visit(node)

        end_line = getattr(node, 'end_lineno', node.lineno)
        source_segment = self._get_source_segment(lines, node.lineno, end_line)

        full_name = f"{module_name}.{class_name}.{node.name}" if class_name else f"{module_name}.{node.name}"

        return ParsedFunction(
            name=node.name,
            full_name=full_name,
            file_path=file_path,
            start_line=node.lineno,
            end_line=end_line,
            docstring=docstring,
            args=args,
            decorators=decorators,
            calls=calls,
            is_method=is_method,
            class_name=class_name,
            source=source_segment,
            complexity=complexity_visitor.complexity,
        )

    def _extract_classes(
        self, tree: ast.AST, file_path: str, module_name: str,
        source: str, lines: List[str]
    ) -> List[ParsedClass]:
        classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                docstring = ast.get_docstring(node)
                base_classes = []
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        base_classes.append(base.id)
                    elif isinstance(base, ast.Attribute):
                        base_classes.append(base.attr)

                decorators = []
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Name):
                        decorators.append(dec.id)

                methods = []
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        methods.append(item.name)

                end_line = getattr(node, 'end_lineno', node.lineno)
                source_segment = self._get_source_segment(lines, node.lineno, end_line)

                classes.append(ParsedClass(
                    name=node.name,
                    full_name=f"{module_name}.{node.name}",
                    file_path=file_path,
                    start_line=node.lineno,
                    end_line=end_line,
                    docstring=docstring,
                    base_classes=base_classes,
                    methods=methods,
                    decorators=decorators,
                    source=source_segment,
                ))
        return classes

    def _extract_globals(self, tree: ast.AST) -> List[str]:
        global_vars = []
        for node in tree.body:  # type: ignore
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        global_vars.append(target.id)
            elif isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name):
                    global_vars.append(node.target.id)
        return global_vars

    def parse_stack_trace(self, trace: str) -> List[Dict[str, Any]]:
        """Parse a Python stack trace and extract file, line, function references."""
        frames = []
        # Pattern: File "path/to/file.py", line N, in function_name
        pattern = re.compile(
            r'File "([^"]+)", line (\d+), in (\S+)'
        )
        for match in pattern.finditer(trace):
            file_path, line_no, func_name = match.groups()
            frames.append({
                "file": file_path,
                "line": int(line_no),
                "function": func_name,
            })

        # Also extract error type and message
        error_pattern = re.compile(r'^(\w+(?:\.\w+)*Error|\w+Exception): (.+)$', re.MULTILINE)
        errors = error_pattern.findall(trace)

        return {
            "frames": frames,
            "errors": [{"type": e[0], "message": e[1]} for e in errors],
        }
