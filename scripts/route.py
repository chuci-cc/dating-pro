#!/usr/bin/env python3
"""本地路由：用户一句话 → 该读哪篇 reference。关键字加权，无需模型猜。"""
import json, os, sys, argparse
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = os.path.join(BASE, "references", "routes.json")

def load():
    with open(CAT, encoding="utf-8") as f:
        return json.load(f)["routes"]

TIER_W = {"primary": 1.0, "supplement": 0.55, "index": 0.2}

TERMINAL_FILE = "references/182-拒绝与拉黑的终局处理.md"
FILLER = str.maketrans("", "", "了的啦呢嘛啊吧呀哦呗么")

def _norm(t):
    """去掉中文语气词，解决「换头像」匹配不上「换了头像」这类问题。"""
    return t.translate(FILLER)

NEGATED_OR_HYPOTHETICAL = (
    "怕", "害怕", "担心", "如果", "假如", "万一", "要是", "会不会",
    "如何避免", "怎样避免", "怎么避免", "防止", "不想被",
    "没有拒绝", "没拒绝", "并未拒绝", "没被拒绝", "没有被拒绝",
    "没有拉黑", "没拉黑", "并未拉黑", "没被拉黑", "没有被拉黑",
    "没有删除", "没删除", "并未删除", "没被删除", "没有被删除",
    "没有删我", "没删我", "没把我删", "没有把我删", "没说不合适",
)

def is_terminal_text(text):
    return bool(terminal_hits(text)) and not any(x in text for x in NEGATED_OR_HYPOTHETICAL)

def terminal_hits(text):
    """只接受明确描述已发生终局的句式；调用方须先排除假设/否定。"""
    explicit = (
        "明确拒绝", "拒绝了我", "拒绝了我的", "她拒绝我", "拒绝我的表白", "拒绝我的追求",
        "她不喜欢我", "对我没感觉", "对你没感觉", "我们不合适",
        "别再联系", "别联系了", "不要联系我", "不要再联系", "不要再发", "别发消息",
        "不要发消息", "不要再打扰", "她把我拉黑", "被她拉黑", "被她删除", "被她删了",
        "把我删了", "把我微信删", "微信被拉黑", "微信被删除", "被删除", "被拉黑",
        "删了我", "删好友", "删除好友", "换小号", "换个号加",
    )
    return [p for p in explicit if p in text]

def score(text, routes, _normed=False):
    text = text.lower()          # 大小写不敏感（Bumble/bumble 同义）
    if _normed:
        text = _norm(text)
    hits = terminal_hits(text) if is_terminal_text(text) and not _normed else []
    if hits:
        for r in routes:
            if r["file"] == TERMINAL_FILE:
                return [{"file": TERMINAL_FILE, "name": r["name"], "score": None,
                         "priority": 0,
                         "hit": hits,
                         "rule": "terminal"}]
        raise ValueError("终局路由已命中，但 routes.json 未注册 " + TERMINAL_FILE)
    out = []
    nonterminal = any(x in text for x in NEGATED_OR_HYPOTHETICAL)
    for r in routes:
        s, hit = 0.0, []
        for kw in r["keywords"]:
            if kw and kw.lower() in text:
                # 假设/否定句不误判终局；其他路由仍按正常关键词工作。
                if nonterminal and r["file"] == TERMINAL_FILE:
                    continue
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
