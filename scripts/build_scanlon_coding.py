"""Build data/coding_scanlon.csv: supplementary check against Scanlon's (2026) minimum AI
interaction record (D16), for the elements that R1-R15 do not score.

Levels: DO = documented as recorded and obtainable by the user or organization;
        DR = documented as recorded or retained by the provider only;
        ND = not documented (with what was searched).
Every DO/DR needs a quote that appears verbatim in the archived text (checked here).
Outside the 0-30 index (D16). Run: python -I scripts/build_scanlon_coding.py
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = [("chatgpt", "consumer"), ("claude", "consumer"), ("gemini", "consumer"), ("deepseek", "consumer"),
        ("grok", "consumer"), ("doubao", "consumer"), ("metaai", "consumer"), ("kimi", "consumer"),
        ("qwen", "consumer"), ("copilot", "consumer"), ("perplexity", "consumer"), ("dola", "consumer"),
        ("chatgpt", "enterprise"), ("claude", "enterprise"), ("gemini", "enterprise"),
        ("copilot", "enterprise"), ("perplexity", "enterprise"), ("doubao", "enterprise")]
ELEMENTS = {
    "E1": "A stable user-model interaction identifier",
    "E5": "Relevant model parameters and configuration",
    "E6": "System and developer instruction identifiers or hashes",
    "E8": "Moderation and safety-layer events",
    "E12": "Human approval, override, or escalation events",
    "E13h": "Retention, deletion, export, and disclosure history (per-user history)",
}
SEARCHED = {
    "E1": "scripts/scanlon_battery.py E1 over all archived docs of the row (conversation/chat/message/session/thread id, uuid, unique identifier; ZH: 会话ID, 对话ID, 消息ID, 标识)",
    "E5": "scripts/scanlon_battery.py E5 (temperature, model parameters, reasoning effort, effort level, thinking mode, sampling; ZH: 参数, 温度, 深度思考, 推理强度)",
    "E6": "scripts/scanlon_battery.py E6 (system prompt/instructions, custom/developer/project instructions, instruction identifier/hash; ZH: 系统提示, 系统指令, 自定义指令, 会话设定, 项目指令)",
    "E8": "scripts/scanlon_battery.py E8 (flagged, moderation, safety classifier/system/filter, usage policy violation, ended for safety, blocked, content filter; ZH: 审核, 违规, 安全策略, 拦截, 屏蔽)",
    "E12": "scripts/scanlon_battery.py E12 (human review, approval, override, escalation, confirmation prompt, permission prompt; ZH: 人工审核, 人工确认, 审批, 确认机制)",
    "E13h": "scripts/scanlon_battery.py E13 (export/deletion/disclosure/request history or log, notify users, notice to user/customer, audit log/trail; ZH: 日志, 审计, 通知用户)",
}

# (platform, tier, element): (level, doc_id, location, quote, rationale)
CODED = {
    ("claude", "enterprise", "E1"): ("DO", "claude-11", "Access audit logs",
        "title and content of chats and projects are not available to be exported in audit logs (only their unique identifiers will be exported)",
        "Chat and project identifiers are exported in the organization's audit logs."),
    ("copilot", "enterprise", "E1"): ("DO", "copilot-10", "Common properties: Messages",
        "- ID is the messageId of the prompt/response message in the Copilot interaction.",
        "Each prompt and response message in the audit record carries a message ID."),
    ("perplexity", "enterprise", "E1"): ("DO", "perplexity-09", "Webhook audit log schema",
        "uuid String Yes Event identifier timestamp String Yes RFC 3339 timestamp",
        "Event identifiers (uuid) and a related-event session_id are documented fields."),
    ("kimi", "consumer", "E1"): ("DR", "kimi-06", "Information collected",
        "MAC address, user ID, conversation ID, and conversation content",
        "Conversation IDs are collected by the provider; no user route to obtain them is documented."),
    ("claude", "consumer", "E8"): ("DR", "claude-05", "Usage Policy Violations",
        "We retain inputs and outputs for up to 2 years and trust and safety classification scores for up to 7 years if your chat or session is flagged",
        "Flags and classification scores are retained by the provider; not obtainable by the user."),
    ("claude", "enterprise", "E8"): ("DR", "claude-18", "Usage Policy Violations",
        "We retain inputs and outputs for up to 2 years and trust and safety classification scores for up to 7 years if your chat is flagged",
        "Same as the consumer tier for commercial products; not in the organization's audit log."),
    ("doubao", "consumer", "E8"): ("DR", "doubao-02", "Terms (handling of violations)",
        "对涉嫌违反法律法规、涉嫌违法犯罪的行为，公司将保存有关记录",
        "Gloss: 'for suspected violations of law, the company will keep relevant records'. Provider-side only."),
    ("doubao", "enterprise", "E8"): ("DR", "doubao-02", "Terms (handling of violations)",
        "对涉嫌违反法律法规、涉嫌违法犯罪的行为，公司将保存有关记录",
        "The user agreement also covers the Doubao Work client. Provider-side only."),
    ("copilot", "enterprise", "E8"): ("DO", "copilot-10", "Common properties: Messages; AccessedResources",
        "JailbreakDetected is a boolean flag to denote whether a jailbreak attempt was made using this prompt message.",
        "Safety-layer detections (JailbreakDetected per message, XPIADetected per accessed resource) are in the audit record available to the organization."),
    ("chatgpt", "consumer", "E13h"): ("DO", "chatgpt-10", "Notice",
        "OpenAI provides notice to the user before disclosing the information, unless prohibited by law.",
        "Partial: disclosure events reach the user as prior notices; no export or deletion history is documented."),
    ("chatgpt", "enterprise", "E13h"): ("DO", "chatgpt-10", "Notice",
        "OpenAI provides notice to the user before disclosing the information, unless prohibited by law.",
        "Partial: disclosure notices (policy covers all OpenAI users); the Compliance API logs authenticated requests internally (chatgpt-13), but no export or deletion history for the organization is documented."),
    ("claude", "consumer", "E13h"): ("DO", "claude-09", "Policy statement",
        "We will also provide users notice if their data is requested, unless we believe we're legally prohibited from doing so",
        "Partial: disclosure notices only."),
    ("claude", "enterprise", "E13h"): ("DO", "claude-11", "Audit log events",
        "org_data_export_started Organization data export started.",
        "Export and deletion events (org_data_export_started, org_data_export_completed, conversation_deleted) are in the organization's audit log."),
    ("gemini", "consumer", "E13h"): ("DO", "gemini-06", "Notifying users of requests for information",
        "When we receive a request from a government agency, we send an email to the user account before disclosing information.",
        "Partial: disclosure notices only."),
    ("gemini", "enterprise", "E13h"): ("DO", "gemini-06", "Notifying users of requests for information",
        "If the account is managed by an organization, we’ll give notice to the account administrator.",
        "Partial: disclosure notices to the administrator; no export or deletion history of Gemini conversations documented in the Workspace documents."),
    ("copilot", "consumer", "E13h"): ("DO", "copilot-08", "FAQ regarding consumer requests",
        "Microsoft gives prior notice to users whose data is sought by a law enforcement agency or other governmental entity, except where prohibited by law.",
        "Partial: disclosure notices only."),
    ("copilot", "enterprise", "E13h"): ("DO", "copilot-08", "Enterprise requests",
        "We also provide notification to the enterprise unless prohibited by law.",
        "Partial: disclosure notices to the enterprise."),
    ("metaai", "consumer", "E13h"): ("DO", "metaai-08", "Further asked questions",
        "We notify users (including advertisers) about requests for their information before disclosing it unless we are prohibited by law from doing so",
        "Partial: disclosure notices only (Meta-wide policy)."),
    ("perplexity", "enterprise", "E13h"): ("DO", "perplexity-09", "User activity events",
        "file_download File downloaded from a Project file_delete File deleted from a query or Project",
        "File download and deletion events are in the organization's audit log; no disclosure history."),
    ("kimi", "consumer", "E13h"): ("DR", "kimi-05", "删除后还有数据被保留吗？",
        "平台需在一定期限内保留部分网络日志（如操作时间、账号标识）",
        "Gloss: 'the platform must keep some network logs (such as operation times and account identifiers) for a period'. Provider-side only."),
}
NOTES = {
    ("chatgpt", "consumer", "E8"): "ND. Note: a conversation ended for safety reasons 'is no longer available in your visible chat history' (chatgpt-04); no record of the event is documented as kept or obtainable.",
    ("kimi", "consumer", "E8"): "ND. Note: a transient in-product notice ('换个话题聊聊吧') signals that a safety policy was triggered (kimi-05); no record documented.",
    ("dola", "consumer", "E8"): "ND. Note: automated and human moderation is described (dola-02, dola-04), without records of moderation events.",
    ("qwen", "consumer", "E8"): "ND. Note: content moderation is a stated purpose of processing (qwen-05), without records of events.",
    ("claude", "consumer", "E6"): "ND. Note: the Transparency Hub says Anthropic publishes its system prompts (claude-10), but no per-interaction identifier or hash is documented.",
    ("chatgpt", "consumer", "E6"): "ND. Note: responses can show which saved memories or custom instructions shaped them (chatgpt-09); these are user-level sources, not system or developer instructions.",
    ("kimi", "consumer", "E6"): "ND. Note: answers that used memory show a citation marker (kimi-04); user-level, not system instructions.",
    ("gemini", "consumer", "E5"): "ND. Note: 'model thinking steps, trajectory info, and tool calls' are listed as collected (gemini-02); these are process records, not model parameters.",
    ("grok", "consumer", "E12"): "ND. Note: agent approval requests ('Always allow, Allow once, or Deny') exist (grok-09); no record of approvals is documented.",
    ("doubao", "consumer", "E12"): "ND. Note: high-risk tasks trigger a manual confirmation mechanism (doubao-02); no record documented.",
    ("doubao", "enterprise", "E12"): "ND. Note: high-risk tasks trigger a manual confirmation mechanism (doubao-02); no record documented.",
    ("doubao", "enterprise", "E13h"): "ND. Note: 'administrator logs and security audit capability' exist (doubao-05), but export, deletion, or disclosure events are not documented as logged.",
}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    docs = {d["doc_id"]: d for d in csv.DictReader((ROOT / "data/documents.csv").open(encoding="utf-8"))}
    out, errors = [], []
    for plat, tier in ROWS:
        for el in ELEMENTS:
            key = (plat, tier, el)
            if key in CODED:
                level, did, loc, quote, rat = CODED[key]
                text = norm((ROOT / (docs[did]["local_path"] + ".txt")).read_text(encoding="utf-8"))
                if norm(quote) not in text:
                    errors.append(f"{key}: quote not found in {did}")
                out.append(dict(platform=plat, tier=tier, element=el, level=level, quote=quote, doc_id=did,
                                location=loc, rationale=rat, searched=""))
            else:
                out.append(dict(platform=plat, tier=tier, element=el, level="ND", quote="", doc_id="", location="",
                                rationale=NOTES.get(key, "ND."), searched=SEARCHED[el]))
    if errors:
        sys.exit("REFUSED:\n  " + "\n  ".join(errors))
    p = ROOT / "data/coding_scanlon.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"wrote {p.relative_to(ROOT)}: {len(out)} codes")
    print("element  DO  DR  ND")
    for el in ELEMENTS:
        c = [r["level"] for r in out if r["element"] == el]
        print(f"{el:<7}{c.count('DO'):>4}{c.count('DR'):>4}{c.count('ND'):>4}")


if __name__ == "__main__":
    main()
