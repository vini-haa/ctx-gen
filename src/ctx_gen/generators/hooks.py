"""Generate .claude/settings.json hooks based on detected stack."""

import json
from pathlib import Path

from ctx_gen.models import ProjectAnalysis


def _build_lint_command(analysis: ProjectAnalysis) -> str | None:
    """Build a lint hook command based on detected linters/formatters."""
    detected_fws = {fw.name for fw in analysis.metadata.frameworks}
    lang_names = {lang.name for lang in analysis.metadata.languages}
    parts: list[str] = []

    if "Ruff" in detected_fws or "Python" in lang_names:
        parts.append('*.py) ruff format "$FILE" 2>/dev/null ;;')

    if (
        "ESLint" in detected_fws
        or "Prettier" in detected_fws
        or "TypeScript" in lang_names
    ):
        parts.append(
            '*.ts|*.tsx|*.js|*.jsx) npx eslint --fix "$FILE" 2>/dev/null || npx prettier --write "$FILE" 2>/dev/null ;;'
        )

    if "Go" in lang_names:
        parts.append('*.go) gofmt -w "$FILE" 2>/dev/null ;;')

    if not parts:
        return None

    cases = "\n    ".join(parts)
    return (
        f"FILE=$(cat | jq -r '.tool_input.file_path // (.tool_input.edits[0].file_path // empty)' 2>/dev/null); "
        f'case "$FILE" in\n    {cases}\n    esac'
    )


def _build_protection_command() -> str:
    """Build a sensitive file protection hook."""
    return (
        "INPUT=$(cat); "
        "FILE=$(echo \"$INPUT\" | jq -r '.tool_input.file_path // (.tool_input.edits[0].file_path // empty)' 2>/dev/null); "
        'case "$FILE" in '
        "*.env|*.env.*|*credentials*|*secret*|*.pem|*.key|*id_rsa*) "
        'echo \'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny",'
        '"permissionDecisionReason":"Protected: sensitive file."}}\'; exit 0;; '
        "esac"
    )


class HooksGenerator:
    """Generates .claude/settings.json hooks based on detected stack."""

    def __init__(self, analysis: ProjectAnalysis) -> None:
        self.analysis = analysis

    def generate(self) -> dict:
        """Generate a settings.json hooks configuration."""
        hooks: dict = {}

        # PreToolUse: sensitive file protection
        hooks["PreToolUse"] = [
            {
                "matcher": "Edit|Write|MultiEdit",
                "hooks": [
                    {
                        "type": "command",
                        "command": _build_protection_command(),
                        "timeout": 5,
                    }
                ],
            }
        ]

        # PostToolUse: auto-lint
        lint_cmd = _build_lint_command(self.analysis)
        if lint_cmd:
            hooks["PostToolUse"] = [
                {
                    "matcher": "Write|Edit|MultiEdit",
                    "hooks": [
                        {
                            "type": "command",
                            "command": lint_cmd,
                            "timeout": 30,
                        }
                    ],
                }
            ]

        return {"hooks": hooks}

    def write(self, output_path: Path) -> Path | None:
        settings_path = output_path / ".claude" / "settings.json"

        # Don't overwrite existing settings
        if settings_path.exists():
            return None

        settings_path.parent.mkdir(parents=True, exist_ok=True)
        config = self.generate()

        with open(settings_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

        return settings_path
