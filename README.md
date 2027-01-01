# Aestas Genome

**Inherit the method. Keep the memories your own.**

**换一个 AI，还能沿用我们一起摸索出来的做事方法吗？**

Aestas Genome 把这些方法写成可以单独带走的 AI 技能。你可以取走一份讲题方法、一套排查错误的步骤，或一种整理知识的方式，交给另一个支持 Agent Skills 的助手。

[挑一个技能](#从一件具体的事开始) · [安装与迁移](hub/guide.md) · [完整清单](manifest.json) · [更新记录](CHANGELOG.md)

## 为什么叫 Genome

Genome 意为「基因组」。在这个项目里，每个技能都记录了一种可以传下去的做法。你可以挑选、组合，也可以根据下一次实践的结果改写它。

### 学习时，换个问法

[learn-with-me](companion/learn-with-me/SKILL.md) 的两次修改，分别讲了[怎样分清容易混用的术语](https://github.com/Valour-bot/aestas-genome/commit/bf18b21f21c31d26584dac1ab3d70f4709be7984)和[怎样根据学习目标选例子](https://github.com/Valour-bot/aestas-genome/commit/8d7fd2ec7d55a0e017a29dbaeb1bc2db1ed12bcc)。

这会怎样改变一次讲解？假设你已经算出通解 $x=su+tv$，其中 $u,v$ 线性无关。只换一下问法，就能看清两个概念。

| 题目问什么 | 答卷上写什么 |
| --- | --- |
| 这个解空间的一组基是什么？ | 写出两个向量 $u,v$。 |
| 这个解在这组基下的坐标是什么？ | 按基的顺序写出系数列 $(s,t)^{T}$。 |

### 写代码时，留下一条能重跑的测试

假设网络超时后，客户端重试了一次，收件箱里就多出一条重复消息。[correct](skills/correct/SKILL.md) 会引导你把故障缩成两个可以反复运行的测试。

| 送入收件箱的消息 | 预期结果 |
| --- | --- |
| 同一条消息重试，消息 ID 相同 | 只保留一条 |
| 用户主动发了两次相同内容，消息 ID 不同 | 两条都保留 |

先在旧版本上复现重复入库，再修复。第二个测试能抓住一种看似有效的错误改法——只按消息内容去重，连用户有意重复发送的消息也删掉了。

这两个例子有一个共同点。只改变一个条件，就能看出原先容易忽略的区别。另一个助手可以沿用这种方法，无需读过最初的对话，也不需要拿到真实消息。

**让方法得以传承，让记忆仍属于自己。**

## 从一件具体的事开始

| 你想做什么 | 可以先读 |
| --- | --- |
| 自己推一道题，或系统地学一门课 | [learn-with-me](companion/learn-with-me/SKILL.md) · [Adaptive Learning Mentor](learning/adaptive-learning-mentor/SKILL.md) |
| 推敲一个想法，看看有没有反例 | [think-with-me](companion/think-with-me/SKILL.md) · [understand-me](companion/understand-me/SKILL.md) |
| 把零散讨论整理成有出处的知识联系 | [knowledge-tree](companion/knowledge-tree/SKILL.md) |
| 接上上次没想完的问题 | [study-bookmarks](skills/study-bookmarks/SKILL.md) · [recall](skills/recall/SKILL.md) |
| 复现一个反复出现的错误，补上能重跑的检查 | [correct](skills/correct/SKILL.md) |
| 回看一次工作，或比较几次学习的实际效果 | [reflect](skills/reflect/SKILL.md) · [learning-review](companion/learning-review/SKILL.md) |
| 从多次协作中找出值得保留的做法，写成技能 | [reflect-and-evolve](companion/reflect-and-evolve/SKILL.md) · [automate-me](skills/automate-me/SKILL.md) |

## 试一个技能

选一个目录，先读其中的 `SKILL.md`。将完整目录复制到客户端的技能目录，保留随附的脚本和参考资料。遇到同名目录，先备份再比较。

例如，装好 `learn-with-me` 后，可以试试下面这句话。

> 我总把基和坐标写反。用同一道小题，只换问法，让我自己判断答卷上该写什么。先别给答案。

换一道题，看看自己能不能独立写出第一行。能否做到这一点，比助手是否复述了技能里的话更值得检查。

## 使用本地工具

使用 Codex 的本地安装工具需要 Python 3.11 或更高版本及 Git。在仓库根目录执行以下命令，先查看状态，再安装一个技能。

```bash
python hub/app.py status
python hub/app.py install learn-with-me
```

不同客户端对技能和脚本的支持有差异。检索历史、读取书签等能力还需要配置本地数据源与权限。安装技能不会自动带来原使用者的记忆。详见[安装、回滚、记忆迁移与 MCP 权限](hub/guide.md)。

[实验目录](experiments/) 存放仍在试验的做法。[第三方扩展](external/) 可按需选用，请先查阅各目录的许可条款。修改本地工具后，可运行 `python -B -m unittest discover -s tests -v` 检查。

*Sapere aude.*
