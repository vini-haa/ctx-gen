"""CLI entry point for ctx-gen."""

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from ctx_gen import __version__

app = typer.Typer(
    name="ctx-gen",
    help="Analyze codebases and generate AI context files (CLAUDE.md, AGENTS.md, .cursorrules).",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"ctx-gen v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """ctx-gen: Generate AI context files from codebase analysis."""


@app.command()
def analyze(
    path: Path = typer.Argument(".", help="Path to codebase root."),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON."),
) -> None:
    """Analyze a codebase and print a summary."""
    path = path.resolve()
    if not path.is_dir():
        console.print(f"[red]Error:[/red] {path} is not a directory.")
        raise typer.Exit(1)

    from ctx_gen.scanner.detector import Detector
    from rich.table import Table

    console.print(Panel(f"Analyzing [bold]{path}[/bold]...", title="ctx-gen"))

    detector = Detector(path)
    metadata = detector.run()

    if json_output:
        console.print_json(metadata.model_dump_json(indent=2))
        return

    # Project name
    console.print(f"\n[bold green]{metadata.name}[/bold green]\n")

    # Languages
    if metadata.languages:
        table = Table(title="Languages")
        table.add_column("Language", style="cyan")
        table.add_column("Files", justify="right")
        table.add_column("%", justify="right")
        table.add_column("Extensions")
        for lang in metadata.languages:
            table.add_row(
                lang.name,
                str(lang.file_count),
                f"{lang.percentage}%",
                ", ".join(lang.extensions),
            )
        console.print(table)

    # Frameworks
    if metadata.frameworks:
        table = Table(title="Frameworks")
        table.add_column("Name", style="cyan")
        table.add_column("Version")
        table.add_column("Category")
        table.add_column("Detected by")
        for fw in metadata.frameworks:
            table.add_row(fw.name, fw.version or "-", fw.category, fw.detected_by)
        console.print(table)

    # Package managers
    if metadata.package_managers:
        managers = ", ".join(
            f"{pm.name} ({pm.config_file})" for pm in metadata.package_managers
        )
        console.print(f"\n[bold]Package managers:[/bold] {managers}")

    # Build commands
    if metadata.build_commands:
        table = Table(title="Build Commands")
        table.add_column("Name", style="cyan")
        table.add_column("Command")
        for cmd in metadata.build_commands[:10]:
            table.add_row(cmd.name, cmd.command)
        console.print(table)

    # Env vars
    if metadata.env_vars:
        console.print(f"\n[bold]Env vars:[/bold] {', '.join(metadata.env_vars)}")

    # Directory structure
    from ctx_gen.scanner.structure import StructureAnalyzer

    structure = StructureAnalyzer(path, frameworks=metadata.frameworks).run()

    console.print("\n[bold]Directory Structure:[/bold]")
    console.print(f"```\n{structure.tree}\n```")

    if structure.key_directories:
        table = Table(title="Key Directories")
        table.add_column("Directory", style="cyan")
        table.add_column("Description")
        for dir_path, desc in structure.key_directories.items():
            table.add_row(dir_path, desc)
        console.print(table)

    if structure.entry_points:
        console.print(
            f"\n[bold]Entry points:[/bold] {', '.join(structure.entry_points)}"
        )

    # AST analysis
    from ctx_gen.scanner.ast_analyzer import ASTAnalyzer

    console.print("\n[bold]Analyzing code structure (AST)...[/bold]")
    code = ASTAnalyzer(path).run()

    if code.functions:
        exported = [f for f in code.functions if f.is_exported]
        console.print(
            f"  Functions: {len(code.functions)} total, {len(exported)} exported"
        )
        if exported[:10]:
            table = Table(title="Top Exported Functions")
            table.add_column("Name", style="cyan")
            table.add_column("File")
            table.add_column("Line", justify="right")
            for fn in exported[:10]:
                table.add_row(fn.name, fn.file_path, str(fn.line))
            console.print(table)

    if code.classes:
        console.print(f"  Classes: {len(code.classes)}")
        table = Table(title="Classes")
        table.add_column("Name", style="cyan")
        table.add_column("File")
        table.add_column("Methods", justify="right")
        for cls in code.classes[:10]:
            table.add_row(cls.name, cls.file_path, str(len(cls.methods)))
        console.print(table)

    if code.patterns:
        console.print("\n[bold]Detected Patterns:[/bold]")
        for pattern in code.patterns:
            console.print(f"  - {pattern}")

    # Git analysis
    from ctx_gen.scanner.git_analyzer import GitAnalyzer

    console.print("\n[bold]Analyzing git history...[/bold]")
    git_info = GitAnalyzer(path).run()

    if git_info:
        console.print(f"  Commits: {git_info.total_commits}")
        console.print(f"  Branch: {git_info.default_branch}")
        conv = git_info.conventions
        if conv.uses_conventional:
            top_prefixes = ", ".join(
                f"{k}({v})" for k, v in list(conv.prefix_counts.items())[:5]
            )
            console.print(f"  Conventional commits: {top_prefixes}")
        console.print(f"  Commit language: {conv.language}")

        if git_info.contributors:
            table = Table(title="Contributors")
            table.add_column("Name", style="cyan")
            table.add_column("Commits", justify="right")
            for c in git_info.contributors[:5]:
                table.add_row(c.name, str(c.commit_count))
            console.print(table)

        if git_info.hotspots:
            table = Table(title="Hotspots (most changed files)")
            table.add_column("File", style="cyan")
            table.add_column("Changes", justify="right")
            for hs in git_info.hotspots[:10]:
                table.add_row(hs.path, str(hs.change_count))
            console.print(table)

        if git_info.recent_activity:
            console.print("\n[bold]Recent Activity:[/bold]")
            for activity in git_info.recent_activity[:5]:
                console.print(f"  - {activity}")
    else:
        console.print("  [dim]No git repository found.[/dim]")


@app.command()
def generate(
    path: Path = typer.Argument(".", help="Path to codebase root."),
    format: list[str] = typer.Option(
        ["claude"],
        "--format",
        "-f",
        help="Output formats: claude, agents, cursorrules, copilot, all.",
    ),
    output_dir: Path = typer.Option(
        None,
        "--output",
        "-o",
        help="Output directory (defaults to codebase root).",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Preview without writing files."
    ),
) -> None:
    """Generate AI context files from codebase analysis."""
    path = path.resolve()
    if not path.is_dir():
        console.print(f"[red]Error:[/red] {path} is not a directory.")
        raise typer.Exit(1)

    from ctx_gen.generators.claude import ClaudeGenerator
    from ctx_gen.scanner.ast_analyzer import ASTAnalyzer
    from ctx_gen.scanner.detector import Detector
    from ctx_gen.scanner.git_analyzer import GitAnalyzer
    from ctx_gen.scanner.structure import StructureAnalyzer
    from ctx_gen.models import ProjectAnalysis

    out = output_dir.resolve() if output_dir else path
    formats = (
        format
        if "all" not in format
        else ["claude", "agents", "cursorrules", "copilot"]
    )

    console.print(
        Panel(f"Generating context for [bold]{path}[/bold]...", title="ctx-gen")
    )
    console.print(f"  Formats: {', '.join(formats)}")

    # Run full analysis
    console.print("  [dim]Running analysis...[/dim]")
    metadata = Detector(path).run()
    structure = StructureAnalyzer(path, frameworks=metadata.frameworks).run()
    code = ASTAnalyzer(path).run()
    git_info = GitAnalyzer(path).run()

    analysis = ProjectAnalysis(
        metadata=metadata,
        structure=structure,
        code=code,
        git=git_info,
    )

    generated_files: list[str] = []

    if "claude" in formats:
        gen = ClaudeGenerator(analysis)
        if dry_run:
            console.print("\n[bold]CLAUDE.md preview:[/bold]")
            console.print(gen.generate())
        else:
            target = gen.write(out)
            generated_files.append(str(target))

    if "agents" in formats:
        from ctx_gen.generators.cursorrules import AgentsMdGenerator

        gen = AgentsMdGenerator(analysis)
        if not dry_run:
            generated_files.append(str(gen.write(out)))

    if "cursorrules" in formats:
        from ctx_gen.generators.cursorrules import CursorRulesGenerator

        gen = CursorRulesGenerator(analysis)
        if not dry_run:
            generated_files.append(str(gen.write(out)))

    if "copilot" in formats:
        from ctx_gen.generators.cursorrules import CopilotGenerator

        gen = CopilotGenerator(analysis)
        if not dry_run:
            generated_files.append(str(gen.write(out)))

    # Generate .claude/ ecosystem (agents, rules, hooks) when claude format is selected
    if "claude" in formats:
        from ctx_gen.generators.agents import AgentsGenerator
        from ctx_gen.generators.rules import RulesGenerator
        from ctx_gen.generators.hooks import HooksGenerator

        if not dry_run:
            for f in AgentsGenerator(analysis).write(out):
                generated_files.append(str(f))
            for f in RulesGenerator(analysis).write(out):
                generated_files.append(str(f))
            hooks_file = HooksGenerator(analysis).write(out)
            if hooks_file:
                generated_files.append(str(hooks_file))

    if generated_files:
        console.print(f"\n[green]Generated {len(generated_files)} file(s):[/green]")
        for f in generated_files:
            console.print(f"  - {f}")
    elif not dry_run:
        console.print("[yellow]No files generated.[/yellow]")


@app.command()
def drift(
    path: Path = typer.Argument(".", help="Path to codebase root."),
) -> None:
    """Detect drift between existing context files and actual codebase state."""
    path = path.resolve()
    if not path.is_dir():
        console.print(f"[red]Error:[/red] {path} is not a directory.")
        raise typer.Exit(1)

    from ctx_gen.drift.checker import DriftChecker
    from ctx_gen.models import ProjectAnalysis
    from ctx_gen.scanner.ast_analyzer import ASTAnalyzer
    from ctx_gen.scanner.detector import Detector
    from ctx_gen.scanner.git_analyzer import GitAnalyzer
    from ctx_gen.scanner.structure import StructureAnalyzer
    from rich.table import Table

    console.print(Panel(f"Checking drift in [bold]{path}[/bold]...", title="ctx-gen"))

    # Run analysis
    metadata = Detector(path).run()
    structure = StructureAnalyzer(path, frameworks=metadata.frameworks).run()
    code = ASTAnalyzer(path).run()
    git_info = GitAnalyzer(path).run()

    analysis = ProjectAnalysis(
        metadata=metadata,
        structure=structure,
        code=code,
        git=git_info,
    )

    checker = DriftChecker(path, analysis)
    reports = checker.run()

    if not reports:
        console.print("[dim]No context files found to check.[/dim]")
        return

    has_any_issues = False
    for report in reports:
        if not report.has_issues:
            console.print(f"\n[green]{report.file_path}[/green] -- no drift detected")
            continue

        has_any_issues = True
        staleness_color = (
            "green"
            if report.staleness_score < 0.3
            else "yellow"
            if report.staleness_score < 0.6
            else "red"
        )
        console.print(
            f"\n[bold]{report.file_path}[/bold] "
            f"(staleness: [{staleness_color}]{report.staleness_score:.0%}[/{staleness_color}])"
        )

        table = Table()
        table.add_column("Category", style="cyan")
        table.add_column("Severity")
        table.add_column("Issue")
        for item in report.items:
            sev_color = {"error": "red", "warning": "yellow", "info": "dim"}.get(
                item.severity, "white"
            )
            table.add_row(
                item.category,
                f"[{sev_color}]{item.severity}[/{sev_color}]",
                item.message,
            )
        console.print(table)

    if not has_any_issues:
        console.print("\n[green]All context files are up to date![/green]")


if __name__ == "__main__":
    app()
