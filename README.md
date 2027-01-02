# GitHub Achievement Lab

一个零第三方依赖的 **GitHub 成就学习与进度工具**。用有实际内容的 Issue、PR、测试和合并练习开源流程，不制造空提交、假协作者、假账号或虚假 Stars。

> GitHub 官方刻意不公开具体成就资格条件；徽章由 GitHub 自动授予，功能仍可能变化。本工具区分「社区观察条件」「可验证的操作」与「个人页实际展示」，不保证解锁或升级。

## 快速开始

需要 Python **3.11+**，不需要安装依赖。在仓库根目录运行：

```console
python -m achievement_lab list
python -m achievement_lab show pull-shark
python -m achievement_lab list --json
python -m achievement_lab plan
python -m achievement_lab inspect domidoremi github-achievement-lab
python -m achievement_lab inspect domidoremi github-achievement-lab --json
python -m unittest discover -s tests -v
```

`list` 浏览目录，`show` 查看单项条件和下一步，`plan` 将可执行的中文 Markdown 计划输出到终端。CLI 的标准输出和错误输出统一使用 UTF-8，方便在 Windows 中重定向。目录和计划均可离线使用，不读凭据、不访问网络、不修改 GitHub。

## 只读进度核验

`inspect OWNER REPO` 独立读取两种证据：

- **仓库操作记录**：先确认仓库公开，再读取已关闭 PR，仅统计确实有合并时间的条目。范围只限指定仓库，不代表账号全部历史或 Pull Shark 档位。
- **个人页实际展示**：读取徽章标识和卡片上的等级标签，不用 PR 次数推断授予。不认识的新徽章标识也会保留。

假设某仓库合并了 5 个 PR，其中 2 个由仓库所有者提交，2 个由其他人提交，另有 1 个缺少作者信息。终端会显示：

```text
本仓库已合并 PR：5；不代表账号全部历史或个人成就档位。
其中可确认由仓库所有者提交：2；作者不明：1。
```

`--json` 的 `pull_requests` 保留仓库总数 `merged_count`，新增 `owner_authored_count`（作者登录名与 `OWNER` 相同，忽略大小写）和 `unknown_author_count`（作者不明）。统计时按 PR 编号去重，依据是提交者的登录名，与执行合并的账号无关。

分页不完整时，`status` 为 `partial`，三项数字都是下限；未成功读取任何一页时，`status` 为 `unknown`，三项均为 `null`。

例如，个人页标注银级时，终端显示 `Pull Shark (pull-shark) · 银级 x3`。JSON 保留 `profile.visible_badges` 列表，并在 `profile.visible_tiers` 中按徽章标识附上等级：

```json
{"pull-shark": {"tier": "silver", "label": "x3"}}
```

只记录卡片颜色与标签相符的铜级 x2、银级 x3、金级 x4。无标签、未知格式或标签冲突时省略该档位，不当作降级。x3 是等级标签，不是 3 个 PR 或 3 次获奖。

默认匿名访问；`--timeout 15` 设置单次请求超时，`--max-pages 3` 限制分页（每页最多 100 条，最高 10 页）。满页达到上限时保守标为部分结果。API 请求失败不会记作零；个人页无可识别标记时标为未知，可能是隐藏、未授予、延迟或页面结构变化。HTML 解析不是 GitHub 稳定 API，未来可能需要调整。

若匿名 API 被限流，可选择先在自己的终端安全设置现有 `GH_TOKEN` 或 `GITHUB_TOKEN`，再运行：

```console
python -m achievement_lab inspect domidoremi github-achievement-lab --use-env-token --json
```

只有显式添加 `--use-env-token` 才读取环境变量，`GH_TOKEN` 优先。**不要把令牌写入仓库、命令参数或 Issue。** 工具不创建令牌、不读取登录文件、不写入 GitHub；令牌仅用于 `api.github.com` 的认证请求头，不发送至个人网页、不进入报告。请求不跟随重定向，也不会自动重试。

退出码：`0` 表示公开仓库 PR 完整核验且个人页取得可识别徽章；`1` 表示仍输出了有用快照但存在部分或未知结果；`2` 表示命令参数错误。完整 JSON 含观察时间、状态、分页范围、合并链接和警告。

已实际验证：本机匿名请求遇到 HTTP 403 时保留三个可见徽章、将 PR 数记为未知并返回 `1`；显式认证请求则正确读取 PR #2 的合并记录并返回 `0`。所有自动化测试模拟 HTTP，不会真实发送网络请求。

## 如何使用这个仓库

1. 为真实需求建立 Issue，写明验收标准。
2. 在功能分支实现、补充测试，再提交关联 Issue 的 PR。
3. 检查差异与测试结果，按仓库正常规则合并；不为成就关闭或绕过保护。
4. 在[个人成就页](https://github.com/domidoremi?tab=achievements)核验徽章，不把合并次数直接当成已授予成就。

使用工具遇到问题，可在 [Q&A](https://github.com/domidoremi/github-achievement-lab/discussions/categories/q-a) 提问。请提供 Python 版本、使用的子命令和脱敏后的错误信息，不要附上令牌或私有仓库信息。代码缺陷请提交 [Issue](https://github.com/domidoremi/github-achievement-lab/issues)。

每个 PR 都应解决实际问题。不会为了下一档徽章批量拆分空 PR，也不承诺集齐所有成就。已有的徽章不能计作新获得。

### 练习记录

2026-12-29 UTC 的初始公开页基线为：**Quickdraw、YOLO、Pull Shark（银级，页面标签 x3）**。这些不是本仓库新获得的徽章；当前可见等级也不能证明授予或升级发生的时间。

- [Issue #1](https://github.com/domidoremi/github-achievement-lab/issues/1) → [PR #2](https://github.com/domidoremi/github-achievement-lab/pull/2)：离线目录、计划和测试。四项远端矩阵检查通过后合并，Issue 自动关闭。
- [Issue #3](https://github.com/domidoremi/github-achievement-lab/issues/3) → [PR #4](https://github.com/domidoremi/github-achievement-lab/pull/4)：只读在线核验及其分页、错误、凭据隔离测试。四项远端检查通过后合并，Issue 自动关闭。

复查时使用上面的 `inspect` 命令查看当前状态。合并记录不能证明已获得新徽章或升级。关于如何核验等级，见 [Issue #5](https://github.com/domidoremi/github-achievement-lab/issues/5)。

## 哪些路径需要外部条件

| 路径 | 例子 | 处理方式 |
| --- | --- | --- |
| 可自主练习 | Pull Shark、YOLO、Quickdraw | 做真实改动，不为限时条件制造空 Issue |
| 真实协作 | Pair Extraordinaire、Galaxy Brain | 需要真实共同作者或被接受的有用回答；不冒用身份 |
| 真实受众 | Starstruck | 提供有用项目，等待自然关注；不刷星 |
| 涉及支出 | Public Sponsor | 本轮不执行任何付费赞助 |
| 历史限定 | Arctic Code Vault、Mars 2020 | 无法用现在的新仓库追补历史资格 |

自动化检查使用公开仓库的标准 GitHub-hosted runner，仅运行测试和 CLI 冒烟检查；不发布包、不部署、不调用付费服务。

## 依据与限制

- [GitHub 官方 Profile reference / Earning Achievements](https://docs.github.com/en/account-and-profile/reference/profile-reference#earning-achievements)：自动授予、不公开具体资格条件。
- [GitHub 官方成就可见性设置](https://docs.github.com/en/account-and-profile/how-tos/contribution-settings/manage-visibility-settings-for-private-contributions-and-achievements)：可隐藏成就；公开页未展示不能证明未获得。
- [社区成就汇总](https://github.com/Schweinepriester/github-profile-achievements)：目录中具体数字和触发方式的观察来源，不是 GitHub 官方承诺。

本项目与 GitHub 官方无隶属关系。MIT License。
