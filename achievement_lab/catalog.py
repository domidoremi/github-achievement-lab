"""A small curated catalog, not an eligibility oracle."""

from dataclasses import asdict, dataclass

OFFICIAL_SOURCE = (
    "https://docs.github.com/en/account-and-profile/reference/"
    "profile-reference#earning-achievements"
)
COMMUNITY_SOURCE = "https://github.com/Schweinepriester/github-profile-achievements"
ELIGIBILITY_NOTE = (
    "以下触发方式是社区观察，不是官方资格规则或授予保证。"
    "GitHub 刻意不公开具体条件；只有实际展示的徽章才能作为公开可见证据。"
)
KINDS = {
    "practice": "可自主练习",
    "collaboration": "需要真实协作",
    "audience": "需要真实受众",
    "spending": "涉及支出，本轮不执行",
    "historical": "历史限定",
}


@dataclass(frozen=True)
class Achievement:
    slug: str
    title: str
    kind: str
    community_hint: str
    next_step: str


CATALOG = (
    Achievement(
        "pull-shark", "Pull Shark", "practice",
        "社区观察：合并 2 个 PR；更高档观察值为 16 / 128 / 1024。",
        "为真实需求提交 PR，检查测试和差异后合并；不要批量拆空 PR。",
    ),
    Achievement(
        "yolo", "YOLO", "practice",
        "社区观察：合并未经代码审查的本人 PR。",
        "仅在仓库正常规则允许时实践；不绕过保护，仍应运行自动化测试。",
    ),
    Achievement(
        "quickdraw", "Quickdraw", "practice",
        "社区观察：在创建后的 5 分钟内关闭 Issue 或 PR。",
        "遇到真实、可迅速解决的问题时正常处理；不要制造秒开秒关的空任务。",
    ),
    Achievement(
        "pair-extraordinaire", "Pair Extraordinaire", "collaboration",
        "社区观察：共同创作的 PR 获得合并。",
        "邀请确实参与实现的共同作者；经本人同意后准确注明贡献，不伪造署名。",
    ),
    Achievement(
        "galaxy-brain", "Galaxy Brain", "collaboration",
        "社区观察：在 Discussions 中提供被接受的有用回答。",
        "回答真正理解的问题，由真实提问者判断是否解决；不自造虚假问答。",
    ),
    Achievement(
        "starstruck", "Starstruck", "audience",
        "社区观察：自己创建的仓库获得至少 16 个 Stars。",
        "持续改善项目可用性，吸引自然使用者；不购买、交换或用假账号刷星。",
    ),
    Achievement(
        "public-sponsor", "Public Sponsor", "spending",
        "社区观察：通过 GitHub Sponsors 赞助开源工作。",
        "是否赞助由用户另行决定；本工具不支付、不创建订阅，本轮不执行。",
    ),
    Achievement(
        "arctic-code-vault-contributor", "Arctic Code Vault Contributor", "historical",
        "历史限定：参与 2020 年相应归档计划的代码贡献。",
        "仅核验已有历史资格；不能用今天创建的仓库追补。",
    ),
    Achievement(
        "mars-2020-contributor", "Mars 2020 Contributor", "historical",
        "历史限定：对指定 NASA 相关项目的历史版本作出合格贡献。",
        "官方已说明活动结束；不承诺现在还能取得。",
    ),
)


def find_achievement(slug: str) -> Achievement:
    for item in CATALOG:
        if item.slug == slug:
            return item
    raise KeyError(slug)


def catalog_document() -> dict:
    return {
        "eligibility_note": ELIGIBILITY_NOTE,
        "sources": {"official": OFFICIAL_SOURCE, "community": COMMUNITY_SOURCE},
        "achievements": [asdict(item) for item in CATALOG],
    }


def render_detail(item: Achievement) -> str:
    return "\n".join((
        f"# {item.title}", "", f"路径：{KINDS[item.kind]}",
        item.community_hint, f"下一步：{item.next_step}", "",
        ELIGIBILITY_NOTE, f"官方说明：{OFFICIAL_SOURCE}",
        f"社区整理：{COMMUNITY_SOURCE}",
    ))


def render_plan() -> str:
    lines = ["# GitHub 成就学习计划", "", ELIGIBILITY_NOTE, ""]
    for kind, label in KINDS.items():
        lines.extend((f"## {label}", ""))
        for item in CATALOG:
            if item.kind == kind:
                lines.append(f"- [ ] **{item.title}**：{item.next_step}")
        lines.append("")
    lines.extend((
        "## 验证与停止条件", "",
        "- 记录真实 Issue、PR、检查与合并链接；操作完成不等于徽章已授予。",
        "- 对比个人成就页的实际展示；已拥有的徽章不能计作新获得。",
        "- 未展示可能是隐藏、未授予或延迟，不能仅凭公开页下结论。",
        "- 完成有限的实质改动即停止，不为集齐徽章无限刷操作。", "",
        f"官方说明：{OFFICIAL_SOURCE}", f"社区整理：{COMMUNITY_SOURCE}",
    ))
    return "\n".join(lines)
