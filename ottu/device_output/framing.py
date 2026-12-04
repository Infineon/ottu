"""Begin and end markers that delimit the output of a test."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from re import Pattern, search, sub
from re import compile as compile_regex
from typing import ClassVar


@dataclass(frozen=True)
class DeviceOutputFrameOpts:
    """Options for handling framed output.

    ``token`` is the unique value compiled into the target build and expected in
    the markers, which read ``=== ottu begin <token> ===`` and
    ``=== ottu end <token> ===`` (without a token, ``=== ottu begin ===``). Each
    instance generates its own; pass ``None`` to run without one. It only exists
    with the default markers, so custom markers drop it, and it must be a bare
    word (letters, digits, ``_``, ``.`` and ``-``) because it is passed to the
    compiler unquoted.
    """

    TOKEN_GROUP: ClassVar[str] = r"(?:\s+(\S+))?"
    TOKEN_FORMAT: ClassVar[Pattern[str]] = compile_regex(r"[\w.-]+")
    DEFAULT_BEGIN_MARKER: ClassVar[Pattern[str]] = compile_regex(
        rf"\s*=== ottu begin{TOKEN_GROUP}\s+===\s*"
    )
    DEFAULT_END_MARKER: ClassVar[Pattern[str]] = compile_regex(
        rf"\s*=== ottu end{TOKEN_GROUP}\s+===\s*"
    )

    begin_marker: Pattern[str] = DEFAULT_BEGIN_MARKER
    end_marker: Pattern[str] = DEFAULT_END_MARKER
    token: str | None = field(default_factory=lambda: str(uuid.uuid4()), compare=False)

    def __post_init__(self) -> None:
        if self.token is None:
            return
        if not self.default_markers:
            object.__setattr__(self, "token", None)
        elif not self.TOKEN_FORMAT.fullmatch(self.token):
            raise ValueError(f"Frame token must be a bare word: {self.token!r}")

    @property
    def default_markers(self) -> bool:
        """Whether both markers are the defaults, the only case tokens apply."""
        return (
            self.begin_marker.pattern == self.DEFAULT_BEGIN_MARKER.pattern
            and self.end_marker.pattern == self.DEFAULT_END_MARKER.pattern
        )

    @classmethod
    def target_build_args(cls, opts: DeviceOutputFrameOpts | None) -> list[str]:
        """Return the build defines for the given framing options.

        Framing is explicitly enabled or disabled, and the token and markers
        are only added when they differ from the defaults. The token is a bare
        word, as the target library expects; markers are C string literals.
        """
        if opts is None:
            return ["OTTU_FRAMED_OUTPUT_ENABLED=0"]
        args = ["OTTU_FRAMED_OUTPUT_ENABLED=1"]
        if opts.token is not None:
            args.append(f"OTTU_TEST_FRAME_TOKEN={opts.token}")
        for name, marker, default in (
            ("OTTU_TEST_FRAME_START", opts.begin_marker, cls.DEFAULT_BEGIN_MARKER),
            ("OTTU_TEST_FRAME_END", opts.end_marker, cls.DEFAULT_END_MARKER),
        ):
            if marker.pattern != default.pattern:
                args.append(f"{name}={cls._c_string(cls._marker_text(marker))}")
        return args

    @staticmethod
    def _c_string(value: str) -> str:
        """Wrap a value as an escaped C string literal."""
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    @staticmethod
    def _marker_text(marker: Pattern[str]) -> str:
        """Return the literal text a marker pattern matches, without token or padding.

        Only plain-text patterns can become a define; anything else raises.
        """
        text = marker.pattern.removeprefix(r"\s*").removesuffix(r"\s*")
        text = text.removesuffix(DeviceOutputFrameOpts.TOKEN_GROUP)
        if search(r"(?<!\\)[.^$*+?{}\[\]|()]", text):
            raise ValueError(f"Marker pattern is not plain text: {marker.pattern}")
        return sub(r"\\(.)", r"\1", text)


@dataclass
class DeviceOutputFrame:
    """Track the optional ottu begin/end markers in streamed device output.

    A begin marker starts the valid output, discarding anything captured
    before it. An end marker finishes the test. Without markers, every line is
    kept and the caller decides when the output is complete.

    The options default to new ones, with their own token, and can be shared
    with the target build. With ``None`` the output is unframed: no markers are
    looked for and every line is kept.
    """

    opts: DeviceOutputFrameOpts | None = field(default_factory=DeviceOutputFrameOpts)
    captured_lines: list[str] = field(default_factory=list, init=False)
    begin_token: str | None = field(default=None, init=False)
    begun: bool = field(default=False, init=False)
    ended: bool = field(default=False, init=False)

    @property
    def lines(self) -> tuple[str, ...]:
        """Output enclosed by the markers, or all output when unframed."""
        return tuple(self.captured_lines)

    @property
    def truncated(self) -> bool:
        """Whether a begin marker was seen but the end marker never arrived."""
        return self.begun and not self.ended

    def feed(self, line: str) -> None:
        """Classify one line as a marker or as output."""
        if self.ended:
            return
        opts = self.opts
        if opts is None:
            self.captured_lines.append(line)
            return
        if not self.begun and (match := opts.begin_marker.fullmatch(line)) is not None:
            self.begun = True
            if opts.token is not None:
                self.begin_token = match.group(1)
                self._verify_token(self.begin_token, opts.token)
            self.captured_lines.clear()
        elif (match := opts.end_marker.fullmatch(line)) is not None:
            self.ended = True
            if opts.token is not None:
                self._verify_token(match.group(1), opts.token)
        else:
            self.captured_lines.append(line)

    @staticmethod
    def _verify_token(found: str | None, expected: str) -> None:
        """Reject a marker whose token differs from the expected one.

        A marker without a token is not checked. Since every token present must
        equal the expected one, the begin and end tokens agree as well.
        """
        if found is not None and found != expected:
            raise ValueError(
                "Test executable does not match the compiled tests: "
                f"ottu frame token {found} does not match {expected}."
            )
