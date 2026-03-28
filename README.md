# ctx-gen

Analyze codebases and generate AI context files automatically.

**ctx-gen** scans your codebase deterministically (no LLM, no API cost) and generates context files for AI coding assistants: `CLAUDE.md`, `AGENTS.md`, `.cursorrules`, and `copilot-instructions.md`. It also generates the full `.claude/` ecosystem (agents, rules, hooks) customized to your stack.

## Features

- **Deterministic analysis** — AST parsing + git history, no LLM needed
- **Multi-format output** — CLAUDE.md, AGENTS.md, .cursorrules, copilot-instructions.md
- **Full ecosystem generation** — .claude/agents/, .claude/rules/, hooks
- **Drift detection** — warns when context files are out of sync with your code
- **Free and local** — no API keys, no cloud, no cost

## Installation

```bash
git clone https://github.com/vini-haa/ctx-gen.git
cd ctx-gen
pip install -e .
```

## Usage

```bash
# Analyze a codebase
ctx-gen analyze /path/to/your/project

# Generate context files
ctx-gen generate --format all /path/to/your/project

# Check for drift
ctx-gen drift /path/to/your/project
```

## Supported Formats

| Format | File | Tool |
|--------|------|------|
| Claude | `CLAUDE.md` + `.claude/` ecosystem | Claude Code |
| Agents | `AGENTS.md` | Multi-agent (Claude, Codex, etc.) |
| Cursor | `.cursorrules` | Cursor IDE |
| Copilot | `copilot-instructions.md` | GitHub Copilot |

## How It Works

1. **Scanner** — Detects languages, frameworks, dependencies from config files
2. **AST Analyzer** — Extracts code structure using tree-sitter (functions, classes, patterns)
3. **Git Analyzer** — Mines commit history for conventions, hotspots, contributors
4. **Generators** — Renders Jinja2 templates with analysis data into context files
5. **Drift Checker** — Compares existing context files against current codebase state

## Tech Stack

- Python 3.11+
- [Typer](https://typer.tiangolo.com/) — CLI framework
- [tree-sitter](https://tree-sitter.github.io/) — AST parsing
- [GitPython](https://gitpython.readthedocs.io/) — Git history
- [Jinja2](https://jinja.palletsprojects.com/) — Template rendering
- [Pydantic](https://docs.pydantic.dev/) — Data models
- [Rich](https://rich.readthedocs.io/) — Terminal output

## License

MIT
