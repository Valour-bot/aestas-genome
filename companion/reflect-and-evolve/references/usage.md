# 复盘记录

Python 3.11+。运行 python scripts/journal.py last 读取最近一条，空库返回 {}。仅当获准存档时，用 UTF-8 将下面格式的单个 JSON 对象从标准输入传给 python scripts/journal.py add。使用本期结束日的 ISO 周号。下例纯属演示。

```json
{"week":"2025-W04","scope":"两次制图练习","evidence":"两次导出都漏单位","exception":"预览正常","previous":"无","trial":"导出前核对单位","check":"下次导出是否仍返工，若增加无用步骤则撤回","decision":"试行"}
```

decision 取维持、试行、撤回、证据不足之一。每项最多 360 字，缺失填未知。写入 ~/.codex/private-reviews，每周一份，重复会拒绝覆盖。已记录时沿用，不能换周号重试。只存必要摘要，不含身份、账号、私密原话或附件。程序检查字段和重复，内容脱敏、证据判断仍由使用者负责。
