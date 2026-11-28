#!/usr/bin/env python3
"""兴趣分/阶段判定：确定性打分，argparserv1 见 SKILL.md"""
import json, argparse

LEN = {"long": 0, "mid": 1, "short": 2, "single": 3}

def cold_score(d):
    s = min(float(d.get("gap_h", 24)) / 24.0, 3) * 8
    s += LEN.get(str(d.get("len", "mid")), 1) * 6
    s += 0 if d.get("initiates") else 8
    s += 6 * min(int(d.get("soft_refuse", 0)), 2)
    s += 14 if d.get("explicit_refuse") else 0
    s += 10 if d.get("channel_closed") else 0
    return max(0.0, min(100.0, s))

def trend(d):
    if float(d.get("gap_h", 24)) > 12 or int(d.get("soft_refuse", 0)) > 0:
        return "下降 ↓"
    return "上升 ↑" if d.get("initiates") else "持平 →"

def plan(d, cold):
    p = []
    if cold < 35:
        p.append("正常推进：直接邀约/升级，不需要降温")
    elif cold < 60:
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
    stage = "吸引/平淡" if i <= 3 else ("暧昧" if i <= 6 else "恋爱/推进期")
    print(json.dumps({"冷度": round(c, 1), "兴趣分": "%d 成" % i, "趋势": trend(d),
                      "阶段建议": stage, "打法": plan(d, c), "输入": d},
                     ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
