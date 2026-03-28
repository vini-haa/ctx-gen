"""Drift detection between existing context files and actual codebase state."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from ctx_gen.models import ProjectAnalysis


@dataclass
class DriftItem:
    category: str  # "tech", "structure", "command", "env"
    severity: str  # "info", "warning", "error"
    message: str
    details: str = ""


@dataclass
class DriftReport:
    file_path: str
    items: list[DriftItem] = field(default_factory=list)
    staleness_score: float = 0.0

    @property
    def has_issues(self) -> bool:
        return len(self.items) > 0


class DriftChecker:
    """Compare existing context files against current codebase analysis."""

    def __init__(self, root: Path, analysis: ProjectAnalysis) -> None:
        self.root = root
        self.analysis = analysis

    def _find_context_files(self) -> list[Path]:
        """Find existing context files in the codebase root."""
        candidates = [
            "CLAUDE.md",
            "AGENTS.md",
            ".cursorrules",
            "copilot-instructions.md",
            ".claude/CLAUDE.md",
        ]
        found: list[Path] = []
        for name in candidates:
            path = self.root / name
            if path.exists():
                found.append(path)
        return found

    def _read_file(self, path: Path) -> str:
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def _extract_mentioned_techs(self, content: str) -> set[str]:
        """Extract technology names mentioned in the context file."""
        techs: set[str] = set()
        # Look for common tech names
        tech_patterns = [
            r"Next\.js\s*[\d.]*",
            r"React\s*[\d.]*",
            r"Vue\.?js\s*[\d.]*",
            r"Angular\s*[\d.]*",
            r"Svelte\s*[\d.]*",
            r"Express\s*[\d.]*",
            r"FastAPI\s*[\d.]*",
            r"Django\s*[\d.]*",
            r"Flask\s*[\d.]*",
            r"NestJS\s*[\d.]*",
            r"Prisma\s*[\d.]*",
            r"TypeORM\s*[\d.]*",
            r"SQLAlchemy\s*[\d.]*",
            r"Tailwind\s*CSS?\s*[\d.]*",
            r"Recharts\s*[\d.]*",
            r"Leaflet\s*[\d.]*",
            r"Jest\s*[\d.]*",
            r"Vitest\s*[\d.]*",
            r"pytest\s*[\d.]*",
            r"ESLint\s*[\d.]*",
            r"Prettier\s*[\d.]*",
            r"Ruff\s*[\d.]*",
            r"Docker\s*[\d.]*",
            r"PostgreSQL\s*[\d.]*",
            r"MongoDB\s*[\d.]*",
            r"Redis\s*[\d.]*",
            r"TypeScript\s*[\d.]*",
            r"Python\s*[\d.]*",
        ]
        for pattern in tech_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for m in matches:
                techs.add(m.strip())
        return techs

    def _extract_mentioned_paths(self, content: str) -> set[str]:
        """Extract file/directory paths mentioned in the context file."""
        paths: set[str] = set()
        # Match backtick-wrapped paths and paths in code blocks
        for match in re.finditer(r"`([a-zA-Z0-9_./-]+(?:\.[a-zA-Z]+)?)`", content):
            candidate = match.group(1)
            # Filter: must look like a path (has / or file extension)
            if "/" in candidate or "." in candidate:
                # Skip common non-path patterns
                if not candidate.startswith("http") and not candidate.startswith("@"):
                    paths.add(candidate)
        return paths

    def _extract_mentioned_commands(self, content: str) -> set[str]:
        """Extract commands mentioned in code blocks."""
        commands: set[str] = set()
        in_code_block = False
        for line in content.splitlines():
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block and line.strip():
                # Skip comment lines
                stripped = line.strip()
                if not stripped.startswith("#") and not stripped.startswith("//"):
                    commands.add(stripped.split("#")[0].strip())
        return commands

    def _extract_mentioned_env_vars(self, content: str) -> set[str]:
        """Extract environment variable names mentioned."""
        env_vars: set[str] = set()
        for match in re.finditer(r"`([A-Z][A-Z0-9_]+)`", content):
            candidate = match.group(1)
            if len(candidate) >= 3 and "_" in candidate:
                env_vars.add(candidate)
        return env_vars

    def check_file(self, path: Path) -> DriftReport:
        """Check a single context file for drift."""
        content = self._read_file(path)
        if not content:
            return DriftReport(file_path=str(path.relative_to(self.root)))

        items: list[DriftItem] = []
        rel_path = str(path.relative_to(self.root))

        # 1. Check tech drift
        mentioned_techs = self._extract_mentioned_techs(content)
        actual_techs = {fw.name for fw in self.analysis.metadata.frameworks}
        actual_langs = {lang.name for lang in self.analysis.metadata.languages}
        all_actual = actual_techs | actual_langs

        # Techs mentioned but not detected
        for tech in mentioned_techs:
            tech_name = re.sub(r"\s*[\d.]+$", "", tech).strip()
            found = False
            for actual in all_actual:
                if (
                    tech_name.lower() in actual.lower()
                    or actual.lower() in tech_name.lower()
                ):
                    found = True
                    break
            if not found:
                items.append(
                    DriftItem(
                        category="tech",
                        severity="warning",
                        message=f"'{tech}' mentioned but not detected in codebase",
                        details="This technology may have been removed or renamed",
                    )
                )

        # New techs not mentioned
        for actual in actual_techs:
            found = False
            for mentioned in mentioned_techs:
                if actual.lower() in mentioned.lower():
                    found = True
                    break
            if not found:
                items.append(
                    DriftItem(
                        category="tech",
                        severity="info",
                        message=f"'{actual}' detected but not mentioned in {rel_path}",
                        details="Consider adding this technology to the context file",
                    )
                )

        # 2. Check path drift
        mentioned_paths = self._extract_mentioned_paths(content)
        for mpath in mentioned_paths:
            # Check if path exists (handle both file and directory)
            full = self.root / mpath.rstrip("/")
            if not full.exists():
                items.append(
                    DriftItem(
                        category="structure",
                        severity="error",
                        message=f"Path '{mpath}' referenced but doesn't exist",
                        details="This file or directory may have been moved or deleted",
                    )
                )

        # 3. Check env var drift
        mentioned_env = self._extract_mentioned_env_vars(content)
        actual_env = set(self.analysis.metadata.env_vars)
        for var in actual_env - mentioned_env:
            items.append(
                DriftItem(
                    category="env",
                    severity="info",
                    message=f"Env var '{var}' found but not documented in {rel_path}",
                )
            )

        # Calculate staleness score
        total_checks = max(
            len(mentioned_techs) + len(mentioned_paths) + len(mentioned_env), 1
        )
        error_count = sum(1 for i in items if i.severity == "error")
        warning_count = sum(1 for i in items if i.severity == "warning")
        staleness = min(
            1.0, (error_count * 0.3 + warning_count * 0.1) / (total_checks * 0.3)
        )

        return DriftReport(
            file_path=rel_path,
            items=items,
            staleness_score=round(staleness, 2),
        )

    def run(self) -> list[DriftReport]:
        """Check all context files for drift."""
        context_files = self._find_context_files()
        if not context_files:
            return []

        reports: list[DriftReport] = []
        for path in context_files:
            report = self.check_file(path)
            reports.append(report)

        return reports
