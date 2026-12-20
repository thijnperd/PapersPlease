"""Police Little Pierre: PNG-backed mascot rendering, CLI help and TUI welcome."""

import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from papersplease import cli, ui
from papersplease.mascot import HELP_COLUMNS, render_mascot
from papersplease.tui import TuiApp

REPO_ROOT = Path(__file__).resolve().parents[1]
COMMANDS = ("find", "check", "explain", "read", "download", "providers", "mirrors", "tui", "mascot", "mcp")


class MascotImageTests(unittest.TestCase):
    def test_packaged_png_is_the_exact_docs_png(self):
        docs = (REPO_ROOT / "docs" / "mascot.png").read_bytes()
        packaged = (REPO_ROOT / "papersplease" / "mascot.png").read_bytes()
        self.assertEqual(docs, packaged)

    def test_truecolor_uses_half_blocks_from_the_png(self):
        art = render_mascot(color=True, unicode=True, columns=HELP_COLUMNS)
        self.assertIn("\x1b[38;2;", art)
        self.assertIn("\x1b[48;2;", art)
        self.assertIn("▀", art)
        self.assertNotIn("\ufffd", art)
        lines = art.splitlines()
        self.assertGreaterEqual(len(lines), 10)
        self.assertLessEqual(len(lines), 30)
        for line in lines:
            self.assertLessEqual(ui.visible_len(line), HELP_COLUMNS)

    def test_plain_and_ascii_fallbacks_come_from_the_same_art(self):
        plain = render_mascot(color=False, unicode=True, columns=HELP_COLUMNS)
        self.assertNotIn("\x1b[", plain)
        self.assertTrue(any(glyph in plain for glyph in "░▒▓█▀▄"))
        ascii_art = render_mascot(color=False, unicode=False, columns=HELP_COLUMNS)
        self.assertTrue(ascii_art.isascii())
        self.assertNotEqual(plain, ascii_art)
        self.assertEqual(
            render_mascot(color=True, unicode=False, columns=HELP_COLUMNS),
            ascii_art,
        )

    def test_narrow_terminal_hides_the_mascot(self):
        self.assertEqual(
            render_mascot(color=True, unicode=True, columns=HELP_COLUMNS, width=HELP_COLUMNS - 1),
            "",
        )


class HelpFormattingTests(unittest.TestCase):
    def test_colour_terminal_gets_truecolor_mascot(self):
        with (
            patch("papersplease.ui.color_enabled", return_value=True),
            patch("papersplease.ui.unicode_enabled", return_value=True),
            patch(
                "papersplease.cli.shutil.get_terminal_size",
                return_value=os.terminal_size((90, 24)),
            ),
        ):
            text = cli.build_parser().format_help()
        self.assertIn("\x1b[38;2;", text)
        self.assertIn("\x1b[48;2;", text)
        self.assertIn("▀", text)
        self.assertIn("Police Little Pierre is the PapersPlease mascot.", text)

    def test_narrow_help_drops_the_mascot(self):
        with patch(
            "papersplease.cli.shutil.get_terminal_size",
            return_value=os.terminal_size((20, 24)),
        ):
            text = cli.build_parser().format_help()
        for glyph in ("▀", "▄", "█", "▓", "▒", "░"):
            self.assertNotIn(glyph, text)
        self.assertIn("usage:", text)

    def test_help_lists_groups_and_an_example_for_every_command(self):
        env = {**os.environ, "COLUMNS": "80", "PAPERSPLEASE_COLOR": "never"}
        completed = subprocess.run(
            [sys.executable, "-m", "papersplease", "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
            timeout=60,
            env=env,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        out = completed.stdout
        self.assertNotIn("\x1b[", out)
        for group in ("search and screen:", "read and fetch:", "inspect and interact:", "for AI agents:"):
            self.assertIn(group, out)
        for command in COMMANDS:
            self.assertIn(f"papersplease {command}", out)
        self.assertIn("about:", out)
        self.assertIn("Made by Thijn Köhne", out)
        self.assertIn("https://thijnperd.github.io", out)
        for line in out.splitlines():
            self.assertLessEqual(len(line), 80, line)

    def test_subcommand_help_stays_plain_without_the_mascot(self):
        completed = subprocess.run(
            [sys.executable, "-m", "papersplease", "find", "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
            timeout=60,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("--min-scope", completed.stdout)
        self.assertNotIn("Police Little Pierre", completed.stdout)
        self.assertNotIn("▀", completed.stdout)


class MascotCommandTests(unittest.TestCase):
    def _run(self, **extra_env):
        env = {**os.environ, **extra_env}
        return subprocess.run(
            [sys.executable, "-m", "papersplease", "mascot"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
            timeout=60,
            env=env,
            check=False,
        )

    def test_mascot_command_prints_name_and_truecolor_art_when_forced(self):
        completed = self._run(PAPERSPLEASE_COLOR="always", PAPERSPLEASE_ASCII="0")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Police Little Pierre", completed.stdout)
        self.assertIn("\x1b[38;2;", completed.stdout)
        self.assertIn("▀", completed.stdout)

    def test_mascot_command_stays_plain_in_a_pipe(self):
        completed = self._run(PAPERSPLEASE_COLOR="never")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Police Little Pierre", completed.stdout)
        self.assertNotIn("\x1b[", completed.stdout)

    def test_mascot_command_honours_ascii_mode(self):
        completed = self._run(PAPERSPLEASE_COLOR="never", PAPERSPLEASE_ASCII="1")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(completed.stdout.isascii())


class WelcomeMascotTests(unittest.TestCase):
    def test_welcome_shows_mascot_when_wide_and_hides_it_when_narrow(self):
        app = TuiApp(stream=io.StringIO())
        app.theme = ui.Theme(enabled=False, unicode=True)
        wide = app.render_lines(100, 28)
        self.assertEqual(len(wide), 28)
        for line in wide:
            self.assertLessEqual(ui.visible_len(line), 100)
        wide_text = "\n".join(wide)
        self.assertIn("PapersPlease", wide_text)
        self.assertIn("█", wide_text)
        narrow = app.render_lines(76, 28)
        self.assertEqual(len(narrow), 28)
        for line in narrow:
            self.assertLessEqual(ui.visible_len(line), 76)
        self.assertFalse(any(glyph in "\n".join(narrow) for glyph in "█▓▒░"))


if __name__ == "__main__":
    unittest.main()
