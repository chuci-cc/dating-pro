#!/usr/bin/env python3
"""兴趣分/阶段判定：确定性打分，argparserv1 见 SKILL.md"""
import json, argparse

LEN = {"long": 0, "mid": 1, "short": 2, "single": 3}

def cold_score(d):
    g = float(d.get("gap_h", 24))
    if g <= 6:    sg = g / 6 * 4
    elif g <= 24: sg = 4 + (g - 6) / 18 * 16
    else:         sg = 20 + min((g - 24) / 24, 2) * 8
    s = sg
    s += LEN.get(str(d.get("len", "mid")), 1) * 5
    s += 0 if d.get("initiates") else 8
    s += 9 * min(int(d.get("soft_refuse", 0)), 2)
    s += 14 if d.get("explicit_refuse") else 0
    s += 10 if d.get("channel_closed") else 0
    return max(0.0, min(100.0, s))

def trend(d):
    if float(d.get("gap_h", 24)) > 12 or int(d.get("soft_refuse", 0)) > 0:
        return "下降 ↓"
    return "上升 ↑" if d.get("initiates") else "持平 →"

def plan(d, cold):
    p = []
    dropping = float(d.get("gap_h", 24)) > 12 or int(d.get("soft_refuse", 0)) > 0
    if cold < 35 and not dropping:
        p.append("正常推进：直接邀约/升级，不需要降温")
    elif cold < 60 or dropping:
        p += ["降频抽离 1 周", "换话题类型：外部事件 / 共同任务 / 她的兴趣"]
    else:
        p += ["停主动 7-14 天制造缺口", "换由头重启（见 04-冷信号与破局.md）"]
    if d.get("explicit_refuse"):
        p.append("同频道不再追问，冷却 3-4 周后用中立由头重启")
    if d.get("channel_closed"):
        p.append("换入口：第三方引荐或线下公共场合，按陌生人开场")
    if d.get("competitor"):
        p.append("降级为高价值朋友位：慢烧、不表态、守在场")
    return p

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True, help='示例: {"gap_h":30,"len":"short","initiates":false}')
    d = json.loads(ap.parse_args().json)
    c = cold_score(d)
    i = max(0, min(10, round((100 - c) / 10)))
    stage = ("吸引/平淡" if i <= 3 else "暧昧" if i <= 5 else "升温" if i <= 7 else "恋爱/推进期")
    warn = []
    if trend(d) == "下降 ↓" and "正常推进" in plan(d, c)[0]:
        warn.append("趋势下降但打法正常推进：以趋势为准")
    if float(d.get("gap_h", 0)) >= 24 and i >= 6:
        warn.append("%s 小时未回却给 %d 成：以实际行为为准，分数仅供参考" % (d.get("gap_h"), i))
    out = {"冷度": round(c, 1), "兴趣分": "%d 成" % i, "趋势": trend(d), "阶段建议": stage, "打法": plan(d, c)}
    if warn: out["一致性警告"] = warn
    out["输入"] = d
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
