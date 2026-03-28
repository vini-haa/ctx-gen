"""CLAUDE.md file generator."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ctx_gen.models import ProjectAnalysis


def _top_prefixes_filter(prefix_counts: dict[str, int]) -> str:
    """Format top commit prefixes."""
    items = sorted(prefix_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    return ", ".join(f"{k}: {v}" for k, v in items)


def _ljust_filter(value: str, width: int) -> str:
    return str(value).ljust(width)


class ClaudeGenerator:
    """Generates CLAUDE.md from a ProjectAnalysis."""

    def __init__(self, analysis: ProjectAnalysis) -> None:
        self.analysis = analysis
        templates_dir = Path(__file__).parent.parent / "templates"
        self.env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.filters["top_prefixes"] = _top_prefixes_filter
        self.env.filters["ljust"] = _ljust_filter

    def _get_primary_frameworks(self) -> str:
        """Build a human-readable string of main frameworks."""
        priority_categories = ["frontend", "backend", "database"]
        main_fws: list[str] = []
        for cat in priority_categories:
            for fw in self.analysis.metadata.frameworks:
                if fw.category == cat:
                    label = fw.name
                    if fw.version:
                        label += f" {fw.version}"
                    main_fws.append(label)
                    break
        return " + ".join(main_fws) if main_fws else ""

    def generate(self) -> str:
        template = self.env.get_template("claude.md.j2")

        exported_functions = [f for f in self.analysis.code.functions if f.is_exported]

        return template.render(
            metadata=self.analysis.metadata,
            structure=self.analysis.structure,
            code=self.analysis.code,
            git=self.analysis.git,
            analyzed_at=self.analysis.analyzed_at,
            primary_frameworks=self._get_primary_frameworks(),
            exported_functions=exported_functions,
        )

    def write(self, output_path: Path) -> Path:
        content = self.generate()
        target = output_path / "CLAUDE.md"
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return target
