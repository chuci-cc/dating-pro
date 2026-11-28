#!/usr/bin/env python3
"""本地路由：用户一句话 → 该读哪篇 reference。关键字加权，无需模型猜。"""
import json, os, sys, argparse
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = os.path.join(BASE, "references", "routes.json")

def load():
    return json.load(open(CAT, encoding="utf-8"))["routes"]

TIER_W = {"primary": 1.0, "supplement": 0.55, "index": 0.2}

FILLER = str.maketrans("", "", "了的啦呢嘛啊吧呀哦呗么")

def _norm(t):
    """去掉中文语气词，解决「换头像」匹配不上「换了头像」这类问题。"""
    return t.translate(FILLER)

def score(text, routes, _normed=False):
    text = text.lower()          # 大小写不敏感（Bumble/bumble 同义）
    if _normed:
        text = _norm(text)
    out = []
    for r in routes:
        s, hit = 0.0, []
        for kw in r["keywords"]:
            if kw and kw.lower() in text:
                s += len(kw) * 2.0
                hit.append(kw)
        if r["name"].lower() in text:
            s += 6
        tier = r.get("tier", "primary")
        s *= TIER_W.get(tier, 1.0)
        if s > 0:
            item = {"file": r["file"], "name": r["name"], "score": round(s, 1), "hit": hit}
            if tier != "primary":
                item["tier"] = tier
            if r.get("canonical"):
                item["主篇"] = r["canonical"]
            out.append(item)
    out.sort(key=lambda x: -x["score"])
    if not out and not _normed:
        return score(text, routes, _normed=True)   # 兜底：去语气词再匹配一次
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", help="用户原话")
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    t = " ".join(a.text) if a.text else sys.stdin.read()
    res = score(t, load())
    if not res:
        print(json.dumps({"建议读取": ["references/_index.md"], "原因": "无关键词命中，走总索引"}, ensure_ascii=False, indent=2))
        return
    print(json.dumps({"输入": t.strip()[:60], "建议读取": res[: a.top]}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
