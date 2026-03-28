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

    console.print(Panel(f"Analyzing [bold]{path}[/bold]...", title="ctx-gen"))
    console.print("[yellow]Not implemented yet.[/yellow]")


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

    console.print(
        Panel(f"Generating context for [bold]{path}[/bold]...", title="ctx-gen")
    )
    console.print(f"  Formats: {', '.join(format)}")
    console.print("[yellow]Not implemented yet.[/yellow]")


@app.command()
def drift(
    path: Path = typer.Argument(".", help="Path to codebase root."),
) -> None:
    """Detect drift between existing context files and actual codebase state."""
    path = path.resolve()
    if not path.is_dir():
        console.print(f"[red]Error:[/red] {path} is not a directory.")
        raise typer.Exit(1)

    console.print(Panel(f"Checking drift in [bold]{path}[/bold]...", title="ctx-gen"))
    console.print("[yellow]Not implemented yet.[/yellow]")


if __name__ == "__main__":
    app()
