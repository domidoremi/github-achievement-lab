"""Bounded, read-only observations; activity is never proof of an award."""

from datetime import datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
import json
import math
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__
from .catalog import ELIGIBILITY_NOTE

_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\Z")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
_BADGE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_TIER_LABELS = {"bronze": "x2", "silver": "x3", "gold": "x4"}
_MAX_RESPONSE_BYTES = 5_000_000
_USER_AGENT = f"github-achievement-lab/{__version__}"
_PROFILE_NOTE = (
    "只记录个人页公开展示的徽章，不从 PR 次数推断授予。"
    "未展示可能是隐藏、未授予或延迟，不能据此断定未获得。"
)


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Even an API redirect must not send credentials to another host.
        return None


# Kept as a module-level callable so tests can replace every HTTP request.
# This opener never follows redirects or changes the process-global opener.
urlopen = build_opener(_NoRedirects()).open


class _InspectionError(Exception):
    """An expected remote failure, with a deliberately non-sensitive message."""


class _BadgeParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.slugs = []
        self._seen = set()
        self._cards = []
        self._summary = None
        self._label = None
        self._tiers = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        slug = attributes.get("data-achievement-slug")
        if not slug or not _BADGE.fullmatch(slug):
            slug = None
        elif slug not in self._seen:
            self._seen.add(slug)
            self.slugs.append(slug)

        # Only trust the label inside the same card's summary, not the sidebar.
        self._label = None
        if tag == "details":
            self._cards.append(slug)
            self._summary = None
        elif tag == "summary" and self._cards:
            self._summary = self._cards[-1]
        elif tag == "span" and self._summary:
            classes = (attributes.get("class") or "").split()
            if "achievement-tier-label" in classes:
                tiers = [c.removeprefix("achievement-tier-label--") for c in classes
                         if c.startswith("achievement-tier-label--")]
                self._label = (tiers[0] if len(tiers) == 1 else None, "")

    def handle_data(self, data):
        if self._label is not None:
            tier, text = self._label
            self._label = (tier, text + data)

    def handle_endtag(self, tag):
        if tag == "span" and self._summary and self._label is not None:
            tier, text = self._label
            # Conflicting labels (including duplicate cards) are not evidence.
            if _TIER_LABELS.get(tier) != text.strip():
                tier = None
            self._tiers.setdefault(self._summary, set()).add(tier)
        self._label = None
        if tag in {"summary", "details"}:
            self._summary = None
        if tag == "details" and self._cards:
            self._cards.pop()

    @property
    def visible_tiers(self):
        result = {}
        for slug, tiers in self._tiers.items():
            if len(tiers) == 1 and None not in tiers:
                tier, = tiers
                result[slug] = {"tier": tier, "label": _TIER_LABELS[tier]}
        return result


def _validate_inputs(owner, repo, timeout, max_pages, token):
    if not isinstance(owner, str) or not _OWNER.fullmatch(owner) or "--" in owner:
        raise ValueError("owner 必须是合法的 GitHub 用户名或组织名，不可包含路径。")
    if (
        not isinstance(repo, str)
        or not _REPOSITORY.fullmatch(repo)
        or repo in {".", ".."}
    ):
        raise ValueError("repo 必须是 1–100 字符的单段仓库名，不可包含路径或 .、..。")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 0 < timeout <= 60
        or not math.isfinite(timeout)
    ):
        raise ValueError("timeout 必须是大于 0 且不超过 60 秒的有限数值。")
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= 10:
        raise ValueError("max_pages 必须是 1–10 之间的整数。")
    if token is not None and (
        not isinstance(token, str)
        or not token
        or any(not 33 <= ord(character) <= 126 for character in token)
    ):
        raise ValueError("token 必须是非空且不含空白的可打印 ASCII 字符串。")


def _http_error_message(code):
    if code == 404:
        return "未找到此公开资源（HTTP 404）；请检查名称与可见性。"
    if code == 401:
        return "认证失败（HTTP 401）；请检查 token 是否有效，不会自动重试。"
    if code in {403, 429}:
        return f"访问受限或触发限流（HTTP {code}）；请稍后再试或检查权限，不会自动重试。"
    if 300 <= code < 400:
        return "收到重定向；为保持固定访问地址已停止，请检查账号或仓库是否改名。"
    if code >= 500:
        return f"GitHub 暂时不可用（HTTP {code}）；请稍后再试，不会自动重试。"
    return f"请求未成功（HTTP {code}）；请检查访问条件后再试。"


def _read_text(url, timeout, *, api=False, token=None):
    headers = {"User-Agent": _USER_AGENT, "Accept": "text/html"}
    if api:
        headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read(_MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        code = error.code
        error.close()
        raise _InspectionError(_http_error_message(code)) from None
    except (TimeoutError, URLError) as error:
        if isinstance(error, TimeoutError) or isinstance(error.reason, TimeoutError):
            message = "请求超时；请检查网络或稍后再试，不会自动重试。"
        else:
            message = "无法连接 GitHub；请检查网络或代理设置，不会自动重试。"
        raise _InspectionError(message) from None
    except (OSError, HTTPException):
        raise _InspectionError("读取响应失败；请检查网络后再试，不会自动重试。") from None
    if len(body) > _MAX_RESPONSE_BYTES:
        raise _InspectionError("响应超过读取上限；本次结果不完整，请稍后再试。")
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        raise _InspectionError("响应不是有效的 UTF-8 文本；请稍后再试。") from None


def _read_json(url, timeout, token):
    text = _read_text(url, timeout, api=True, token=token)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, RecursionError):
        raise _InspectionError("响应不是有效的 JSON；请稍后再试。") from None


def _public_metadata(value, full_name):
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("full_name"), str)
        or value["full_name"].casefold() != full_name.casefold()
        or not isinstance(value.get("private"), bool)
    ):
        raise _InspectionError("仓库响应结构异常；不能确认公开性，请稍后再试。")
    visibility = value.get("visibility")
    if visibility is not None and (
        not isinstance(visibility, str)
        or visibility not in {"public", "private", "internal"}
    ):
        raise _InspectionError("仓库可见性响应异常；请稍后再试。")
    return not value["private"] and visibility in {None, "public"}


def _merged_items(value, full_name):
    if not isinstance(value, list) or len(value) > 100:
        raise _InspectionError("PR 响应结构异常；不能当作完整统计，请稍后再试。")
    merged = []
    for item in value:
        if not isinstance(item, dict) or "merged_at" not in item:
            raise _InspectionError("PR 条目结构异常；不能当作完整统计，请稍后再试。")
        number = item.get("number")
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise _InspectionError("PR 编号结构异常；请稍后再试。")
        expected_url = f"https://github.com/{full_name}/pull/{number}"
        if not isinstance(item.get("html_url"), str) or item["html_url"].casefold() != expected_url.casefold():
            raise _InspectionError("PR 链接结构异常；请稍后再试。")
        user = item.get("user")
        if "user" not in item or (
            user is not None and (
                not isinstance(user, dict)
                or not isinstance(user.get("login"), str)
                or not user["login"]
            )
        ):
            raise _InspectionError("PR 作者结构异常；请稍后再试。")
        merged_at = item["merged_at"]
        if merged_at is None:
            continue
        try:
            parsed_date = datetime.fromisoformat(merged_at) if isinstance(merged_at, str) else None
        except ValueError:
            parsed_date = None
        if parsed_date is None or parsed_date.tzinfo is None:
            raise _InspectionError("PR 合并时间结构异常；请稍后再试。")
        merged.append({
            "number": number, "url": expected_url, "merged_at": merged_at,
            "author": user["login"] if user is not None else None,
        })
    return merged


def inspect_github(owner, repo, *, timeout=15.0, max_pages=3, token=None) -> dict:
    """Observe one public repository and independently its owner's profile.

    Failed pages do not become zero counts. ``pages_examined`` counts only
    fully decoded and validated pages. A full final page at the configured
    limit is conservatively partial because another page may exist.
    """
    _validate_inputs(owner, repo, timeout, max_pages, token)
    full_name = f"{owner}/{repo}"
    profile_url = f"https://github.com/{owner}?tab=achievements"
    api_url = f"https://api.github.com/repos/{full_name}"
    report = {
        "schema_version": 1,
        "observed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "repository": {
            "full_name": full_name, "url": f"https://github.com/{full_name}",
            "status": "unknown", "public": None,
        },
        "profile": {
            "url": profile_url, "status": "unknown", "visible_badges": [], "visible_tiers": {},
            "note": _PROFILE_NOTE,
        },
        "pull_requests": {
            "status": "unknown", "scope": "repository_only",
            "pages_examined": 0, "merged_count": None,
            "owner_authored_count": None, "unknown_author_count": None,
            "merged": [], "truncated": False,
        },
        "warnings": [],
        "eligibility_note": ELIGIBILITY_NOTE,
    }
    try:
        metadata = _read_json(api_url, timeout, token)
        public = _public_metadata(metadata, full_name)
        report["repository"].update(status="observed", public=public)
    except _InspectionError as error:
        report["warnings"].append(f"仓库元数据：{error}")
    else:
        if not public:
            report["warnings"].append("仓库不是公开仓库；未读取或统计其 PR，请选择公开仓库。")
        else:
            pulls = report["pull_requests"]
            seen_numbers = set()
            for page in range(1, max_pages + 1):
                try:
                    value = _read_json(
                        f"{api_url}/pulls?state=closed&per_page=100&page={page}",
                        timeout, token,
                    )
                    items = _merged_items(value, full_name)
                except _InspectionError as error:
                    if pulls["pages_examined"]:
                        pulls.update(status="partial", truncated=True)
                    report["warnings"].append(f"仓库 PR：{error}")
                    break
                pulls["pages_examined"] += 1
                for item in items:
                    if item["number"] not in seen_numbers:
                        seen_numbers.add(item["number"])
                        pulls["merged"].append(item)
                if len(value) < 100:
                    pulls.update(status="complete", truncated=False)
                    break
            else:
                pulls.update(status="partial", truncated=True)
                report["warnings"].append("仓库 PR：已达到分页上限；结果可能遗漏，请增大 max_pages（最高 10）。")
            if pulls["pages_examined"]:
                # Count only validated, deduplicated PRs and keep the original logins intact.
                authors = [
                    item["author"].casefold() if item["author"] is not None else None
                    for item in pulls["merged"]
                ]
                pulls.update(
                    merged_count=len(authors),
                    owner_authored_count=authors.count(owner.casefold()),
                    unknown_author_count=authors.count(None),
                )
    try:
        page = _read_text(profile_url, timeout)
        parser = _BadgeParser()
        parser.feed(page)
        parser.close()
        if parser.slugs:
            report["profile"].update(
                status="observed", visible_badges=parser.slugs, visible_tiers=parser.visible_tiers,
            )
        else:
            report["warnings"].append(
                "个人成就页：未找到可识别徽章标记；可能未展示或页面结构变化，不能据此断定未获得。"
            )
    except _InspectionError as error:
        report["warnings"].append(f"个人成就页：{error}")
    return report
