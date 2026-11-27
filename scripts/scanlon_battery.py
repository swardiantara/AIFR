"""Fixed keyword battery for the supplementary check against Scanlon's (2026) minimum
AI interaction record (D16). Same procedure as search_battery.py, for elements that R1-R15
do not score: E1, E5, E6, E8, E12, and the history part of E13.

usage: python -I scripts/scanlon_battery.py ELEMENT [WIDTH] [HITS] [PLATFORM,...]
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN = {
    "E1": r"conversation[ _]id|chat[ _]id|message[ _]id|session[ _]id|thread[ _]id|interaction id|\buuid\b|unique identifier",
    "E5": r"temperature|model parameters?|reasoning effort|effort level|thinking (mode|level|steps)|sampling|configuration of the model",
    "E6": r"system prompt|system instructions?|custom instructions?|developer instructions?|project instructions?|instruction (identifier|hash)",
    "E8": r"flagged|moderation|safety (classifier|system|filter|layer)|usage policy violation|ended for safety|blocked|content filter",
    "E12": r"human review|reviewed by (human|people)|approv\w+|override|escalat\w+|confirm(ation)? (before|prompt)|permission (prompt|bypass)",
    "E13": r"(export|deletion|download|disclosure|request)s? (history|log)|notify (you|users|the user)|notice to (the )?(user|account|customer)|notif\w+ (users|you) (of|about|before)|logged for security|audit (log|trail)",
}
ZH = {
    "E1": r"会话\s?ID|对话\s?ID|消息\s?ID|标识",
    "E5": r"参数|温度|深度思考|推理强度",
    "E6": r"系统提示|系统指令|自定义指令|会话设定|项目指令",
    "E8": r"审核|违规|安全策略|拦截|屏蔽",
    "E12": r"人工审核|人工确认|审批|确认机制",
    "E13": r"日志|审计|通知(你|您|用户)",
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    el = sys.argv[1]
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 110
    mx = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    plats = sys.argv[4].split(",") if len(sys.argv) > 4 else None
    docs = [d for d in csv.DictReader((ROOT / "data/documents.csv").open(encoding="utf-8"))
            if "OLDER" not in d["notes"] and (plats is None or d["platform"] in plats)]
    for d in docs:
        t = re.sub(r"\s+", " ", (ROOT / (d["local_path"] + ".txt")).read_text(encoding="utf-8"))
        t = t.split('{"docsConfig')[0]  # drop help-centre JSON payloads
        pat = ZH[el] if d["language"] == "zh" else EN[el]
        hits = list(re.finditer(pat, t, re.I))
        if not hits:
            continue
        print(f"--- {d['doc_id']} [{d['tier']}/{d['doc_type']}] ({len(hits)})")
        last, n = -10**9, 0
        for m in hits:
            if m.start() - last < 2 * w:
                continue
            last = m.start()
            print("   ..." + t[max(0, m.start() - w):m.end() + w] + "...")
            n += 1
            if n >= mx:
                break


if __name__ == "__main__":
    main()
