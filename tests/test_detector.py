"""Tests for language/framework detection."""

import json
from pathlib import Path

import pytest

from ctx_gen.scanner.detector import Detector


@pytest.fixture
def tmp_project(tmp_path: Path) -> Path:
    """Create a minimal Next.js + Python project."""
    # package.json
    pkg = {
        "name": "test-project",
        "scripts": {"dev": "next dev", "build": "next build"},
        "dependencies": {
            "next": "14.0.0",
            "react": "18.2.0",
            "prisma": "5.0.0",
        },
        "devDependencies": {
            "typescript": "5.0.0",
            "eslint": "8.0.0",
        },
    }
    (tmp_path / "package.json").write_text(json.dumps(pkg))
    (tmp_path / "package-lock.json").write_text("{}")
    (tmp_path / "next.config.ts").write_text("export default {}")

    # Python files
    (tmp_path / "etl").mkdir()
    (tmp_path / "etl" / "process.py").write_text("import pandas\n")
    (tmp_path / "requirements.txt").write_text("pandas>=2.0\nrequests\n")

    # TypeScript files
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "page.tsx").write_text("export default function Home() {}")
    (tmp_path / "app" / "layout.tsx").write_text("export default function Layout() {}")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "db.ts").write_text(
        "import { PrismaClient } from '@prisma/client'"
    )

    return tmp_path


def test_detect_languages(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    langs = detector.detect_languages()

    names = {l.name for l in langs}
    assert "TypeScript" in names
    assert "Python" in names


def test_detect_frameworks(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    frameworks = detector.detect_frameworks()

    fw_names = {fw.name for fw in frameworks}
    assert "Next.js" in fw_names
    assert "React" in fw_names
    assert "Prisma" in fw_names


def test_detect_dependencies(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    deps = detector.detect_dependencies()

    dep_names = {d.name for d in deps}
    assert "next" in dep_names
    assert "react" in dep_names
    assert "pandas" in dep_names
    assert "requests" in dep_names


def test_detect_package_managers(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    managers = detector.detect_package_managers()

    names = {pm.name for pm in managers}
    assert "npm" in names
    assert "pip" in names
    # Should not duplicate npm/yarn/pnpm
    js_managers = [pm for pm in managers if pm.config_file == "package.json"]
    assert len(js_managers) == 1


def test_detect_build_commands(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    commands = detector.detect_build_commands()

    cmd_names = {c.name for c in commands}
    assert "dev" in cmd_names
    assert "build" in cmd_names


def test_detect_project_name(tmp_project: Path) -> None:
    detector = Detector(tmp_project)
    metadata = detector.run()
    assert metadata.name == "test-project"


def test_empty_directory(tmp_path: Path) -> None:
    detector = Detector(tmp_path)
    metadata = detector.run()
    assert metadata.name == tmp_path.name
    assert metadata.languages == []
    assert metadata.frameworks == []
