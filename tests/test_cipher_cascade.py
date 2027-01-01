"""Regression tests for bugs found by auditing cipher-cascade.

Run with the stdlib only (no pytest needed)::

    python -m unittest discover -s tests -v
"""

import contextlib
import io
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import effects
import menu
import utils
from config import FOREGROUND_COLORS
from effects import TextAnimator


def capture(func):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        func()
    return buf.getvalue()


class TestUtils(unittest.TestCase):
    def test_text_width_ascii_and_cyrillic(self):
        self.assertEqual(utils.text_width("HELLO"), 5)
        self.assertEqual(utils.text_width("привет"), 6)

    def test_text_width_wide_chars(self):
        # len() says 2/1 here; a terminal renders them 4/2 cells wide.
        self.assertEqual(utils.text_width("你好"), 4)
        self.assertEqual(utils.text_width("🔥"), 2)

    def test_text_width_combining_char_is_zero_width(self):
        self.assertEqual(utils.text_width("é"), 1)       # precomposed
        self.assertEqual(utils.text_width("é"), 1)  # e + combining acute

    def test_center_offset_never_negative(self):
        self.assertEqual(utils.center_offset(5, 80), 37)
        self.assertEqual(utils.center_offset(16, 10), 0)  # wider than screen
        self.assertEqual(utils.center_offset(0, 80), 40)

    def test_interpolate_color_clamps_out_of_range(self):
        self.assertEqual(
            utils.interpolate_color((0, 0, 0), (255, 255, 255), 2.0),
            (255, 255, 255))
        self.assertEqual(
            utils.interpolate_color((0, 0, 0), (255, 255, 255), -1.0),
            (0, 0, 0))
        self.assertEqual(
            utils.interpolate_color((0, 0, 0), (10, 20, 30), 0.5),
            (5, 10, 15))

    def test_generate_gradient_empty(self):
        self.assertEqual(utils.generate_gradient("", [(255, 0, 0), (0, 255, 0)]), "")

    def test_move_cursor_clamps_coordinates(self):
        out = capture(lambda: utils.move_cursor(-3, 0))
        self.assertEqual(out, "\033[1;1H")

    def test_windows_special_key_names(self):
        # Regression: f"arrow_{b'H'}" == "arrow_b'H'" never matched the menu.
        self.assertEqual(utils._windows_special_key(b"H"), "arrow_up")
        self.assertEqual(utils._windows_special_key(b"P"), "arrow_down")
        self.assertEqual(utils._windows_special_key(b"K"), "arrow_left")
        self.assertEqual(utils._windows_special_key(b"M"), "arrow_right")
        self.assertEqual(utils._windows_special_key(b"Z"), "arrow_Z")

    @unittest.skipIf(sys.platform == "win32", "Unix get_key only")
    def test_get_key_non_tty_raises_eof_not_termios_error(self):
        with mock.patch.object(sys, "stdin", io.StringIO("x")):
            with self.assertRaises(EOFError):
                utils.get_key()

    def test_import_utils_does_not_pollute_stdout_at_exit(self):
        result = subprocess.run(
            [sys.executable, "-c", "import utils; print('HI')"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "HI\n")  # no stray "\033[?25h..." from atexit

    def test_terminal_size_always_positive(self):
        cols, rows = utils.get_terminal_size()
        self.assertGreater(cols, 0)
        self.assertGreater(rows, 0)

    def test_foreground_colors_exclude_service_codes(self):
        self.assertIn("BLUE", FOREGROUND_COLORS)
        self.assertIn("ORANGE", FOREGROUND_COLORS)
        self.assertNotIn("RESET", FOREGROUND_COLORS)
        self.assertNotIn("BOLD", FOREGROUND_COLORS)


class TestTextAnimatorInit(unittest.TestCase):
    def test_invalid_color_raises(self):
        with self.assertRaises(ValueError):
            TextAnimator("HI", color_name="GRENN")

    def test_service_color_names_rejected(self):
        with self.assertRaises(ValueError):
            TextAnimator("HI", color_name="RESET")

    def test_invalid_theme_raises(self):
        with self.assertRaises(ValueError):
            TextAnimator("HI", theme="bogus")

    def test_theme_case_insensitive(self):
        animator = TextAnimator("HI", theme="RAINBOW")
        self.assertEqual(animator.theme, "rainbow")
        self.assertIsNotNone(animator.theme_colors)

    def test_color_case_insensitive(self):
        animator = TextAnimator("HI", color_name="cyan")
        self.assertEqual(animator.color_name, "CYAN")

    def test_none_color_defaults_to_green(self):
        animator = TextAnimator("HI", color_name=None)
        self.assertEqual(animator.color_name, "GREEN")

    def test_none_text_raises_type_error(self):
        with self.assertRaises(TypeError):
            TextAnimator(None)

    def test_invalid_speeds_raise(self):
        for bad in (-1, float("nan"), float("inf")):
            with self.subTest(speed=bad):
                with self.assertRaises(ValueError):
                    TextAnimator("HI", speed=bad)

    def test_zero_speed_accepted(self):
        self.assertEqual(TextAnimator("HI", speed=0).speed, 0.0)


class TestAnimations(unittest.TestCase):
    def test_empty_text_all_modes_are_noop(self):
        # waterfall used to crash with UnboundLocalError here.
        for mode in ("waterfall", "decoder", "matrix", "slide"):
            with self.subTest(mode=mode):
                animator = TextAnimator("", speed=0)
                out = capture(getattr(animator, f"animate_{mode}"))
                self.assertEqual(out, "")

    def test_narrow_terminal_matrix_has_no_bad_coordinates(self):
        # Used to emit ESC[3;-2H etc. for words wider than the terminal.
        with mock.patch.object(effects, "get_terminal_size", lambda: (10, 5)):
            out = capture(
                lambda: TextAnimator("HELLO_WORLD_LONG", speed=0).animate_matrix())
        coords = re.findall(r"\x1b\[(-?\d+);(-?\d+)H", out)
        self.assertTrue(coords)
        for row, col in coords:
            self.assertGreaterEqual(int(row), 1)
            self.assertGreaterEqual(int(col), 1)
        self.assertIn("HELLO_WORLD_LONG", out)

    def test_narrow_terminal_slide_still_runs(self):
        # Used to produce an empty range() and jump straight to the end.
        with mock.patch.object(effects, "get_terminal_size", lambda: (10, 5)):
            out = capture(
                lambda: TextAnimator("HELLO_WORLD_LONG", speed=0).animate_slide())
        self.assertGreaterEqual(out.count("\x1b[2;1H"), 2)

    def test_slide_centers_by_display_width(self):
        with mock.patch.object(effects, "get_terminal_size", lambda: (80, 24)):
            out = capture(lambda: TextAnimator("HELLO", speed=0).animate_slide())
        self.assertIn(" " * 37 + "\x1b[38;5;46mHELLO", out)

    def test_decoder_centers_cjk_by_display_width(self):
        # "你好" is 4 cells wide in an 80-col terminal -> 38 spaces of padding,
        # not the 36 spaces len()-based centering produced.
        with mock.patch.object(effects, "get_terminal_size", lambda: (80, 24)):
            out = capture(lambda: TextAnimator("你好", speed=0).animate_decoder())
        self.assertIn("\x1b[K" + " " * 38, out)

    def test_waterfall_ends_with_colored_text(self):
        # The blink loop used to finish on the plain (uncolored) frame.
        with mock.patch("effects.time.sleep", lambda _s: None):
            out = capture(lambda: TextAnimator("AB", speed=0).animate_waterfall())
        self.assertIn("\x1b[38;5;46mAB\x1b[0m", out[-120:])

    def test_waterfall_emoji_word(self):
        with mock.patch("effects.time.sleep", lambda _s: None):
            out = capture(lambda: TextAnimator("🔥", speed=0).animate_waterfall())
        self.assertIn("🔥", out)

    def test_matrix_respects_speed(self):
        # Used to hardcode time.sleep(0.04), ignoring --speed entirely.
        calls = []
        with mock.patch("effects.time.sleep", lambda s: calls.append(s)):
            capture(lambda: TextAnimator("HI", speed=0.123).animate_matrix())
        self.assertTrue(calls)
        self.assertTrue(all(abs(c - 0.123) < 1e-9 for c in calls))

    def test_uppercase_theme_actually_colorizes_as_gradient(self):
        out = TextAnimator("HI", theme="RAINBOW")._colorize("HI")
        self.assertIn("\x1b[38;2;", out)  # truecolor gradient escape


class TestMenu(unittest.TestCase):
    def test_menu_offers_orange_and_neon(self):
        offered = menu.InteractiveMenu().colors
        values = {c.get("value") or c.get("theme") for c in offered}
        self.assertIn("ORANGE", values)
        self.assertIn("neon", values)

    def test_run_flow_down_enter_enter(self):
        m = menu.InteractiveMenu()
        buf = io.StringIO()
        with mock.patch.object(menu, "get_key",
                               side_effect=["arrow_down", "\r", "\r"]), \
                mock.patch("builtins.input", return_value="TEST"), \
                contextlib.redirect_stdout(buf):
            word, mode, color, theme = m.run()
        self.assertEqual((word, mode, color, theme), ("TEST", "decoder", "GREEN", None))

    def test_run_escape_quits_and_restores_cursor(self):
        m = menu.InteractiveMenu()
        buf = io.StringIO()
        with mock.patch.object(menu, "get_key", return_value="escape"), \
                contextlib.redirect_stdout(buf):
            with self.assertRaises(KeyboardInterrupt):
                m.run()
        self.assertIn("\x1b[?25h", buf.getvalue())

    def test_run_eof_from_get_key_propagates_cleanly(self):
        m = menu.InteractiveMenu()
        buf = io.StringIO()
        with mock.patch.object(menu, "get_key", side_effect=EOFError("eof")), \
                contextlib.redirect_stdout(buf):
            with self.assertRaises(EOFError):
                m.run()
        self.assertIn("\x1b[?25h", buf.getvalue())

    def test_run_eof_from_word_input_propagates_cleanly(self):
        # Ctrl+D at the word prompt used to dump an EOFError traceback.
        m = menu.InteractiveMenu()
        with mock.patch.object(menu, "get_key", side_effect=["\r", "\r"]), \
                mock.patch("builtins.input", side_effect=EOFError("eof")), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(EOFError):
                m.run()


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *args],
            cwd=str(ROOT), capture_output=True, text=True, timeout=15)

    def test_empty_word_is_usage_error(self):
        r = self.run_cli("", "--mode", "waterfall", "--speed", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("must not be empty", r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_negative_speed_is_usage_error(self):
        r = self.run_cli("A", "--mode", "decoder", "--speed", "-1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("non-negative", r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_nan_speed_is_usage_error(self):
        r = self.run_cli("A", "--mode", "decoder", "--speed", "nan")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_invalid_color_is_usage_error(self):
        r = self.run_cli("A", "--mode", "decoder", "--color", "GRENN", "--speed", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("invalid choice", r.stderr)

    def test_lowercase_color_still_works(self):
        r = self.run_cli("A", "--mode", "decoder", "--color", "cyan", "--speed", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("\x1b[38;5;51m", r.stdout)  # CYAN

    def test_matrix_theme_now_reachable_from_cli(self):
        r = self.run_cli("A", "--mode", "decoder", "--theme", "matrix", "--speed", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("\x1b[38;2;0;50;0m", r.stdout)

    def test_uppercase_theme_works(self):
        r = self.run_cli("A", "--mode", "decoder", "--theme", "RAINBOW", "--speed", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("\x1b[38;2;255;0;0m", r.stdout)


@unittest.skipUnless(
    os.name == "posix" and hasattr(os, "fork"), "PTY test needs POSIX fork")
class TestGetKeyPTY(unittest.TestCase):
    """Drive utils.get_key() in a real pseudo-terminal (subprocess)."""

    def run_get_key(self, payload: bytes) -> str:
        import pty
        import select
        import time

        pid, fd = pty.fork()
        if pid == 0:  # child
            os.chdir(str(ROOT))
            os.execv(sys.executable, [sys.executable, "-c", (
                "import sys; sys.path.insert(0, %r)\n"
                "from utils import get_key\n"
                "print('KEY=' + repr(get_key()), flush=True)\n" % str(ROOT)
            )])
        out = b""
        try:
            time.sleep(0.4)
            os.write(fd, payload)
            deadline = time.time() + 4
            while time.time() < deadline and b"KEY=" not in out:
                ready, _, _ = select.select([fd], [], [], 0.1)
                if ready:
                    try:
                        chunk = os.read(fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    out += chunk
            # The child still needs a moment to finish exiting after
            # printing; poll briefly instead of checking status once.
            exited = False
            exit_deadline = time.time() + 2
            while time.time() < exit_deadline:
                if os.waitpid(pid, os.WNOHANG)[0] != 0:
                    exited = True
                    break
                time.sleep(0.05)
            self.assertTrue(
                exited, f"get_key did not return after {payload!r} (hang?)")
        finally:
            try:
                os.kill(pid, 9)
            except OSError:
                pass
            try:
                os.waitpid(pid, 0)
            except OSError:
                pass
            os.close(fd)
        return out.decode(errors="replace")

    def test_escape_alone_returns_promptly(self):
        # Regression: the old blocking read(2) hung forever on a lone Esc.
        out = self.run_get_key(b"\x1b")
        self.assertIn("KEY='escape'", out)

    def test_arrow_up(self):
        out = self.run_get_key(b"\x1b[A")
        self.assertIn("KEY='arrow_up'", out)

    def test_arrow_down(self):
        out = self.run_get_key(b"\x1b[B")
        self.assertIn("KEY='arrow_down'", out)


if __name__ == "__main__":
    unittest.main()
