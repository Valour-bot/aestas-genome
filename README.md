# Aestas · Skills

[安装、同步、记忆迁移与 MCP 权限](hub/guide.md) · [技能清单](manifest.json) · [变更记录](CHANGELOG.md)

日常交流和学习方法在 companion，工程协作和书签在 skills，试验项在 experiments，独立导师在 learning。external 包含可选第三方组件，需遵守子目录许可证。仓库不分发个人记忆。

一个持续维护的 AI Skills 集合，涵盖学习、工程、软件开发和知识管理。

## 学习 / Learning

| Skill | 版本 | 用途 |
| --- | --- | --- |
| [Adaptive Learning Mentor](learning/adaptive-learning-mentor/SKILL.md) | V1.1 | 个性化教学、概念诊断、实践与交互实验、资料推荐、学习进度评估 |

## 目录约定

每个 Skill 使用独立目录，包含 `SKILL.md`，按需附带 `references/`、`scripts/` 或其他必要资源。后续按学习、工程、开发、知识管理等主题扩充。

## 使用方法

将目标 Skill 的完整目录导入支持 Agent Skills 的环境，或参考其 `SKILL.md` 使用。具体导入方式取决于平台。个人学习记录应独立保存，不提交至公开仓库。


## 交流与复盘 · Companion v1

按需独立安装。学习导师保留原有课程与诊断功能。这里把日常交流、当场学习、事后验证分开，复盘本身不会启动定时任务。

- [knowledge-tree](companion/knowledge-tree/SKILL.md) 受托把对话整理成有出处的知识联系、概念新问题或更新已有知识库时使用。
- [learn-with-me](companion/learn-with-me/SKILL.md) 学习具体题目、程序或概念，尤其想自己反推、做变式或弄清用途时使用。
- [learning-review](companion/learning-review/SKILL.md) 用户要求总结学习风格、比较学习方法，或在已授权周期回顾中评估学习效果时使用。
- [reflect-and-evolve](companion/reflect-and-evolve/SKILL.md) 仅在要求跨任务总结、寻找重复流程或已授权的周期复盘中使用。单次纠错不启动。
- [think-with-me](companion/think-with-me/SKILL.md) 讨论一个观察、意象或猜想，寻找新角度或跨学科联系。单纯报近况时不展开。
- [understand-me](companion/understand-me/SKILL.md) 用户主动要求了解自己、梳理变化或检验自我判断时使用。普通情绪表达不自动分析。

把选中的技能目录复制到个人 skills 目录，先备份同名目录。Python 3.11+ 可运行 `python -B -m unittest discover -s tests -v` 检查本地摘要工具。有关效果的判断保留反例，更新时用相同问题重测。仓库不存个人档案。
