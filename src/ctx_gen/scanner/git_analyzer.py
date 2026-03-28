"""Git history analysis: contributors, hotspots, commit conventions."""

import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ctx_gen.models import (
    CommitConventions,
    ContributorInfo,
    GitInfo,
    HotspotInfo,
)
from ctx_gen.scanner.detector import IGNORE_DIRS

CONVENTIONAL_PREFIXES = {
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
}


class GitAnalyzer:
    """Analyzes git history for contributors, hotspots, and conventions."""

    def __init__(self, root: Path, max_commits: int = 500) -> None:
        self.root = root
        self.max_commits = max_commits
        self._repo = None

    def _get_repo(self):
        if self._repo is None:
            try:
                from git import InvalidGitRepositoryError, Repo

                self._repo = Repo(self.root, search_parent_directories=True)
            except (ImportError, InvalidGitRepositoryError, Exception):
                return None
        return self._repo

    def _is_ignored_path(self, path: str) -> bool:
        parts = Path(path).parts
        return any(part in IGNORE_DIRS for part in parts)

    def get_contributors(self) -> list[ContributorInfo]:
        repo = self._get_repo()
        if not repo:
            return []

        author_data: dict[str, dict] = {}
        for commit in repo.iter_commits(max_count=self.max_commits):
            key = commit.author.email or commit.author.name
            if key not in author_data:
                author_data[key] = {
                    "name": commit.author.name,
                    "email": commit.author.email or "",
                    "count": 0,
                    "first": commit.committed_datetime,
                    "last": commit.committed_datetime,
                }
            author_data[key]["count"] += 1
            dt = commit.committed_datetime
            if dt < author_data[key]["first"]:
                author_data[key]["first"] = dt
            if dt > author_data[key]["last"]:
                author_data[key]["last"] = dt

        contributors = []
        for data in author_data.values():
            contributors.append(
                ContributorInfo(
                    name=data["name"],
                    email=data["email"],
                    commit_count=data["count"],
                    first_commit=data["first"],
                    last_commit=data["last"],
                )
            )

        return sorted(contributors, key=lambda c: c.commit_count, reverse=True)

    def get_hotspots(self, top_n: int = 15) -> list[HotspotInfo]:
        repo = self._get_repo()
        if not repo:
            return []

        file_changes: Counter[str] = Counter()
        file_last_changed: dict[str, datetime] = {}

        for commit in repo.iter_commits(max_count=self.max_commits):
            try:
                for filepath in commit.stats.files:
                    if self._is_ignored_path(filepath):
                        continue
                    file_changes[filepath] += 1
                    dt = commit.committed_datetime
                    if (
                        filepath not in file_last_changed
                        or dt > file_last_changed[filepath]
                    ):
                        file_last_changed[filepath] = dt
            except Exception:
                continue

        # Filter out files that no longer exist
        hotspots = []
        for filepath, count in file_changes.most_common(top_n * 2):
            full_path = self.root / filepath
            if full_path.exists():
                hotspots.append(
                    HotspotInfo(
                        path=filepath,
                        change_count=count,
                        last_changed=file_last_changed.get(filepath),
                    )
                )
            if len(hotspots) >= top_n:
                break

        return hotspots

    def detect_commit_conventions(self) -> CommitConventions:
        repo = self._get_repo()
        if not repo:
            return CommitConventions()

        messages: list[str] = []
        prefix_counts: Counter[str] = Counter()
        conventional_count = 0

        for commit in repo.iter_commits(max_count=self.max_commits):
            msg = commit.message.strip().split("\n")[0]  # first line only
            messages.append(msg)

            # Check for conventional commit format: type(scope): description or type: description
            match = re.match(r"^(\w+)(?:\(.+?\))?:\s", msg)
            if match:
                prefix = match.group(1).lower()
                prefix_counts[prefix] += 1
                if prefix in CONVENTIONAL_PREFIXES:
                    conventional_count += 1

        total = len(messages) or 1
        avg_length = sum(len(m) for m in messages) / total

        # Detect language heuristic
        language = self._detect_message_language(messages)

        return CommitConventions(
            uses_conventional=conventional_count / total > 0.5,
            prefix_counts=dict(prefix_counts.most_common(10)),
            avg_length=round(avg_length, 1),
            language=language,
        )

    def _detect_message_language(self, messages: list[str]) -> str:
        """Simple heuristic to detect commit message language."""
        pt_words = {
            "adicionado",
            "corrigido",
            "atualizado",
            "removido",
            "criado",
            "alterado",
            "ajuste",
            "melhoria",
        }
        en_words = {
            "add",
            "fix",
            "update",
            "remove",
            "create",
            "change",
            "improve",
            "merge",
            "initial",
        }

        text = " ".join(messages).lower()
        pt_score = sum(1 for w in pt_words if w in text)
        en_score = sum(1 for w in en_words if w in text)

        if pt_score > en_score:
            return "Portuguese"
        return "English"

    def get_recent_activity(self, days: int = 30) -> list[str]:
        repo = self._get_repo()
        if not repo:
            return []

        cutoff = datetime.now(timezone.utc).timestamp() - (days * 86400)
        activity: list[str] = []

        for commit in repo.iter_commits(max_count=50):
            if commit.committed_date < cutoff:
                break
            msg = commit.message.strip().split("\n")[0][:80]
            ago = self._time_ago(commit.committed_datetime)
            activity.append(f"{msg} ({ago})")

        return activity

    def _time_ago(self, dt: datetime) -> str:
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        diff = now - dt
        days = diff.days
        if days == 0:
            hours = diff.seconds // 3600
            if hours == 0:
                return "just now"
            return f"{hours}h ago"
        if days == 1:
            return "1 day ago"
        if days < 30:
            return f"{days} days ago"
        months = days // 30
        return f"{months} months ago"

    def get_default_branch(self) -> str:
        repo = self._get_repo()
        if not repo:
            return "main"
        try:
            return repo.active_branch.name
        except Exception:
            return "main"

    def run(self) -> GitInfo | None:
        repo = self._get_repo()
        if not repo:
            return None

        try:
            total = sum(1 for _ in repo.iter_commits(max_count=self.max_commits))
        except Exception:
            return None

        return GitInfo(
            total_commits=total,
            contributors=self.get_contributors(),
            hotspots=self.get_hotspots(),
            conventions=self.detect_commit_conventions(),
            recent_activity=self.get_recent_activity(),
            default_branch=self.get_default_branch(),
        )
