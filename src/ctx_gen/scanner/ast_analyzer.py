"""AST-based code analysis using tree-sitter."""

from pathlib import Path

from ctx_gen.models import ClassInfo, CodeStructure, ExportInfo, FunctionInfo
from ctx_gen.scanner.detector import IGNORE_DIRS

# Map file extensions to tree-sitter language names
LANG_MAP: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".rb": "ruby",
}

MAX_FILE_SIZE = 100 * 1024  # 100KB
MAX_FILES = 200


class ASTAnalyzer:
    """Extracts code structure using tree-sitter AST parsing."""

    def __init__(self, root: Path, target_langs: set[str] | None = None) -> None:
        self.root = root
        self.target_langs = target_langs or set(LANG_MAP.values())
        self._parsers: dict[str, object] = {}
        self._languages: dict[str, object] = {}

    def _get_parser(self, lang_name: str):
        """Lazily load and cache tree-sitter parsers."""
        if lang_name not in self._parsers:
            try:
                from tree_sitter_language_pack import get_language, get_parser

                self._languages[lang_name] = get_language(lang_name)
                self._parsers[lang_name] = get_parser(lang_name)
            except (ImportError, Exception):
                return None
        return self._parsers.get(lang_name)

    def _should_ignore(self, path: Path) -> bool:
        return any(part in IGNORE_DIRS for part in path.relative_to(self.root).parts)

    def _collect_files(self) -> list[tuple[Path, str]]:
        """Collect source files with their tree-sitter language name."""
        files: list[tuple[Path, str]] = []
        for filepath in self.root.rglob("*"):
            if not filepath.is_file():
                continue
            if self._should_ignore(filepath):
                continue
            if filepath.stat().st_size > MAX_FILE_SIZE:
                continue
            ext = filepath.suffix.lower()
            lang = LANG_MAP.get(ext)
            if lang and lang in self.target_langs:
                files.append((filepath, lang))
            if len(files) >= MAX_FILES:
                break
        return files

    def _parse_file(self, filepath: Path, lang: str):
        """Parse a file and return the tree, or None on failure."""
        parser = self._get_parser(lang)
        if not parser:
            return None
        try:
            with open(filepath, "rb") as f:
                source = f.read()
            return parser.parse(source), source
        except (OSError, Exception):
            return None

    def _extract_python_functions(
        self,
        tree,
        source: bytes,
        filepath: str,
    ) -> list[FunctionInfo]:
        functions: list[FunctionInfo] = []
        root = tree.root_node

        for node in self._walk_nodes(root):
            if node.type != "function_definition":
                continue

            name_node = node.child_by_field_name("name")
            if not name_node:
                continue
            name = source[name_node.start_byte : name_node.end_byte].decode(
                "utf-8", errors="replace"
            )

            params: list[str] = []
            params_node = node.child_by_field_name("parameters")
            if params_node:
                for child in params_node.children:
                    if child.type in (
                        "identifier",
                        "typed_parameter",
                        "default_parameter",
                    ):
                        param_text = source[child.start_byte : child.end_byte].decode(
                            "utf-8", errors="replace"
                        )
                        if param_text != "self" and param_text != "cls":
                            params.append(param_text)

            return_type = None
            ret_node = node.child_by_field_name("return_type")
            if ret_node:
                return_type = source[ret_node.start_byte : ret_node.end_byte].decode(
                    "utf-8", errors="replace"
                )

            # Top-level functions are considered exported
            is_exported = node.parent and node.parent.type == "module"

            functions.append(
                FunctionInfo(
                    name=name,
                    file_path=filepath,
                    line=node.start_point[0] + 1,
                    params=params,
                    return_type=return_type,
                    is_exported=bool(is_exported),
                )
            )

        return functions

    def _extract_python_classes(
        self,
        tree,
        source: bytes,
        filepath: str,
    ) -> list[ClassInfo]:
        classes: list[ClassInfo] = []
        root = tree.root_node

        for node in self._walk_nodes(root):
            if node.type != "class_definition":
                continue

            name_node = node.child_by_field_name("name")
            if not name_node:
                continue
            name = source[name_node.start_byte : name_node.end_byte].decode(
                "utf-8", errors="replace"
            )

            # Extract bases
            bases: list[str] = []
            for child in node.children:
                if child.type == "argument_list":
                    for arg in child.children:
                        if arg.type in ("identifier", "attribute"):
                            bases.append(
                                source[arg.start_byte : arg.end_byte].decode(
                                    "utf-8", errors="replace"
                                )
                            )

            # Extract method names
            methods: list[str] = []
            body = node.child_by_field_name("body")
            if body:
                for child in body.children:
                    if child.type == "function_definition":
                        method_name = child.child_by_field_name("name")
                        if method_name:
                            methods.append(
                                source[
                                    method_name.start_byte : method_name.end_byte
                                ].decode("utf-8", errors="replace")
                            )

            classes.append(
                ClassInfo(
                    name=name,
                    file_path=filepath,
                    line=node.start_point[0] + 1,
                    bases=bases,
                    methods=methods,
                    is_exported=node.parent and node.parent.type == "module",
                )
            )

        return classes

    def _extract_ts_functions(
        self,
        tree,
        source: bytes,
        filepath: str,
    ) -> list[FunctionInfo]:
        functions: list[FunctionInfo] = []
        root = tree.root_node

        for node in self._walk_nodes(root):
            name = None
            params: list[str] = []
            is_exported = False

            if node.type in ("function_declaration", "method_definition"):
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = source[name_node.start_byte : name_node.end_byte].decode(
                        "utf-8", errors="replace"
                    )

            elif node.type == "lexical_declaration":
                # const foo = (...) => {} or const foo = function() {}
                for child in node.children:
                    if child.type == "variable_declarator":
                        var_name = child.child_by_field_name("name")
                        value = child.child_by_field_name("value")
                        if (
                            var_name
                            and value
                            and value.type in ("arrow_function", "function_expression")
                        ):
                            name = source[
                                var_name.start_byte : var_name.end_byte
                            ].decode("utf-8", errors="replace")
                            node = value  # use arrow/function node for params
                            break

            if not name:
                continue

            # Check if exported
            parent = node.parent
            if parent and parent.type == "export_statement":
                is_exported = True

            # Extract params
            params_node = node.child_by_field_name("parameters")
            if params_node:
                for child in params_node.children:
                    if child.type in (
                        "identifier",
                        "required_parameter",
                        "optional_parameter",
                        "rest_parameter",
                    ):
                        param_text = source[child.start_byte : child.end_byte].decode(
                            "utf-8", errors="replace"
                        )
                        params.append(param_text)

            functions.append(
                FunctionInfo(
                    name=name,
                    file_path=filepath,
                    line=node.start_point[0] + 1,
                    params=params,
                    is_exported=is_exported,
                )
            )

        return functions

    def _extract_ts_classes(
        self,
        tree,
        source: bytes,
        filepath: str,
    ) -> list[ClassInfo]:
        classes: list[ClassInfo] = []
        root = tree.root_node

        for node in self._walk_nodes(root):
            if node.type != "class_declaration":
                continue

            name_node = node.child_by_field_name("name")
            if not name_node:
                continue
            name = source[name_node.start_byte : name_node.end_byte].decode(
                "utf-8", errors="replace"
            )

            bases: list[str] = []
            for child in node.children:
                if child.type == "class_heritage":
                    heritage_text = source[child.start_byte : child.end_byte].decode(
                        "utf-8", errors="replace"
                    )
                    for keyword in ("extends", "implements"):
                        heritage_text = heritage_text.replace(keyword, "")
                    for base in heritage_text.split(","):
                        base = base.strip()
                        if base:
                            bases.append(base)

            methods: list[str] = []
            body = node.child_by_field_name("body")
            if body:
                for child in body.children:
                    if child.type in ("method_definition", "public_field_definition"):
                        m_name = child.child_by_field_name("name")
                        if m_name:
                            methods.append(
                                source[m_name.start_byte : m_name.end_byte].decode(
                                    "utf-8", errors="replace"
                                )
                            )

            is_exported = node.parent and node.parent.type == "export_statement"
            classes.append(
                ClassInfo(
                    name=name,
                    file_path=filepath,
                    line=node.start_point[0] + 1,
                    bases=bases,
                    methods=methods,
                    is_exported=bool(is_exported),
                )
            )

        return classes

    def _extract_ts_exports(
        self,
        tree,
        source: bytes,
        filepath: str,
    ) -> list[ExportInfo]:
        exports: list[ExportInfo] = []
        root = tree.root_node

        for node in self._walk_nodes(root):
            if node.type != "export_statement":
                continue

            for child in node.children:
                if child.type == "function_declaration":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        exports.append(
                            ExportInfo(
                                name=source[
                                    name_node.start_byte : name_node.end_byte
                                ].decode("utf-8", errors="replace"),
                                file_path=filepath,
                                kind="function",
                            )
                        )
                elif child.type == "class_declaration":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        exports.append(
                            ExportInfo(
                                name=source[
                                    name_node.start_byte : name_node.end_byte
                                ].decode("utf-8", errors="replace"),
                                file_path=filepath,
                                kind="class",
                            )
                        )
                elif child.type == "lexical_declaration":
                    for var_decl in child.children:
                        if var_decl.type == "variable_declarator":
                            var_name = var_decl.child_by_field_name("name")
                            if var_name:
                                value = var_decl.child_by_field_name("value")
                                kind = (
                                    "function"
                                    if value
                                    and value.type
                                    in ("arrow_function", "function_expression")
                                    else "variable"
                                )
                                exports.append(
                                    ExportInfo(
                                        name=source[
                                            var_name.start_byte : var_name.end_byte
                                        ].decode("utf-8", errors="replace"),
                                        file_path=filepath,
                                        kind=kind,
                                    )
                                )
                elif child.type == "type_alias_declaration":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        exports.append(
                            ExportInfo(
                                name=source[
                                    name_node.start_byte : name_node.end_byte
                                ].decode("utf-8", errors="replace"),
                                file_path=filepath,
                                kind="type",
                            )
                        )
                elif child.type == "interface_declaration":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        exports.append(
                            ExportInfo(
                                name=source[
                                    name_node.start_byte : name_node.end_byte
                                ].decode("utf-8", errors="replace"),
                                file_path=filepath,
                                kind="type",
                            )
                        )

        return exports

    def _detect_patterns(self, files: list[tuple[Path, str]]) -> list[str]:
        """Detect architectural patterns from file contents."""
        patterns: set[str] = set()

        for filepath, lang in files:
            try:
                with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                    head = f.read(2048)  # Only read start of file
            except OSError:
                continue

            # Detect patterns by content
            if '"use client"' in head or "'use client'" in head:
                patterns.add("React Client Components ('use client' directive)")
            if '"use server"' in head or "'use server'" in head:
                patterns.add("React Server Actions ('use server' directive)")

            if lang == "python":
                if "@app.get" in head or "@app.post" in head or "@router." in head:
                    patterns.add("FastAPI/Starlette route decorators")
                if "class Meta:" in head:
                    patterns.add("Django-style Meta classes")
                if "BaseModel" in head and "pydantic" in head:
                    patterns.add("Pydantic data validation")

            if lang in ("typescript", "tsx", "javascript"):
                if "useEffect" in head or "useState" in head:
                    patterns.add("React Hooks pattern")
                if "dynamic(" in head and "import(" in head:
                    patterns.add("Next.js dynamic imports (code splitting)")
                if "NextResponse" in head or "NextRequest" in head:
                    patterns.add("Next.js API Route handlers")
                if "prisma" in head.lower() or "PrismaClient" in head:
                    patterns.add("Prisma ORM database access")
                if "createContext" in head or "useContext" in head:
                    patterns.add("React Context API for state management")

            # File naming patterns
            rel = str(filepath.relative_to(self.root))
            if "route.ts" in rel or "route.js" in rel:
                patterns.add("Next.js App Router file-based routing")
            if "/api/" in rel and ("route.ts" in rel or "route.js" in rel):
                patterns.add("Next.js API routes (server endpoints)")

        return sorted(patterns)

    def _walk_nodes(self, node):
        """Recursively walk all nodes in a tree-sitter tree."""
        yield node
        for child in node.children:
            yield from self._walk_nodes(child)

    def analyze_file(
        self,
        filepath: Path,
        lang: str,
    ) -> tuple[list[FunctionInfo], list[ClassInfo], list[ExportInfo]]:
        result = self._parse_file(filepath, lang)
        if not result:
            return [], [], []

        tree, source = result
        rel_path = str(filepath.relative_to(self.root))

        functions: list[FunctionInfo] = []
        classes: list[ClassInfo] = []
        exports: list[ExportInfo] = []

        if lang == "python":
            functions = self._extract_python_functions(tree, source, rel_path)
            classes = self._extract_python_classes(tree, source, rel_path)
        elif lang in ("typescript", "tsx", "javascript"):
            functions = self._extract_ts_functions(tree, source, rel_path)
            classes = self._extract_ts_classes(tree, source, rel_path)
            exports = self._extract_ts_exports(tree, source, rel_path)

        return functions, classes, exports

    def run(self) -> CodeStructure:
        files = self._collect_files()

        all_functions: list[FunctionInfo] = []
        all_classes: list[ClassInfo] = []
        all_exports: list[ExportInfo] = []

        for filepath, lang in files:
            functions, classes, exports = self.analyze_file(filepath, lang)
            all_functions.extend(functions)
            all_classes.extend(classes)
            all_exports.extend(exports)

        patterns = self._detect_patterns(files)

        return CodeStructure(
            functions=all_functions,
            classes=all_classes,
            exports=all_exports,
            patterns=patterns,
        )
