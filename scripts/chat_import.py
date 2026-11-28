#!/usr/bin/env python3
"""通用聊天导出 → JSONL（供 chat_stats / fwti 用）
支持：微信 txt、QQ txt、JSON（list 或 {messages:[]}）、简单 HTML。
用法：python3 chat_import.py --input export.txt --me 我,Me --out chat.jsonl
"""
import sys, os, re, json, argparse, datetime as dt, html as htmlmod, zipfile

PATS = [
    re.compile(r"^\[(\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}(?::\d{2})?)\]\s*([^:：]+)[:：]\s*(.+)$"),
    re.compile(r"^(\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}(?::\d{2})?)\s+([^\s:：]{1,20})\s*[:：]?\s*(.+)$"),
    re.compile(r"^\[(.+?)\]\s*(.+?)\s*说[:：]\s*(.+)$"),
]

# 兜底：无时间戳的「昵称: 内容」（手打聊天记录最常见格式）
PATS_NO_TS = re.compile(r"^([^\s:：]{1,20})\s*[:：]\s*(.+)$")

def ts_of(s, fallback):
    s = s.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return dt.datetime.strptime(s, fmt).timestamp()
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(s).timestamp()
    except Exception:
        return fallback

def parse_text(raw, base):
    out = []
    for i, line in enumerate(raw.splitlines()):
        line = line.strip()
        if not line or line.startswith("==") or len(line) > 2000:
            continue
        m = None
        for p in PATS:
            m = p.match(line)
            if m:
                t, who, txt = m.group(1), m.group(2), m.group(3)
                who = re.sub(r"\s*说$", "", who.strip())          # QQ "昵称 说: xxx"
                who = re.sub(r"\s*(发送|接收)$", "", who).strip()
                out.append({"ts": ts_of(t, base + i), "from": who, "text": txt.strip()})
                break
        else:
            m2 = PATS_NO_TS.match(line)
            if m2:
                who = re.sub(r"\s*说$", "", m2.group(1).strip())
                out.append({"ts": ts_of("", base + i), "from": who, "text": m2.group(2).strip()})
                continue
            # 续行：并入上一条
            if out and len(line) < 300:
                out[-1]["text"] += " " + line
    return out

def parse_json(raw, base):
    try:
        d = json.loads(raw)
    except Exception:
        return []
    rows = d if isinstance(d, list) else (d.get("messages") or d.get("data") or [])
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        t = r.get("ts") or r.get("timestamp") or r.get("time") or r.get("createTime") or base + i
        if isinstance(t, str):
            t = ts_of(t, base + i)
        if isinstance(t, (int, float)) and t > 1e11:
            t = t / 1000.0
        who = r.get("from") or r.get("sender") or r.get("senderName") or r.get("nickname") or r.get("talker") or "?"
        txt = r.get("text") or r.get("content") or r.get("message") or ""
        if txt:
            out.append({"ts": float(t), "from": str(who), "text": str(txt)})
    return out

def read_text(path):
    """编码回退：utf-8-sig → utf-8 → gb18030（Windows 导出常见）"""
    data = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")

def parse_docx(path):
    """DOCX 是 zip：取 word/document.xml，按 <w:p> 分段、<w:t> 取字（纯标准库，无需 python-docx）"""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    except Exception as e:
        print("DOCX 解析失败: %s" % e, file=sys.stderr)
        return ""
    out = []
    for para in re.split(r"</w:p>", xml):
        texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", para, flags=re.S)
        if texts:
            out.append(htmlmod.unescape("".join(texts)))
    return "\n".join(out)

def parse_html(raw, base):
    txt = re.sub(r"<script.*?</script>", "", raw, flags=re.S)
    txt = re.sub(r"<style.*?</style>", "", txt, flags=re.S)
    txt = re.sub(r"<br\s*/?>", "\n", txt, flags=re.I)
    txt = re.sub(r"</(div|p|li|tr)>", "\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return parse_text(htmlmod.unescape(txt), base)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--me", default="me", help="你的昵称，多个用逗号分隔")
    ap.add_argument("--date", help="记录无时间戳时的基准日期 YYYY-MM-DD")
    ap.add_argument("--out", default="-")
    a = ap.parse_args()
    ext0 = os.path.splitext(a.input)[1].lower()
    if ext0 == ".docx":
        raw = parse_docx(a.input)
    else:
        raw = read_text(a.input)
    base = dt.datetime.fromisoformat(a.date).timestamp() if a.date else dt.datetime(2024, 1, 1).timestamp()
    ext = ext0
    if ext in (".json",):
        rows = parse_json(raw, base)
    elif ext in (".html", ".htm"):
        rows = parse_html(raw, base)
    else:
        rows = parse_text(raw, base)
    mine = {x.strip() for x in a.me.split(",") if x.strip()}
    for r in rows:
        r["from"] = "me" if r["from"] in mine else "her"
    rows.sort(key=lambda r: r["ts"])
    lines = [json.dumps({"ts": int(r["ts"]), "from": r["from"], "text": r["text"]}, ensure_ascii=False) for r in rows]
    if a.out == "-":
        print("\n".join(lines))
    else:
        open(a.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        print("导入 %d 条 → %s" % (len(lines), a.out), file=sys.stderr)

if __name__ == "__main__":
    main()
