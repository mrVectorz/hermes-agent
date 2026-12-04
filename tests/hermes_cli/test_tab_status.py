"""The classic prompt-toolkit client owns the title for one foreground turn."""

import asyncio
from types import SimpleNamespace

import pytest

from cli import HermesCLI


def test_busy_title_animates_until_the_foreground_turn_settles(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    async def run():
        writes = asyncio.Queue()
        cli = HermesCLI.__new__(HermesCLI)
        cli._agent_running = cli._terminal_io_broken = cli._last_turn_interrupted = cli._voice_mode = False
        cli._pending_tool_info = {}
        cli._app = SimpleNamespace(loop=asyncio.get_running_loop(), invalidate=lambda: None,
                                   output=SimpleNamespace(write_raw=writes.put_nowait, flush=lambda: None))
        for method in ("_sync_program_status", "_sync_program_resume", "_turn_summary_emit",
                       "_pet_react_turn_end", "_drain_interrupt_queue_to_pending_input", "_drain_process_notifications",
                       "_maybe_continue_goal_after_turn", "_maybe_complete_loop_tick_after_turn"):
            monkeypatch.setattr(cli, method, lambda *args: None)

        cli._tui_start_tab_status()
        cli._agent_running = True
        cli._tui_sync_tab_status()
        for expected in ("\x1b[22;0t", "\x1b]0;✓ Hermes\x07", "\x1b]0;⠋ Hermes\x07", "\x1b]0;⠙ Hermes\x07"):
            assert await asyncio.wait_for(writes.get(), 5) == expected
        cli._tui_after_turn()
        assert await asyncio.wait_for(writes.get(), 5) == "\x1b]0;✓ Hermes\x07"
        cli._tab_status.close()
        cli._tab_status.show(True)  # a late worker callback must not repaint after quit
        assert writes.get_nowait() == "\x1b]0;\x07\x1b[23;0t"
        assert writes.empty()

    asyncio.run(run())


@pytest.mark.parametrize(("result", "rings"), [
    ({"completed": True}, True),
    ({"completed": False, "interrupted": True}, False),
    ({"completed": False, "failed": True}, False),
])
def test_completion_bell_follows_a_normal_reply(monkeypatch, result, rings):
    cli = HermesCLI.__new__(HermesCLI)
    cli._should_exit = cli._voice_tts = False
    for method in ("_chat_print_reasoning_box", "_chat_print_response_panel", "_emit_focus_recovery_line",
                   "_sync_program_status"):
        monkeypatch.setattr(cli, method, lambda *args: None)
    cli.agent = None
    rung = []
    cli._ring_bell = lambda **kwargs: rung.append(kwargs)
    turn = SimpleNamespace(result={"final_response": "reply", **result}, use_streaming_tts=False)
    cli._chat_render_turn(turn, None, None)
    assert len(rung) == int(rings)
