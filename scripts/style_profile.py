#!/usr/bin/env python3
"""她的语言风格谱（并入自 shuixian 的 style/cognition 分析维度）
输入：JSONL（ts, from, text），--me 指定我方
输出：节奏 / 密度 / 情绪表面 / 形式依赖 + 口头禅 + 语气词 + 禁区线索
"""
import json, sys, re, statistics, argparse, datetime as dt
from collections import Counter

PARTICLES = list("吧呢啊呀嘛哦嗯啦咯诶哈嘿唉嗯哪哇噢")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\u2764\u2b50]")
EMO_WORDS = ["难受","难过","累","烦","气","哭","开心","喜欢","想","崩","无语","受不了","焦虑","委屈","害怕"]
STOP = set("我你他她它的了是在有和就不都一也这那很还个上下来去说会要对给让被把着过与及或者但而且所以因为如果就是这么什么怎么没有可以一个我们你们他们自己知道觉得时候现在今天明天昨天".split())

def load(p, me):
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
    return rows, me, next((w for _, w, _ in rows if w != me), "her")

def ngrams(texts, n=(2, 3)):
    c = Counter()
    for t in texts:
        t = re.sub(r"[^\u4e00-\u9fa5]", "", t)
        for k in n:
            for i in range(len(t) - k + 1):
                g = t[i:i + k]
                if g in STOP or any(ch in STOP for ch in g): continue
                c[g] += 1
    return [w for w, v in c.most_common(8) if v >= 2][:5]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True); ap.add_argument("--me", default="me")
    a = ap.parse_args()
    rows, me, her = load(a.input, a.me)
    H = [r for r in rows if r[1] == her]
    if not H: sys.exit("没有对方的消息")
    texts = [r[2] for r in H]
    lens = [len(t) for t in texts]
    med = statistics.median(lens); mean = round(statistics.mean(lens), 1)
    sd = round(statistics.pstdev(lens), 1) if len(lens) > 1 else 0
    q = sum(1 for t in texts if "?" in t or "？" in t) / len(texts)
    ex = sum(1 for t in texts if "!" in t or "！" in t) / len(texts)
    tilde = sum(1 for t in texts if "~" in t or "～" in t) / len(texts)
    ell = sum(1 for t in texts if "…" in t or "..." in t) / len(texts)
    emo = sum(1 for t in texts if EMOJI.search(t)) / len(texts)
    par = Counter(ch for t in texts for ch in t if ch in PARTICLES)
    part_top = [f"{k}×{v}" for k, v in par.most_common(5)]
    burst = sum(1 for i in range(1, len(H)) if H[i][0] - H[i - 1][0] < 120) / max(len(H) - 1, 1)
    latin = sum(1 for t in texts if re.search(r"[a-zA-Z]{2,}", t)) / len(texts)

    pace = "快" if med <= 8 and burst < 0.3 else ("碎" if burst >= 0.3 else "中")
    density = "惜字" if med <= 6 else ("正常" if med <= 18 else "话痨")
    emo_word = sum(1 for t in texts if any(w in t for w in EMO_WORDS)) / len(texts)
    surface = "外露" if ((ex + tilde + emo) / 3 > 0.15 or emo_word > 0.2) else "内敛"
    form = "表情依赖" if emo > 0.3 else ("文字型" if latin < 0.2 else "混用")

    out = {
        "样本": {"她": len(texts), "句长中位": med, "均值": mean, "波动": sd,
                 "短句率": round(sum(1 for l in lens if l <= 6) / len(lens), 2),
                 "长句率": round(sum(1 for l in lens if l >= 30) / len(lens), 2)},
        "节奏": pace, "密度": density, "情绪表面": surface, "形式": form,
        "标点": {"疑问率": round(q, 2), "感叹率": round(ex, 2), "波浪号率": round(tilde, 2), "省略号率": round(ell, 2)},
        "表情使用率": round(emo, 2), "情绪词率": round(emo_word, 2), "连发率": round(burst, 2),
        "语气词": part_top or "无",
        "口头禅候选": ngrams(texts) or "样本不足",
        "用法": "把「口头禅/语气词」写进 profile，回话时模仿她的节奏而不是复制她的词"
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
