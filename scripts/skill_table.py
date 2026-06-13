# -*- coding: utf-8 -*-
"""全25英雄技能数据总表 + 跨英雄排行（支撑结论的数据基础）。输出 JSON + 参考md。"""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data, HERODIR
from collections import defaultdict

info=json.load(open(data('champion_info.json')))
DESC=json.load(open(data('champion_text.json')))['zh-hans']['description']
ROSTER="僧侣 僵尸 剑客 双刀客 吸血鬼 处刑人 寒冰法师 巫女 弓箭手 忍者 快枪手 恶魔 格斗家 棒行者 步枪手 火焰法师 牧师 狂战士 赌徒 重锤手 长枪兵 食人魔 骑兵 骑士 魔剑士".split()
n2k={v['name']:k for k,v in DESC.items()}
META={'stat','growth','attack','attaca','category','tags'}
def ab(h): return h.get('attack') or h.get('attaca') or {}
def clean(s):
    s=re.sub(r'<i#[^>]*>','',s); s=re.sub(r'<#[0-9a-fA-F]{6,8}>','',s)
    return re.sub(r'\s+',' ',s.replace('<>','')).strip()
def sec(v): return round(v/60,2)

AOE_KW=['范围内','周围','所有敌','区域','扇形','半圆','直线','链','扩散','爆炸','炎域','寒域','碰撞到的所有','轨迹上','落点']
def is_aoe(txt):
    """是否范围伤害(团战命中多目标)。基于描述语义，比 submech 更准。"""
    return any(k in txt for k in AOE_KW)

def targeting(txt):
    """基于描述文本判定指向性。返回(二分, 机制子标签)。"""
    ally=('友方' in txt or '己方' in txt or '队友' in txt)
    enemy=('敌' in txt or '对手' in txt or '目标' in txt)
    if '召唤' in txt:
        return '指向性','召唤物(自动索敌)'
    if ally and not (enemy and txt.find('敌')<txt.find('友') if '友' in txt else False):
        if not enemy: return '指向性','友方增益(自动覆盖)'
    if any(w in txt for w in ['发射','射出','射击','投掷','扔','掷','放出','射箭','飞向','箭矢','弹']):
        return '非指向性','弹道(可被走位躲)'
    if any(w in txt for w in ['冲向','冲锋','突进','跳跃','跃向','扑向','冲撞','突袭']):
        return '非指向性','位移突进'
    if any(w in txt for w in ['范围内的所有','周围','地面','区域','直线','扇形','半圆','链','扩散','落点']):
        return '非指向性','范围/地面(依赖站位)'
    if any(w in txt for w in ['获得','自身','进入','变身']) and not enemy:
        return '指向性','自身增益(必生效)'
    return '指向性','单体锁定(必中)'

# 时长型控制(帧→秒)
DUR_CC={'stun':'眩晕','stun_duration':'眩晕','airborne':'击飞','airborne_time':'击飞',
        'bind_duration':'禁锢','charm_duration':'魅惑','taunt_duration':'嘲讽',
        'fear_duration':'恐惧','fear_tick':'恐惧','silence_duration':'沉默'}
# 位移型控制(值是速度/距离,非时长,不计入时长排行)
DISP_CC={'grab':'抓取','knockback_tick':'击退','knockback_speed':'击退','push_distance':'击退','pull_speed':'拉拽'}

def cc_of(blk):
    out=[]  # (类型, 时长秒[位移控为None], 显示串)
    if blk.get('slow_speed') and blk.get('slow_duration'):
        out.append(('减速',sec(blk['slow_duration']),f"减速{blk['slow_speed']}%/{sec(blk['slow_duration'])}秒"))
    elif blk.get('slow_duration'):
        out.append(('减速',sec(blk['slow_duration']),f"减速{sec(blk['slow_duration'])}秒"))
    seen=set()
    for f,zh in DUR_CC.items():
        if blk.get(f) and zh not in seen:
            seen.add(zh); t=sec(blk[f])
            out.append((zh,t,f"{zh}{t}秒"))
    for f,zh in DISP_CC.items():
        if blk.get(f) and zh not in seen:
            seen.add(zh); out.append((zh,None,zh))  # 位移控无时长
    return out

def cn2num(t):
    cn={'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
    if t.isdigit(): return int(t)
    return cn.get(t, 0)

def hits_of(blk, txt):
    """每次施放的命中段数(多段/DOT/多发)。优先级: hit_count > 文本N发次 > DOT跳数 > interval连射。"""
    if isinstance(blk.get('hit_count'),(int,float)) and blk['hit_count']>1:
        return int(blk['hit_count'])
    m=re.search(r'([一二三四五六七八九两\d]+)\s*(发|次|连|段|枚|道)',txt)
    if m:
        n=cn2num(m.group(1))
        if 2<=n<=12: return n
    if blk.get('attack_tick') and blk.get('attack_period'):          # DOT: 持续帧/跳间隔
        return max(1,round(blk['attack_tick']/blk['attack_period']))
    if blk.get('interval') and blk.get('duration') and blk['duration']>blk['interval']:  # 连射窗口/间隔
        return max(1,round(blk['duration']/blk['interval']))
    return 1

def block_slots(h):
    """按槽位名映射数据块 → {1:blk,2:blk,'ult':blk}，修正 skill/skill1/heal_skill/skill2 命名与数量不一致导致的错位。"""
    blocks=[(sk,sv) for sk,sv in h.items() if sk not in META and isinstance(sv,dict)]
    has1=any(sk in ('skill1','heal_skill') for sk,_ in blocks)
    sm={}
    for sk,sv in blocks:
        if sk=='ult': slot='ult'
        elif sk=='skill2': slot=2
        elif sk in ('skill1','heal_skill'): slot=1
        elif sk=='skill': slot=2 if has1 else 1   # 有skill1/heal_skill时,裸'skill'是二技能(如僵尸)
        else: continue
        sm.setdefault(slot,sv)
    return sm

records=[]   # 每个技能一条
for nm in ROSTER:
    h=info[n2k[nm]]; d=DESC[n2k[nm]]; s=h['stat']
    slotmap=block_slots(h)
    dkeys=[x for x in ('skill','skill2','ult') if x in d]
    dt='AP法术' if (s['magic_power']>0 or 'AP' in h['tags'] or 'Magic' in h['tags']) else 'AD物理'
    for dk in dkeys:
        slot={'skill':1,'skill2':2,'ult':'ult'}[dk]
        blk=slotmap.get(slot,{})
        txt=clean(d[dk])
        tg,sub=targeting(txt)
        ccs=cc_of(blk)
        # 统一系数: 系数字段名因英雄而异(attack_ratio/ap_ratio/magic_ratio), 取非零者
        _coef=next((blk[f] for f in ('attack_ratio','ap_ratio','magic_ratio','damage_ratio') if isinstance(blk.get(f),(int,float)) and blk.get(f)),0)
        # scale: 优先描述文本判定; 文本未提"攻击力/法术强度"时(如步枪手一技能)按系数字段名兜底, 再退英雄伤害类型
        scale='AP' if '法术强度' in txt else ('AD' if '攻击力' in txt else None)
        if scale is None and (_coef or blk.get('attack') or blk.get('damage')):
            if (isinstance(blk.get('ap_ratio'),(int,float)) and blk.get('ap_ratio')) or (isinstance(blk.get('magic_ratio'),(int,float)) and blk.get('magic_ratio')):
                scale='AP'
            elif isinstance(blk.get('attack_ratio'),(int,float)) and blk.get('attack_ratio'):
                scale='AD'
            else:
                scale='AP' if dt=='AP法术' else 'AD'
        records.append(dict(hero=nm,slot={1:'一技能',2:'二技能','ult':'终极'}[slot], scale=scale, coef=_coef,
            hits=hits_of(blk,txt), aoe=is_aoe(txt),
            cd=sec(blk['cooltime']) if blk.get('cooltime') else None,
            prewind=sec(blk['start_timing']) if blk.get('start_timing') else None,
            targeting=tg,submech=sub,
            cc=ccs, cc_max=max([c[1] for c in ccs if c[1] is not None],default=0),
            has_cc=len(ccs)>0,
            atk_ratio=blk.get('attack_ratio',0) if isinstance(blk.get('attack_ratio'),(int,float)) else 0,
            ap_ratio=(blk.get('ap_ratio') if isinstance(blk.get('ap_ratio'),(int,float)) else blk.get('magic_ratio',0) if isinstance(blk.get('magic_ratio'),(int,float)) else 0),
            base_dmg=(blk['attack'] if isinstance(blk.get('attack'),(int,float)) else blk['damage'] if isinstance(blk.get('damage'),(int,float)) else 0),  # 召唤类技能attack是嵌套块,需数值保护
            heal=(blk.get('heal') if isinstance(blk.get('heal'),(int,float)) else blk.get('heal_self',0) if isinstance(blk.get('heal_self'),(int,float)) else 0),
            shield=blk.get('shield',0) if isinstance(blk.get('shield'),(int,float)) else 0,
            range=blk.get('range',0)//1000, dmg_type=dt, text=txt))

json.dump(records,open(data('skill_records.json'),'w'),ensure_ascii=False,indent=1)

# ====== 排行参考文档 ======
O=[];W=O.append
W("# 技能数据排行参考（V0-初始）\n")
W("> 全25英雄共 "+str(len(records))+" 个技能（一/二/终极）的横向数据排行，作为英雄分析中各类结论（如「控制频繁」「爆发高」）的**客观依据**。\n")
W("> 时间单位已换算为秒（60帧=1秒）。本表与英雄分析文档共享同一数据源。\n")

W("## 1. 指向性分布\n")
tg=defaultdict(list)
for r in records: tg[(r['targeting'],r['submech'])].append(f"{r['hero']}{r['slot']}")
W("> **自动战斗下，指向性决定命中可靠性**（非玩家操作）：指向性技能锁定必中；非指向性（弹道/范围/位移）依赖站位、可能落空。\n")
W("| 类别 | 机制 | 数量 | 占比 |\n|---|---|--:|--:|")
ndir=sum(1 for r in records if r['targeting']=='指向性')
W(f"| **指向性（必中）** | — | {ndir} | {round(100*ndir/len(records))}% |")
W(f"| **非指向性（可落空）** | — | {len(records)-ndir} | {round(100*(len(records)-ndir)/len(records))}% |")
for (t,sub),lst in sorted(tg.items()):
    W(f"| {t} | {sub} | {len(lst)} | |")

W("\n## 2. 控制时长排行（硬控+软控，取技能最长控制）\n")
ccrecs=[r for r in records if r['cc_max']>0]
ccrecs.sort(key=lambda x:-x['cc_max'])
W("| 排名 | 英雄 | 技能 | 控制效果 | 时长(秒) | 指向性 |\n|--:|---|---|---|--:|---|")
for i,r in enumerate(ccrecs,1):
    eff='，'.join(c[2] for c in r['cc'])
    W(f"| {i} | {r['hero']} | {r['slot']} | {eff} | {r['cc_max']} | {r['targeting']} |")

W("\n## 3. 冷却排行（越短=越频繁）\n")
cdrecs=[r for r in records if r['cd'] is not None and r['slot']!='终极']
cdrecs.sort(key=lambda x:x['cd'])
W("**非终极技能（一/二技能）冷却最短 Top15：**\n")
W("| 排名 | 英雄 | 技能 | 冷却(秒) |\n|--:|---|---|--:|")
for i,r in enumerate(cdrecs[:15],1):
    W(f"| {i} | {r['hero']} | {r['slot']} | {r['cd']} |")
ults=[r for r in records if r['slot']=='终极' and r['cd']]
ults.sort(key=lambda x:x['cd'])
W("\n**终极技能冷却（越短越能频繁开大）：**\n")
W("| 英雄 | 终极冷却(秒) |\n|---|--:|")
for r in ults: W(f"| {r['hero']} | {r['cd']} |")

W("\n## 4. 前摇排行（越短=出手越快/越难打断）\n")
pw=[r for r in records if r['prewind'] is not None]
pw.sort(key=lambda x:x['prewind'])
W("| 最快出手 Top10 | 英雄 | 技能 | 前摇(秒) |\n|--:|---|---|--:|")
for i,r in enumerate(pw[:10],1):
    W(f"| {i} | {r['hero']} | {r['slot']} | {r['prewind']} |")

W("\n## 5. 治疗/护盾排行（基础值，不含系数）\n")
hp=[r for r in records if r['heal']>0 or r['shield']>0]
hp.sort(key=lambda x:-(x['heal']+x['shield']))
W("| 英雄 | 技能 | 治疗 | 护盾 |\n|---|---|--:|--:|")
for r in hp: W(f"| {r['hero']} | {r['slot']} | {r['heal'] or '—'} | {r['shield'] or '—'} |")

W("\n## 6. 技能爆发系数排行（衡量单技能伤害倍率）\n")
W("> **有效系数 = 单段系数 × 命中段数**（多段/DOT/多发技能一次施放打多下）。按有效系数排序，反映真实单技能爆发。\n")
br=[r for r in records if r['coef']>0]
br.sort(key=lambda x:-(x['coef']*x.get('hits',1)))
W("| 排名 | 英雄 | 技能 | 单段系数% | 段数 | 有效系数% | 伤害类型 |\n|--:|---|---|--:|--:|--:|---|")
for i,r in enumerate(br[:15],1):
    h=r.get('hits',1)
    W(f"| {i} | {r['hero']} | {r['slot']} | {r['coef']} | {('×'+str(h)) if h>1 else '—'} | {r['coef']*h} | {r['dmg_type']} |")

open(os.path.join(HERODIR,'技能数据排行.md'),'w').write('\n'.join(O))
print("已生成技能数据排行.md, 技能总数:",len(records))
# 打印指向性分布供核对
print("\n指向性分布:")
for (t,sub),lst in sorted(tg.items()): print(f"  {t}/{sub}: {len(lst)}")
