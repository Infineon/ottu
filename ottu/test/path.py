"""Test path models, configuration, and selector resolution."""

import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatch
from glob import glob, has_magic
from pathlib import Path, PureWindowsPath

from pydantic import BaseModel, ConfigDict, Field

from ottu.config import ProjectConfig
from ottu.errors import OttuConfigError, OttuInputError


class TestPathInput(BaseModel):
    """A test selector, optionally assigned to one device role."""

    model_config = ConfigDict(extra="forbid", strict=True)

    test_selector: str = Field(min_length=1)
    role: str | None = Field(default=None, min_length=1)


@dataclass(frozen=True)
class TestPath:
    """A resolved test path with its useful path representations."""

    absolute_path: Path
    working_dir_relative_path: Path
    project_root_relative_path: Path | None
    file_name: str

    @classmethod
    def from_input(
        cls, test_input: TestPathInput, context: "TestPathContext"
    ) -> list["TestPath"]:
        """Resolve the selector of a test input into its test paths.

        A directory or a glob pattern resolves to several paths. The role of
        the input is not used, and no exclusions are applied.
        """
        return TestPathResolver.resolve(test_input.test_selector, context)


@dataclass(frozen=True)
class TestPathContext:
    """Context used to resolve test selectors into paths."""

    working_dir: str | Path = field(default_factory=Path.cwd)
    project_root: str | Path | None = None
    test_dirs: tuple[str | Path, ...] = ("test", "tests")
    test_include_patterns: list[str] = field(default_factory=lambda: ["**/*"])
    test_exclude_patterns: list[str] = field(default_factory=list)

    @classmethod
    def load(
        cls,
        working_dir: str | Path = Path.cwd(),
        project_root: str | Path | None = None,
    ) -> "TestPathContext":
        project_config = ProjectConfig.from_project_root(project_root)
        try:
            return cls(
                working_dir=working_dir,
                project_root=project_root,
                test_dirs=tuple(project_config.test_dirs),
                test_include_patterns=project_config.test_include_patterns,
                test_exclude_patterns=project_config.test_exclude_patterns,
            )
        except OttuConfigError as error:
            raise error.with_path(ProjectConfig.file_for(project_root)) from error

    def __post_init__(self) -> None:
        """Validate context arguments and normalize configured test directories."""
        self._validate_working_dir()
        self._validate_project_root()
        self._validate_test_dirs()
        self._validate_test_include_patterns()
        self._validate_test_exclude_patterns()

    def _validate_working_dir(self) -> None:
        """Validate that the working directory is a directory when provided."""
        if not Path(self.working_dir).is_dir():
            raise OttuInputError(
                f"Working directory does not exist: {self.working_dir}"
            )

    def _validate_project_root(self) -> None:
        """Validate that the project root is a directory when provided."""
        if self.project_root is not None and not Path(self.project_root).is_dir():
            raise OttuInputError(f"Project root does not exist: {self.project_root}")

    def _validate_test_dirs(self) -> None:
        """Validate and normalize configured test directories."""
        if not self.test_dirs or any(
            not str(test_dir).strip() for test_dir in self.test_dirs
        ):
            raise OttuConfigError("test_dirs must contain non-empty paths.")

        roots = [Path(self.working_dir)]
        if self.project_root:
            project_root = Path(self.project_root).resolve()
            if project_root != roots[0].resolve():
                roots.append(project_root)
        existing_dirs = tuple(
            test_dir
            for test_dir in self.test_dirs
            if any((root / test_dir).is_dir() for root in roots)
        )
        object.__setattr__(self, "test_dirs", existing_dirs)

    def _validate_test_include_patterns(self) -> None:
        """Validate include patterns and require at least one pattern."""
        self._validate_patterns(
            self.test_include_patterns,
            "test_include_patterns",
            allow_empty=False,
        )

    def _validate_test_exclude_patterns(self) -> None:
        """Validate optional exclude patterns."""
        self._validate_patterns(
            self.test_exclude_patterns,
            "test_exclude_patterns",
            allow_empty=True,
        )

    @staticmethod
    def _validate_patterns(
        patterns: list[str], name: str, *, allow_empty: bool
    ) -> None:
        """Validate that patterns are non-empty relative glob patterns."""
        if not allow_empty and not patterns:
            raise OttuConfigError(f"{name} must contain at least one pattern.")
        for pattern in patterns:
            if not isinstance(pattern, str) or not pattern.strip():
                raise OttuConfigError(f"{name} must contain non-empty strings.")
            if Path(pattern).is_absolute() or PureWindowsPath(pattern).is_absolute():
                raise OttuConfigError(
                    f"{name} must contain relative patterns: {pattern}"
                )
            if ".." in Path(pattern).parts:
                raise OttuConfigError(
                    f"{name} must not escape its test directory: {pattern}"
                )


class TestPathResolver:
    """Validate and resolve test selectors into :class:`TestPath` objects.

    Relative selectors are searched in the working directory, the project root
    when available, and the default ``test`` or ``tests`` directories under
    those roots. Custom ``test_dirs`` can replace the default directories.
    Absolute selectors are used directly, and glob patterns resolve to all
    matching files. Every resolved result contains absolute, working-directory
    relative, and project-root relative path representations when available.
    """

    @staticmethod
    def resolve(
        test_selector: str,
        context: TestPathContext,
        *,
        allow_no_matches: bool = False,
    ) -> list[TestPath]:
        """Resolve one selector into one or more concrete test paths."""
        if has_magic(test_selector):
            matched_files = sorted(
                {
                    Path(match).resolve()
                    for candidate in TestPathResolver._candidate_paths(
                        test_selector, context
                    )
                    for match in glob(str(candidate), recursive=True)
                    if Path(match).is_file()
                }
            )
            if not matched_files and not allow_no_matches:
                raise OttuInputError(
                    f"Test pattern '{test_selector}' did not match any files."
                )
            return [
                TestPathResolver._describe_path(Path(match), context)
                for match in matched_files
            ]

        resolved_path = TestPathResolver._find_input(test_selector, context)
        if resolved_path is None:
            raise OttuInputError(f"Test path '{test_selector}' does not exist.")
        if resolved_path.is_dir():
            test_files = sorted(
                path for path in resolved_path.iterdir() if path.is_file()
            )
            if not test_files:
                raise OttuInputError(
                    f"Test directory '{test_selector}' contains no test files."
                )
            return [
                TestPathResolver._describe_path(path, context) for path in test_files
            ]
        return [TestPathResolver._describe_path(resolved_path, context)]

    @staticmethod
    def discover(
        context: TestPathContext,
    ) -> list[TestPath]:
        """Discover test files in configured test directories.

        Discovery searches the configured test directory under the working
        directory and, when available, under the project root. It never
        searches either root directly. By default it searches ``test`` and
        ``tests`` recursively. ``test_dirs`` selects custom directories, and
        ``test_include_patterns`` can restrict discovery by extension or any
        glob rule.
        """
        working_path = Path(context.working_dir)
        project_path = (
            Path(context.project_root).resolve() if context.project_root else None
        )
        roots = [working_path]
        if project_path and project_path != working_path.resolve():
            roots.append(project_path)
        matches = {
            Path(match).resolve()
            for root in roots
            for directory in TestPathResolver._existing_test_dirs(context, root)
            for pattern in context.test_include_patterns
            for match in glob(str(root / directory / pattern), recursive=True)
            if Path(match).is_file()
        }
        return [
            TestPathResolver._describe_path(match, context) for match in sorted(matches)
        ]

    @staticmethod
    def exclude(
        test_paths: Sequence[TestPath],
        exclude_test_paths: Sequence[TestPath],
        context: TestPathContext,
    ) -> list[TestPath]:
        """Return the test paths without the excluded ones, in the same order.

        A test path is excluded when it is one of the given exclude paths, or
        when it matches one of the context's own exclude patterns. A pattern
        that matches nothing is ignored.
        """
        excluded = {test_path.absolute_path for test_path in exclude_test_paths}
        return [
            test_path
            for test_path in test_paths
            if test_path.absolute_path not in excluded
            and not TestPathResolver._matches_exclude_pattern(
                test_path.absolute_path, context
            )
        ]

    @staticmethod
    def is_single_file(test_selector: str, context: TestPathContext) -> bool:
        """Return whether a selector names one file that is not context-excluded."""
        if has_magic(test_selector):
            return False
        resolved_path = TestPathResolver._find_input(test_selector, context)
        if resolved_path is None or not resolved_path.is_file():
            return False
        return not TestPathResolver._matches_exclude_pattern(
            resolved_path.resolve(), context
        )

    @staticmethod
    def _matches_exclude_pattern(absolute_path: Path, context: TestPathContext) -> bool:
        """Return whether a file matches one of the context's exclude patterns.

        A pattern is relative to the same locations as a test selector. The
        file is matched against it instead of expanding the pattern on disk,
        which would walk every directory below the working directory and the
        project root.
        """
        if not context.test_exclude_patterns:
            return False
        for base in TestPathResolver._search_roots(context):
            base = base.resolve()
            if not absolute_path.is_relative_to(base):
                continue
            relative_parts = absolute_path.relative_to(base).parts
            if any(
                TestPathResolver._match_parts(Path(pattern).parts, relative_parts)
                for pattern in context.test_exclude_patterns
            ):
                return True
        return False

    @staticmethod
    def _match_parts(pattern: Sequence[str], parts: Sequence[str]) -> bool:
        """Match path parts against pattern parts with the rules of ``glob``.

        ``**`` stands for any number of directories, and neither it nor a
        wildcard matches a name starting with a dot, unless the pattern
        names the dot itself.
        """
        if not pattern:
            return not parts
        head, rest = pattern[0], pattern[1:]
        if head == "**":
            if not rest:
                return bool(parts) and not any(p.startswith(".") for p in parts)
            return any(
                TestPathResolver._match_parts(rest, parts[skipped:])
                for skipped in range(len(parts) + 1)
                if not any(p.startswith(".") for p in parts[:skipped])
            )
        if not parts:
            return False
        name = parts[0]
        if has_magic(head):
            matches = (head.startswith(".") or not name.startswith(".")) and fnmatch(
                name, head
            )
        else:
            matches = name == head
        return matches and TestPathResolver._match_parts(rest, parts[1:])

    @staticmethod
    def _describe_path(test_path: Path, context: TestPathContext) -> TestPath:
        working_dir = Path(context.working_dir)
        project_root = (
            Path(context.project_root).resolve() if context.project_root else None
        )
        absolute_path = test_path.resolve()
        project_relative = (
            absolute_path.relative_to(project_root)
            if project_root and absolute_path.is_relative_to(project_root)
            else None
        )
        return TestPath(
            absolute_path=absolute_path,
            working_dir_relative_path=Path(
                os.path.relpath(absolute_path, working_dir.resolve())
            ),
            project_root_relative_path=project_relative,
            file_name=absolute_path.name,
        )

    @staticmethod
    def _candidate_paths(
        test_selector: str,
        context: TestPathContext,
    ) -> list[Path]:
        """Build candidate paths in selector resolution order.

        Absolute selectors are used as-is. Relative selectors are checked from the
        working directory, the project root when available, and each root's
        ``test`` and ``tests`` directories. Custom ``test_dirs`` replace
        the default directory names.
        """
        input_path = Path(test_selector)
        if input_path.is_absolute():
            return [input_path]
        return [base / input_path for base in TestPathResolver._search_roots(context)]

    @staticmethod
    def _search_roots(context: TestPathContext) -> list[Path]:
        """Return the directories that relative selectors and patterns start from.

        These are the working directory and the project root when available,
        followed by the existing test directories under each of them.
        """
        working_dir = Path(context.working_dir)
        project_root = (
            Path(context.project_root).resolve() if context.project_root else None
        )
        roots = [working_dir]
        if project_root:
            roots.append(project_root)
        directory_names = TestPathResolver._existing_test_dirs(context, working_dir)
        project_directories = (
            TestPathResolver._existing_test_dirs(context, project_root)
            if project_root
            else []
        )
        return roots + [
            root / directory
            for root, directories in zip(roots, [directory_names, project_directories])
            for directory in directories
        ]

    @staticmethod
    def _existing_test_dirs(context: TestPathContext, root: Path | None) -> list[Path]:
        """Return configured test directories that exist below a root."""
        if root is None:
            return []
        return [
            Path(test_dir)
            for test_dir in context.test_dirs
            if (root / test_dir).is_dir()
        ]

    @staticmethod
    def _find_input(
        test_selector: str,
        context: TestPathContext,
    ) -> Path | None:
        """Return the first existing candidate that is a file or directory."""
        for candidate in TestPathResolver._candidate_paths(test_selector, context):
            if candidate.exists() and (candidate.is_file() or candidate.is_dir()):
                return candidate
        return None
