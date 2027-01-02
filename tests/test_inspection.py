from datetime import datetime, timezone
from http.client import IncompleteRead
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from achievement_lab.catalog import ELIGIBILITY_NOTE
from achievement_lab.inspection import _NoRedirects, inspect_github

OWNER = "octocat"
REPO = "achievement-lab"
FULL_NAME = f"{OWNER}/{REPO}"
PROFILE = '<details data-achievement-slug="pull-shark"></details>'
PATCH_TARGET = "achievement_lab.inspection.urlopen"


def json_response(value):
    return BytesIO(json.dumps(value).encode("utf-8"))


def html_response(value=PROFILE):
    return BytesIO(value.encode("utf-8"))


def tier_card(slug, tier, label):
    return (
        f'<details data-achievement-slug="{slug}"><summary><img /><div>'
        f'<span class="Label achievement-tier-label achievement-tier-label--{tier} text-small">'
        f'{label}</span></div></summary></details>'
    )


def metadata(full_name=FULL_NAME, private=False, **extra):
    return {"full_name": full_name, "private": private, **extra}


def pull(number=1, *, merged=True, user=OWNER):
    return {
        "number": number,
        "html_url": f"https://github.com/{FULL_NAME}/pull/{number}",
        "merged_at": "2026-12-29T12:00:00Z" if merged else None,
        "user": {"login": user} if user is not None else None,
    }


def http_error(code, secret="remote-detail-must-not-leak"):
    return HTTPError(
        f"https://api.github.com/?token={secret}", code, secret, {}, BytesIO(secret.encode()),
    )


class InspectionTests(unittest.TestCase):
    def observe(self, responses, **options):
        with patch(PATCH_TARGET, side_effect=responses) as opener:
            report = inspect_github(OWNER, REPO, **options)
        return report, opener

    def test_report_schema_and_zero_are_observed_without_inferring_awards(self):
        report, opener = self.observe([
            json_response(metadata()), json_response([]), html_response(),
        ])
        self.assertEqual(1, report["schema_version"])
        self.assertEqual(ELIGIBILITY_NOTE, report["eligibility_note"])
        self.assertEqual(timezone.utc, datetime.fromisoformat(report["observed_at"]).tzinfo)
        self.assertEqual({
            "full_name": FULL_NAME, "url": f"https://github.com/{FULL_NAME}",
            "status": "observed", "public": True,
        }, report["repository"])
        self.assertEqual({
            "status": "complete", "scope": "repository_only", "pages_examined": 1,
            "merged_count": 0, "owner_authored_count": 0, "unknown_author_count": 0,
            "merged": [], "truncated": False,
        }, report["pull_requests"])
        self.assertEqual(["pull-shark"], report["profile"]["visible_badges"])
        self.assertEqual({}, report["profile"]["visible_tiers"])
        self.assertEqual("observed", report["profile"]["status"])
        self.assertIn("隐藏", report["profile"]["note"])
        self.assertIn("延迟", report["profile"]["note"])
        self.assertEqual([], report["warnings"])
        self.assertEqual(3, opener.call_count)

    def test_requests_have_fixed_hosts_paths_user_agent_and_default_timeout(self):
        _, opener = self.observe([json_response(metadata()), json_response([]), html_response()])
        requests = [call.args[0] for call in opener.call_args_list]
        self.assertEqual(["api.github.com", "api.github.com", "github.com"], [
            urlsplit(request.full_url).netloc for request in requests
        ])
        self.assertEqual(f"/repos/{FULL_NAME}/pulls", urlsplit(requests[1].full_url).path)
        self.assertEqual({"state": ["closed"], "per_page": ["100"], "page": ["1"]},
                         parse_qs(urlsplit(requests[1].full_url).query))
        self.assertEqual(f"https://github.com/{OWNER}?tab=achievements", requests[2].full_url)
        for call in opener.call_args_list:
            self.assertEqual(15.0, call.kwargs["timeout"])
            self.assertEqual("GET", call.args[0].get_method())
            self.assertIn("github-achievement-lab/", call.args[0].get_header("User-agent"))

    def test_valid_single_segment_names(self):
        for owner, repo in [("a", ".github"), ("A-b9", "dot.repo_1-2"), ("a" * 39, "r" * 100)]:
            with self.subTest(owner=owner, repo=repo), patch(PATCH_TARGET, side_effect=[
                json_response(metadata(f"{owner}/{repo}")), json_response([]), html_response(),
            ]):
                result = inspect_github(owner, repo, timeout=60, max_pages=10)
                self.assertTrue(result["repository"]["public"])

    def test_invalid_names_are_rejected_before_any_request(self):
        owners = [None, 1, "", ".", "..", "a/b", "a\\b", "-a", "a-", "a--b", "a" * 40, "a\n"]
        repos = [None, 1, "", ".", "..", "a/b", "a\\b", "r?x", "r#x", "%2f", "r" * 101]
        with patch(PATCH_TARGET) as opener:
            for owner in owners:
                with self.subTest(owner=owner), self.assertRaises(ValueError):
                    inspect_github(owner, REPO)
            for repo in repos:
                with self.subTest(repo=repo), self.assertRaises(ValueError):
                    inspect_github(OWNER, repo)
            opener.assert_not_called()

    def test_invalid_timeouts_and_page_limits_are_rejected_without_network(self):
        with patch(PATCH_TARGET) as opener:
            for timeout in [True, False, None, "15", 0, -1, 61, float("nan"), float("inf"), 10**1000]:
                with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                    inspect_github(OWNER, REPO, timeout=timeout)
            for pages in [True, False, None, "3", 0, -1, 11, 1.5]:
                with self.subTest(pages=pages), self.assertRaises(ValueError):
                    inspect_github(OWNER, REPO, max_pages=pages)
            opener.assert_not_called()

    def test_token_validation_never_echoes_the_supplied_value(self):
        with patch(PATCH_TARGET) as opener:
            for token in ["", "secret-value\n", "secret value", "中文", False, 42]:
                with self.subTest(token=token), self.assertRaises(ValueError) as raised:
                    inspect_github(OWNER, REPO, token=token)
                self.assertNotIn("secret", str(raised.exception))
            opener.assert_not_called()

    def test_token_only_reaches_api_authorization_headers(self):
        token = "test-token-never-publish"
        report, opener = self.observe([
            json_response(metadata()), json_response([]), html_response(),
        ], token=token, timeout=2.5)
        for call in opener.call_args_list[:2]:
            self.assertEqual(f"Bearer {token}", call.args[0].get_header("Authorization"))
            self.assertNotIn(token, call.args[0].full_url)
            self.assertEqual(2.5, call.kwargs["timeout"])
        self.assertIsNone(opener.call_args_list[2].args[0].get_header("Authorization"))
        self.assertNotIn(token, json.dumps(report))

    def test_pagination_completes_and_only_merged_prs_count(self):
        first_page = [pull(number, merged=number != 50) for number in range(1, 101)]
        report, opener = self.observe([
            json_response(metadata()), json_response(first_page),
            json_response([pull(101)]), html_response(),
        ])
        pulls = report["pull_requests"]
        self.assertEqual("complete", pulls["status"])
        self.assertEqual(2, pulls["pages_examined"])
        self.assertEqual(100, pulls["merged_count"])
        self.assertFalse(pulls["truncated"])
        self.assertEqual({
            "number": 101, "url": f"https://github.com/{FULL_NAME}/pull/101",
            "merged_at": "2026-12-29T12:00:00Z", "author": OWNER,
        }, pulls["merged"][-1])
        self.assertIn("page=2", opener.call_args_list[2].args[0].full_url)

    def test_authorship_uses_the_pr_author_not_the_merger(self):
        page = [
            pull(1, user="OcToCaT"), pull(2),
            {**pull(3, user="alice"), "merged_by": {"login": OWNER}},
            pull(4, user=None), pull(5, user="bob"), pull(6, merged=False),
        ]
        report, opener = self.observe([json_response(metadata()), json_response(page), html_response()])
        pulls = report["pull_requests"]
        self.assertEqual(5, pulls["merged_count"])
        self.assertEqual(2, pulls["owner_authored_count"])
        self.assertEqual(1, pulls["unknown_author_count"])
        self.assertEqual("OcToCaT", pulls["merged"][0]["author"])
        self.assertEqual(3, opener.call_count)

    def test_duplicate_pr_numbers_across_pages_count_once(self):
        report, _ = self.observe([
            json_response(metadata()), json_response([pull(n) for n in range(1, 101)]),
            json_response([pull(1), pull(101, user=None)]), html_response(),
        ])
        pulls = report["pull_requests"]
        self.assertEqual(101, pulls["merged_count"])
        self.assertEqual(100, pulls["owner_authored_count"])
        self.assertEqual(1, pulls["unknown_author_count"])

    def test_page_limit_is_explicitly_partial_even_if_last_page_might_be_final(self):
        report, opener = self.observe([
            json_response(metadata()), json_response([pull(n) for n in range(1, 101)]),
            html_response(),
        ], max_pages=1)
        pulls = report["pull_requests"]
        self.assertEqual("partial", pulls["status"])
        self.assertEqual(100, pulls["merged_count"])
        self.assertEqual(100, pulls["owner_authored_count"])
        self.assertEqual(0, pulls["unknown_author_count"])
        self.assertEqual(1, pulls["pages_examined"])
        self.assertTrue(pulls["truncated"])
        self.assertIn("分页上限", " ".join(report["warnings"]))
        self.assertEqual(3, opener.call_count)

    def test_second_page_failure_preserves_observed_prs_and_never_retries(self):
        report, opener = self.observe([
            json_response(metadata()), json_response([pull(1, user=None)] + [pull(n) for n in range(2, 101)]),
            http_error(429), html_response(),
        ])
        pulls = report["pull_requests"]
        self.assertEqual("partial", pulls["status"])
        self.assertTrue(pulls["truncated"])
        self.assertEqual(1, pulls["pages_examined"])
        self.assertEqual(100, pulls["merged_count"])
        self.assertEqual(100, len(pulls["merged"]))
        self.assertEqual(99, pulls["owner_authored_count"])
        self.assertEqual(1, pulls["unknown_author_count"])
        self.assertEqual("observed", report["profile"]["status"])
        self.assertEqual(4, opener.call_count)

    def test_bad_json_on_second_page_also_preserves_earlier_data(self):
        report, _ = self.observe([
            json_response(metadata()), json_response([pull(n) for n in range(1, 101)]),
            BytesIO(b"not json"), html_response(),
        ])
        self.assertEqual(100, report["pull_requests"]["merged_count"])
        self.assertEqual("partial", report["pull_requests"]["status"])
        self.assertTrue(report["pull_requests"]["truncated"])

    def test_first_pr_page_failure_is_unknown_not_zero(self):
        report, _ = self.observe([json_response(metadata()), http_error(404), html_response()])
        self.assertEqual("unknown", report["pull_requests"]["status"])
        self.assertIsNone(report["pull_requests"]["merged_count"])
        self.assertIsNone(report["pull_requests"]["owner_authored_count"])
        self.assertIsNone(report["pull_requests"]["unknown_author_count"])
        self.assertEqual(0, report["pull_requests"]["pages_examined"])
        self.assertEqual("observed", report["profile"]["status"])

    def test_http_errors_still_allow_profile_and_do_not_leak_remote_details(self):
        secret = "test-secret-never-echo"
        for code in [301, 401, 403, 404, 429, 500]:
            with self.subTest(code=code):
                report, opener = self.observe([http_error(code, secret), html_response()], token=secret)
                self.assertEqual("unknown", report["repository"]["status"])
                self.assertIsNone(report["repository"]["public"])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual("observed", report["profile"]["status"])
                self.assertTrue(report["warnings"])
                self.assertNotIn(secret, json.dumps(report))
                self.assertEqual(2, opener.call_count)

    def test_network_timeout_and_incomplete_read_are_controlled(self):
        errors = [TimeoutError("secret"), URLError(TimeoutError("secret")),
                  URLError("secret"), IncompleteRead(b"secret", 1), OSError("secret")]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                report, opener = self.observe([error, html_response()])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual("observed", report["profile"]["status"])
                self.assertNotIn("secret", json.dumps(report))
                self.assertEqual(2, opener.call_count)

    def test_bad_json_and_invalid_utf8_are_not_success(self):
        for body in [b"not json", b"{\"private\":", b"\xff"]:
            with self.subTest(body=body):
                report, _ = self.observe([BytesIO(body), html_response()])
                self.assertEqual("unknown", report["repository"]["status"])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual("observed", report["profile"]["status"])

    def test_malformed_metadata_does_not_authorize_pr_requests(self):
        values = [[], None, {}, metadata(private="false"), metadata("another/repo"),
                  metadata(visibility=[])]
        for value in values:
            with self.subTest(value=value):
                report, opener = self.observe([json_response(value), html_response()])
                self.assertEqual("unknown", report["repository"]["status"])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual(2, opener.call_count)

    def test_private_and_internal_repositories_are_not_inspected(self):
        for value in [metadata(private=True), metadata(visibility="internal")]:
            with self.subTest(value=value):
                report, opener = self.observe([json_response(value), html_response()])
                self.assertEqual("observed", report["repository"]["status"])
                self.assertFalse(report["repository"]["public"])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual("observed", report["profile"]["status"])
                self.assertEqual(2, opener.call_count)

    def test_malformed_pr_pages_never_become_complete_zero(self):
        bad_number = {**pull(), "number": True}
        bad_url = {**pull(), "html_url": "https://example.invalid/pull/1"}
        bad_date = {**pull(), "merged_at": "not a date"}
        naive_date = {**pull(), "merged_at": "2026-12-29T12:00:00"}
        bad_user = {**pull(), "user": {"login": None}}
        missing_merge = {key: value for key, value in pull().items() if key != "merged_at"}
        values = [None, {}, [None], [{}], [bad_number], [bad_url], [bad_date],
                  [naive_date], [bad_user], [missing_merge], [pull()] * 101]
        for value in values:
            with self.subTest(value_type=type(value).__name__):
                report, _ = self.observe([json_response(metadata()), json_response(value), html_response()])
                self.assertEqual("unknown", report["pull_requests"]["status"])
                self.assertIsNone(report["pull_requests"]["merged_count"])
                self.assertEqual(0, report["pull_requests"]["pages_examined"])
                self.assertEqual("observed", report["profile"]["status"])

    def test_deleted_pr_author_is_represented_without_inventing_an_identity(self):
        report, _ = self.observe([
            json_response(metadata()), json_response([pull(user=None)]), html_response(),
        ])
        self.assertEqual(1, report["pull_requests"]["merged_count"])
        self.assertIsNone(report["pull_requests"]["merged"][0]["author"])

    def test_badges_are_deduplicated_and_new_valid_slugs_are_preserved(self):
        html = '''<details data-achievement-slug="yolo"></details>
                  <section data-achievement-slug='yolo'></section>
                  <section DATA-ACHIEVEMENT-SLUG="future-badge"></section>'''
        report, _ = self.observe([json_response(metadata()), json_response([]), html_response(html)])
        self.assertEqual(["yolo", "future-badge"], report["profile"]["visible_badges"])
        self.assertEqual("observed", report["profile"]["status"])

    def test_visible_tiers_belong_only_to_their_own_badge_cards(self):
        html = (
            tier_card("pull-shark", "silver", "x3")
            + '<details data-achievement-slug="yolo"><summary>YOLO</summary></details>'
            + '<span class="achievement-tier-label achievement-tier-label--gold">x4</span>'
            + tier_card("starstruck", "bronze", "x2")
            + tier_card("galaxy-brain", "gold", "x4")
        )
        report, _ = self.observe([json_response(metadata()), json_response([]), html_response(html)])
        self.assertEqual(["pull-shark", "yolo", "starstruck", "galaxy-brain"],
                         report["profile"]["visible_badges"])
        self.assertEqual({
            "pull-shark": {"tier": "silver", "label": "x3"},
            "starstruck": {"tier": "bronze", "label": "x2"},
            "galaxy-brain": {"tier": "gold", "label": "x4"},
        }, report["profile"]["visible_tiers"])

    def test_unreliable_tiers_are_omitted_without_losing_the_badge(self):
        pages = {
            "conflict": tier_card("pull-shark", "silver", "x3") + tier_card("pull-shark", "gold", "x4"),
            "mismatch": tier_card("pull-shark", "silver", "x2"),
            "unsupported": tier_card("pull-shark", "platinum", "x5"),
        }
        for case, html in pages.items():
            with self.subTest(case=case):
                report, _ = self.observe([json_response(metadata()), json_response([]), html_response(html)])
                self.assertEqual(["pull-shark"], report["profile"]["visible_badges"])
                self.assertEqual({}, report["profile"]["visible_tiers"])

    def test_no_real_marker_or_changed_html_is_unknown_not_no_badges(self):
        pages = ["", "<h1>Pull Shark YOLO</h1>",
                 '<img alt="Achievement: YOLO" src="yolo.png">',
                 '<div data-achievement-slug="../yolo"></div>',
                 '<!-- <div data-achievement-slug="yolo"> -->',
                 """<script>const value = '<div data-achievement-slug="yolo">';</script>"""]
        for page in pages:
            with self.subTest(page=page):
                report, _ = self.observe([json_response(metadata()), json_response([]), html_response(page)])
                self.assertEqual("unknown", report["profile"]["status"])
                self.assertEqual([], report["profile"]["visible_badges"])
                self.assertEqual({}, report["profile"]["visible_tiers"])
                self.assertIn("不能据此断定", " ".join(report["warnings"]))
                self.assertEqual("complete", report["pull_requests"]["status"])

    def test_profile_failure_does_not_erase_repository_evidence(self):
        for error in [http_error(404), TimeoutError("secret")]:
            with self.subTest(error=type(error).__name__):
                report, opener = self.observe([
                    json_response(metadata()), json_response([pull()]), error,
                ])
                self.assertEqual("observed", report["repository"]["status"])
                self.assertEqual("complete", report["pull_requests"]["status"])
                self.assertEqual(1, report["pull_requests"]["merged_count"])
                self.assertEqual("unknown", report["profile"]["status"])
                self.assertEqual(3, opener.call_count)

    def test_oversized_responses_are_bounded_and_reported(self):
        with patch("achievement_lab.inspection._MAX_RESPONSE_BYTES", 256):
            report, _ = self.observe([BytesIO(b"x" * 257), html_response()])
        self.assertIsNone(report["repository"]["public"])
        self.assertIn("读取上限", " ".join(report["warnings"]))
        self.assertEqual("observed", report["profile"]["status"])

    def test_redirect_handler_does_not_follow_even_cross_host_redirects(self):
        handler = _NoRedirects()
        for code in [301, 302, 303, 307, 308]:
            with self.subTest(code=code):
                self.assertIsNone(handler.redirect_request(
                    None, None, code, "redirect", {}, "https://example.invalid/",
                ))

    def test_programming_errors_are_not_silently_converted_to_network_failures(self):
        with patch(PATCH_TARGET, side_effect=RuntimeError("programming bug")):
            with self.assertRaisesRegex(RuntimeError, "programming bug"):
                inspect_github(OWNER, REPO)


if __name__ == "__main__":
    unittest.main()
