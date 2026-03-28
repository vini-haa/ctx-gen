"""Tests for context file generators."""

from datetime import datetime
from pathlib import Path

from ctx_gen.generators.claude import ClaudeGenerator
from ctx_gen.generators.agents import AgentsGenerator
from ctx_gen.generators.rules import RulesGenerator
from ctx_gen.generators.hooks import HooksGenerator
from ctx_gen.generators.cursorrules import (
    AgentsMdGenerator,
    CursorRulesGenerator,
    CopilotGenerator,
)
from ctx_gen.models import (
    CodeStructure,
    DirectoryStructure,
    FrameworkInfo,
    LanguageInfo,
    ProjectAnalysis,
    ProjectMetadata,
    BuildCommand,
)


def _make_analysis(tmp_path: Path) -> ProjectAnalysis:
    return ProjectAnalysis(
        metadata=ProjectMetadata(
            name="test-project",
            root_path=tmp_path,
            languages=[
                LanguageInfo(
                    name="TypeScript",
                    percentage=70.0,
                    file_count=10,
                    extensions=[".ts", ".tsx"],
                ),
                LanguageInfo(
                    name="Python", percentage=30.0, file_count=4, extensions=[".py"]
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
            build_commands=[
                BuildCommand(name="dev", command="next dev", source="package.json"),
            ],
        ),
        structure=DirectoryStructure(
            tree="test-project/\n|--app/\n|--lib/",
            key_directories={"app/": "Routes", "lib/": "Utilities"},
        ),
        code=CodeStructure(patterns=["React Hooks pattern"]),
        analyzed_at=datetime(2026, 1, 1),
    )


def test_claude_generator_produces_markdown(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = ClaudeGenerator(analysis)
    content = gen.generate()

    assert "# test-project" in content
    assert "Next.js" in content
    assert "Prisma" in content
    assert "TypeScript" in content
    assert "React Hooks pattern" in content


def test_claude_generator_writes_file(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = ClaudeGenerator(analysis)
    target = gen.write(tmp_path)

    assert target.exists()
    assert target.name == "CLAUDE.md"
    assert "test-project" in target.read_text(encoding="utf-8")


def test_agents_generator_creates_relevant_agents(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = AgentsGenerator(analysis)
    agents = gen.generate()

    assert "frontend.md" in agents
    assert "backend.md" in agents
    assert "database.md" in agents
    assert "architect.md" in agents
    assert "security.md" in agents


def test_rules_generator_creates_relevant_rules(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = RulesGenerator(analysis)
    rules = gen.generate()

    assert "python.md" in rules
    assert "typescript.md" in rules
    assert "security.md" in rules
    assert "testing.md" in rules
    assert "go.md" not in rules  # Go not in this project


def test_hooks_generator_creates_settings(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = HooksGenerator(analysis)
    config = gen.generate()

    assert "hooks" in config
    assert "PreToolUse" in config["hooks"]
    assert "PostToolUse" in config["hooks"]


def test_hooks_generator_skips_existing_settings(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "settings.json").write_text("{}")

    gen = HooksGenerator(analysis)
    result = gen.write(tmp_path)
    assert result is None


def test_cursorrules_generator(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = CursorRulesGenerator(analysis)
    content = gen.generate()

    assert "test-project" in content
    assert "TypeScript" in content


def test_copilot_generator(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = CopilotGenerator(analysis)
    content = gen.generate()

    assert "test-project" in content
    assert "Next.js" in content


def test_agents_md_generator(tmp_path: Path) -> None:
    analysis = _make_analysis(tmp_path)
    gen = AgentsMdGenerator(analysis)
    content = gen.generate()

    assert "AGENTS.md" in content
    assert "test-project" in content
