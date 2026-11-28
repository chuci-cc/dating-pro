#!/usr/bin/env python3
"""六维配对兼容度（并入自 love-skill 算法）
输入：JSON {A:{...}, B:{...}}，字段见 --help 或 21-配对兼容度.md
输出：0-100 总分 + 六维明细 + 红旗（=要提前补的作业）+ 最弱三维补法
"""
import json, sys, argparse

LOVE = ["words", "time", "gifts", "service", "touch"]

def mbti_score(a, b):
    if not a or not b or len(a) < 4 or len(b) < 4:
        return None
    A, B = a.upper(), b.upper()
    axes = [(0, 0.20, 10, 5), (1, 0.30, 10, 6), (2, 0.25, 10, 7), (3, 0.25, 10, 6)]
    diffs = 0; s = 0.0
    for i, w, same, diff in axes:
        if A[i] == B[i]:
            s += same * w
        else:
            s += diff * w; diffs += 1
    if diffs >= 2:
        s += 3          # 互补潜力加成
    return min(15.0, round(s, 2))

def love_score(a, b):
    pa = (a or [None, None])[0]; sa = (a or [None, None])[1] if len(a or []) > 1 else None
    pb = (b or [None, None])[0]; sb = (b or [None, None])[1] if len(b or []) > 1 else None
    if not pa or not pb: return None
    if pa == pb: return 10.0
    if pa == sb or sa == pb: return 8.0
    if sa and sa == sb: return 6.0
    return 3.0

def comm_score(ca, cb):
    if not ca or not cb: return None
    rank = {"daily": 3, "weekly": 2, "monthly": 1, "rare": 0}
    fa, fb = rank.get(ca.get("freq", "weekly"), 2), rank.get(cb.get("freq", "weekly"), 2)
    d = abs(fa - fb)
    freq = 9.0 if d == 0 else (5.0 if d == 1 else 2.0)
    depth = 9.0 if ca.get("depth") == cb.get("depth") else 5.0
    style = 9.0 if ca.get("style") == cb.get("style") else 4.0
    cf = {ca.get("conflict"), cb.get("conflict")}
    if cf == {"collab"}: conflict = 10.0
    elif "collab" in cf: conflict = 7.0
    elif {"confront", "avoid"} <= cf or cf == {"confront"}: conflict = 3.0
    else: conflict = 5.0
    return round(freq * 0.3 + depth * 0.3 + style * 0.2 + conflict * 0.2, 2)

def values_score(va, vb):
    if not va or not vb: return None
    w = {"goal": 0.25, "money": 0.20, "family": 0.20, "lifestyle": 0.20, "belief": 0.15}
    s = 0.0; detail = {}
    for k, wt in w.items():
        diff = abs(float(va.get(k, 0)) - float(vb.get(k, 0))) / 2.0   # 0..1，输入为 -1..1
        sc = (1 - diff) * 10
        detail[k] = round(sc, 1); s += sc * wt
    return round(s, 2), detail

ATT = {"secure": 0, "anxious": 1, "avoidant": 2, "fearful": 3}
MAT = [[10, 8, 8, 5],
       [8, 5, 2, 0],
       [8, 2, 4, 0],
       [5, 0, 0, 2]]

def emotion_score(a, b, ca, cb):
    if not a or not b: return None
    A, B = ATT.get(a, 0), ATT.get(b, 0)
    att = MAT[A][B]
    if ca and cb:
        same = sum(1 for k in ("style", "conflict") if ca.get(k) == cb.get(k))
        expr = 9.0 if same == 2 else (7.0 if same == 1 else 4.0)
    else:
        expr = 6.0
    return round(att * 0.5 + expr * 0.5, 2)

def potential_score(p):
    if not p: return 5.0
    m = {"learn": {"both": 3, "one": 1, "none": -2},
         "conflict_skill": {"both": 3, "one": 1, "none": -2},
         "awareness": {"both": 2, "one": 1, "none": 0},
         "growth": {"both": 2, "one": 1, "none": 0},
         "depth": {"both": 2, "one": 1, "none": 0}}
    s = 5.0
    for k, table in m.items():
        s += table.get(p.get(k, "none"), 0)
    return max(0.0, min(10.0, round(s, 2)))

def main():
    ap = argparse.ArgumentParser(description="六维配对兼容度")
    ap.add_argument("--json", required=True, help='{"A":{...},"B":{...}}')
    ap.add_argument("--file", help="从文件读 JSON")
    a = ap.parse_args()
    d = json.load(open(a.file, encoding="utf-8")) if a.file else json.loads(a.json)
    if not isinstance(d, dict):
        print(json.dumps({"错误": "输入必须是 JSON 对象，形如 {\"A\":{...},\"B\":{...}}"}, ensure_ascii=False)); return
    # 兼容大小写 A/a、B/b
    A = d.get("A") if d.get("A") is not None else d.get("a") or {}
    B = d.get("B") if d.get("B") is not None else d.get("b") or {}
    if not A and not B:
        print(json.dumps({"错误": "未找到 A / B 两个对象。正确格式：{\"A\":{\"mbti\":\"INTJ\",...},\"B\":{\"mbti\":\"ENFP\",...}}",
                          "支持的字段": ["mbti", "love_lang", "comm{freq,depth,style,conflict}", "values", "attach", "potential"]},
                         ensure_ascii=False, indent=2)); return

    m = mbti_score(A.get("mbti"), B.get("mbti"))
    l = love_score(A.get("love_lang"), B.get("love_lang"))
    c = comm_score(A.get("comm"), B.get("comm"))
    v = values_score(A.get("values"), B.get("values"))
    e = emotion_score(A.get("attach"), B.get("attach"), A.get("comm"), B.get("comm"))
    p = potential_score(A.get("potential") or B.get("potential"))

    dims = {"MBTI": m, "爱语": l, "沟通": c, "价值观": (v[0] if v else None), "情感": e, "潜力": p}
    wts = {"MBTI": 0.15, "爱语": 0.20, "沟通": 0.20, "价值观": 0.20, "情感": 0.15, "潜力": 0.10}
    have = {k: val for k, val in dims.items() if val is not None}
    if len(have) < 2:
        total = None          # 单维或零维：不给总分，避免「缺数据算成 50 分」
    else:
        total = round(sum(have[k] * wts[k] for k in have) / sum(wts[k] for k in have) * 10, 1)

    flags = []
    aa, ab = A.get("attach"), B.get("attach")
    if {aa, ab} == {"anxious", "avoidant"}:
        flags.append("依恋冲突（焦虑×回避）：追-逃循环 → 先约定'追的人不追问、逃的人 24h 内回话'")
    fa = (A.get("comm") or {}).get("freq"); fb = (B.get("comm") or {}).get("freq")
    if fa and fb and {fa, fb} & {"daily"} and {fa, fb} & {"monthly", "rare"}:
        flags.append("沟通频率差 >50%：把'多久联系一次'写成明确数字，别靠感觉")
    if v and min(v[1].values()) < 3:
        worst = min(v[1], key=v[1].get)
        flags.append(f"价值观硬分歧（{worst}）：列底线与可让项，谈一次比拖一年便宜")
    ca = (A.get("comm") or {}).get("conflict"); cb = (B.get("comm") or {}).get("conflict")
    if {ca, cb} == {"confront", "avoid"}:
        flags.append("冲突方式相反（对抗×回避）：定'吵架规则'——不隔夜、不翻旧账、一次只谈一件")
    if any(x in ("anxious", "avoidant", "fearful") for x in (aa, ab)) and p < 6:
        flags.append("不安全依恋 + 成长意愿不足：先各自做'情绪自管'，再谈长期")

    weak = sorted(have, key=lambda k: have[k])[:3]
    fix = {
        "MBTI": "差异大的轴（S-N / J-P）用'先对齐事实再谈感受'的方式沟通",
        "爱语": "各自说出最喜欢被对待的 2 种方式，写进日常动作清单",
        "沟通": "定频率、定深度话题时间（每周一次深聊）、定冲突规则",
        "价值观": "把 5 个领域各写'底线 / 可让'两栏，交换看",
        "情感": "用'观察→感受→需求→请求'四步表达（NVC），先练一周",
        "潜力": "设 90 天共同目标（一起做成一件事），看承诺兑现率",
    }
    grade = ("数据不足" if total is None else ("高" if total >= 75 else ("中" if total >= 55 else "低")))
    out = {"总分": total, "等级": grade, "可评估维度数": len(have),
           "六维": dims, "未评估维度": [k for k, val in dims.items() if val is None],
           "红旗": flags or "无",
           "最脆弱三维": [{"维度": k, "分": have[k], "补法": fix[k]} for k in weak],
           "提醒": "分数只说明'哪些作业要提前做'，不构成劝退；缺失维度按现有维度加权计算"}
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
