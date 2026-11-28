#!/usr/bin/env python3
"""本地路由：用户一句话 → 该读哪篇 reference。关键字加权，无需模型猜。"""
import json, os, sys, argparse, re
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

# 终局信号采用规则化局部语境，不宣称覆盖完整中文语义。
NEGATED_OR_HYPOTHETICAL = (
    "没有拒绝", "没拒绝", "并未拒绝", "没被拒绝", "没有被拒绝",
    "没有拉黑", "没拉黑", "并未拉黑", "没被拉黑", "没有被拉黑",
    "没有删除", "没删除", "并未删除", "没被删除", "没有被删除",
    "没有删我", "没删我", "没把我删", "没有把我删", "没说不合适",
)
TERMINAL_RULES = (
    ("明确拒绝追求", re.compile(r"(?:她|对方|女生|女孩|女神)?[^，。！？；\n]{0,12}(?:明确|直接|清楚)(?:地|的)?(?:说|表示|告知|回复)?[^，。！？；\n]{0,8}(?:拒绝|不喜欢我|对我没感觉|不想(?:和我)?谈恋爱|不想和我在一起)")),
    ("明确拒绝追求", re.compile(r"(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,12}拒绝了?我(?:的)?(?:表白|追求|好感|感情|告白)")),
    ("明确拒绝追求", re.compile(r"(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,8}(?:不喜欢我|对我没感觉|对(?:你|我)没感觉|不想(?:和我)?谈恋爱|不想和我在一起|觉得我们不合适)")),
    ("明确拒绝追求", re.compile(r"(?:她|对方)[^，。！？；\n]{0,8}(?:说|表示)[^，。！？；\n]{0,5}我们不合适")),
    ("明确拒绝追求", re.compile(r"(?:她|对方)[^，。！？；\n]{0,8}(?:明确拒绝|拒绝了?我)(?![^，。！？；\n]{0,4}(?:邀约|邀请|约会|见面|吃饭|电影|咖啡|出去玩|出来))")),
    ("要求停止追求", re.compile(r"别(?:再)?(?:追|纠缠|打扰|烦)(?:我|她了)?|不要再?追(?:我|求我)|别再?找我了")),
    ("要求停止联系", re.compile(r"(?:别再?|不要再?|不要|别)(?:主动)?(?:联系|发消息|发信息|发微信|打扰)(?:我|给我)?|不要再?给我发")),
    ("拉黑", re.compile(r"(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,7}(?:把我|给我)?[^，。！？；\n]{0,4}拉黑|被(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,4}拉黑")),
    ("删除", re.compile(r"(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,7}(?:把我|给我)?[^，。！？；\n]{0,4}(?:删除|删了|删掉)|被(?:她|对方|女生|女孩|女神)[^，。！？；\n]{0,4}(?:删除|删了|删掉)")),
)


USER_INITIATED_BLOCK = re.compile(
    r"(?:我|俺|本人)(?:把)?[^，。！？；\n]{0,5}"
    r"(?:拉黑|删除|删了|删掉)(?:了)?(?:她|对方)"
)
THIRD_PARTY_TERMINAL = re.compile(
    r"(?:我|俺|本人)的?(?:朋友|哥们|兄弟|同事|同学|闺蜜)[^，。！？；\n]*"
    r"(?:被|遭)[^，。！？；\n]*(?:拒绝|拉黑|删除|删了)"
)

def terminal_hits(text):
    """返回用户本人已发生且语境明确的终局信号；拒绝单次邀约不在其中。"""
    # 第三方经历不是用户本人的终局事实，交普通路由处理。
    if THIRD_PARTY_TERMINAL.search(text):
        return []
    hits = []
    for name, pattern in TERMINAL_RULES:
        for match in pattern.finditer(text):
            # 每个候选只看前方短语；另一个子句里的「担心」不会屏蔽已发生事实。
            context = text[max(0, match.start() - 12):match.end()]
            if any(x in context for x in NEGATED_OR_HYPOTHETICAL):
                continue
            if re.search(r"(?:如果|假如|万一|要是|怕|害怕|担心|会不会|如何避免|怎样避免|怎么避免|防止)[^，。！？；\n]*$", context):
                continue
            if USER_INITIATED_BLOCK.search(match.group()):
                continue
            hits.append(name)
    return list(dict.fromkeys(hits))

def is_terminal_text(text):
    return bool(terminal_hits(text))

def terminal_context_excluded(text):
    """供普通路由排除终局文档：分别处理各子句，不影响其他普通路由。"""
    if terminal_hits(text):
        return False
    return (any(x in text for x in NEGATED_OR_HYPOTHETICAL)
            or USER_INITIATED_BLOCK.search(text) is not None
            or THIRD_PARTY_TERMINAL.search(text) is not None
            or bool(re.search(
                r"如果|假如|万一|要是|怕|害怕|担心|会不会|如何避免|怎样避免|怎么避免|防止|拒绝了?我(?:的)?(?:邀约|邀请|约会|见面|吃饭|电影|咖啡|出去玩|出来)", text)))


def terminal_keyword_hit(text, keyword):
    """182 的普通候选也要区分行为主体，不能由用户自己的行为触发。"""
    if USER_INITIATED_BLOCK.search(text):
        return False
    if re.search(r"拒绝了?我(?:的)?(?:邀约|邀请|约会|见面|吃饭|电影|咖啡|出去玩|出来)", text):
        return False
    if THIRD_PARTY_TERMINAL.search(text):
        return False
    return keyword.lower() in text

def score(text, routes, _normed=False):
    text = text.lower()          # 大小写不敏感（Bumble/bumble 同义）
    if _normed:
        text = _norm(text)
    hits = terminal_hits(text) if not _normed else []
    if hits:
        for r in routes:
            if r["file"] == TERMINAL_FILE:
                return [{"file": TERMINAL_FILE, "name": r["name"], "score": None,
                         "priority": 0, "hit": hits, "rule": "terminal"}]
        raise ValueError("终局路由已命中，但 routes.json 未注册 " + TERMINAL_FILE)
    out = []
    nonterminal = terminal_context_excluded(text)
    for r in routes:
        s, hit = 0.0, []
        for kw in r["keywords"]:
            if kw and kw.lower() in text:
                # 非终局语境中不把 182 当普通关键词候选；其他路由保持原行为。
                if r["file"] == TERMINAL_FILE and (nonterminal or not terminal_keyword_hit(text, kw)):
                    continue
                s += len(kw) * 2.0
                hit.append(kw)
        if r["name"].lower() in text and not (r["file"] == TERMINAL_FILE and nonterminal):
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
