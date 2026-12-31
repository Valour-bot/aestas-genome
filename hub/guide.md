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

stage-skill 只在干净工作树复制选定的规则、界面、LICENSE 和 Python 脚本，额外参考资料须人工检查。新技能进入 experiments。核对 Git 差异，显式暂存通用文件，检查 manifest 与测试后提交。不要整目录上传。手动执行 daily 会比对远端、刷新索引并重建本机页面。同步队列只接受已核对的完整 40 位提交号。用 approve publish <本地提交号> 排队发布，或 approve update <远端提交号> 排队快进更新。未审核提交、分叉、工作区改动、冲突均不强推。不同版本的程序代码只能在核对后更新，正式技能的本机改动需要人工合并。提交前用 Git 核查所有新内容，扫描不能识别所有私密信息。

Windows 可运行 hub/schedule.ps1 注册每日 17:45 本机任务。任务用当前用户权限，需登录，错过后可补跑。运行 hub/schedule.ps1 -Remove 可移除。查看 last-run.json 和 sync.json 排错。本任务不调用云端模型，和每日知识整理、每周复盘独立。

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

## 无需打开 AI 客户端的本机巡检

在已核对过的仓库执行 python hub/monitor.py scan 建立基线，再执行 python hub/monitor.py install-hooks 。使用 hub/live.ps1 时请停用旧的 Aestas Skill Watch 任务。旧脚本 hub/watch.ps1 只供未使用常驻监听的电脑选用。原来的每日索引任务仍单独运行。未开机期间无法实时运行。巡检只读个人技能内的常用文本和代码文件，跳过隐藏目录、链接和二进制文件。变化会保存私有 ZIP 和检查历史，不主动清理，需留意磁盘空间。无需 GitHub 就能建立本机快照。

仓库提交前自动运行隐私规则、清单校验、单元测试和空白检查。只在已逐项审阅、允许公开的提交正文单独写一行 Aestas-Public: yes，提交后会排队。也可运行 python hub/app.py approve publish <完整提交号>，然后 python hub/maintenance.py。只接受干净 main 上紧随 origin/main 的单个普通提交。断网保留队列，分叉或有本机冲突时人工核对，不强推。私有变更不会自动复制进仓库。检查结果见工作台的版本页，队列位于私有目录 publish-head。钩子只在安装它的本地仓库生效。

## 本机检索

默认无需模型。可在 Python 3.14 环境安装 numpy、onnxruntime 和 tokenizers，再运行 python hub/app.py model-setup 下载并核验固定版本的 Xenova/bge-small-zh-v1.5 量化文件。首次下载联网，检索在本机完成。每天 refresh 增量更新向量，手动重算缺失项用 index。MCP 使用的解释器也需安装依赖。search 混合关键词、向量和已有 Wiki 链接，search-terms 只用关键词，search-exact 只查原句。命令后跟引号包围的问题和可选来源。发生模型错误时自动退回关键词。相似内容可能无关，依据以返回的原文和出处为准。forget 会同步删除不再引用的向量，旧备份另行管理。

## 方法对照

先用 lab-stage 暂存，lab-decide ID 试用 理由 启动。每个场景内使用难度相近的不同任务，交替安排新旧顺序，按实际投入秒数和自报费力程度（1 到 5）登记。下例仅作模拟。

    python hub/app.py lab-sample ID 练习 组1 A 题1 pass 90 3 simulation
    python hub/app.py lab-sample ID 练习 组1 B 题2 pass 75 2 simulation
    python hub/app.py lab-compare ID

真实记录用 real，失败用 fail。A 为原方法，B 为新方法。任务名不可重复。模拟、未配齐组均不贡献差值。每个场景至少两组完整对照，B 全对、平均时间和费力程度不增加且至少一项改善，另有两条独立任务证据（至少一次迁移），无反例，才允许 lab-decide ID 条件采纳 练习。条件只限写明的场景。门槛是试行规则，不能证明因果。反例会取消资格并提示检查，60 天无活动建议休眠。程序不会自行修改正式技能。lab-history 保留决策和样本。旧记录没有真实用时或反馈时保留空白。

## 跨客户端共享

Windows 上在私有数据目录的 sdk 虚拟环境安装 hub/requirements.txt，备份原有配置后运行 python hub/portable.py setup。它保留现有服务，在 ~/.gemini/config/mcp_config.json 登记独立的 aestas_memory。只授权 Codex 和反重力检索、查看学习状态和书签。原文片段会进入发起查询的客户端及其模型上下文。共享前请确认来源和目标可信。索引和私人台账不进仓库。客户端可能要求本人确认工具调用，旧会话可能需要新开窗口。

全局规则按需引导调用。适配已安装且与发行清单一致的技能。回忆、书签、试验和复盘使用平台专用规则。备考、成稿检查与个人协作附带配套脚本，分发过程不运行这些脚本。常驻监听在技能变化或每小时补查时运行 update，修改前备份到私有目录 backups/portable，目标被手改、删除或源文件与清单不一致会报冲突。手动复查可运行 python hub/portable.py update。仅将被采纳的做法作为方法提供给客户端，条件采纳还要核对使用范围与反例。规则无法强制模型每次调用。

每日索引只更新发生变化的文件。用 python hub/digest.py day 或 week 为各自的整理任务选取材料。每次最多三个窗口，各两条用户片段，每条最多 220 字，兼顾两个来源，跳过引用、测试与已处理指纹。首次 day 回看 24 小时，以后最多回补 7 天，week 看 7 天。只抽样，未覆盖全部记录。成功处理后执行 python hub/digest.py ack day <批次号> 或 ack week，失败不确认。确认记录只保存指纹。日、周任务由使用者另行配置，配置不会随着公开仓库分发。

验证时在反重力新会话的第一条输入开头放 [AESTAS-CHECK]，整条会话不进入索引。刷新索引后用 sdk 环境运行 python hub/verify_cross.py <测试会话完整编号>，核验两端只读查询、技能读取、工具发起和测试排除。工具发起不证明返回成功，仍需核对实际答案与原始记录。

## 低延迟同步和唤起

Windows 用户可在完成备份后运行 hub/live.ps1，登录时及每十分钟尝试启动 Aestas Live Memory，任务计划程序会跳过重复实例。首次可手动启动该任务。停用时先停止它，再运行 hub/live.ps1 -Remove。目录变动后等待 5 秒合并写入，连续写入约 14 秒开始处理。程序每小时补查，监听 Codex 活跃与归档会话、反重力本机记录和个人技能。客户端未落盘、休眠、模型冷启动、目录不可用或数据库繁忙都会增加延迟。记忆索引只处理变动文件，追加写入时校验旧字节前缀，仅解析新行。前缀不同、截断、无完整换行时重新读取。解析失败滚回上一版。live.json 和工作台显示上一批结果，不保证进程此刻在线。Git 发布仍须独立核准。

新技能先进入发行清单并安装，基础 Markdown 可自动适配；依赖平台路径、私有状态或额外程序时需检查适配结果。额外脚本只分发明确支持的部分。编辑过的目标会保留并标为冲突。只在用户需要时使用平台提供的权限。

运行 python hub/cue.py install 可登记两端全局提示钩子，已存在的其他钩子保留。Codex 需要用户自行在设置中审阅信任。反重力只在首轮调用前从本会话末尾解析提问，Codex 直接读取本轮输入。只输出固定的技能提示，不把私人记录写进规则或强行放入上下文。提示不代替工具权限。卸载时移除反重力配置中的 aestas-cue 以及 Codex UserPromptSubmit 下指向 cue.py 的那一项即可。客户端可能需要重新打开会话。分类是启发式判断，未命中时可直接点名技能。

## 后台负载与资源监控

推荐保留 Aestas Live Memory 和 Aestas Local Index。前者在目录变化时只扫描对应来源，文件元数据未变时复用技能校验值，每小时完整核对。每十分钟的计划触发只负责在进程退出后重新启动，已有进程运行时跳过。监听进程每分钟检查少量队列及状态文件的修改时间，不启动 Git 查询空队列。新队列先留出 45 秒供显式发布流程使用。失败后按 1、2、4 分钟等间隔延长至一小时，保留授权限制，不强推。Windows Git 子进程不创建控制台。工作台按本地提交号缓存最近提交，页面内容变动时合并刷新。每日任务仍做索引、检查和页面快照，只有存在排队提交才联网同步。需要主动确认远端时执行 python hub/app.py daily。

监听和只读接口分别按需启动本地模型子进程，空闲 900 秒后退出，下一次冷启动会较慢。监听、索引与筛选都在本机完成。命令行搜索独立退出。工作台资源监控显示最近快照，内存是当时的工作集，CPU 是监听主进程在采样间隔内占整机逻辑 CPU 总时间的比例。不含独立客户端和模型的 CPU。安装 psutil 才能采样内存。统计按本机日期重置。没有数据变动时页面不会随时钟刷新。

日、周任务入口先运行 digest.py day 或 week。对重复确认和无内容片段提前过滤，同一窗口优先选取不同角度的片段，只对已有向量进行相似度比较。run 为 false 时结束，不需 ack。周任务也检查笔记和学习台账的最近修改。此机制减少传给模型的内容，不能免除定时任务被唤起的用量。

### 可选的自动发布

仅在专门存放公开内容的工作区启用。在 AestasMemory 数据目录设置 public-repo.json，指定 enabled 为 true、root 为仓库绝对路径、origin 为固定远端地址、delay 为稳定等待秒数（至少 60）。定期串行运行 python -B -X utf8 hub/auto_public.py。暂停时把 enabled 改为 false，已入队任务仍走原流程。

程序只处理 main 上连续两次内容一致的改动，检查文件范围、敏感内容、清单、测试和提交快照，再按完整提交号入队并比对远端。可处理正式技能正文和界面配置、常规程序、测试与清单。新建文件仅允许正式技能正文、界面配置及符合命名的测试。涉及发布程序、访问控制、未知路径、删除、已暂存改动或分叉时留待核对。状态见 auto-public.json。自动检测无法判断所有文字的含义，个人内容请放在仓库外。
