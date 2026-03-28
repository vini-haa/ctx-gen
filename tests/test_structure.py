"""Tests for directory structure analysis."""

from pathlib import Path

from ctx_gen.models import FrameworkInfo
from ctx_gen.scanner.structure import StructureAnalyzer


def test_build_tree(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "page.tsx").write_text("")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "utils.ts").write_text("")

    analyzer = StructureAnalyzer(tmp_path)
    structure = analyzer.run()

    assert tmp_path.name in structure.tree
    assert "app/" in structure.tree
    assert "lib/" in structure.tree


def test_key_directories_basic(tmp_path: Path) -> None:
    (tmp_path / "components").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "lib").mkdir()

    analyzer = StructureAnalyzer(tmp_path)
    dirs = analyzer.detect_key_directories()

    assert "components/" in dirs
    assert "tests/" in dirs
    assert "lib/" in dirs


def test_framework_aware_annotations(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    frameworks = [
        FrameworkInfo(name="Next.js", detected_by="next.config.ts", category="frontend")
    ]

    analyzer = StructureAnalyzer(tmp_path, frameworks=frameworks)
    dirs = analyzer.detect_key_directories()

    assert "app/" in dirs
    assert "Next.js" in dirs["app/"]


def test_entry_points(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "page.tsx").write_text("")

    analyzer = StructureAnalyzer(tmp_path)
    eps = analyzer.find_entry_points()

    assert "app/page.tsx" in eps


def test_ignores_hidden_dirs(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "src").mkdir()

    analyzer = StructureAnalyzer(tmp_path)
    tree = analyzer.build_tree()

    assert ".git" not in tree
    assert "node_modules" not in tree
    assert "src" in tree
