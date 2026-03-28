"""Language, framework, and dependency detection from config files."""

import json
import re
from pathlib import Path

from ctx_gen.models import (
    BuildCommand,
    DependencyInfo,
    FrameworkInfo,
    LanguageInfo,
    PackageManagerInfo,
    ProjectMetadata,
)

IGNORE_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    "venv",
    ".venv",
    "env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".cache",
    "coverage",
    ".tox",
    "target",
    "bin",
    "obj",
    ".eggs",
    "*.egg-info",
    ".ruff_cache",
    ".mypy_cache",
    ".pytest_cache",
    "generated",
    ".turbo",
}

EXTENSION_TO_LANGUAGE: dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".vue": "Vue",
    ".svelte": "Svelte",
}

# Maps (config_file, dependency_name_pattern) -> FrameworkInfo template
FRAMEWORK_SIGNATURES: dict[str, dict[str, tuple[str, str]]] = {
    # from package.json dependencies
    "package.json": {
        "next": ("Next.js", "frontend"),
        "react": ("React", "frontend"),
        "vue": ("Vue.js", "frontend"),
        "angular": ("Angular", "frontend"),
        "@angular/core": ("Angular", "frontend"),
        "svelte": ("Svelte", "frontend"),
        "express": ("Express", "backend"),
        "fastify": ("Fastify", "backend"),
        "nestjs": ("NestJS", "backend"),
        "@nestjs/core": ("NestJS", "backend"),
        "hono": ("Hono", "backend"),
        "prisma": ("Prisma", "database"),
        "@prisma/client": ("Prisma", "database"),
        "drizzle-orm": ("Drizzle", "database"),
        "typeorm": ("TypeORM", "database"),
        "sequelize": ("Sequelize", "database"),
        "mongoose": ("Mongoose", "database"),
        "tailwindcss": ("Tailwind CSS", "styling"),
        "recharts": ("Recharts", "visualization"),
        "d3": ("D3.js", "visualization"),
        "leaflet": ("Leaflet", "mapping"),
        "jest": ("Jest", "testing"),
        "vitest": ("Vitest", "testing"),
        "mocha": ("Mocha", "testing"),
        "playwright": ("Playwright", "testing"),
        "cypress": ("Cypress", "testing"),
        "eslint": ("ESLint", "linting"),
        "prettier": ("Prettier", "formatting"),
    },
    # from requirements.txt / pyproject.toml
    "python": {
        "django": ("Django", "backend"),
        "flask": ("Flask", "backend"),
        "fastapi": ("FastAPI", "backend"),
        "starlette": ("Starlette", "backend"),
        "sqlalchemy": ("SQLAlchemy", "database"),
        "alembic": ("Alembic", "database"),
        "pandas": ("Pandas", "data"),
        "numpy": ("NumPy", "data"),
        "scipy": ("SciPy", "data"),
        "scikit-learn": ("scikit-learn", "ml"),
        "tensorflow": ("TensorFlow", "ml"),
        "torch": ("PyTorch", "ml"),
        "pytest": ("pytest", "testing"),
        "unittest": ("unittest", "testing"),
        "ruff": ("Ruff", "linting"),
        "black": ("Black", "formatting"),
        "celery": ("Celery", "task-queue"),
        "redis": ("Redis", "cache"),
        "psycopg2": ("PostgreSQL (psycopg2)", "database"),
        "psycopg2-binary": ("PostgreSQL (psycopg2)", "database"),
        "asyncpg": ("PostgreSQL (asyncpg)", "database"),
        "requests": ("Requests", "http"),
        "httpx": ("HTTPX", "http"),
        "pydantic": ("Pydantic", "validation"),
    },
}

# Signature files that indicate specific frameworks
SIGNATURE_FILES: dict[str, tuple[str, str, str]] = {
    # filename -> (framework_name, category, detected_by)
    "next.config.js": ("Next.js", "frontend", "next.config.js"),
    "next.config.ts": ("Next.js", "frontend", "next.config.ts"),
    "next.config.mjs": ("Next.js", "frontend", "next.config.mjs"),
    "nuxt.config.ts": ("Nuxt.js", "frontend", "nuxt.config.ts"),
    "angular.json": ("Angular", "frontend", "angular.json"),
    "svelte.config.js": ("Svelte", "frontend", "svelte.config.js"),
    "vite.config.ts": ("Vite", "build", "vite.config.ts"),
    "vite.config.js": ("Vite", "build", "vite.config.js"),
    "webpack.config.js": ("Webpack", "build", "webpack.config.js"),
    "tailwind.config.js": ("Tailwind CSS", "styling", "tailwind.config.js"),
    "tailwind.config.ts": ("Tailwind CSS", "styling", "tailwind.config.ts"),
    "postcss.config.js": ("PostCSS", "styling", "postcss.config.js"),
    "postcss.config.mjs": ("PostCSS", "styling", "postcss.config.mjs"),
    "manage.py": ("Django", "backend", "manage.py"),
    "Dockerfile": ("Docker", "devops", "Dockerfile"),
    "docker-compose.yml": ("Docker Compose", "devops", "docker-compose.yml"),
    "docker-compose.yaml": ("Docker Compose", "devops", "docker-compose.yaml"),
    "Makefile": ("Make", "build", "Makefile"),
    ".github/workflows": ("GitHub Actions", "ci", ".github/workflows"),
    "Cargo.toml": ("Rust/Cargo", "build", "Cargo.toml"),
    "go.mod": ("Go Modules", "build", "go.mod"),
}


class Detector:
    """Detects languages, frameworks, dependencies, and build commands."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _should_ignore(self, path: Path) -> bool:
        return any(part in IGNORE_DIRS for part in path.parts)

    def _walk_source_files(self) -> list[Path]:
        files: list[Path] = []
        for item in self.root.rglob("*"):
            if item.is_file() and not self._should_ignore(item.relative_to(self.root)):
                files.append(item)
        return files

    def detect_languages(self) -> list[LanguageInfo]:
        ext_counts: dict[str, int] = {}
        for f in self._walk_source_files():
            ext = f.suffix.lower()
            if ext in EXTENSION_TO_LANGUAGE:
                ext_counts[ext] = ext_counts.get(ext, 0) + 1

        total = sum(ext_counts.values()) or 1
        lang_groups: dict[str, dict[str, int | list[str]]] = {}

        for ext, count in ext_counts.items():
            lang_name = EXTENSION_TO_LANGUAGE[ext]
            if lang_name not in lang_groups:
                lang_groups[lang_name] = {"count": 0, "extensions": []}
            lang_groups[lang_name]["count"] += count  # type: ignore[operator]
            if ext not in lang_groups[lang_name]["extensions"]:  # type: ignore[operator]
                lang_groups[lang_name]["extensions"].append(ext)  # type: ignore[union-attr]

        languages = []
        for name, data in lang_groups.items():
            count = data["count"]
            languages.append(
                LanguageInfo(
                    name=name,
                    percentage=round(count / total * 100, 1),  # type: ignore[arg-type]
                    file_count=count,  # type: ignore[arg-type]
                    extensions=sorted(data["extensions"]),  # type: ignore[arg-type]
                )
            )

        return sorted(languages, key=lambda l: l.file_count, reverse=True)

    def _read_json(self, filename: str) -> dict | None:
        path = self.root / filename
        if not path.exists():
            return None
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def _read_text_lines(self, filename: str) -> list[str]:
        path = self.root / filename
        if not path.exists():
            return []
        try:
            with open(path, encoding="utf-8") as f:
                return [
                    line.strip()
                    for line in f
                    if line.strip() and not line.startswith("#")
                ]
        except OSError:
            return []

    def _parse_toml_deps(self, path: Path) -> list[tuple[str, str | None]]:
        """Simple TOML dependency parser (no full TOML lib needed for this)."""
        deps: list[tuple[str, str | None]] = []
        if not path.exists():
            return deps
        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
        except OSError:
            return deps

        # Match lines like: package = ">=1.0" or package = {version = "1.0"}
        in_deps_section = False
        for line in content.splitlines():
            stripped = line.strip()
            if re.match(r"\[(.*dependencies.*)\]", stripped, re.IGNORECASE):
                in_deps_section = True
                continue
            if stripped.startswith("[") and in_deps_section:
                in_deps_section = False
                continue
            if in_deps_section and "=" in stripped:
                name = stripped.split("=")[0].strip().strip('"')
                version_match = re.search(r'"([^"]*)"', stripped.split("=", 1)[1])
                version = version_match.group(1) if version_match else None
                if name and not name.startswith("#"):
                    deps.append((name, version))
        return deps

    def detect_dependencies(self) -> list[DependencyInfo]:
        deps: list[DependencyInfo] = []
        seen: set[str] = set()

        # package.json
        pkg = self._read_json("package.json")
        if pkg:
            for section, is_dev in [("dependencies", False), ("devDependencies", True)]:
                for name, version in pkg.get(section, {}).items():
                    if name not in seen:
                        seen.add(name)
                        deps.append(
                            DependencyInfo(name=name, version=str(version), dev=is_dev)
                        )

        # requirements.txt
        for line in self._read_text_lines("requirements.txt"):
            match = re.match(r"^([a-zA-Z0-9_-]+)(?:[=<>!~]+(.+))?", line)
            if match and match.group(1) not in seen:
                seen.add(match.group(1))
                deps.append(
                    DependencyInfo(
                        name=match.group(1),
                        version=match.group(2),
                        dev=False,
                    )
                )

        # pyproject.toml
        for name, version in self._parse_toml_deps(self.root / "pyproject.toml"):
            if name not in seen:
                seen.add(name)
                deps.append(DependencyInfo(name=name, version=version, dev=False))

        # go.mod
        for line in self._read_text_lines("go.mod"):
            parts = line.split()
            if len(parts) >= 2 and "/" in parts[0]:
                name = parts[0]
                if name not in seen:
                    seen.add(name)
                    deps.append(DependencyInfo(name=name, version=parts[1], dev=False))

        return deps

    def detect_frameworks(self) -> list[FrameworkInfo]:
        frameworks: list[FrameworkInfo] = []
        seen: set[str] = set()

        # Check signature files
        for filename, (fw_name, category, detected_by) in SIGNATURE_FILES.items():
            target = self.root / filename
            if target.exists():
                if fw_name not in seen:
                    seen.add(fw_name)
                    frameworks.append(
                        FrameworkInfo(
                            name=fw_name,
                            category=category,
                            detected_by=detected_by,
                        )
                    )

        # Check package.json dependencies
        pkg = self._read_json("package.json")
        if pkg:
            all_deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            for dep_name, version in all_deps.items():
                dep_key = dep_name.lower()
                for pattern, (fw_name, category) in FRAMEWORK_SIGNATURES.get(
                    "package.json", {}
                ).items():
                    if dep_key == pattern or dep_key.startswith(pattern):
                        if fw_name not in seen:
                            seen.add(fw_name)
                            frameworks.append(
                                FrameworkInfo(
                                    name=fw_name,
                                    version=str(version).lstrip("^~>=<"),
                                    category=category,
                                    detected_by="package.json",
                                )
                            )

        # Check Python dependencies
        python_deps = set()
        for line in self._read_text_lines("requirements.txt"):
            match = re.match(r"^([a-zA-Z0-9_-]+)", line)
            if match:
                python_deps.add(match.group(1).lower())

        for name, _ in self._parse_toml_deps(self.root / "pyproject.toml"):
            python_deps.add(name.lower())

        for dep_name in python_deps:
            for pattern, (fw_name, category) in FRAMEWORK_SIGNATURES.get(
                "python", {}
            ).items():
                if dep_name == pattern or dep_name.replace("-", "_") == pattern.replace(
                    "-", "_"
                ):
                    if fw_name not in seen:
                        seen.add(fw_name)
                        frameworks.append(
                            FrameworkInfo(
                                name=fw_name,
                                category=category,
                                detected_by="python deps",
                            )
                        )

        return sorted(frameworks, key=lambda f: f.category)

    def detect_package_managers(self) -> list[PackageManagerInfo]:
        managers: list[PackageManagerInfo] = []
        checks = [
            ("npm", "package-lock.json", "package.json"),
            ("yarn", "yarn.lock", "package.json"),
            ("pnpm", "pnpm-lock.yaml", "package.json"),
            ("pip", None, "requirements.txt"),
            ("poetry", "poetry.lock", "pyproject.toml"),
            ("uv", "uv.lock", "pyproject.toml"),
            ("cargo", "Cargo.lock", "Cargo.toml"),
            ("go", "go.sum", "go.mod"),
        ]
        # Group by config file to avoid duplicates (npm/yarn/pnpm all use package.json)
        js_managers = []
        other_managers = []
        for name, lockfile, config in checks:
            config_path = self.root / config
            if not config_path.exists():
                continue
            lock_exists = lockfile and (self.root / lockfile).exists()
            pm = PackageManagerInfo(
                name=name,
                lockfile=lockfile if lock_exists else None,
                config_file=config,
            )
            if config == "package.json":
                js_managers.append((pm, lock_exists))
            else:
                other_managers.append(pm)

        # For JS: prefer the one with a lockfile, fallback to npm
        if js_managers:
            with_lock = [pm for pm, has_lock in js_managers if has_lock]
            if with_lock:
                managers.extend(with_lock)
            else:
                managers.append(js_managers[0][0])  # default to npm

        managers.extend(other_managers)
        return managers

    def detect_build_commands(self) -> list[BuildCommand]:
        commands: list[BuildCommand] = []

        # package.json scripts
        pkg = self._read_json("package.json")
        if pkg and "scripts" in pkg:
            for name, cmd in pkg["scripts"].items():
                commands.append(
                    BuildCommand(name=name, command=str(cmd), source="package.json")
                )

        # Makefile targets
        makefile = self.root / "Makefile"
        if makefile.exists():
            try:
                with open(makefile, encoding="utf-8") as f:
                    for line in f:
                        match = re.match(r"^([a-zA-Z_-]+)\s*:", line)
                        if match and not line.startswith("\t"):
                            commands.append(
                                BuildCommand(
                                    name=match.group(1),
                                    command=f"make {match.group(1)}",
                                    source="Makefile",
                                )
                            )
            except OSError:
                pass

        return commands

    def detect_env_vars(self) -> list[str]:
        env_vars: list[str] = []
        env_files = [
            ".env.example",
            ".env.sample",
            ".env.template",
            ".env.local.example",
        ]
        for filename in env_files:
            for line in self._read_text_lines(filename):
                if "=" in line:
                    var_name = line.split("=")[0].strip()
                    if var_name and var_name not in env_vars:
                        env_vars.append(var_name)
        return env_vars

    def _detect_project_name(self) -> str:
        pkg = self._read_json("package.json")
        if pkg and "name" in pkg:
            return pkg["name"]

        pyproject = self.root / "pyproject.toml"
        if pyproject.exists():
            try:
                with open(pyproject, encoding="utf-8") as f:
                    for line in f:
                        match = re.match(r'^name\s*=\s*"([^"]+)"', line.strip())
                        if match:
                            return match.group(1)
            except OSError:
                pass

        return self.root.name

    def run(self) -> ProjectMetadata:
        return ProjectMetadata(
            name=self._detect_project_name(),
            root_path=self.root,
            languages=self.detect_languages(),
            frameworks=self.detect_frameworks(),
            dependencies=self.detect_dependencies(),
            package_managers=self.detect_package_managers(),
            build_commands=self.detect_build_commands(),
            env_vars=self.detect_env_vars(),
        )
