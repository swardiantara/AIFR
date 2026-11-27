"""Fixed keyword battery used to find evidence for R1-R15 in a platform's archived documents.

The same patterns are run for every platform, so the search effort is identical; the
patterns listed here are what the 'searched' column of coding.csv refers to.

usage: python -I scripts/search_battery.py PLATFORM TIER [CRITERIA, e.g. R1,R2] [WIDTH] [HITS]
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EN = {
    "R1": r"export|download (your|my) (data|information|chat)|copy of (your|the) (personal )?data|data portability|right (of|to) access",
    "R2": r"(export|download)[^.]{0,150}(archiv\w*|shared|project\w*|upload\w*|attach\w*|file\w*|image\w*|media)|(archiv\w*|shared|project\w*|upload\w*|attach\w*|image\w*)[^.]{0,100}(export|download)",
    "R3": r"timestamp|time ?zone|\bUTC\b",
    "R4": r"which model|model (name|version|used|identifier)",
    "R5": r"\bedit(ed|s)? (a |your )?(message|prompt)|regenerat\w*|branch\w*",
    "R6": r"memor(y|ies)|tool (call|use)|web search|code (execution|interpreter)|connector\w*|plugin\w*|agent mode",
    "R7": r"\bJSON\b|\bCSV\b|\bHTML\b|schema|file format|machine-readable|structured",
    "R8": r"hash|checksum|digital signature|tamper|integrity of|link (will )?expire\w*|encrypt\w* (the )?(export|download|file)",
    "R9": r"\b\d+[- ](days?|months?|years?)\b|retain\w*|retention",
    "R10": r"delet\w*[^.]{0,120}(within|after|days|backup|permanent)|backup",
    "R11": r"train\w*|improve (our|the) model|opt[- ]?out",
    "R12": r"de-?identif\w*|anonymi[sz]\w*|pseudonym\w*|disassociat\w*",
    "R13": r"audit log|compliance api|admin console|activity log",
    "R14": r"law enforcement|legal process|subpoena|warrant|court order|government (request|agenc)",
    "R15": r"transparency report|government requests? (for|report)|requests for user (data|information)",
}
ZH = {
    "R1": r"导出|下载|复制|副本|可携带|转移",
    "R2": r"(导出|下载)[^。]{0,80}(归档|分享|项目|上传|附件|文件|图片)",
    "R3": r"时间戳|时区",
    "R4": r"模型(名称|版本)",
    "R5": r"编辑|重新生成",
    "R6": r"记忆|工具|联网搜索|代码",
    "R7": r"JSON|CSV|格式",
    "R8": r"哈希|校验|签名|完整性",
    "R9": r"保存期限|存储期限|保留|\d+\s*(天|日|个月|年)",
    "R10": r"删除|注销|备份",
    "R11": r"训练|优化模型|改进模型|关闭",
    "R12": r"去标识化|匿名化",
    "R13": r"审计|日志|管理员",
    "R14": r"执法|司法机关|公安|法律程序|调取",
    "R15": r"透明度报告",
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    plat, tier = sys.argv[1], sys.argv[2]
    crit = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else list(EN)
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 140
    mx = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    docs = [d for d in csv.DictReader((ROOT / "data/documents.csv").open(encoding="utf-8"))
            if d["platform"] == plat and (tier == "all" or d["tier"] == tier)
            and "OLDER VERSION" not in d["notes"]]
    texts = {d["doc_id"]: re.sub(r"\s+", " ", (ROOT / (d["local_path"] + ".txt")).read_text(encoding="utf-8"))
             for d in docs}
    for c in crit:
        print(f"################ {c}")
        for d in docs:
            pat = ZH[c] if d["language"] == "zh" else EN[c]
            t = texts[d["doc_id"]]
            hits = list(re.finditer(pat, t, re.I))
            if not hits:
                continue
            print(f"--- {d['doc_id']} [{d['doc_type']}] ({len(hits)} hits)")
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
