#!/usr/bin/env python3
"""聊天截图 → JSONL（供 chat_stats.py 使用）。
两种输入：
  --tsv file.tsv     已有 tesseract TSV（可离线/先OCR后解析）
  --image a.png ...  直接 OCR（需要 tesseract + chi_sim，缺失会明确报错）
气泡判定：按行中心 x 与画面宽度比较，左=her 右=me；连续同侧合并为一条消息。
"""
import sys, os, json, re, argparse, subprocess, datetime as dt

def run_tesseract(img, lang="chi_sim", psm=6):
    if not (os.system("command -v tesseract >/dev/null 2>&1") == 0):
        sys.exit("缺少 tesseract。安装：apt-get install -y tesseract-ocr tesseract-ocr-chi-sim")
    p = subprocess.run(["tesseract", img, "stdout", "-l", lang, "--psm", str(psm), "tsv"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit("tesseract 失败: " + (p.stderr or "").strip()[:300])
    return p.stdout

def parse_tsv(text):
    lines = {}
    for ln in text.splitlines():
        f = ln.split("\t")
        if len(f) < 12 or not f[0].isdigit():
            continue
        level = f[0]
        if level != "5":
            continue
        key = (f[1], f[2], f[3], f[4])          # page,block,par,line
        try:
            left, top, w, h, conf = int(f[6]), int(f[7]), int(f[8]), int(f[9]), float(f[10])
        except ValueError:
            continue
        word = f[11].strip()
        if not word or conf < 30:
            continue
        e = lines.setdefault(key, {"left": left, "right": left + w, "top": top, "words": []})
        e["left"] = min(e["left"], left); e["right"] = max(e["right"], left + w)
        e["top"] = min(e["top"], top); e["words"].append(word)
    return [{**v, "text": "".join(v["words"])} for _, v in sorted(lines.items(), key=lambda kv: kv[1]["top"])]

def classify(lst, width=None):
    width = width or max((e["right"] for e in lst), default=1000)
    out, side = [], None
    for e in lst:
        cx = (e["left"] + e["right"]) / 2.0
        if cx < width * 0.45:
            s = "her"
        elif cx > width * 0.55:
            s = "me"
        else:
            s = side or "her"
        side = s
        out.append((s, e))
    return out, width

def merge(items, gap_px=8):
    msgs = []
    for s, e in items:
        if msgs and msgs[-1]["from"] == s and abs(e["top"] - msgs[-1]["_top"]) <= gap_px * 6:
            msgs[-1]["text"] += e["text"]; msgs[-1]["_top"] = e["top"]
        else:
            msgs.append({"from": s, "text": e["text"], "_top": e["top"]})
    return msgs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tsv"); ap.add_argument("--image", nargs="*", default=[])
    ap.add_argument("--lang", default="chi_sim"); ap.add_argument("--psm", type=int, default=6)
    ap.add_argument("--image-width", type=int); ap.add_argument("--date", default=None,
                    help="截图无时间时用这个基准日期，例如 2024-11-01")
    ap.add_argument("--out", default="-")
    a = ap.parse_args()
    if not a.tsv and not a.image:
        sys.exit("需要 --tsv 或 --image")

    blocks = []
    if a.tsv:
        blocks.append(open(a.tsv, encoding="utf-8", errors="ignore").read())
    for img in a.image:
        blocks.append(run_tesseract(img, a.lang, a.psm))

    all_msgs = []
    for b in blocks:
        lst = parse_tsv(b)
        if not lst:
            continue
        items, _ = classify(lst, a.image_width)
        all_msgs += merge(items)

    base = dt.datetime.fromisoformat(a.date) if a.date else dt.datetime.now().replace(hour=20, minute=0, second=0, microsecond=0)
    for i, m in enumerate(all_msgs):
        ts = int((base + dt.timedelta(minutes=2 * i)).timestamp())
        m2 = {"ts": ts, "from": m["from"], "text": m["text"]}
        m.pop("_top", None)
        out_line = json.dumps(m2, ensure_ascii=False)
        if a.out == "-":
            print(out_line)
        else:
            pass
        all_msgs[i] = out_line
    if a.out != "-":
        open(a.out, "w", encoding="utf-8").write("\n".join(all_msgs) + "\n")
        print("写出 %d 条 → %s" % (len(all_msgs), a.out), file=sys.stderr)

if __name__ == "__main__":
    main()
