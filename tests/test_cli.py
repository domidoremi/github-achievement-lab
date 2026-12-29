import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, *args, output_encoding="utf-8"):
        return subprocess.run(
            [sys.executable, "-m", "achievement_lab", *args], cwd=ROOT,
            capture_output=True, text=True, encoding="utf-8", timeout=10,
            env={**os.environ, "PYTHONIOENCODING": output_encoding},
        )

    def test_list_json_is_machine_readable(self):
        result = self.run_cli("list", "--json")
        self.assertEqual(0, result.returncode, result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("pull-shark", [item["slug"] for item in data["achievements"]])
        self.assertIn("eligibility_note", data)
        self.assertEqual("", result.stderr)

    def test_list_is_readable_without_json(self):
        result = self.run_cli("list")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("需要真实协作", result.stdout)
        self.assertIn("不是官方", result.stdout)

    def test_show_known_and_unknown_achievement(self):
        known = self.run_cli("show", "pull-shark")
        self.assertEqual(0, known.returncode, known.stderr)
        self.assertIn("# Pull Shark", known.stdout)
        unknown = self.run_cli("show", "not-a-badge")
        self.assertEqual(2, unknown.returncode)
        self.assertIn("未知成就", unknown.stderr)
        self.assertNotIn("Traceback", unknown.stderr)

    def test_plan_outputs_markdown(self):
        result = self.run_cli("plan")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(result.stdout.startswith("# GitHub 成就学习计划"))
        self.assertIn("- [ ]", result.stdout)

    def test_missing_command_fails_with_usage(self):
        result = self.run_cli()
        self.assertEqual(2, result.returncode)
        self.assertIn("usage:", result.stderr)

    def test_version_is_available_without_subcommand(self):
        result = self.run_cli("--version")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("0.1.0", result.stdout.strip())

    def test_redirected_output_is_utf8_even_with_legacy_console_encoding(self):
        result = self.run_cli("show", "pull-shark", output_encoding="cp1252")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("社区观察", result.stdout)
        invalid = self.run_cli("show", "invalid", output_encoding="cp1252")
        self.assertEqual(2, invalid.returncode)
        self.assertIn("未知成就", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
