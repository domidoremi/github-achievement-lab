from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

from achievement_lab.cli import main


def snapshot(*, status="complete", profile_status="observed", count=1):
    return {
        "schema_version": 1, "observed_at": "2026-12-29T00:00:00Z",
        "repository": {"full_name": "octocat/lab", "url": "https://github.com/octocat/lab",
                       "status": "observed", "public": True},
        "profile": {"url": "https://github.com/octocat?tab=achievements",
                    "status": profile_status, "visible_badges": ["pull-shark", "future-badge"],
                    "note": "未展示可能是隐藏、未授予或延迟。"},
        "pull_requests": {"status": status, "scope": "repository_only",
                          "pages_examined": 1, "merged_count": count,
                          "merged": [], "truncated": status == "partial"},
        "warnings": [] if status == "complete" else ["请求未完成"],
        "eligibility_note": "社区观察不是授予保证。",
    }


class InspectCliTests(unittest.TestCase):
    def invoke(self, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                code = main(["inspect", *args])
            except SystemExit as error:
                code = error.code
        return code, stdout.getvalue(), stderr.getvalue()

    def test_complete_snapshot_shows_observations_not_award_inference(self):
        with patch("achievement_lab.inspection.inspect_github", return_value=snapshot()) as inspect:
            code, output, error = self.invoke("octocat", "lab")
        self.assertEqual(0, code, error)
        self.assertIn("本仓库已合并 PR：1", output)
        self.assertIn("不代表账号全部历史", output)
        self.assertIn("Pull Shark (pull-shark)", output)
        self.assertIn("future-badge", output)
        self.assertNotIn("新获得", output)
        self.assertEqual("# GitHub 核验：octocat/lab", output.splitlines()[0])
        self.assertIn("个人页实际展示：", output.splitlines())
        inspect.assert_called_once_with("octocat", "lab", timeout=15.0, max_pages=3, token=None)

    def test_author_counts_follow_the_repository_page_status(self):
        for status, expected in (
            ("complete", "可确认由仓库所有者提交：2；作者不明：1"),
            ("partial", "可确认由仓库所有者提交：至少 2；作者不明：至少 1"),
            ("unknown", "可确认由仓库所有者提交：未知；作者不明：未知"),
        ):
            with self.subTest(status=status):
                unknown = status == "unknown"
                report = snapshot(status=status, count=None if unknown else 5)
                report["pull_requests"].update(
                    owner_authored_count=None if unknown else 2,
                    unknown_author_count=None if unknown else 1,
                )
                with patch("achievement_lab.inspection.inspect_github", return_value=report):
                    code, output, error = self.invoke("octocat", "lab")
                self.assertEqual(0 if status == "complete" else 1, code, error)
                self.assertIn(expected, output)

    def test_tier_is_displayed_only_for_the_matching_badge(self):
        report = snapshot()
        report["profile"]["visible_tiers"] = {"pull-shark": {"tier": "silver", "label": "x3"}}
        with patch("achievement_lab.inspection.inspect_github", return_value=report):
            code, output, error = self.invoke("octocat", "lab")
        self.assertEqual(0, code, error)
        self.assertIn("- Pull Shark (pull-shark) · 银级 x3", output.splitlines())
        self.assertIn("- future-badge (future-badge)", output.splitlines())

    def test_json_matches_the_underlying_snapshot(self):
        report = snapshot(count=5)
        report["pull_requests"].update(owner_authored_count=2, unknown_author_count=1)
        report["profile"]["visible_tiers"] = {"pull-shark": {"tier": "gold", "label": "x4"}}
        with patch("achievement_lab.inspection.inspect_github", return_value=report):
            code, output, error = self.invoke("octocat", "lab", "--json")
        self.assertEqual(0, code, error)
        self.assertEqual(report, json.loads(output))

    def test_partial_snapshot_is_useful_but_exits_one(self):
        with patch("achievement_lab.inspection.inspect_github", return_value=snapshot(status="partial", count=100)):
            code, output, error = self.invoke("octocat", "lab")
        self.assertEqual(1, code, error)
        self.assertIn("至少 100", output)
        self.assertIn("结果不完整", output)
        self.assertIn("请求未完成", output)

    def test_unknown_api_count_is_never_rendered_as_zero(self):
        report = snapshot(status="unknown", count=None)
        report["repository"].update(status="unknown", public=None)
        with patch("achievement_lab.inspection.inspect_github", return_value=report):
            code, output, _ = self.invoke("octocat", "lab")
        self.assertEqual(1, code)
        self.assertIn("本仓库已合并 PR：未知", output)
        self.assertNotIn("本仓库已合并 PR：0", output)
        self.assertIn("Pull Shark", output)

    def test_unrecognized_profile_markers_do_not_imply_no_achievements(self):
        with patch("achievement_lab.inspection.inspect_github", return_value=snapshot(profile_status="unknown")):
            code, output, _ = self.invoke("octocat", "lab")
        self.assertEqual(1, code)
        self.assertIn("不能据此断定未获得", output)

    def test_credentials_are_not_read_without_explicit_opt_in(self):
        with patch.dict(os.environ, {"GH_TOKEN": "synthetic-secret"}), patch(
            "achievement_lab.inspection.inspect_github", return_value=snapshot(),
        ) as inspect:
            code, output, _ = self.invoke("octocat", "lab")
        self.assertEqual(0, code)
        self.assertIsNone(inspect.call_args.kwargs["token"])
        self.assertNotIn("synthetic-secret", output)

    def test_explicit_token_uses_environment_and_is_not_printed(self):
        with patch.dict(os.environ, {"GH_TOKEN": "synthetic-secret", "GITHUB_TOKEN": "other-value"}), patch(
            "achievement_lab.inspection.inspect_github", return_value=snapshot(),
        ) as inspect:
            code, output, _ = self.invoke("octocat", "lab", "--use-env-token", "--timeout", "3", "--max-pages", "2")
        self.assertEqual(0, code)
        inspect.assert_called_once_with("octocat", "lab", timeout=3.0, max_pages=2, token="synthetic-secret")
        self.assertNotIn("synthetic-secret", output)
        self.assertNotIn("other-value", output)

    def test_github_token_fallback_is_supported(self):
        with patch.dict(os.environ, {"GH_TOKEN": "", "GITHUB_TOKEN": "fallback-token"}), patch(
            "achievement_lab.inspection.inspect_github", return_value=snapshot(),
        ) as inspect:
            code, _, _ = self.invoke("octocat", "lab", "--use-env-token")
        self.assertEqual(0, code)
        self.assertEqual("fallback-token", inspect.call_args.kwargs["token"])

    def test_missing_opted_in_token_fails_before_request(self):
        with patch.dict(os.environ, {"GH_TOKEN": "", "GITHUB_TOKEN": ""}), patch(
            "achievement_lab.inspection.inspect_github",
        ) as inspect:
            code, _, error = self.invoke("octocat", "lab", "--use-env-token")
        self.assertEqual(2, code)
        self.assertIn("未设置", error)
        inspect.assert_not_called()

    def test_invalid_inputs_fail_with_usage_without_network(self):
        cases = [("../bad", "lab"), ("octocat", "lab", "--timeout", "nan"),
                 ("octocat", "lab", "--max-pages", "0")]
        with patch("achievement_lab.inspection.urlopen") as opener:
            for args in cases:
                with self.subTest(args=args):
                    code, _, error = self.invoke(*args)
                    self.assertEqual(2, code)
                    self.assertIn("usage:", error)
                    self.assertNotIn("Traceback", error)
            opener.assert_not_called()

    def test_large_snapshot_summary_links_only_first_ten_prs(self):
        report = snapshot(count=11)
        report["pull_requests"]["merged"] = [
            {"number": number, "url": f"https://github.com/octocat/lab/pull/{number}"}
            for number in range(1, 12)
        ]
        with patch("achievement_lab.inspection.inspect_github", return_value=report):
            code, output, _ = self.invoke("octocat", "lab")
        self.assertEqual(0, code)
        self.assertIn("PR #10：", output)
        self.assertNotIn("PR #11：", output)
        self.assertIn("--json", output)


if __name__ == "__main__":
    unittest.main()
