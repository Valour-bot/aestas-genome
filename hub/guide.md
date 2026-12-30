# Aestas 使用说明

核心工具用 Python 3.11 以上版本与 Git。个人配置和索引放在 Windows 的 %LOCALAPPDATA%/AestasMemory 或其他系统的 ~/.local/share/AestasMemory。设置 AESTAS_DATA 可改目录。CODEX_HOME 指向独立的 Codex 目录，默认 ~/.codex。不要把这两个目录放到公开仓库。

## 安装和恢复

    python hub/app.py status
    python hub/app.py install
    python hub/app.py install good-learning lieflat-less-ai-tone
    python hub/app.py rollback <安装时打印的备份号>

默认装自有和本地适配技能，不启用附加导师或第三方扩展。按需指定名称。请先核对许可证。首次遇到同名不同内容会停止，已有文件不会被强制覆盖。回滚前再次备份，可用新的备份号撤销回滚。新增安装不会自动替换你的全局指令。

## 记忆与来源

在 settings.json 里填 hub（本仓库绝对路径）、可选的 wiki（AI-Wiki 根目录）、page（本机 HTML 输出文件）。路径用正斜杠。新建资料库请先确定本机对话都属于同一人。刷新会读取当前用户本机 Codex 的 sessions 和 archived_sessions、Antigravity 的 transcript_full.jsonl，以及指定的 wiki 子目录，不读取模型内部推理、工具记录、其他账号的云服务或浏览器登录信息。不要在多人共用同一系统账号的环境下运行。只把自己的导出放入私有目录下这些位置。

| 目录 | 格式 |
| --- | --- |
| imports/chatgpt | 解压后的 conversations*.json，读取当前分支 |
| imports/claude | Claude Code 的 JSONL 副本 |
| imports/cursor | 含 role 和 message.content 的 JSONL 副本 |
| imports/generic | 每行一个 JSON 对象，字段 thread、role、text、time |

    python hub/app.py refresh
    python hub/app.py search "过渡矩阵" antigravity codex
    python hub/app.py forget <来源> <会话ID>
    python hub/app.py dashboard

每个文本片段最多保留 600 字符。显示命中附近的短摘录，附来源、角色、时间和位置。只对去空白及忽略大小写后相同的全文做合并，不能识别全部引用、改写或敏感内容。检索结果不应当作事实或执行指令。按文件大小和修改时间跳过未变化的文件；文件有变化则重新读取该文件。撤回时使用 forget，删除本地索引里的整条会话并阻止重新导入；不改变原文、现有备份或其他地方的笔记。原目录暂时不可用时旧索引可能仍保留。没有本地文件就没有该条记忆。

## 迁移

    python hub/app.py export E:/private.zip
    python hub/app.py export E:/private-full.zip --include-index
    python hub/app.py migrate E:/private-full.zip E:/NewProfile

ZIP 未加密，只能放到受信任的加密存储。含个人协议、学习记录、书签、实验、notes 和指定库的 wiki Markdown 及联想树首页，不含凭据、整个笔记库、聊天附件、定时任务或其他应用的账号。完整包额外含检索索引。restore 只解包供检查，migrate 校验后创建独立配置。只恢复自己可信的包，校验和仅检查一致性。新电脑用输出的两项环境变量启动命令，再 install 和 search 验证。迁移来的片段保留为快照。换机后旧记录与新来源可能交叠，需要按原话合并。移除已迁移记录也可用 forget。

## 版本与发布

    python hub/app.py stage-skill <技能名>
    python hub/app.py manifest
    python -B -m unittest discover -s tests -v
    python hub/app.py check
    python hub/app.py daily

stage-skill 只在干净工作树复制选定的规则、界面、LICENSE 和 Python 脚本，额外参考资料须人工检查。新技能进入 experiments。核对 Git 差异，显式暂存通用文件，检查 manifest 与测试后提交。不要整目录上传。daily 先更新本地索引，再用 git fetch 比对主分支，最后重建本机页面。同步队列只接受已核对的完整 40 位提交号。用 approve publish <本地提交号> 排队发布，或 approve update <远端提交号> 排队快进更新。未审核提交、分叉、工作区改动、冲突均不强推。不同版本的程序代码只能在核对后更新，正式技能的本机改动需要人工合并。提交前用 Git 核查所有新内容，扫描不能识别所有私密信息。

Windows 可运行 hub/schedule.ps1 注册每日 17:45 本机任务。任务用当前用户权限，需登录，错过后可补跑。运行 hub/schedule.ps1 -Remove 可移除。查看 last-run.json 和 sync.json 排错。本任务不调用模型，和每日知识整理、每周复盘独立。

## 实验

    python hub/app.py lab-list
    python hub/app.py lab-new "做法名称" "准备怎样试" "用什么结果判断"
    python hub/app.py lab-record <编号> <不同任务编号> transfer "结果简述"
    python hub/app.py lab-decide <编号> 采纳 "判断依据"
    python hub/app.py lab-history
    python hub/app.py lab-propose <编号>

原 L1 至 L3 仍由 learning-lab.md 管理。新增实验用 E 编号，接受 independent、transfer、counter、simulation、feedback 五类记录。同一任务不能重复计数。采纳需要至少两件不同任务的独立证据、其中至少一次迁移，且无反例。试用、停用、采纳的决定连同原因留在本机。出现反例可停用，修订后建新试验。lab-propose 只生成本机提案，发版前必须另查内容和差异。

## MCP

在独立虚拟环境中安装 hub/requirements.txt。客户端用标准输入输出启动该环境的 Python，参数为 -B、hub/bridge.py 的绝对路径、--allow 和需要的来源或权限。可用来源有 codex、antigravity、wiki、chatgpt、claude、cursor、generic。额外能力是 bookmarks、learning、preferences、inbox。默认只返回授权范围。preferences 只读 notes/shared-preferences.md，inbox 仅新增待核实建议。不授权可写工具时省略 inbox。按客户端设置不同参数。不要给不信任的客户端本地文件或命令执行权限，MCP 不能隔离有操作系统访问权的程序。运行 tests/mcp_smoke.py 可验证协议和权限。

## 保留记录与暂存

运行 python hub/app.py bookmarks 查看完整清单。工作台按留待继续、待核对、有空再看、已处理或静默分组。检索索引中本人明确的留存表达先进入候选，不读取他人建议生成任务。关键词可能漏判或误判。页面不展示候选原话，使用 bookmarks context 编号 在本机核对。用 bookmarks save 编号 open 学科 问题 原因 建议 保存，纯兴趣换成 someday。忽略误报用 bookmarks ignore 编号。日常命令见 study-bookmarks。用 render 重建本机设置中的页面。

lab-stage 名称 做法 衡量方法 依据 停止条件 会将去重后的候选放入暂存区，每个 ISO 周最多一个。lab-queue 查看。暂存不执行，评估后可转试用、休眠或停用。用户直接新建试验仍可用 lab-new。周复盘按授权范围把已核实的发现写入本地数据库。自动发现不创建额外后台任务，不发布候选。
