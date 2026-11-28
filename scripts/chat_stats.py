#!/usr/bin/env python3
"""聊天统计（自包含）：JSONL -> 确定性指标。字段兼容 ts/time + from/sender/role + text/content。"""
import json, sys, argparse, statistics, re, datetime as dt
from collections import defaultdict

SOFT = ["忙", "看情况", "下次", "再说", "改天", "有空"]
HARD = ["别发了", "别再发", "不想聊", "不想谈", "不合适", "拉黑", "别联系"]
EMO = ["哈哈", "笑死", "烦", "累", "难过", "开心", "气", "怕", "喜欢", "想", "烦死", "无语"]

def load(p):
    rows = []
    with open(p, encoding="utf-8", errors="ignore") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            t = d.get("ts") or d.get("time") or d.get("timestamp") or 0
            if isinstance(t, str):
                try:
                    t = dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
                except Exception:
                    continue
            if t > 1e11:
                t = t / 1000.0
            who = str(d.get("from") or d.get("sender") or d.get("role") or "?")
            txt = str(d.get("text") or d.get("content") or "")
            rows.append((float(t), who, txt))
    rows.sort(key=lambda r: r[0])
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--me", default="me", help="哪一方是用户")
    ap.add_argument("--session-gap-min", type=int, default=30)
    a = ap.parse_args()
    rows = load(a.input)
    if not rows:
        print(json.dumps({"error": "无可解析消息"}, ensure_ascii=False))
        return
    me = a.me
    others = list(dict.fromkeys(w for _, w, _ in rows if w != me))
    her = others[0] if others else None
    gap = a.session_gap_min * 60

    # 会话（用于统计"谁先开口"）
    sessions, cur = [], [rows[0]]
    for r in rows[1:]:
        if r[0] - cur[-1][0] > gap:
            sessions.append(cur); cur = [r]
        else:
            cur.append(r)
    sessions.append(cur)
    start_by_me = sum(1 for s in sessions if s[0][1] == me)
    start_by_her = len(sessions) - start_by_me

    # 回复延迟（同会话内交替）。多方发言不能塞进固定的 me/her 两键。
    lat = defaultdict(list)
    other_lat = []
    for s in sessions:
        for i in range(1, len(s)):
            if s[i][1] != s[i-1][1]:
                delay = s[i][0] - s[i-1][0]
                lat[s[i][1]].append(delay)
                if s[i][1] != me:
                    other_lat.append(delay)

    def med(x):
        return round(statistics.median(x) / 60.0, 1) if x else None

    n_me = sum(1 for r in rows if r[1] == me)
    n_her = len(rows) - n_me
    len_me = statistics.mean([len(r[2]) for r in rows if r[1] == me]) if n_me else 0
    len_her = statistics.mean([len(r[2]) for r in rows if r[1] != me]) if n_her else 0

    # 连续单向天数
    days = {}
    for t, w, _ in rows:
        days.setdefault(dt.datetime.fromtimestamp(t).date(), set()).add(w)
    streak = best = 0
    for d in sorted(days):
        if days[d] == {me}:
            streak += 1; best = max(best, streak)
        else:
            streak = 0

    her_txt = [r[2] for r in rows if r[1] != me]
    soft = sum(1 for x in her_txt if any(k in x for k in SOFT))
    hard = sum(1 for x in her_txt if any(k in x for k in HARD))
    emo = sum(1 for x in her_txt if any(k in x for k in EMO))

    share = n_me / len(rows)
    symmetry = round(max(0.0, min(10.0, 10 - abs(share - 0.5) * 20 - (0 if start_by_her else 2))), 1)

    out = {
        "消息数": len(rows), "我": n_me, "她": n_her,
        "对方人数": len(others),
        "统计口径": "多方会话：她及其余旧字段为所有非 me 参与人的聚合；个人指标见分身份中位回复" if len(others) > 1 else "双人对话",
        "参与人": {w: sum(1 for r in rows if r[1] == w) for w in [me] + others},
        "我的消息占比": round(share, 2),
        "会话数": len(sessions), "她先开口": start_by_her, "我先开口": start_by_me,
        "她中位回复(分钟)": med(other_lat), "我中位回复(分钟)": med(lat[me]),
        "分身份中位回复(分钟)": {w: med(lat[w]) for w in [me] + others},
        "平均字数_我": round(len_me, 1), "平均字数_她": round(len_her, 1),
        "她软拒词命中": soft, "她硬拒词命中": hard, "她情绪词命中": emo,
        "最长单向天数": best,
        "对称性分(0-10)": symmetry,
        "首条": dt.datetime.fromtimestamp(rows[0][0]).strftime("%Y-%m-%d"),
        "末条": dt.datetime.fromtimestamp(rows[-1][0]).strftime("%Y-%m-%d"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
