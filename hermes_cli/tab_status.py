"""Terminal title animation on the interactive renderer's event loop."""

import asyncio
import os
from collections.abc import Callable
from contextlib import suppress
from itertools import cycle
from typing import TextIO

_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
_FRAME_SECONDS = 0.15
_SAVE_TITLE = "\x1b[22;0t"
_READY_TITLE = "\x1b]0;✓ Hermes\x07"
# Clear on terminals without a title stack, then restore where one is supported.
_RESTORE_TITLE = "\x1b]0;\x07\x1b[23;0t"


def supports_tab_status(stdout: TextIO) -> bool:
    return stdout.isatty() and os.environ.get("TERM") != "dumb"


class TerminalTabStatus:
    """One timer for the foreground turn; title writes share the renderer's output."""

    def __init__(self, write: Callable[[str], None]):
        self._output = write
        self._busy: bool | None = None
        self._closed = False
        self._timer: asyncio.TimerHandle | None = None
        self._write(_SAVE_TITLE)

    def _write(self, sequence: str) -> None:
        with suppress(OSError, ValueError):
            self._output(sequence)

    def _stop(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def show(self, busy: bool) -> None:
        if self._closed or busy == self._busy:
            return
        self._stop()
        self._busy = busy
        if not busy:
            self._write(_READY_TITLE)
            return

        frames = cycle(_FRAMES)
        loop = asyncio.get_running_loop()

        def tick() -> None:
            self._write(f"\x1b]0;{next(frames)} Hermes\x07")
            self._timer = loop.call_later(_FRAME_SECONDS, tick)

        tick()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._stop()
        self._write(_RESTORE_TITLE)
