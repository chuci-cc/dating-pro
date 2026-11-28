#!/usr/bin/env python3
"""好感度引擎（并入自 dating-sim/scoring）
用法：
  python3 affinity.py --motive sincere --attach anxious --love words \
      --event 赞美 --event 幽默 --event 接情绪 --event 邀约成功 [--night] [--days 3]
  python3 affinity.py --list        # 列出事件与基础分
"""
import json, argparse, sys

EV = {  # 事件 -> (基础分, 对应爱语)
 "赞美": (3, "words"), "幽默": (3, None), "分享": (3, None), "共同兴趣": (4, None),
 "接情绪": (4, "time"), "邀约成功": (6, "touch"), "情绪价值": (5, "time"),
 "惊喜": (5, "gifts"), "记住小事": (5, "service"), "深夜": (3, "time"),
 "松弛": (3, None), "朋友圈": (2, None),
 "敷衍": (-2, None), "查户口": (-3, None), "油腻": (-5, None), "自吹": (-3, None),
 "说教": (-5, None), "逼问": (-6, None), "踩雷": (-10, None), "迟到": (-15, None),
 "黏人": (-3, None), "吃醋": (-3, None), "不自信": (-4, None), "消失不解释": (-2, None),
}
INIT = {"sincere": (55, 65), "curious": (45, 55), "lonely": (40, 55), "friend-push": (30, 45),
        "slow": (35, 50), "network": (45, 55), "challenge": (40, 55), "picky": (30, 45),
        "healing": (25, 40), "forced": (20, 35)}
ATT_MOD = {"secure": 3, "anxious": 0, "avoidant": -5, "fearful": 0}
MOTIVE_MULT = {"sincere": (1.2, 0.8), "curious": (1.0, 1.0), "lonely": (0.8, 1.2),
               "friend-push": (0.8, 1.2), "slow": (0.8, 1.1), "network": (1.0, 1.0),
               "challenge": (1.1, 0.9), "picky": (0.6, 1.4), "healing": (0.7, 1.3),
               "forced": (0.5, 1.5)}
DECAY = [1.0, 0.7, 0.4, 0.2]
TIME_PEN = [(2/24, 0), (6/24, 1), (1, 2.5), (3, 5), (7, 10), (14, 17), (10**9, 25)]

def stage(s):
    if s <= 15: return "拉黑区"
    if s < 40: return "破冰期（20–39）"
    if s < 60: return "日常（40–59）"
    if s < 75: return "互生好感（60–74）"
    if s < 90: return "暧昧（75–89）"
    return "确定关系（90+）"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--motive", default="curious"); ap.add_argument("--attach", default="secure")
    ap.add_argument("--love", default=""); ap.add_argument("--init", type=float)
    ap.add_argument("--event", action="append", default=[]); ap.add_argument("--night", action="store_true")
    ap.add_argument("--days", type=float, default=0, help="距上次聊天过了几天")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for k, (v, l) in EV.items(): print("%-6s %+d%s" % (k, v, ("  爱语:"+l) if l else ""))
        return
    lo, hi = INIT.get(a.motive, (45, 55))
    score = a.init if a.init is not None else (lo + hi) / 2
    score += ATT_MOD.get(a.attach, 0)
    up, dn = MOTIVE_MULT.get(a.motive, (1.0, 1.0))
    log, last, cnt = [], None, 0
    for e in a.event:
        name, _, forced = e.partition("=")
        base, love = EV.get(name, (0, None))
        if base == 0:
            log.append({"事件": name, "说明": "未知事件（用 --list 查）"}); continue
        cnt = cnt + 1 if name == last else 0
        last = name
        mult = DECAY[min(cnt, 3)]
        lm = 2.0 if (love and a.love and love == a.love) else 1.0
        nm = 1.5 if (a.night and base > 0 and love in ("time", "touch")) else 1.0
        mm = up if base > 0 else dn
        d = base * lm * nm * mm * mult
        score += d
        log.append({"事件": name, "基础": base, "爱语×": lm, "深夜×": nm, "难度×": mm, "衰减×": mult,
                    "本次": round(d, 2), "累计": round(score, 1)})
    pen = 0
    if a.days:
        for lim, p in TIME_PEN:
            if a.days <= lim:
                pen = p; break
        score -= pen
    score = max(0.0, min(100.0, score))
    nxt = {"破冰期（20–39）": "用三问三答（22）找共同话题，别急着暧昧",
           "日常（40–59）": "加情绪钩子 + 模糊邀约（03）",
           "互生好感（60–74）": "直接邀约、假定成交，一周内落地一次线下",
           "暧昧（75–89）": "梯度进挪（40）+ 转场（41），升级后必推",
           "确定关系（90+）": "半确认或直接给身份（23）",
           "拉黑区": "低分不等于已拒绝：先核对明确信号；已拒绝/拉黑走 182，未拒绝的冷场走 04"}.get(stage(score), "先补事实，再判断")
    print(json.dumps({"动机": a.motive, "依恋": a.attach, "爱语": a.love or "未指定",
                      "初始": round(score - sum(x.get('本次', 0) for x in log) + pen, 1),
                      "时间惩罚": -pen, "最终好感": round(score, 1), "阶段": stage(score),
                      "明细": log, "下一步": nxt,
                      "提醒": "分数是刻度：掉的每一分都能指到具体动作，别当她的真心话"}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
