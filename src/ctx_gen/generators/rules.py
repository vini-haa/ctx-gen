"""Generate .claude/rules/ files based on detected languages and frameworks."""

from pathlib import Path

from ctx_gen.models import ProjectAnalysis

# Rule templates mapped to language detection
# Adapted from vini-haa/dotfiles claude/rules/
RULE_TEMPLATES: dict[str, dict] = {
    "python": {
        "trigger": "Python",
        "glob": "**/*.py",
        "content": """# Python Rules

## Required
- Use type hints in all function signatures.
- Specific exceptions only -- never bare `except Exception` without re-raise.
- Use `dataclasses` or `pydantic` for data structures, not nested dicts.
- Imports organized: stdlib > third-party > local.

## Expected
- Prefer f-strings over `.format()` or `%`.
- Use `pathlib.Path` instead of `os.path`.
- Docstrings in Google style (`Args:`, `Returns:`, `Raises:`).
- Use context managers (`with`) for I/O.
- Prefer list/dict comprehensions when readable.

## Recommended
- Use `ruff` for linting and formatting.
- Consider `__slots__` in high-frequency dataclasses.
""",
    },
    "typescript": {
        "trigger": "TypeScript",
        "glob": "**/*.{ts,tsx,js,jsx}",
        "content": """# TypeScript Rules

## Required
- Use `interface` over `type` for object shapes (unless union/intersection needed).
- Prefer `const` over `let`; never use `var`.
- Always use strict TypeScript -- no explicit `any`.
- Use async/await over raw Promises.

## Expected
- Named exports preferred over default exports.
- Destructure props in function signatures.
- Use `readonly` for immutable properties.
- Error handling with typed error boundaries.

## React Patterns
- Functional components only (no class components).
- Custom hooks for shared stateful logic.
- Memoize expensive computations with `useMemo`/`useCallback`.
- Use `React.FC` sparingly -- prefer explicit return types.
""",
    },
    "go": {
        "trigger": "Go",
        "glob": "**/*.go",
        "content": """# Go Rules

## Required
- Always handle errors explicitly -- never ignore with `_`.
- Use `context.Context` as first parameter in public functions.
- Accept interfaces, return structs.
- Table-driven tests for all test functions.

## Expected
- Short variable names in small scopes (i, err, ctx).
- Descriptive names for exported identifiers.
- Group related declarations with `var()` or `const()` blocks.
- Use `errors.Is`/`errors.As` for error comparison.

## Recommended
- Use `golangci-lint` with project config.
- Benchmark critical paths with `testing.B`.
""",
    },
    "sql": {
        "trigger": "SQL",
        "glob": "**/*.sql",
        "content": """# SQL Rules

## Required
- UPPERCASE for SQL keywords (SELECT, FROM, WHERE, JOIN).
- Use CTEs (WITH clauses) for complex queries instead of subqueries.
- Always include indexes for foreign keys.
- Use parameterized queries -- never string interpolation.

## Expected
- snake_case for table and column names.
- Singular table names (user, not users).
- Explicit column lists in INSERT statements.
- Add comments for complex business logic in queries.
""",
    },
    "security": {
        "trigger": None,  # Always included
        "glob": "**/*",
        "content": """# Security Rules

## Required
- Never hardcode secrets, tokens, passwords, or API keys.
- Sanitize all user input -- SQL injection, XSS, command injection.
- Use prepared statements / parameterized queries for SQL.
- HTTPS required in production.
- Never log sensitive data (passwords, tokens, PII).

## Expected
- Use environment variables or secret managers for credentials.
- Validate and escape output rendered in frontend.
- Keep dependencies updated; run security audits periodically.
""",
    },
    "testing": {
        "trigger": None,  # Always included
        "glob": "**/{test_*,*_test,*.test,*.spec}.*",
        "content": """# Testing Rules

## Required
- Follow AAA pattern: Arrange, Act, Assert.
- Descriptive test names that explain the scenario.
- Test edge cases: empty inputs, nulls, boundaries.
- Each test should be independent and idempotent.

## Expected
- Use fixtures/factories for test data setup.
- Mock external services, not internal logic.
- Aim for >80% coverage on business logic.
- Test error paths, not just happy paths.
""",
    },
}


class RulesGenerator:
    """Generates .claude/rules/ files based on detected languages."""

    def __init__(self, analysis: ProjectAnalysis) -> None:
        self.analysis = analysis
        self._detected_langs = {lang.name for lang in self.analysis.metadata.languages}

    def _should_include(self, rule_key: str) -> bool:
        rule = RULE_TEMPLATES[rule_key]
        trigger = rule["trigger"]
        if trigger is None:
            return True  # Always include (security, testing)
        return trigger in self._detected_langs

    def generate(self) -> dict[str, str]:
        """Returns dict of {filename: content} for rules to generate."""
        rules: dict[str, str] = {}
        for key, rule in RULE_TEMPLATES.items():
            if self._should_include(key):
                rules[f"{key}.md"] = rule["content"]
        return rules

    def write(self, output_path: Path) -> list[Path]:
        rules_dir = output_path / ".claude" / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)

        written: list[Path] = []
        for filename, content in self.generate().items():
            target = rules_dir / filename
            with open(target, "w", encoding="utf-8") as f:
                f.write(content)
            written.append(target)

        return written
