# -*- coding: utf-8 -*-
"""BP实战手册生成器(纯理论推断)。5维归一化+加权综合强度 → Pick梯队/Ban优先级/阵容模板/克制矩阵。"""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data, VERDIR
from collections import defaultdict

INFO=json.load(open(data('champion_info.json')))
DESC=json.load(open(data('champion_text.json')))['zh-hans']['description']
SK=json.load(open(data('skill_records.json')))
ROSTER="僧侣 僵尸 剑客 双刀客 吸血鬼 处刑人 寒冰法师 巫女 弓箭手 忍者 快枪手 恶魔 格斗家 棒行者 步枪手 火焰法师 牧师 狂战士 赌徒 重锤手 长枪兵 食人魔 骑兵 骑士 魔剑士".split()
n2k={v['name']:k for k,v in DESC.items()}
CATMAP={'Melee':'战士','Range':'射手','Magician':'法师','Util':'辅助','Assassin':'刺客'}
META={'stat','growth','attack','attaca','category','tags'}
def ab(h): return h.get('attack') or h.get('attaca') or {}
def num(x): return x if isinstance(x,(int,float)) else 0
def skof(nm): return [r for r in SK if r['hero']==nm]
OUT=VERDIR

# ---- 英雄基础 ----
H={}
for nm in ROSTER:
    h=INFO[n2k[nm]]; s=h['stat']; g=h['growth']; a=ab(h); ct=a.get('cooltime',0); L=11  # 满级Lv12=初始+成长×11
    atk12=s['attack']+g['attack']*L; ap12=s['magic_power']+g['magic_power']*L
    hp12=s['hp']+g['hp']*L; ar12=s['defence']+g['defence']*L; mr12=s['magic_resistance']+g['magic_resistance']*L
    H[nm]=dict(cat=CATMAP[h['category']],tags=h['tags'],is_ap=('AP' in h['tags'] or 'Magic' in h['tags']),
        atk=atk12,ap=ap12,aspd=round(60/ct,3) if ct else 0,hp=hp12,ar=ar12,mr=mr12,
        ms=s['move_speed'],range=a.get('range',0)//1000,sk=skof(nm),
        ehp_p=round(hp12*(100+ar12)/100),ehp_m=round(hp12*(100+mr12)/100),
        ehp_p_base=round(s['hp']*(100+s['defence'])/100))

# ---- 5维原始分 ----
def output_raw(nm):
    r=H[nm]; o=r['atk']*r['aspd']   # 所有英雄都普攻(游戏内法师也有普攻)
    for sr in r['sk']:
        if not sr['cd']: continue
        scl=r['ap'] if sr['scale']=='AP' else r['atk']
        d=(num(sr['base_dmg'])+num(sr['coef'])/100*scl)*sr.get('hits',1)  # 多段/DOT/多发
        if sr.get('aoe'): d*=3.0  # 范围技能团战命中多目标
        if d>0 and sr['scale']: o+=d/sr['cd']
    return o
def control_raw(nm):
    HARD={'眩晕','击飞','禁锢','恐惧','魅惑','嘲讽','抓取','击退','拉拽'}
    tot=0
    for sr in H[nm]['sk']:
        aoe=1.3 if (sr['targeting']=='非指向性' and '范围' in sr['submech']) else 1.0
        for c in sr['cc']:
            dur=c[1] if c[1] is not None else 0.5  # 位移控记0.5秒
            w=2 if c[0] in HARD else 1
            tot+=dur*w*aoe
    return tot
def func_raw(nm):
    r=H[nm]; tot=0
    for sr in r['sk']:
        hs=num(sr['heal'])+num(sr['shield'])
        if hs>0: tot+=hs+0.5*r['ap']  # 治疗/护盾含满级法强加成(典型50%系数)
    tot*=0.05  # 缩放到与其它维可比
    txt=' '.join(sr['text'] for sr in r['sk'])
    if any('unhealable' in f or 'heal_reduce' in f for sk,sv in INFO[n2k[nm]].items() if isinstance(sv,dict) for f in sv): tot+=8
    if ('友方' in txt or '己方' in txt) and ('增加' in txt or '提升' in txt): tot+=5  # 团队增益
    if '复活' in txt or '无法选中' in txt or '免疫' in txt: tot+=5
    return tot
def reliab_raw(nm):
    sk=H[nm]['sk'];
    return sum(1 for sr in sk if sr['targeting']=='指向性')/len(sk) if sk else 0

RAW={nm:dict(输出=output_raw(nm),坦度=(H[nm]['ehp_p']+H[nm]['ehp_m'])/2,
             控制=control_raw(nm),功能=func_raw(nm),可靠=reliab_raw(nm)) for nm in ROSTER}
def norm(dim):
    # 排名百分位归一化(抗离群,并列同分): 分数=100×(严格小于本值的英雄数)/(N-1)
    n=len(ROSTER)-1
    return {nm:round(100*sum(1 for x in ROSTER if RAW[x][dim]<RAW[nm][dim])/n) for nm in ROSTER}
N={d:norm(d) for d in ['输出','坦度','控制','功能','可靠']}
W={'控制':.25,'坦度':.20,'输出':.25,'功能':.20,'可靠':.10}
# 综合 = max(加权和, 最强单维×0.55) —— 专精保底:单项顶尖也算强,避免专精型(射手/刺客)被全能坦克埋没
SCORE={}
for nm in ROSTER:
    ws=sum(N[d][nm]*W[d] for d in W)
    spec=max(N[d][nm] for d in ['输出','坦度','控制','功能'])*0.55
    SCORE[nm]=round(max(ws,spec),1)

def tier(s):
    return 'S' if s>=56 else 'A' if s>=51 else 'B' if s>=45 else 'C' if s>=36 else 'D'

# ---- 机制集合(克制/阵容用) ----
def maxcc(nm):
    cs=[c[1] for sr in H[nm]['sk'] for c in sr['cc'] if c[1] is not None]; return max(cs,default=0)
HARDCC=[nm for nm in ROSTER if any(c[0] in('眩晕','击飞','禁锢','恐惧','魅惑','嘲讽','抓取') for sr in H[nm]['sk'] for c in sr['cc'])]
MOBILE=[nm for nm in ROSTER if any(sr['submech']=='位移突进' for sr in H[nm]['sk']) or H[nm]['ms']>=1100]
RANGED=[nm for nm in ROSTER if H[nm]['range']>=50]
BURST=[nm for nm in ROSTER if max([num(sr['coef']) for sr in H[nm]['sk']],default=0)>=150 or H[nm]['cat']=='刺客']
HEALCUT=[nm for nm in ROSTER if any('unhealable' in f or 'heal_reduce' in f for sk,sv in INFO[n2k[nm]].items() if isinstance(sv,dict) for f in sv)]
SUSTAIN=[nm for nm in ROSTER if any(sr['heal']>0 for sr in H[nm]['sk']) or '吸血' in ' '.join(sr['text'] for sr in H[nm]['sk'])]
HEALER=[nm for nm in ROSTER if 'Heal' in H[nm]['tags'] or 'Shield' in H[nm]['tags']]
TANKY=[nm for nm in ROSTER if H[nm]['ehp_p_base']>=1300]
SQUISHY=[nm for nm in ROSTER if H[nm]['ehp_p_base']<1100]
AOECC=[nm for nm in ROSTER if any(sr['cc'] and sr['targeting']=='非指向性' and '范围' in sr['submech'] for sr in H[nm]['sk'])]
def top(lst,key,k=5): return sorted(lst,key=key,reverse=True)[:k]

# ---- Ban分 ----
def ban_score(nm):
    r=H[nm]; press=0
    if nm in HARDCC: press+=15
    if nm in AOECC: press+=10
    if r['range']>=50 or nm in MOBILE: press+=8   # 不易被风筝
    press+=N['可靠'][nm]*0.1
    if nm in HEALCUT or '复活' in ' '.join(sr['text'] for sr in r['sk']) or '无法选中' in ' '.join(sr['text'] for sr in r['sk']): press+=10
    counter=0
    if r['range']<40 and nm not in MOBILE: counter+=12  # 易被风筝
    if nm in SQUISHY: counter+=8
    if nm in SUSTAIN and HEALCUT: counter+=5
    return round(SCORE[nm]*0.6+press*0.4-counter*0.3,1)

# ============ 写手册 ============
O=[];Wr=O.append
Wr("# 《团战经理 2》BP 实战手册（V0-初始）\n")
Wr("> **纯理论推断**：基于已提取的数值/技能/装备数据，按透明评分方法推导，**不搬用游戏内梯队**。\n")
Wr("> 适用版本 V0-初始（25 英雄初始数值）。本游戏为自动战斗，BP 与阵容质量直接决定胜负。\n")

Wr("## 评分方法（先看这个，结论才可证伪）\n")
Wr("每个英雄在 5 维上跨 25 人归一化(0–100)，加权得综合强度：\n")
Wr("| 维度 | 权重 | 含义 |\n|---|--:|---|")
for d,zh in [('输出','普攻DPS+技能DPS(系数按AD/AP归属)'),('坦度','物理/魔法有效生命均值'),('控制','硬控秒×2+软控秒×1，范围控×1.3'),('功能','治疗+护盾产出+独特机制(治疗削减/团队增益/免控)'),('可靠','指向性技能占比=自动战斗命中稳定性')]:
    Wr(f"| {d} | {int(W[d]*100)}% | {zh} |")
Wr("\n- **归一化用排名百分位**(抗离群)：某维分数=比你弱的英雄占比×100。")
Wr("- **综合 = max(加权和, 最强单维×0.55)**——专精保底，避免「单项顶尖的射手/刺客」被全能坦克埋没。")
Wr("- **战斗维(输出/坦度/功能)按满级Lv12评估**(团战在中后期，体现成长/法师scaling)；控制/可靠与等级无关。")
Wr("- 梯队线（S→D 五档）：综合≥56=S，≥51=A，≥45=B，≥36=C，<36=D。\n")

# 1. Pick梯队
Wr("## 1. Pick 强度梯队\n")
Wr("### 1.1 综合梯队\n")
Wr("| 梯队 | 英雄（综合分） |\n|---|---|")
for t in ['S','A','B','C','D']:
    members=sorted([nm for nm in ROSTER if tier(SCORE[nm])==t],key=lambda x:-SCORE[x])
    Wr(f"| **{t}** | {'，'.join(f'{nm}({SCORE[nm]})' for nm in members)} |")
Wr("\n### 1.2 五维明细（前因后果都在这）\n")
Wr("| 英雄 | 职业 | 综合 | 输出 | 坦度 | 控制 | 功能 | 可靠 |\n|---|---|--:|--:|--:|--:|--:|--:|")
for nm in sorted(ROSTER,key=lambda x:-SCORE[x]):
    Wr(f"| {nm} | {H[nm]['cat']} | **{SCORE[nm]}** | {N['输出'][nm]} | {N['坦度'][nm]} | {N['控制'][nm]} | {N['功能'][nm]} | {N['可靠'][nm]} |")
Wr("\n### 1.3 分角色梯队（避免坦克与脆皮硬比）\n")
for cat in ['战士','射手','法师','辅助','刺客']:
    g=sorted([nm for nm in ROSTER if H[nm]['cat']==cat],key=lambda x:-SCORE[x])
    Wr(f"- **{cat}**：" + " ＞ ".join(f"{nm}({SCORE[nm]})" for nm in g))
Wr("")

# 2. Ban优先级
Wr("## 2. Ban 优先级清单\n")
Wr("> Ban分 = 综合强度×0.6 + 机制压迫性×0.4 − 易克制度×0.3。压迫性=硬控/范围控/不可风筝/高可靠/独特机制；易克制度=近战易风筝/脆皮/续航被针对。\n")
Wr("| 优先级 | 英雄 | Ban分 | 为什么该禁 |\n|--:|---|--:|---|")
bs=sorted(ROSTER,key=lambda x:-ban_score(x))
for i,nm in enumerate(bs[:12],1):
    reasons=[]
    if nm in HARDCC: reasons.append('硬控开团')
    if nm in AOECC: reasons.append('范围控')
    if H[nm]['range']>=50: reasons.append('远程难近身')
    elif nm in MOBILE: reasons.append('高机动难抓')
    if nm in HEALCUT: reasons.append('独特治疗削减')
    if SCORE[nm]>=55: reasons.append('综合强度高')
    if N['可靠'][nm]>=80: reasons.append('技能必中')
    Wr(f"| {i} | {nm} | {ban_score(nm)} | {'、'.join(reasons[:3]) or '综合强度均衡'} |")
Wr("")

# 3. 阵容模板
Wr("## 3. 阵容搭配模板\n")
Wr("> 从机制协同推导的阵容原型。每型给出机制逻辑 + 适配英雄（按综合分排序取前列）。\n")
arch=[
 ("开团收割流","硬控坦克开团 → 高爆发/远程在控制窗口内收割。最稳的通用体系。",
  sorted([n for n in HARDCC if n in TANKY or H[n]['cat'] in('战士','辅助')],key=lambda x:-SCORE[x])[:3],
  sorted([n for n in set(BURST+RANGED)],key=lambda x:-SCORE[x])[:4]),
 ("消耗续航流","高续航前排+持续伤害/远程消耗，拖后期靠回血赖赢。怕治疗削减。",
  sorted([n for n in SUSTAIN if n in TANKY],key=lambda x:-SCORE[x])[:3],
  sorted([n for n in ROSTER if 'Dot' in H[n]['tags'] or n in RANGED],key=lambda x:-SCORE[x])[:3]),
 ("保护核心流","治疗/护盾辅助 + 最高输出核心 + 控制保护，把火力集中喂给一个点。",
  sorted(HEALER,key=lambda x:-SCORE[x])[:2],
  sorted(ROSTER,key=lambda x:-RAW[x]['输出'])[:3]),
 ("双控锁场流","堆叠多段硬控/范围控，让对手开不出技能、站不出输出。",
  sorted(AOECC,key=lambda x:-N['控制'][x])[:3],
  sorted([n for n in HARDCC if n not in AOECC],key=lambda x:-N['控制'][x])[:3]),
]
for name,logic,core,mem in arch:
    Wr(f"### {name}\n")
    Wr(f"- **机制逻辑**：{logic}")
    Wr(f"- **核心/开团位**：{'、'.join(core)}")
    Wr(f"- **配套位**：{'、'.join(dict.fromkeys(mem))}")
    Wr("")
Wr("> **抗性配比提醒**：纯AD阵容易被全员堆护甲克制、纯AP易被堆魔抗克制。"
   f"当前AP英雄：{'、'.join(n for n in ROSTER if H[n]['is_ap'])}；其余为AD。混伤更难被单一抗性针对。\n")

# 4. 克制矩阵
Wr("## 4. 克制关系矩阵\n")
Wr("> 按机制分类的克制手段，每行给出克制方与被克方（点名）。\n")
Wr("| 克制手段 | 机制 | 克制方（代表） | 被克方（点名） |\n|---|---|---|---|")
kited=[n for n in ROSTER if H[n]['range']<40 and n not in MOBILE]
Wr(f"| 风筝拉扯 | 远程/机动 边打边走 | {'、'.join(sorted(RANGED,key=lambda x:-SCORE[x])[:4])} | {'、'.join(kited[:6])} |")
Wr(f"| 治疗削减 | 重伤压续航 | {'、'.join(HEALCUT)} | {'、'.join(sorted(SUSTAIN,key=lambda x:-N['功能'][x])[:6])} |")
Wr(f"| 爆发秒脆 | 先手集火脆皮 | {'、'.join(sorted(BURST,key=lambda x:-RAW[x]['输出'])[:4])} | {'、'.join(sorted(SQUISHY,key=lambda x:H[x]['ehp_p_base'])[:6])} |")
Wr(f"| 控制链锁场 | 连续控制打断 | {'、'.join(sorted(AOECC,key=lambda x:-N['控制'][x])[:4])} | 需站桩输出的射手/法师：{'、'.join([n for n in RANGED if n not in MOBILE][:5])} |")
ad_heavy=[n for n in ROSTER if not H[n]['is_ap']]; ap_heroes=[n for n in ROSTER if H[n]['is_ap']]
Wr(f"| 堆护甲 | 高护甲克物理 | 堆护甲装/A重装体格 | 全AD输出：{'、'.join(sorted(ad_heavy,key=lambda x:-RAW[x]['输出'])[:5])} |")
Wr(f"| 堆魔抗 | 高魔抗克法术 | 堆魔抗装/D法体体格 | AP法师：{'、'.join(ap_heroes)} |")
Wr("")
Wr("---\n*评分为理论模型，反映数据层面的相对强弱与机制关系；实战还受站位、选手熟练度、版本补丁影响。*")

os.makedirs(OUT,exist_ok=True)
open(f"{OUT}/团战经理2-BP实战手册.md",'w').write('\n'.join(O))
print("已生成 BP实战手册.md")
# 打印梯队分布供核对
for t in ['S','A','B','C','D']:
    print(t, sorted([nm for nm in ROSTER if tier(SCORE[nm])==t],key=lambda x:-SCORE[x]))
