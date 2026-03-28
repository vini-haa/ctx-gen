"""Directory structure analysis and annotation."""

from pathlib import Path

from ctx_gen.models import DirectoryStructure, FrameworkInfo
from ctx_gen.scanner.detector import IGNORE_DIRS

# Heuristic annotations for common directory names
DIR_ANNOTATIONS: dict[str, str] = {
    "app": "Application routes/pages",
    "pages": "Page routes",
    "src": "Source code",
    "lib": "Shared utilities and helpers",
    "utils": "Utility functions",
    "helpers": "Helper functions",
    "components": "UI components",
    "hooks": "Custom hooks",
    "api": "API endpoints",
    "routes": "Route handlers",
    "controllers": "Controllers",
    "services": "Business logic services",
    "models": "Data models",
    "schemas": "Schema definitions",
    "prisma": "Prisma ORM schema and migrations",
    "migrations": "Database migrations",
    "middleware": "Middleware",
    "config": "Configuration files",
    "public": "Static/public assets",
    "static": "Static files",
    "assets": "Asset files",
    "templates": "Template files",
    "views": "View templates",
    "tests": "Test files",
    "test": "Test files",
    "__tests__": "Test files",
    "spec": "Test specifications",
    "fixtures": "Test fixtures",
    "scripts": "Utility scripts",
    "etl": "ETL/data pipeline scripts",
    "docs": "Documentation",
    "types": "Type definitions",
    "interfaces": "Interface definitions",
    "generated": "Auto-generated code",
    "cmd": "CLI entry points (Go)",
    "internal": "Internal packages (Go)",
    "pkg": "Public packages (Go)",
    ".github": "GitHub config (workflows, actions)",
    "docker": "Docker configuration",
    "deploy": "Deployment configuration",
    "infra": "Infrastructure as code",
    "k8s": "Kubernetes manifests",
}

# Context-aware annotations when framework is detected
FRAMEWORK_DIR_ANNOTATIONS: dict[str, dict[str, str]] = {
    "Next.js": {
        "app": "Next.js App Router (pages + API routes)",
        "pages": "Next.js Pages Router",
        "api": "Next.js API routes",
        "public": "Next.js static assets",
    },
    "Django": {
        "templates": "Django HTML templates",
        "static": "Django static files",
        "migrations": "Django database migrations",
    },
    "FastAPI": {
        "routers": "FastAPI route handlers",
        "schemas": "Pydantic request/response schemas",
    },
    "React": {
        "components": "React components",
        "hooks": "React custom hooks",
    },
}

ENTRY_POINT_FILES = [
    "main.py",
    "app.py",
    "manage.py",
    "wsgi.py",
    "asgi.py",
    "index.ts",
    "index.js",
    "main.ts",
    "main.js",
    "index.tsx",
    "index.jsx",
    "main.go",
    "main.rs",
    "app/page.tsx",
    "app/page.ts",
    "pages/index.tsx",
    "pages/index.ts",
    "src/main.py",
    "src/main.ts",
    "src/index.ts",
]


class StructureAnalyzer:
    """Analyzes directory structure and annotates key directories."""

    def __init__(
        self,
        root: Path,
        frameworks: list[FrameworkInfo] | None = None,
        max_depth: int = 4,
    ) -> None:
        self.root = root
        self.frameworks = frameworks or []
        self.max_depth = max_depth
        self._framework_names = {fw.name for fw in self.frameworks}

    def _should_ignore(self, name: str) -> bool:
        return name in IGNORE_DIRS or name.startswith(".")

    def build_tree(self) -> str:
        lines: list[str] = [f"{self.root.name}/"]
        self._build_tree_recursive(self.root, "", 0, lines)
        return "\n".join(lines)

    def _build_tree_recursive(
        self,
        directory: Path,
        prefix: str,
        depth: int,
        lines: list[str],
    ) -> None:
        if depth >= self.max_depth:
            return

        try:
            entries = sorted(
                directory.iterdir(), key=lambda e: (not e.is_dir(), e.name)
            )
        except PermissionError:
            return

        # Filter out ignored dirs and hidden files
        visible = [e for e in entries if not self._should_ignore(e.name)]

        # If too many files at this level, summarize
        dirs = [e for e in visible if e.is_dir()]
        files = [e for e in visible if e.is_file()]

        items_to_show: list[Path] = dirs.copy()
        if len(files) <= 8:
            items_to_show.extend(files)
        else:
            items_to_show.extend(files[:5])

        show_file_count = len(files) > 8

        for i, entry in enumerate(items_to_show):
            is_last = i == len(items_to_show) - 1 and not show_file_count
            connector = "+--" if is_last else "|--"
            extension = "    " if is_last else "|"

            if entry.is_dir():
                child_count = sum(
                    1 for _ in entry.iterdir() if not self._should_ignore(_.name)
                )
                suffix = (
                    f" ({child_count} items)"
                    if depth >= self.max_depth - 1 and child_count > 0
                    else ""
                )
                lines.append(f"{prefix}{connector}{entry.name}/{suffix}")
                self._build_tree_recursive(entry, prefix + extension, depth + 1, lines)
            else:
                lines.append(f"{prefix}{connector}{entry.name}")

        if show_file_count:
            remaining = len(files) - 5
            lines.append(f"{prefix}+--... and {remaining} more files")

    def detect_key_directories(self) -> dict[str, str]:
        key_dirs: dict[str, str] = {}

        # Build framework-aware annotation lookup
        fw_annotations: dict[str, str] = {}
        for fw_name in self._framework_names:
            if fw_name in FRAMEWORK_DIR_ANNOTATIONS:
                fw_annotations.update(FRAMEWORK_DIR_ANNOTATIONS[fw_name])

        try:
            for entry in self.root.iterdir():
                if not entry.is_dir() or self._should_ignore(entry.name):
                    continue

                dir_name = entry.name
                rel_path = f"{dir_name}/"

                # Check framework-specific annotation first
                if dir_name in fw_annotations:
                    key_dirs[rel_path] = fw_annotations[dir_name]
                elif dir_name in DIR_ANNOTATIONS:
                    key_dirs[rel_path] = DIR_ANNOTATIONS[dir_name]

                # Check second-level dirs for deeper annotations
                if entry.is_dir():
                    try:
                        for subentry in entry.iterdir():
                            if subentry.is_dir() and not self._should_ignore(
                                subentry.name
                            ):
                                sub_name = subentry.name
                                sub_rel = f"{dir_name}/{sub_name}/"
                                if sub_name in fw_annotations:
                                    key_dirs[sub_rel] = fw_annotations[sub_name]
                                elif sub_name in DIR_ANNOTATIONS:
                                    key_dirs[sub_rel] = DIR_ANNOTATIONS[sub_name]
                    except PermissionError:
                        continue
        except PermissionError:
            pass

        return key_dirs

    def find_entry_points(self) -> list[str]:
        found: list[str] = []
        for ep in ENTRY_POINT_FILES:
            if (self.root / ep).exists():
                found.append(ep)
        return found

    def run(self) -> DirectoryStructure:
        return DirectoryStructure(
            tree=self.build_tree(),
            key_directories=self.detect_key_directories(),
            entry_points=self.find_entry_points(),
        )
