#!/usr/bin/env python3
"""社交场四维（并入自 astrbot love_formula 的 Simp/Vibe/Ick/Nostalgia）
S 投入（纯爱值） V 被反馈（存在感） I 尴尬（败犬值） N 积累（白月光）
默认单人私聊版；--group 时按多说话人归一。
"""
import json, sys, re, argparse, statistics, datetime as dt
from collections import Counter

RECALL = ["撤回", "算了当我没说", "当我没问", "说错了", "打错了"]

def load(p):
    rows = []
    for ln in open(p, encoding="utf-8", errors="ignore"):
        ln = ln.strip()
        if not ln: continue
        try: d = json.loads(ln)
        except Exception: continue
        t = d.get("ts") or d.get("time") or 0
        if isinstance(t, str):
            try: t = dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
            except Exception: continue
        if isinstance(t, (int, float)) and t > 1e11: t = t / 1000.0
        rows.append((float(t), str(d.get("from") or d.get("sender") or "?"), str(d.get("text") or d.get("content") or "")))
    rows.sort()
    return rows

def clamp(x): return round(max(0.0, min(100.0, x)), 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True); ap.add_argument("--me", default="me"); ap.add_argument("--group", action="store_true")
    a = ap.parse_args()
    rows = load(a.input)
    if len(rows) < 5: sys.exit("消息太少（<5）")
    me = a.me
    others = [w for _, w, _ in rows if w != me]
    her = Counter(others).most_common(1)[0][0] if others else "her"

    # 会话切分
    sess, cur = [], [rows[0]]
    for r in rows[1:]:
        if r[0] - cur[-1][0] > 1800: sess.append(cur); cur = [r]
        else: cur.append(r)
    sess.append(cur)
    start_me = sum(1 for s in sess if s[0][1] == me)
    start_her = len(sess) - start_me

    mine = [r for r in rows if r[1] == me]
    hers = [r for r in rows if r[1] == her]
    share = len(mine) / len(rows)

    # S 投入：我方占比 + 我方开场占比
    S = clamp((share * 55) + ((start_me / max(len(sess), 1)) * 45))

    # V 被反馈：她回应率（她消息/我消息）+ 她主动开场占比
    resp = len(hers) / max(len(mine), 1)
    V = clamp(min(resp, 1.5) / 1.5 * 65 + (start_her / max(len(sess), 1)) * 35)

    # I 尴尬：撤回/改口 + 长连发 + 复读
    recall = sum(1 for t in (r[2] for r in mine) if any(k in t for k in RECALL))
    burst = 0; run = 1
    for i in range(1, len(rows)):
        if rows[i][1] == rows[i-1][1] == me: run += 1
        else: run = 1
        if run == 4: burst += 1
    rep = sum(v - 1 for v in Counter(r[2] for r in mine).values() if v > 1)
    nm = max(len(mine), 1)
    I = clamp(min(recall / nm * 300, 40) + min(burst / max(len(rows), 1) * 200, 30) + min(rep / nm * 250, 30))

    # N 积累：活跃天数占比 + 会话数/天（破冰）
    days = {}
    for t, w, _ in rows:
        days.setdefault(dt.datetime.fromtimestamp(t).date(), set()).add(w)
    span = (max(days) - min(days)).days + 1
    both = sum(1 for d, s in days.items() if len(s) > 1)
    N = clamp((both / max(span, 1)) * 55 + min(len(sess) / max(span, 1), 3) / 3 * 45)

    if S > 65 and V < 40: arche = "纯爱战神（高投入低回报）"
    elif V > 70 and S < 40: arche = "现充达人（低投入高反馈）"
    elif V > 70 and N > 65: arche = "白月光/顶级偶像（被偏爱且有积累）"
    elif I > 45 and V > 50: arche = "遗憾败犬（有魅力但掉分行为多）"
    elif S < 30 and V < 30: arche = "背景板 NPC（存在感低）"
    else: arche = "正常波动（没有明显标签）"

    tips = []
    if S > 65: tips.append("降 S：把 3 条连发合成 1 条，主动次数减 1/3，留缺口")
    if V < 40: tips.append("升 V：多给'她被需要'的场景（请教/借力/共同任务），而不是继续输出")
    if I > 30: tips.append("去 I：不撤回、不改口、不复读；发前读一遍，错字就认")
    if N < 40: tips.append("增 N：固定一个每周的仪式（同一时间做同一件事），别每天随机出现")
    if not tips: tips.append("四维均衡，保持节奏即可")

    print(json.dumps({
        "口径": "群聊" if a.group else "私聊", "对象": her, "样本": len(rows), "天数": span, "会话数": len(sess),
        "四维": {"S投入": S, "V被反馈": V, "I尴尬": I, "N积累": N},
        "人设": arche,
        "明细": {"我方占比": round(share, 2), "她回应率": round(resp, 2), "我方开场": start_me, "她开场": start_her,
                 "撤回/改口": recall, "长连发": burst, "复读": rep, "双人活跃天数": both},
        "调法": tips,
        "提醒": "N 的'昨日累积'需要跨天喂数据才准；单次运行只反映这批样本"
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
