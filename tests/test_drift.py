"""Tests for drift detection."""

from datetime import datetime
from pathlib import Path

from ctx_gen.drift.checker import DriftChecker
from ctx_gen.models import (
    CodeStructure,
    DirectoryStructure,
    FrameworkInfo,
    LanguageInfo,
    ProjectAnalysis,
    ProjectMetadata,
)


def _make_analysis(root: Path) -> ProjectAnalysis:
    return ProjectAnalysis(
        metadata=ProjectMetadata(
            name="test-project",
            root_path=root,
            languages=[
                LanguageInfo(
                    name="TypeScript",
                    percentage=80.0,
                    file_count=10,
                    extensions=[".ts"],
                ),
            ],
            frameworks=[
                FrameworkInfo(
                    name="Next.js",
                    version="14.0",
                    detected_by="next.config.ts",
                    category="frontend",
                ),
                FrameworkInfo(
                    name="Prisma",
                    version="5.0",
                    detected_by="package.json",
                    category="database",
                ),
            ],
            env_vars=["DATABASE_URL", "API_KEY"],
        ),
        structure=DirectoryStructure(),
        code=CodeStructure(),
        analyzed_at=datetime(2026, 1, 1),
    )


def test_detects_missing_tech_in_context_file(tmp_path: Path) -> None:
    """Should report techs detected in code but not mentioned in context file."""
    (tmp_path / "CLAUDE.md").write_text("# Project\nThis uses TypeScript.")
    analysis = _make_analysis(tmp_path)

    checker = DriftChecker(tmp_path, analysis)
    reports = checker.run()

    assert len(reports) == 1
    # Prisma and Next.js should be flagged as not mentioned
    info_items = [
        i
        for i in reports[0].items
        if i.severity == "info" and "detected but not mentioned" in i.message
    ]
    mentioned_techs = {i.message for i in info_items}
    assert any("Prisma" in m for m in mentioned_techs)
    assert any("Next.js" in m for m in mentioned_techs)


def test_detects_nonexistent_paths(tmp_path: Path) -> None:
    """Should report referenced paths that don't exist."""
    (tmp_path / "CLAUDE.md").write_text(
        "# Project\n\nKey files:\n- `src/deleted-file.ts`\n- `app/page.tsx`\n"
    )
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "page.tsx").write_text("")
    analysis = _make_analysis(tmp_path)

    checker = DriftChecker(tmp_path, analysis)
    reports = checker.run()

    error_items = [i for i in reports[0].items if i.severity == "error"]
    assert any("src/deleted-file.ts" in i.message for i in error_items)


def test_detects_undocumented_env_vars(tmp_path: Path) -> None:
    """Should report env vars found but not documented."""
    (tmp_path / "CLAUDE.md").write_text("# Project\nEnv: `DATABASE_URL`\n")
    analysis = _make_analysis(tmp_path)

    checker = DriftChecker(tmp_path, analysis)
    reports = checker.run()

    info_items = [i for i in reports[0].items if i.category == "env"]
    assert any("API_KEY" in i.message for i in info_items)


def test_no_context_files_returns_empty(tmp_path: Path) -> None:
    """Should return empty list when no context files found."""
    analysis = _make_analysis(tmp_path)

    checker = DriftChecker(tmp_path, analysis)
    reports = checker.run()

    assert reports == []


def test_staleness_score_increases_with_errors(tmp_path: Path) -> None:
    """Should have higher staleness score when there are errors."""
    # Create a CLAUDE.md with a non-existent path
    (tmp_path / "CLAUDE.md").write_text(
        "# Project\n`src/gone.ts`\n`lib/missing.ts`\n`app/nope.ts`\n"
    )
    analysis = _make_analysis(tmp_path)

    checker = DriftChecker(tmp_path, analysis)
    reports = checker.run()

    assert reports[0].staleness_score > 0
