"""Generate .cursorrules and copilot-instructions.md files."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ctx_gen.models import ProjectAnalysis


class _BaseFormatGenerator:
    """Base class for simple template-based generators."""

    template_name: str = ""
    output_filename: str = ""

    def __init__(self, analysis: ProjectAnalysis) -> None:
        self.analysis = analysis
        templates_dir = Path(__file__).parent.parent / "templates"
        self.env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def _get_primary_frameworks(self) -> str:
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
        template = self.env.get_template(self.template_name)
        lang_names = {lang.name for lang in self.analysis.metadata.languages}
        return template.render(
            metadata=self.analysis.metadata,
            structure=self.analysis.structure,
            code=self.analysis.code,
            git=self.analysis.git,
            analyzed_at=self.analysis.analyzed_at,
            primary_frameworks=self._get_primary_frameworks(),
            lang_names=lang_names,
        )

    def write(self, output_path: Path) -> Path:
        content = self.generate()
        target = output_path / self.output_filename
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return target


class CursorRulesGenerator(_BaseFormatGenerator):
    template_name = "cursorrules.j2"
    output_filename = ".cursorrules"


class CopilotGenerator(_BaseFormatGenerator):
    template_name = "copilot.md.j2"
    output_filename = "copilot-instructions.md"


class AgentsMdGenerator(_BaseFormatGenerator):
    template_name = "agents.md.j2"
    output_filename = "AGENTS.md"
