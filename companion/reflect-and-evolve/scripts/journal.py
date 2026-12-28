"""One validated local JSON summary per ISO week. No network or transcript reader."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path.home() / ".codex" / "private-reviews"
FIELDS = {"week", "scope", "evidence", "exception", "previous", "trial", "check", "decision"}


def save(row, root=ROOT):
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("unexpected fields")
    if any(type(v) is not str or not v.strip() or len(v)>360 for v in row.values()):
        raise ValueError("only short non-empty summaries")
    week = row["week"]
    if "%04d-W%02d" % date.fromisoformat(week+"-1").isocalendar()[:2] != week:
        raise ValueError("ISO week required")
    if row["decision"] not in ("维持", "试行", "撤回", "证据不足"):
        raise ValueError("invalid decision")
    if row["decision"] == "试行" and any(row[k].strip() in ("无","未知","待定") for k in ("trial","check","evidence")):
        raise ValueError("trial needs evidence and check")
    root.mkdir(parents=True, exist_ok=True)
    path = root / (week+".json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(row, stream, ensure_ascii=False, indent=2)
    return path


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "last":
        files = sorted(ROOT.glob("????-W??.json"))
        print(files[-1].read_text(encoding="utf-8") if files else "{}")
    elif len(sys.argv) == 2 and sys.argv[1] == "add":
        print(save(json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))))
    else:
        raise SystemExit("journal.py last | add (UTF-8 JSON stdin)")
