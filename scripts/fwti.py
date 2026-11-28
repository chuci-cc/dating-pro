#!/usr/bin/env python3
"""四维识人（FWTI 四维 → 聊天行为版）
输入：JSONL（{ts,from,text}），--me 指定我方 sender，另一方即"她"
输出：她的四字母人格 + ratio + 置信度 + 证据 + 打法
四维：GD 主动性(G冲/D蹲) ZR 情绪表达(Z炸/R忍) NL 亲密需求(N黏/L离) YF 安全感(Y疑/F佛)
"""
import json, sys, statistics, argparse, re, datetime as dt

TYPES = {
 "GZNY": "自爆卡车：爱你爱到自毁，怀疑你怀疑到自闭", "GZNF": "恋爱脑：脑子空了，全是你",
 "GZLY": "醋王：不是在吃醋，是在喝醋", "GZLF": "海王：爱得热烈，走得潇洒",
 "GRNY": "卑微战士：低到尘埃里，还嫌尘埃嫌弃自己", "GRNF": "舔狗：你骂我我汪汪叫",
 "GRLY": "钓系大师：不是在恋爱，在下棋", "GRLF": "正常人：理论上存在的生物",
 "DZNY": "定时炸弹：表面稳如狗，内心核爆十七次", "DZNF": "林黛玉：风吹一下哭半小时",
 "DZLY": "刺猬：别靠近我！……你怎么真走了", "DZLF": "猫系恋人：叫你别碰，没叫你走",
 "DRNY": "透明人：存在感和安全感一样低", "DRNF": "树懒：急不来的……三年后见",
 "DRLY": "仙人掌：三年浇一次水就够了", "DRLF": "已读不回：看到了，然后呢",
}
PLAY = {
 "GZNY": "接住她的冲锋，但每次都要给确定性；不玩消失，一消失她就自爆",
 "GZNF": "给节奏别给无限陪伴；她对你的想象>你本人，用见面校准",
 "GZLY": "主动报备关键信息（不是解释），把竞争当噪音",
 "GZLF": "不押注、不表白，用稀缺和场外价值换她的注意力",
 "GRNY": "抬她身价、给她决策权；别用她的付出来要挟",
 "GRNF": "立规矩：她的讨好不是爱，先让她学会说不",
 "GRLY": "不拆穿、不上钩，用行为而不是情绪回应",
 "GRLF": "正常推进，按 02/03 的节奏走即可",
 "DZNY": "给安全出口、低压力邀约；别逼当场表态",
 "DZNF": "先接情绪再谈事；小事不要冷处理",
 "DZLY": "靠近要慢、给台阶；她说别来时要确认一次",
 "DZLF": "给空间、不追问；她回来时别提她消失的原因",
 "DRNY": "明确表达你需要她；别用模糊邀约考验她",
 "DRNF": "设时间点、给短平快的小事；大计划会拖死",
 "DRLY": "低频高质量；不追问、不热脸贴冷屁股",
 "DRLF": "换渠道/换由头重启（见 04），同频道不追",
}
KW = {
 "emo": ["哈哈","笑死","无语","烦","气","难过","累","开心","讨厌","喜欢","想","崩","哭","受不了","绝了"],
 "share": ["我小时候","我以前","我妈","我家","我难过","我害怕","我担心","跟你说个事","我前任","我秘密","我今天","我刚"],
 "shallow": ["我朋友","我同事","我同学"],
 "close": ["不聊了","去洗澡","先这样","回头聊","改天聊","睡了","下线","拜拜","先忙"],
 "greet": ["早安","晚安","吃了吗","在干嘛","忙吗","睡了吗","到家","注意身体"],
 "probe": ["你是不是","你到底","你是不是不喜欢","你在跟谁","谁啊","哪来的","为什么不回","怎么不回","你是不是有别人","你还喜欢我吗"],
 "invite": ["要不要一起","出来","见个面","有空吗","约","一起吃饭"],
 "jealous": ["她是谁","那个女生","你前女友","吃醋","是不是还有别人"],
 "revoke": ["撤回","算了当我没说","没事","当我没问"],
 "neg": ["不想说","随便","没什么","不用","算了","别问了","无所谓"],
 "affirm": ["好呀","可以啊","几点","在的","马上到","我陪你","我听你的"],
 "lneg": ["没空","改天","看情况","有局","不用陪","别管我","懒得","一个人待着"],
 "supp": ["没事","不用管我","我不生气","不打扰","算了","随你","我理解","没关系"],
 "cling": ["等你","陪你","我等你","别走","在的","想你"],
}

def load(p, me):
    rows=[]
    for ln in open(p,encoding="utf-8",errors="ignore"):
        ln=ln.strip()
        if not ln: continue
        try: d=json.loads(ln)
        except Exception: continue
        t=d.get("ts") or d.get("time") or 0
        if isinstance(t,str):
            try: t=dt.datetime.fromisoformat(t.replace("Z","+00:00")).timestamp()
            except Exception: continue
        if isinstance(t,(int,float)) and t>1e11: t=t/1000.0
        rows.append((float(t), str(d.get("from") or d.get("sender") or "?"), str(d.get("text") or d.get("content") or "")))
    rows.sort()
    return rows, me, next((w for _,w,_ in rows if w!=me), "her")

def ratio(pos, neg, base):
    # pos/neg 为计数，base 为总样本规模；映射到 [-1,1]
    if base<=0: return 0.0
    r=(pos-neg)/max(base,1.0)
    return max(-1.0,min(1.0,r*3.0))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--input",required=True); ap.add_argument("--me",default="me")
    a=ap.parse_args()
    rows, me, her = load(a.input, a.me)
    if not rows: sys.exit("无可解析消息")
    H=[r for r in rows if r[1]==her]; M=[r for r in rows if r[1]==me]
    n=len(rows); nh=len(H); nm=len(M)
    if nh==0: sys.exit("没有对方的消息，无法判断")

    txt=lambda rs:" ".join(r[2] for r in rs)
    ht=txt(H); mt=txt(M)

    # 会话切分（30 分钟）
    sess=[]; cur=[rows[0]]
    for r in rows[1:]:
        if r[0]-cur[-1][0] > 1800: sess.append(cur); cur=[r]
        else: cur.append(r)
    sess.append(cur)
    start_her=sum(1 for s in sess if s[0][1]==her); start_me=len(sess)-start_her

    # 她的回复延迟（同会话内交替）
    lat=[]
    for s in sess:
        for i in range(1,len(s)):
            if s[i][1]==her and s[i-1][1]==me: lat.append(s[i][0]-s[i-1][0])
    lat_med=statistics.median(lat)/60 if lat else 240

    cnt=lambda t,kws: sum(t.count(k) for k in kws)
    emo=cnt(ht,KW["emo"]); share=cnt(ht,KW["share"]); greet=cnt(ht,KW["greet"])
    probe=cnt(ht,KW["probe"]); invite=cnt(ht,KW["invite"]); jeal=cnt(ht,KW["jealous"])
    revoke=cnt(ht,KW["revoke"]); neg=cnt(ht,KW["neg"]); affirm=cnt(ht,KW["affirm"])
    excl=ht.count("！")+ht.count("!")
    q_her=sum(1 for r in H if "?" in r[2] or "？" in r[2])
    len_h=statistics.mean([len(r[2]) for r in H]); len_m=statistics.mean([len(r[2]) for r in M]) if M else len_h
    burst=sum(1 for i in range(1,nh) if H[i][0]-H[i-1][0]<120)

    # 四维
    gd = ratio(start_her*2 + invite*2 + q_her*0.5 + (1 if lat_med<10 else 0), start_me*1.5 + (2 if lat_med>180 else 0) + neg, max(len(sess),1))
    supp=cnt(ht,KW["supp"])
    zr = ratio(emo + excl*0.5, neg*0.5 + revoke + supp*1.5, max(nh,1))
    lneg=cnt(ht,KW["lneg"])
    shallow=cnt(ht,KW["shallow"]); close=cnt(ht,KW["close"])
    cling=cnt(ht,KW["cling"])
    nl = ratio(share*2 + shallow*0.5 + greet*2 + burst*0.4 + affirm + cling*2,
               revoke + lneg*1.5 + close*2 + (2 if len_h < len_m*0.6 else 0), max(nh,1))
    yf = ratio(probe*3 + jeal*2 + revoke, affirm*0.5, max(nh,1))

    rs={"GD":round(gd,2),"ZR":round(zr,2),"NL":round(nl,2),"YF":round(yf,2)}
    weak=[k for k,v in rs.items() if abs(v)<0.15]
    code="".join(("G" if rs["GD"]>0 else "D"), ) if False else \
         ("G" if rs["GD"]>0 else "D")+("Z" if rs["ZR"]>0 else "R")+("N" if rs["NL"]>0 else "L")+("Y" if rs["YF"]>0 else "F")

    # 置信度：样本量 + 各维信号量
    sig=sum(1 for k in (emo,share,greet,probe,invite,jeal,revoke,neg,affirm) if k>0)
    conf = "低" if (n<30 or sig<=2) else ("中" if (n<120 or sig<=4) else "高")

    out={"类型":code,"人格":TYPES.get(code,"?"),"四维比值":rs,
         "置信度":conf,"样本":{"总消息":n,"她":nh,"我":nm,"会话数":len(sess),"她先开口":start_her,"她中位回复(分)":round(lat_med,1)},
         "命中":{k:v for k,v in {"情绪词":emo,"深分享":share,"泛分享":shallow,"收尾词":close,"分享":share,"问候":greet,"查岗":probe,"邀约":invite,"吃醋":jeal,"撤回/收话":revoke,"冷淡词":neg,"顺从词":affirm,"她提问数":q_her}.items() if v},
         "弱信号维度":weak or "无",
         "打法":PLAY.get(code,"按 20-四维识人.md 对应条目"),
         "提醒":"单方情境（忙/生病/刚吵完）会污染判断；样本<30 条或命中<3 项时只当假设"}
    print(json.dumps(out,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
