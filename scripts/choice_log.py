#!/usr/bin/env python3
"""选择日志：记录「多方案里你选了哪条 → 结果如何」，算出你自己的选项命中率。
用法：
  记录   : choice_log.py --scene "她两周没回" --school S1 --picked A [--note "抽离重启"]
  回访   : choice_log.py --id 2 --outcome good|bad|half|pending --react "她主动找我了"
  报告   : choice_log.py --report [--school S1]
存储：/storage/emulated/0/DatingPro/choices.jsonl（追加写，不覆盖）
"""
import json, os, sys, argparse, datetime as dt
DB = "/storage/emulated/0/DatingPro/choices.jsonl"

def load():
    if not os.path.exists(DB): return []
    rows = []
    for ln in open(DB, encoding="utf-8", errors="ignore"):
        ln = ln.strip()
        if ln:
            try: rows.append(json.loads(ln))
            except Exception: pass
    return rows

def append(obj):
    obj["at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(DB, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def merged():
    """把 record + outcome 事件合成一条条决策记录"""
    cases = {}
    for r in load():
        if r.get("kind") == "record":
            cases[r["id"]] = dict(r, outcome=None, react="")
        elif r.get("kind") == "outcome" and r.get("id") in cases:
            cases[r["id"]]["outcome"] = r.get("outcome")
            cases[r["id"]]["react"] = r.get("react", "")
            cases[r["id"]]["closed_at"] = r.get("at")
    return cases

def next_id(cases):
    return max(cases) + 1 if cases else 1

def due(days=3, as_json=False):
    """列出超过 N 天仍未回访的记录（供会话开场自检 / 定时提醒用）"""
    import datetime as _dt
    out = []
    for c in merged().values():
        if c.get("outcome"):
            continue
        try:
            t = _dt.datetime.strptime(c.get("at", ""), "%Y-%m-%d %H:%M")
        except Exception:
            continue
        age = (_dt.datetime.now() - t).days
        if age >= days:
            out.append({**{k: c.get(k) for k in ("id", "scene", "school", "picked", "note", "at")}, "age_days": age})
    if as_json:
        print(json.dumps(out, ensure_ascii=False)); return out
    if not out:
        print("无到期回访（%d 天内）" % days); return out
    print("到期回访 %d 条（≥%d 天未回访）：" % (len(out), days))
    for o in out:
        print("  #%s [%s-%s] %s（%d 天前）→ 问一句结果：--id %s --outcome good|half|bad"
              % (o["id"], o["school"], o["picked"], o["scene"][:36], o["age_days"], o["id"]))
    return out

def report(school=None):
    cases = merged()
    rows = [c for c in cases.values() if (not school or c.get("school") == school)]
    if not rows:
        print("还没有记录。先跑：--scene '场景' --school S1 --picked A"); return
    agg = {}
    for c in rows:
        k = (c.get("school") or "-", c.get("picked") or "-")
        a = agg.setdefault(k, {"n": 0, "good": 0, "half": 0, "bad": 0, "pending": 0})
        a["n"] += 1
        o = c.get("outcome")
        a[o if o in ("good", "half", "bad") else "pending"] += 1
    print("%-8s %-4s %4s %5s %5s %5s %6s  %s" % ("分歧", "选项", "次数", "好", "一般", "差", "命中率", "结论"))
    best = []
    for (sc, pk), a in sorted(agg.items()):
        done = a["good"] + a["half"] + a["bad"]
        rate = (a["good"] + 0.5 * a["half"]) / done if done else None
        verdict = "样本不足" if done < 2 else ("推荐" if rate >= 0.6 else ("可用" if rate >= 0.4 else "慎用"))
        print("%-8s %-4s %4d %5d %5d %5d %6s  %s" % (sc, pk, a["n"], a["good"], a["half"], a["bad"],
              ("%.0f%%" % (rate * 100)) if rate is not None else "-", verdict))
        if rate is not None and done >= 2: best.append((sc, pk, rate))
    if best:
        print("\n按分歧给出默认推荐（样本≥2 且命中率最高）：")
        for sc in sorted({b[0] for b in best}):
            cand = sorted([b for b in best if b[0] == sc], key=lambda x: -x[2])[0]
            print("  %s → 选 %s（%.0f%%）" % (sc, cand[1], cand[2] * 100))
    pend = [c for c in rows if not c.get("outcome")]
    if pend:
        print("\n待回访 %d 条：%s" % (len(pend), ", ".join("#%d" % c["id"] for c in pend)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene"); ap.add_argument("--school"); ap.add_argument("--picked"); ap.add_argument("--note", default="")
    ap.add_argument("--id", type=int); ap.add_argument("--outcome", choices=["good", "half", "bad", "pending"]); ap.add_argument("--react", default="")
    ap.add_argument("--report", action="store_true"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--due", action="store_true", help="列出到期未回访")
    ap.add_argument("--days", type=int, default=3, help="回访阈值天数（默认 3）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.due: return due(a.days, a.json)
    if a.report: return report(a.school)
    if a.list:
        for c in merged().values():
            print("#%d %s [%s-%s] %s → %s %s" % (c["id"], c.get("at", ""), c.get("school"), c.get("picked"),
                  c.get("scene", "")[:40], c.get("outcome") or "待回访", c.get("react", "")))
        return
    if a.id and a.outcome:
        if a.id not in merged(): sys.exit("没有 #%d 这条记录" % a.id)
        append({"kind": "outcome", "id": a.id, "outcome": a.outcome, "react": a.react})
        print("已回访 #%d → %s" % (a.id, a.outcome)); return
    if a.scene and a.school and a.picked:
        i = next_id(merged())
        append({"kind": "record", "id": i, "scene": a.scene, "school": a.school, "picked": a.picked, "note": a.note})
        print("已记录 #%d：%s → %s-%s（3 天后回访：--id %d --outcome good|half|bad --react '她…'）"
              % (i, a.scene, a.school, a.picked, i)); return
    sys.exit("用法：--scene/--school/--picked 记录；--id/--outcome 回访；--report 报告；--list 列表")

if __name__ == "__main__":
    main()
