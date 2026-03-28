"""Pydantic models for ctx-gen project analysis."""

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field


class LanguageInfo(BaseModel):
    """Information about a detected programming language."""

    name: str
    percentage: float
    file_count: int
    extensions: list[str]


class FrameworkInfo(BaseModel):
    """Information about a detected framework."""

    name: str
    version: str | None = None
    detected_by: str
    category: str = "unknown"  # frontend, backend, database, testing, etc.


class DependencyInfo(BaseModel):
    """Information about a project dependency."""

    name: str
    version: str | None = None
    dev: bool = False


class PackageManagerInfo(BaseModel):
    """Information about a detected package manager."""

    name: str
    lockfile: str | None = None
    config_file: str


class BuildCommand(BaseModel):
    """A build/script command detected from config files."""

    name: str
    command: str
    source: str  # "package.json", "Makefile", etc.


class ProjectMetadata(BaseModel):
    """Top-level metadata about the project."""

    name: str
    root_path: Path
    languages: list[LanguageInfo] = Field(default_factory=list)
    frameworks: list[FrameworkInfo] = Field(default_factory=list)
    dependencies: list[DependencyInfo] = Field(default_factory=list)
    package_managers: list[PackageManagerInfo] = Field(default_factory=list)
    build_commands: list[BuildCommand] = Field(default_factory=list)
    env_vars: list[str] = Field(default_factory=list)


class DirectoryStructure(BaseModel):
    """Analyzed directory structure."""

    tree: str = ""
    key_directories: dict[str, str] = Field(default_factory=dict)
    entry_points: list[str] = Field(default_factory=list)


class FunctionInfo(BaseModel):
    """Extracted function information."""

    name: str
    file_path: str
    line: int
    params: list[str] = Field(default_factory=list)
    return_type: str | None = None
    is_exported: bool = False


class ClassInfo(BaseModel):
    """Extracted class information."""

    name: str
    file_path: str
    line: int
    bases: list[str] = Field(default_factory=list)
    methods: list[str] = Field(default_factory=list)
    is_exported: bool = False


class ExportInfo(BaseModel):
    """Extracted export information (JS/TS)."""

    name: str
    file_path: str
    kind: str  # "function", "class", "variable", "type", "default"


class CodeStructure(BaseModel):
    """Analyzed code structure from AST."""

    functions: list[FunctionInfo] = Field(default_factory=list)
    classes: list[ClassInfo] = Field(default_factory=list)
    exports: list[ExportInfo] = Field(default_factory=list)
    patterns: list[str] = Field(default_factory=list)


class ContributorInfo(BaseModel):
    """Git contributor information."""

    name: str
    email: str
    commit_count: int
    first_commit: datetime | None = None
    last_commit: datetime | None = None


class HotspotInfo(BaseModel):
    """A frequently changed file."""

    path: str
    change_count: int
    last_changed: datetime | None = None


class CommitConventions(BaseModel):
    """Detected commit message conventions."""

    uses_conventional: bool = False
    prefix_counts: dict[str, int] = Field(default_factory=dict)
    avg_length: float = 0.0
    language: str = "english"


class GitInfo(BaseModel):
    """Analyzed git history."""

    total_commits: int = 0
    contributors: list[ContributorInfo] = Field(default_factory=list)
    hotspots: list[HotspotInfo] = Field(default_factory=list)
    conventions: CommitConventions = Field(default_factory=CommitConventions)
    recent_activity: list[str] = Field(default_factory=list)
    default_branch: str = "main"


class ProjectAnalysis(BaseModel):
    """Root model: the full analysis output."""

    metadata: ProjectMetadata
    structure: DirectoryStructure = Field(default_factory=DirectoryStructure)
    code: CodeStructure = Field(default_factory=CodeStructure)
    git: GitInfo | None = None
    analyzed_at: datetime = Field(default_factory=datetime.now)
