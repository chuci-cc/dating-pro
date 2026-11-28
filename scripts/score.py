#!/usr/bin/env python3
"""确定性冷信号评估：未知不伪造，终局优先，分支互斥。"""
import json, argparse

LEN = {"long": 0, "mid": 1, "short": 2, "single": 3}
FIELDS = ("gap_h", "len", "initiates", "soft_refuse", "explicit_refuse", "channel_closed", "competitor")
BOOL_FIELDS = ("initiates", "explicit_refuse", "channel_closed", "competitor")


def validate(d):
    """拒绝非法输入，不把未知值静默变成行为证据。"""
    if not isinstance(d, dict):
        raise ValueError("输入必须是 JSON 对象")
    if "gap_h" in d:
        if isinstance(d["gap_h"], bool) or not isinstance(d["gap_h"], (int, float)):
            raise ValueError("gap_h 必须是非负有限数字")
        if not (-float("inf") < float(d["gap_h"]) < float("inf")) or d["gap_h"] < 0:
            raise ValueError("gap_h 必须是非负有限数字")
    if "len" in d and d["len"] not in LEN:
        raise ValueError("len 必须是 long / mid / short / single")
    if "soft_refuse" in d:
        if isinstance(d["soft_refuse"], bool) or not isinstance(d["soft_refuse"], int) or not 0 <= d["soft_refuse"] <= 2:
            raise ValueError("soft_refuse 必须是 0 / 1 / 2")
    for field in BOOL_FIELDS:
        if field in d and not isinstance(d[field], bool):
            raise ValueError(field + " 必须是 true / false")

def cold_score(d):
    """只累加已提供的行为证据；缺省 gap_h 不当作 24 小时未回。"""
    s = 0.0
    if "gap_h" in d:
        g = max(0.0, float(d["gap_h"]))
        if g <= 6:      s += g / 6 * 4
        elif g <= 24:   s += 4 + (g - 6) / 18 * 16
        else:           s += 20 + min((g - 24) / 24, 2) * 8
    s += LEN[d["len"]] * 5 if "len" in d else 0
    if "initiates" in d:
        s += 0 if d["initiates"] else 8
    s += 9 * max(0, min(int(d.get("soft_refuse", 0)), 2))
    s += 14 if d.get("explicit_refuse") else 0
    s += 10 if d.get("channel_closed") else 0
    return max(0.0, min(100.0, s))

def terminal(d):
    if d.get("explicit_refuse"): return "explicit_refuse"
    if d.get("channel_closed"): return "channel_closed"
    return None

def trend(d):
    t = terminal(d)
    if t == "explicit_refuse": return "已拒绝"
    if t == "channel_closed": return "已拉黑/入口关闭"
    if ("gap_h" in d and float(d["gap_h"]) > 12) or int(d.get("soft_refuse", 0)) > 0:
        return "下降 ↓"
    return "上升 ↑" if d.get("initiates") else "持平 →"

def plan(d, cold):
    t = terminal(d)
    if t == "explicit_refuse":
        p = ["停止追求、升级与主动联系；尊重明确拒绝，不通过技巧或换渠道继续争取"]
    elif t == "channel_closed":
        p = ["当前入口已关闭；不换平台、不换号、不借第三方传话、不制造偶遇；仅处理必要事务"]
    elif cold >= 60:
        p = ["停主动 7-14 天制造缺口", "换由头重启（见 04-冷信号与破局.md）"]
    elif "gap_h" not in d or "len" not in d or "initiates" not in d:
        p = ["信息不足：先补充最近 3 次回复间隔、消息长度与主动方；暂不升级为默认结论",
             "保持低频、非索取式联系，不追问未兑现事项"]
    elif cold < 35 and trend(d) != "下降 ↓":
        p = ["正常推进：直接邀约/升级，不需要降温"]
    else:
        p = ["降频抽离 1 周（别追问上次没兑现的事）",
             "换话题类型：外部事件 / 共同任务 / 她的兴趣"]
    if d.get("competitor") and not t:
        p.append("有竞争者：降级为高价值朋友位，慢烧、不表态、守在场；仍需遵守对方边界")
    return p

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True, help='示例: {"gap_h":30,"len":"short","initiates":false}')
    try:
        raw = json.loads(ap.parse_args().json)
        if not isinstance(raw, dict) or not raw:
            raise ValueError("至少提供一个对象字段：" + " / ".join(FIELDS))
        unknown = [k for k in raw if k not in FIELDS]
        d = {k: raw[k] for k in FIELDS if k in raw}
        if not d:
            raise ValueError("没有可识别字段，支持：" + " / ".join(FIELDS))
        validate(d)
    except (ValueError, TypeError) as exc:
        ap.exit(2, json.dumps({"错误": str(exc)}, ensure_ascii=False) + "\n")

    t = terminal(d)
    c = cold_score(d)
    enough_evidence = "gap_h" in d and "len" in d and "initiates" in d
    if t:
        interest = 0
    elif not enough_evidence:
        interest = None
    else:
        interest = max(0, min(10, round((100 - c) / 10)))
    stage = "无法判定" if interest is None else (
        "终局" if t else "吸引/平淡" if interest <= 3 else "暧昧" if interest <= 5 else "升温" if interest <= 7 else "恋爱/推进期")
    out = {"冷度": round(c, 1), "兴趣分": "未知" if interest is None else "%d 成" % interest,
           "趋势": trend(d), "阶段建议": stage, "打法": plan(d, c)}
    limitations = []
    if "gap_h" not in d and not t:
        limitations.append("未提供回复间隔")
    if not enough_evidence and not t:
        limitations.append("兴趣分与阶段需同时提供 gap_h、len、initiates；缺失证据不按零风险处理")
    if limitations:
        out["证据限制"] = "；".join(limitations)
    if unknown: out["未知字段"] = unknown
    out["输入"] = raw
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
