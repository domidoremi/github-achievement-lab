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
python -m unittest discover -s tests -v
```

`list` 浏览目录，`show` 查看单项条件和下一步，`plan` 将可执行的中文 Markdown 计划输出到终端。CLI 的标准输出和错误输出统一使用 UTF-8，方便在 Windows 中重定向。目录和计划均可离线使用，不读凭据、不访问网络、不修改 GitHub。只读在线核验将在后续独立 PR 中加入。

## 如何使用这个仓库

1. 为真实需求建立 Issue，写明验收标准。
2. 在功能分支实现、补充测试，再提交关联 Issue 的 PR。
3. 检查差异与测试结果，按仓库正常规则合并；不为成就关闭或绕过保护。
4. 在[个人成就页](https://github.com/domidoremi?tab=achievements)核验徽章，不把合并次数直接当成已授予成就。

本轮 Goal 有限：交付离线目录/计划与只读核验工具，通过两个实质 PR 展示完整流程，然后复查真实结果。不会为了下一档徽章批量拆分空 PR，也不承诺集齐所有成就。已有的徽章不能计作本轮新获得。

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
