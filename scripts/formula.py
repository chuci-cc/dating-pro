#!/usr/bin/env python3
"""战态公式（并入自 loveMentor）
1) --action  --ivi X --spe Y --ews Z   → 进攻/拉扯/重置/维持
2) --composite --metrics '{...}'        → 15 维加权 + 需求感惩罚 + 信号档
3) --slope 0.62,0.58,0.51               → 趋势斜率与标签
"""
import json, argparse

W = {"fback": .10, "rlatency": .10, "fback_quality": .10, "qscore_personal": .10, "trend": .10,
     "escore_volatility": .08, "moments": .06, "qscore_functional": .05, "rlatency_context": .05,
     "msg_volume_trend": .05, "latency_trend": .05, "recent": .05, "escore": .05,
     "active_days": .04, "msg_count": .02}
NEG = {"qscore_functional", "recent"}   # 这两项越低越好（内部先取反）

def norm(v, lo=0.0, hi=1.0):
    return max(0.0, min(1.0, (v - lo) / (hi - lo) if hi > lo else 0.0))

def action(ivi, spe, ews):
    lvl = lambda v, hi, mid: "高" if v >= hi else ("中" if v >= mid else "低")
    I, S, E = lvl(ivi, 1.0, 0.5), lvl(spe, 0.8, 0.6), lvl(ews, 0.8, 0.5)
    if E == "低" or ews < 0.3:
        d = "维持（等窗口，不硬推）"
    elif I == "高" and S == "高" and E == "高":
        d = "进攻（约/推进/升级）"
    elif I == "低" and S == "低" and E == "中":
        d = "重置（降温、换频道、重建框架）"
    elif I == "低" and S == "低":
        d = "重置（降温、换频道、重建框架）"
    else:
        d = "拉扯（维持框架、别加码）"
    return {"IVI 意图": ivi, "SPE 势能": spe, "EWS 窗口": ews, "档位": {"IVI": I, "SPE": S, "EWS": E}, "决策": d}

def composite(m):
    total_w = sum(w for k, w in W.items() if k in m)
    if total_w == 0: return {"错误": "没有可用指标"}
    s = 0.0; detail = {}
    for k, w in W.items():
        if k not in m: continue
        v = float(m[k]); v = norm(v)
        if k in NEG: v = 1 - v
        detail[k] = round(v, 2); s += v * w
    raw = s / total_w
    hits = 0
    if float(m.get("msg_ratio", 0)) > 2: hits += 1
    if float(m.get("initiate_rate", 0)) > 0.7: hits += 1
    pen = max(0.4, 1.0 - 0.3 * hits)
    final = raw * pen
    lvl = ("强窗口" if final >= .70 else "中窗口" if final >= .50 else
           "弱窗口" if final >= .30 else "冷淡" if final >= .15 else "无信号")
    return {"原始composite": round(raw, 3), "需求感惩罚": pen, "最终composite": round(final, 3),
            "信号档": lvl, "缺失维度": [k for k in W if k not in m], "明细": detail,
            "下一步": {"强窗口": "可以推进（约/升级）", "中窗口": "继续观察、加情绪钩子",
                     "弱窗口": "换话题/换场景刺激", "冷淡": "重新吸引", "无信号": "考虑重置或换目标"}[lvl]}

def slope(vals):
    pts = [float(v) for v in vals.split(",")]
    if len(pts) < 2: return {"错误": "至少 2 个点"}
    days = [0, -7, -14][:len(pts)]
    n = len(pts)
    mx = sum(days) / n; my = sum(pts) / n
    num = sum((d - mx) * (v - my) for d, v in zip(days, pts))
    den = sum((d - mx) ** 2 for d in days)
    k = num / den if den else 0
    label = "上升（健康）" if k > 0.005 else ("下降（预警）" if k < -0.005 else "平稳")
    return {"点": pts, "斜率": round(k, 4), "趋势": label,
            "读法": "分数低但在上升＝值得继续；分数高但在下降＝正在流失，比低分更危险"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--action", action="store_true"); ap.add_argument("--ivi", type=float)
    ap.add_argument("--spe", type=float); ap.add_argument("--ews", type=float)
    ap.add_argument("--composite", action="store_true"); ap.add_argument("--metrics")
    ap.add_argument("--slope")
    a = ap.parse_args()
    if a.action:
        if None in (a.ivi, a.spe, a.ews): ap.error("--action 需要 --ivi --spe --ews")
        print(json.dumps(action(a.ivi, a.spe, a.ews), ensure_ascii=False, indent=2))
    elif a.composite:
        print(json.dumps(composite(json.loads(a.metrics)), ensure_ascii=False, indent=2))
    elif a.slope:
        print(json.dumps(slope(a.slope), ensure_ascii=False, indent=2))
    else:
        ap.print_help()

if __name__ == "__main__":
    main()
