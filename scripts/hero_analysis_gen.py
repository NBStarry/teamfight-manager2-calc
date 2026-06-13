# -*- coding: utf-8 -*-
"""英雄分析批量生成器 v3：整合5点反馈。
反馈1: 结论引用排行数据。 反馈2: 指向性=命中可靠性(已验证自动战斗)。
反馈3: 出装收益算法(金币效率+边际增益)。 反馈4: 协同克制点名。 反馈5: 同模板对比独立成文。"""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data, HERODIR
from fillph import fillph
from collections import defaultdict

INFO=json.load(open(data('champion_info.json')))
TXT=json.load(open(data('champion_text.json')))['zh-hans']
DESC=TXT['description']
ITEMS=json.load(open(data('items.json')))
SK=json.load(open(data('skill_records.json')))
ROSTER="僧侣 僵尸 剑客 双刀客 吸血鬼 处刑人 寒冰法师 巫女 弓箭手 忍者 快枪手 恶魔 格斗家 棒行者 步枪手 火焰法师 牧师 狂战士 赌徒 重锤手 长枪兵 食人魔 骑兵 骑士 魔剑士".split()
n2k={v['name']:k for k,v in DESC.items()}
CATMAP={'Melee':'战士','Range':'射手','Magician':'法师','Util':'辅助','Assassin':'刺客'}
TAGMAP={'AD':'物理','AP':'法术','Tank':'坦克','CC':'控制','Heal':'治疗','Shield':'护盾','Magic':'魔法','Dot':'持续伤害','Range':'远程'}
META={'stat','growth','attack','attaca','category','tags'}
OUTDIR=HERODIR
os.makedirs(OUTDIR,exist_ok=True)
def ab(h): return h.get('attack') or h.get('attaca') or {}
def num(x): return x if isinstance(x,(int,float)) else 0
def sec(v): return round(v/60,2)
def skof(nm): return [r for r in SK if r['hero']==nm]

# ---------- 英雄记录 ----------
def build(nm):
    h=INFO[n2k[nm]]; s=h['stat']; a=ab(h); gr=h['growth']
    ct=a.get('cooltime',0); aspd=round(60/ct,3) if ct else 0
    return dict(nm=nm,key=n2k[nm],cat=CATMAP[h['category']],rawtags=h['tags'],
        tags=[TAGMAP.get(t,t) for t in h['tags']],
        atk=s['attack'],ap=s['magic_power'],aspd=aspd,hp=s['hp'],ar=s['defence'],mr=s['magic_resistance'],
        ms=s['move_speed'],range=a.get('range',0)//1000,
        g_atk=gr['attack'],g_ap=gr['magic_power'],g_hp=gr['hp'],g_def=gr['defence'],g_mr=gr['magic_resistance'],
        dps=round(s['attack']*aspd,1),ehp_p=round(s['hp']*(100+s['defence'])/100),ehp_m=round(s['hp']*(100+s['magic_resistance'])/100),
        is_ap=('AP' in h['tags'] or 'Magic' in h['tags']),sk=skof(nm),h=h)
R={nm:build(nm) for nm in ROSTER}

def rank(nm,field,reverse=True):
    vals=sorted([R[x][field] for x in ROSTER],reverse=reverse)
    return vals.index(R[nm][field])+1
def pctile(nm,field):
    rk=rank(nm,field); return rk, round(100*(len(ROSTER)-rk+1)/len(ROSTER))

# ---------- 机制类别集合(供协同/克制点名) ----------
def maxcc(nm):
    cs=[c for r in R[nm]['sk'] for c in r['cc'] if c[1] is not None]
    return max(cs,key=lambda x:x[1]) if cs else None
HEALCUT=[nm for nm in ROSTER if any('unhealable' in f or 'heal_reduce' in f for sk,sv in INFO[n2k[nm]].items() if isinstance(sv,dict) for f in sv)]
MOBILE=[nm for nm in ROSTER if any(r['submech']=='位移突进' for r in R[nm]['sk']) or R[nm]['ms']>=1100]
RANGED=[nm for nm in ROSTER if R[nm]['range']>=50]
BURST=[nm for nm in ROSTER if max([num(r['coef']) for r in R[nm]['sk']],default=0)>=150]
HARDCC=[nm for nm in ROSTER if any(c[0] in ('眩晕','击飞','禁锢','恐惧','魅惑','嘲讽','抓取') for r in R[nm]['sk'] for c in r['cc'])]
# 治疗/护盾源仅指"治疗友方"的辅助(游戏标签), 不含自疗英雄
HEALER=[nm for nm in ROSTER if 'Heal' in R[nm]['rawtags']]
SHIELDER=[nm for nm in ROSTER if 'Shield' in R[nm]['rawtags']]
TANKY=[nm for nm in ROSTER if R[nm]['ehp_p']>=1300]
SUSTAIN=[nm for nm in ROSTER if any(r['heal']>0 for r in R[nm]['sk']) or any('vamp' in f for sk,sv in INFO[n2k[nm]].items() if isinstance(sv,dict) for f in sv) or '吸血' in ' '.join(r['text'] for r in R[nm]['sk'])]
def others(lst,nm,k=4): return [x for x in lst if x!=nm][:k]

# ---------- 出装收益模型 ----------
import statistics as _st
# 游戏内金币价值(增量定价反推, 仅6主属性有独立来源; 二级属性无独立装备故金币效率不计入)
GPV={'attack':33.3,'hp':5,'defence':25,'magic_power':16.7,'attack_speed_mult':50,'magic_resistance':8.3}
# 典型敌人抗性(全英雄中位)——穿透建模需要
ENEMY_AR=int(_st.median(R[nm]['ar'] for nm in ROSTER)); ENEMY_MR=int(_st.median(R[nm]['mr'] for nm in ROSTER))
CATZH={'AD':'攻击力','AttackSpeed':'攻击速度','Defense':'护甲','MagicResistance':'魔抗','Magic':'法强','Hp':'生命'}
STATZH={'attack':'攻击','magic_power':'法强','defence':'护甲','hp':'生命','magic_resistance':'魔抗','attack_speed_mult':'攻速%','move_speed_mult':'移速%','crit_chance':'暴击%','vamp':'吸血%','defence_penetration':'物穿%','magic_resistance_penetration':'法穿%','skill_cooldown_mult':'冷却%','toughness':'韧性','base_attack_damaged_reduce':'普攻减伤%','skill_damaged_reduce':'技能减伤%'}
# 各类T4装备直接从数据读完整属性(含全部2/3/4级属性+特效), 不手敲
def _t4(cat): return max((v for v in ITEMS.values() if v['category']==cat),key=lambda x:x['tier'])
T4={c:_t4(c) for c in ['AD','AttackSpeed','Defense','MagicResistance','Magic','Hp']}
COST=5200
def output(r,datk=0,dam=0,dap=0,crit=0,cdr=0,pen_ar=0,pen_mr=0):
    """有效输出(对典型敌人)。物理/法术分开按敌方抗性减免; cdr降技能CD; 穿透降敌抗。"""
    atk=r['atk']+datk; ap=r['ap']+dap; aspd=r['aspd']*(1+dam/100); cdm=1-cdr/100
    phys=(atk*aspd*(1+crit/100)) if not r['is_ap'] else 0  # 普攻=物理
    magic=0
    for sr in r['sk']:
        if not sr['cd'] or not sr['scale']: continue
        scl=ap if sr['scale']=='AP' else atk
        d=(num(sr['base_dmg'])+num(sr['coef'])/100*scl)*sr.get('hits',1)  # 多段/DOT/多发
        if sr.get('aoe'): d*=3.0  # 范围技能团战命中多目标
        if d<=0: continue
        dps=d/(sr['cd']*cdm)
        if sr['scale']=='AP': magic+=dps
        else: phys+=dps
    ear=ENEMY_AR*(1-pen_ar/100); emr=ENEMY_MR*(1-pen_mr/100)
    return phys*100/(100+ear)+magic*100/(100+emr)
def func_gain(r,dap=200):
    base=0;new=0
    for sr in r['sk']:
        h0=num(sr['heal'])+num(sr['shield'])
        if h0<=0: continue
        ratio=0.5
        base+=h0+ratio*r['ap']; new+=h0+ratio*(r['ap']+dap)
    return round(100*(new/base-1)) if base>0 else 0
def ehp_gain(r,dhp=0,dar=0,dmr=0,dr=0,phys=True):
    """有效生命增益%。dr=减伤%(普攻/技能减伤)直接放大有效生命。"""
    res=r['ar'] if phys else r['mr']
    base=r['hp']*(100+res)/100
    new=(r['hp']+dhp)*(100+res+(dar if phys else dmr))/100/(1-dr/100)
    return round(100*(new/base-1))
def item_table(r):
    base_out=output(r); rows=[]
    for cat,it in T4.items():
        st=it['stat']
        eff=round(100*sum(GPV.get(k,0)*v for k,v in st.items())/COST)
        # 输出增益: 一次性把该装备所有影响输出的属性都传进去(主属性+暴击+冷却+穿透)
        og=round(100*(output(r,datk=st.get('attack',0),dam=st.get('attack_speed_mult',0),dap=st.get('magic_power',0),
                              crit=st.get('crit_chance',0),cdr=st.get('skill_cooldown_mult',0),
                              pen_ar=st.get('defence_penetration',0),pen_mr=st.get('magic_resistance_penetration',0))/base_out-1)) if base_out else 0
        pp=ehp_gain(r,dhp=st.get('hp',0),dar=st.get('defence',0),dr=st.get('base_attack_damaged_reduce',0),phys=True)
        mp=ehp_gain(r,dhp=st.get('hp',0),dmr=st.get('magic_resistance',0),dr=st.get('skill_damaged_reduce',0),phys=False)
        fg=func_gain(r) if cat=='Magic' else 0
        # 附加(难量化为单一数字的): 吸血续航估算、韧性、移速、特效
        extra=[]
        if st.get('vamp'): extra.append(f"吸血{st['vamp']}%≈{int(round(output(r)*st['vamp']/100))}HP/秒续航")
        if st.get('toughness'): extra.append(f"韧性{st['toughness']}(缩短受控时长)")
        if st.get('move_speed_mult'): extra.append(f"移速+{st['move_speed_mult']}%")
        if it['option']:
            P=it.get('passive',{})  # 特效数值(items.json顶层非标准字段)回填占位符
            m={'Flat':P.get('flat_damage',P.get('flat_regen',0)),'Ratio':P.get('defence_ratio',P.get('max_hp_regen_ratio',0)),
               'RegenFlat':P.get('flat_regen',0),'Range':P.get('aoe_range',0)//1000,
               'DmgFlat':P.get('flat_aoe_damage',0),'DmgRatio':P.get('max_hp_aoe_ratio',0)}
            opt=re.sub(r'\{([A-Za-z]+)\}',lambda x:str(m.get(x.group(1),x.group(0))),clean(it['option']))
            extra.append("特效:"+opt)
        fullstat='、'.join(f"{STATZH.get(k,k)}+{v}" for k,v in st.items())
        rows.append(dict(cat=CATZH[cat],iname=it['name'],fullstat=fullstat,eff=eff,og=og,pp=pp,mp=mp,fg=fg,extra=extra))
    return rows

# ---------- 角色与主需求 ----------
def role_need(r):
    if '坦克' in r['tags'] or r['ehp_p']>=1400: return '坦克/前排','坦度'
    if r['cat']=='辅助': return '辅助','功能/坦度'
    if r['is_ap']: return '法术输出','法强输出'
    if r['cat'] in ('射手','刺客'): return '物理输出核心','攻击输出'
    return '物理战士','攻击/坦度兼顾'

# ---------- 出装推荐(3槽) ----------
def recommend_build(nm, r, need, its):
    """返回 (第一件, 第二件, 第三件, 依据)。对应游戏内3装备槽，每槽选一个大类。"""
    itd={it['cat']:it for it in its}
    ally_support=(r['cat']=='辅助') or any(('友方' in sr['text'] or '己方' in sr['text'] or '队友' in sr['text']) and (sr['heal'] or sr['shield']) for sr in r['sk'])
    is_healer=ally_support and (nm in HEALER or nm in SHIELDER) and itd['法强']['fg']>0
    if is_healer:
        if '坦克' in r['tags'] or r['ehp_p']>=1300:
            return '生命','法强','护甲/魔抗（看对手）', f"肉辅前排：首件生命站场抗压（+{itd['生命']['pp']}%有效生命），二件法强放大治疗/护盾（功能+{itd['法强']['fg']}%），三件补抗性"
        return '法强','生命','护甲/魔抗（看对手）', f"后排辅助：首件法强放大治疗/护盾核心功能（+{itd['法强']['fg']}%），二件生命保命，三件补抗性"
    if need=='攻击输出':
        ad,asp=itd['攻击力']['og'],itd['攻击速度']['og']
        s1='攻击力' if ad>=asp else '攻击速度'; other='攻击速度' if s1=='攻击力' else '攻击力'
        s2=other if itd[other]['og']>=30 else '生命'
        why=f"首件{s1}最大化输出（+{itd[s1]['og']}%）；" + (f"次件{s2}继续叠输出（+{itd[s2]['og']}%）" if s2==other else "次件生命保命，脆皮射手怕被秒")
        return s1,s2,'护甲/魔抗（看对手）',why
    if need=='法强输出':
        return '法强','生命','魔抗/护甲（看对手）', f"首件法强是唯一输出装（+{itd['法强']['og']}%）；法师脆，二件生命保命（+{itd['生命']['pp']}%有效生命），三件按对手补抗性"
    if need=='坦度':
        return '生命','护甲','魔抗（对面法术多则提前到二件）', f"生命同时放大物理({itd['生命']['pp']}%)与魔法({itd['生命']['mp']}%)有效生命，性价比最高；护甲应对物理、魔抗应对法术，按对手调整二三件"
    if need=='功能/坦度':
        if itd['法强']['fg']>0:
            return '法强','生命','护甲/魔抗（看对手）', f"法强放大治疗/护盾功能（+{itd['法强']['fg']}%）是辅助的输出；二件生命站场，三件补抗性"
        return '生命','护甲','魔抗（看对手）', "无治疗/护盾加成，纯肉辅助走坦度三件"
    return '攻击力','生命','护甲/魔抗（看对手）', f"半肉战士：首件攻击力转化战力（+{itd['攻击力']['og']}%），二件生命提坦度（+{itd['生命']['pp']}%），三件按对手补抗性"

# ---------- 文本清洗与技能 ----------
def clean(s):
    s=re.sub(r'<i#[^>]*>','',s); s=re.sub(r'<#[0-9a-fA-F]{6,8}>','',s)
    return re.sub(r'\s+',' ',s.replace('<>','')).strip()
def skill_role(sr):
    if sr['cc']: return '控制' + ('(先手)' if sr['slot']!='终极' else '')
    if sr['heal'] or sr['shield']: return '保护/续航'
    if sr['submech'] in ('位移突进',): return '突进/位移'
    if num(sr['coef'])>=120 or sr['slot']=='终极': return '爆发输出'
    return '输出'

# ============ 单英雄文档 ============
def hero_doc(nm):
    r=R[nm]; O=[];W=O.append
    role,need=role_need(r)
    W(f"# {nm} · 英雄分析（V0-初始）\n")
    W("> 客观资料库 + 机制层协同。所有横向结论均引用《技能数据排行》《数值模板分析》。\n")
    # 0 速览
    W("## 0. 速览\n")
    bn={(1100,40,30):'A 重装',(1000,30,20):'B 重甲',(950,30,20):'B- 准重甲',(900,30,15):'C+ 铁炮',(900,25,15):'C 标准战士',(900,20,20):'D 法体',(900,20,15):'E 轻甲'}.get((r['hp'],r['ar'],r['mr']),f"{r['hp']}/{r['ar']}/{r['mr']}")
    W(f"- **职业** {r['cat']}　**标签** {'、'.join(r['tags'])}　**伤害类型** {'AP法术' if r['is_ap'] else 'AD物理'}　**定位** {role}")
    W(f"- **体格档** {bn}　**进攻档** 攻{r['atk']}/速{r['aspd']}（秒伤{r['dps']}）　**成长** 命+{r['g_hp']}/攻+{r['g_atk']}/法+{r['g_ap']} 每级")
    # 孪生
    s8=[x for x in ROSTER if x!=nm and (R[x]['hp'],R[x]['ar'],R[x]['mr'],R[x]['atk'],R[x]['ap'],R[x]['aspd'],R[x]['ms'],R[x]['range'])==(r['hp'],r['ar'],r['mr'],r['atk'],r['ap'],r['aspd'],r['ms'],r['range'])]
    tt=[x for x in s8 if (R[x]['g_atk'],R[x]['g_ap'],R[x]['g_hp'],R[x]['g_def'],R[x]['g_mr'])==(r['g_atk'],r['g_ap'],r['g_hp'],r['g_def'],r['g_mr'])]
    if tt: W(f"- **孪生** 与 {'、'.join(tt)} 八维+成长全等（真·孪生，详见《同模板对比》）")
    elif s8: W(f"- **孪生** 与 {'、'.join(s8)} 1级八维相同（成长分化，详见《同模板对比》）")
    W("")
    # 1 八维画像
    W("## 1. 八维数值画像\n")
    W("| 属性 | 1级 | 满级Lv12 | 25人排名 |\n|---|--:|--:|---|")
    for lab,f,gf in [('攻击力','atk','g_atk'),('法术强度','ap','g_ap'),('攻击速度','aspd',None),('生命值','hp','g_hp'),('护甲','ar','g_def'),('魔法抗性','mr','g_mr'),('攻击距离','range',None),('移动速度','ms',None)]:
        mx=r[f]+(r[gf]*11 if gf else 0); rk=rank(nm,f)
        flag='**第1**' if rk==1 else f'第{rk}/25'
        W(f"| {lab} | {r[f]} | {mx} | {flag} |")
    W(f"\n- 普攻秒伤 **{r['dps']}**（第{rank(nm,'dps')}）｜物理有效生命 **{r['ehp_p']}**（第{rank(nm,'ehp_p')}）｜魔法有效生命 **{r['ehp_m']}**（第{rank(nm,'ehp_m')}）\n")
    # 2 技能拆解
    W("## 2. 技能机制拆解\n")
    W("> 指向性=命中可靠性（本游戏自动战斗，玩家不手动施法）：指向性必中；非指向性依赖站位、可能落空。\n")
    marks={'一技能':'①','二技能':'②','终极':'★'}
    sblocks=[sv for sk,sv in INFO[r['key']].items() if sk not in META and isinstance(sv,dict)]
    for i,sr in enumerate(r['sk']):
        meta=[]
        if sr['cd'] is not None: meta.append(f"冷却{sr['cd']}秒")
        if sr['prewind'] is not None: meta.append(f"前摇{sr['prewind']}秒")
        meta.append(sr['targeting']+f"·{sr['submech']}")
        W(f"**{marks[sr['slot']]} {sr['slot']}**（{('，'.join(meta))}）｜定位：{skill_role(sr)}｜{'AP法术' if sr['scale']=='AP' else ('AD物理' if sr['scale']=='AD' else '无伤害/特殊')}")
        blk=sblocks[i] if i<len(sblocks) else {}
        W(f"> {fillph(DESC[r['key']][{'一技能':'skill','二技能':'skill2','终极':'ult'}[sr['slot']]], blk)}")
        pm=[]
        if num(sr['coef']): pm.append(f"系数{sr['coef']}%")
        if num(sr['base_dmg']): pm.append(f"基础伤害{num(sr['base_dmg'])}")
        for cz in sr['cc']: pm.append(cz[2])
        if sr['heal']: pm.append(f"治疗{sr['heal']}")
        if sr['shield']: pm.append(f"护盾{sr['shield']}")
        if pm: W(f"- 参数：{'，'.join(pm)}\n")
        else: W("")
    # 3 连招与节奏(数据驱动)
    W("## 3. 连招与节奏\n")
    ccsk=[sr for sr in r['sk'] if sr['cc']]
    order=sorted(r['sk'],key=lambda x:(0 if x['cc'] else (1 if x['submech']=='位移突进' else 2)))
    seq=' → '.join(f"{x['slot']}({skill_role(x)})" for x in order)
    W(f"- **建议出手顺序**（按机制：控制/突进先手 → 输出 → 续航）：{seq}")
    if ccsk:
        mc=maxcc(nm)
        cdmin=min([sr['cd'] for sr in r['sk'] if sr['cd'] and sr['slot']!='终极'],default=None)
        W(f"- **控制节奏**：最长控制 {mc[2] if mc else '—'}；非终极技能最短冷却 {cdmin}秒（全25英雄冷却排行见《技能数据排行》）。")
    ult=[sr for sr in r['sk'] if sr['slot']=='终极']
    if ult and ult[0]['cd']: W(f"- **终极节奏**：冷却 {ult[0]['cd']}秒，是团战节点技能。")
    pw=[sr['prewind'] for sr in r['sk'] if sr['prewind'] is not None]
    if pw: W(f"- **出手速度**：技能前摇 {min(pw)}~{max(pw)}秒，{'前摇短、容错高' if max(pw)<=0.4 else '部分技能前摇偏长，易被打断'}。")
    ndir=sum(1 for sr in r['sk'] if sr['targeting']=='非指向性')
    W(f"- **命中可靠性**：{len(r['sk'])-ndir}个指向性(必中)/{ndir}个非指向性(依赖站位)。{'技能多为指向性，命中稳定' if ndir<=1 else ('非指向技能较多，命中受站位影响大' if ndir>=2 else '')}")
    W("")
    # 4 出装收益
    W("## 4. 出装属性收益\n")
    W(f"> **收益模型**：金币效率%=主属性按游戏内金币价值÷售价（二级属性无独立装备故不计入，效率<100%的差额即由它们补偿）。增益%=用已验证DPS/有效生命公式算该装备（**含全部主+二/三/四级属性**）对**本英雄**的边际提升——穿透按典型敌人（护甲{ENEMY_AR}/魔抗{ENEMY_MR}）折算、技能冷却降CD提技能DPS、减伤%放大有效生命、暴击提普攻。吸血/韧性/移速/特效见「附加」列。{nm}为{role}，主需求 **{need}**。\n")
    W("| 装备类 | T4装备(完整属性) | 金币效率 | 输出增益 | 物理坦度 | 魔法坦度 | 功能 |\n|---|---|--:|--:|--:|--:|--:|")
    its=item_table(r)
    for it in its:
        W(f"| {it['cat']} | {it['iname']}（{it['fullstat']}） | {it['eff']}% | {it['og'] or '—'}{'%' if it['og'] else ''} | {it['pp'] or '—'}{'%' if it['pp'] else ''} | {it['mp'] or '—'}{'%' if it['mp'] else ''} | {it['fg'] or '—'}{'%' if it['fg'] else ''} |")
    # 附加效果(难量化属性/特效)
    extras=[(it['cat'],it['iname'],it['extra']) for it in its if it['extra']]
    if extras:
        W("\n**附加效果（未计入上表增益%，但有实战价值）：**")
        for c,iname,ex in extras: W(f"- {c}（{iname}）：{'；'.join(ex)}")
    # 结论: 按主需求排序
    if need in ('攻击输出','法强输出'):
        outs=sorted([it for it in its if it['og']>0],key=lambda x:-x['og'])
        surv=max(its,key=lambda x:max(x['pp'],x['mp']))
        if len(outs)>=2:
            line=f"核心 **{outs[0]['cat']}**（输出+{outs[0]['og']}%）、{outs[1]['cat']}（+{outs[1]['og']}%）；生存可补{surv['cat']}"
        elif outs:
            line=f"核心 **{outs[0]['cat']}**（输出+{outs[0]['og']}%，唯一吃{('法强' if r['is_ap'] else '攻击')}的输出装）；生存补{surv['cat']}"
        else:
            line=f"输出装收益有限，以生存装{surv['cat']}为主"
        W(f"\n- **收益结论**：作为{role}，{line}。身板偏脆需兼顾生存，坦度装堆物理/魔法缺口大的一侧每点收益最高。")
    elif need=='坦度':
        best=sorted(its,key=lambda x:-(max(x['pp'],x['mp'])))[:2]; W(f"\n- **收益结论**：作为{role}，优先坦度装；面对物理阵容堆**护甲**、法术阵容堆**魔抗/生命**。本就双抗高，缺什么补什么每点收益最大。")
    else:
        W(f"\n- **收益结论**：作为{role}，坦度装保生存、法强装强化治疗/护盾功能（法强+200可使治疗/护盾增益约+{its[ [i['cat'] for i in its].index('法强') ]['fg']}%）。")
    W("")
    # 出装推荐(对应游戏内3装备槽) —— 逻辑抽到 recommend_build
    s1,s2,s3,why=recommend_build(nm,r,need,its)
    W("**🎯 出装推荐（对应游戏内 3 个装备槽）**\n")
    W(f"| 槽位 | 推荐大类 |\n|---|---|")
    W(f"| 第一件 | **{s1}** |\n| 第二件 | {s2} |\n| 第三件 | {s3} |")
    W(f"\n- 依据：{why}。（第三件游戏内也可「交给选手判断」）\n")
    # 5 协同与克制(点名)
    W("## 5. 机制层协同与克制\n")
    W(f"> 基于客观机制（伤害{'AP法术' if r['is_ap'] else 'AD物理'}/{'有硬控' if nm in HARDCC else '无硬控'}/射程{r['range']}/{'高机动' if nm in MOBILE else '低机动'}/{'有续航' if nm in SUSTAIN else '无续航'}），从25英雄中点名机制关系。**只列机制关系，不排BP梯队、不推固定阵容。**\n")
    syn=[];cnt=[]
    if nm in HARDCC and (nm in TANKY or r['cat'] in ('战士','辅助')):
        picks=others([x for x in BURST+RANGED if x!=nm],nm,4)
        if picks: syn.append(f"**作为开团/拉控点**，先手控制能为高爆发/远程跟进创造窗口 → 机制上与 {('、'.join(dict.fromkeys(picks)))} 互补")
    if nm in BURST or r['cat']=='刺客':
        picks=others([x for x in HARDCC if x!=nm],nm,4)
        if picks: syn.append(f"**作为爆发收割点**，需要队友先手定身 → 机制上吃 {('、'.join(picks))} 的硬控开团")
    if nm in HEALER or nm in SHIELDER:
        picks=others(TANKY+BURST,nm,4)
        if picks: syn.append(f"**作为治疗/护盾源**，能放大前排/输出的续航 → 机制上服务于 {('、'.join(dict.fromkeys(picks)))}")
    if not syn: syn.append("作为通用输出，机制上与硬控开团英雄（如 "+ '、'.join(others(HARDCC,nm,3)) +"）配合最稳——它们创造的控制窗口能让其安全输出")
    for x in syn: W(f"- 协同：{x}")
    # 克制
    if r['range']<40 and nm not in MOBILE:
        cnt.append(f"近战中低机动 → 被高射程英雄放风筝：{('、'.join(others(RANGED,nm,4)))}")
    if r['range']<40 and nm in MOBILE:
        cnt.append(f"近战但有位移，仍怕持续拉开距离的远程：{('、'.join(others(RANGED,nm,3)))}")
    if nm in SUSTAIN:
        hc=others(HEALCUT,nm,3)
        if hc: cnt.append(f"依赖续航/吸血 → 被 {('、'.join(hc))} 的治疗削减针对")
    if r['is_ap']:
        cnt.append("AP伤害 → 对手可针对性堆魔抗（寂灭魔女的面纱）削弱，或被高魔抗体格（A重装/D法体）压制")
    if r['ehp_p']<1100 and not r['is_ap']:
        cnt.append("身板偏脆 → 怕高爆发刺客先手秒杀（如 "+'、'.join(others(BURST,nm,3))+"）")
    if not cnt: cnt.append("无明显机制硬克制点，主要靠数值对拼。")
    for x in cnt: W(f"- 克制：{x}")
    W("")
    return '\n'.join(O)

# ============ 同模板对比文档 ============
def body_key(nm): r=R[nm]; return (r['hp'],r['ar'],r['mr'])
def body_name(k):
    return {(1100,40,30):'A 重装',(1000,30,20):'B 重甲',(950,30,20):'B- 准重甲',(900,30,15):'C+ 铁炮',(900,25,15):'C 标准战士',(900,20,20):'D 法体',(900,20,15):'E 轻甲'}.get(k,f"{k[0]}/{k[1]}/{k[2]}")
def main_cc(nm):
    cs=[c for sr in R[nm]['sk'] for c in sr['cc']]
    if not cs: return '无'
    return '、'.join(dict.fromkeys(c[0] for c in cs))
def role_brief(nm):
    rs=[skill_role(sr) for sr in R[nm]['sk']]
    return '/'.join(dict.fromkeys(rs))

def template_doc():
    O=[];W=O.append
    W("# 同模板对比（V0-初始）\n")
    W("> 游戏用离散数值模板搭英雄，许多英雄**底子相同、靠技能区分**。本文把所有同模板英雄放在一起横向比较，\n"
      "> 便于看清「数值一样时，到底差在哪」。数据源同《数值模板分析》《技能数据排行》。\n")
    # 一、真孪生
    twin=defaultdict(list)
    for nm in ROSTER:
        r=R[nm]; twin[(r['hp'],r['ar'],r['mr'],r['atk'],r['ap'],r['aspd'],r['ms'],r['range'],r['g_atk'],r['g_ap'],r['g_hp'],r['g_def'],r['g_mr'])].append(nm)
    twins=[v for v in twin.values() if len(v)>=2]
    W("## 一、真·孪生组（八维+成长 13 项数值全等，纯靠技能区分）\n")
    W(f"共 {len(twins)} 组。每组底子完全一样，选择只取决于想要的技能机制。\n")
    for g in twins:
        r=R[g[0]]
        W(f"### {' = '.join(g)}（共用模板：生命{r['hp']}/护甲{r['ar']}/魔抗{r['mr']}/攻{r['atk']}/速{r['aspd']}）\n")
        W("| 英雄 | 伤害类型 | 主要控制 | 技能定位 | 一句话风格 |\n|---|---|---|---|---|")
        for nm in g:
            style={'僵尸':'续航坦：自疗+吸血赖场','重锤手':'控制坦：击飞/减速/击退多段锁场',
                   '寒冰法师':'单体冰控法师：点控+减速','火焰法师':'持续灼烧法师：DOT消耗',
                   '忍者':'突进刺客：位移切入','恶魔':'恐惧刺客：范围恐惧开团'}.get(nm,'—')
            W(f"| {nm} | {'AP法术' if R[nm]['is_ap'] else 'AD物理'} | {main_cc(nm)} | {role_brief(nm)} | {style} |")
        W("")
    # 二、同体格档横向
    W("## 二、按体格档横向对比（防御底子相同，看进攻与技能分化）\n")
    bodies=defaultdict(list)
    for nm in ROSTER: bodies[body_key(nm)].append(nm)
    for k in sorted(bodies,key=lambda x:(-x[0],-x[1])):
        g=bodies[k]
        if len(g)<2: continue
        W(f"### {body_name(k)}（生命{k[0]}/护甲{k[1]}/魔抗{k[2]}，{len(g)}人）\n")
        W("| 英雄 | 职业 | 进攻档(攻/速/秒伤) | 伤害类型 | 主要控制 | 续航 | 射程 |\n|---|---|---|---|---|---|--:|")
        for nm in sorted(g,key=lambda x:-R[x]['dps']):
            r=R[nm]
            W(f"| {nm} | {r['cat']} | {r['atk']}/{r['aspd']}/{r['dps']} | {'AP' if r['is_ap'] else 'AD'} | {main_cc(nm)} | {'有' if nm in SUSTAIN else '无'} | {r['range']} |")
        W("")
    # 三、同进攻档
    W("## 三、按进攻档横向对比（攻击×攻速相同，看体格与技能分化）\n")
    off=defaultdict(list)
    for nm in ROSTER: off[(R[nm]['atk'],R[nm]['aspd'])].append(nm)
    for k in sorted(off,key=lambda x:-(x[0]*x[1])):
        g=off[k]
        if len(g)<2: continue
        W(f"- **攻{k[0]}/速{k[1]}（秒伤{round(k[0]*k[1],1)}，{len(g)}人）**："
          + '；'.join(f"{nm}（{body_name(body_key(nm))[:4]}/{main_cc(nm)}）" for nm in g))
    W("")
    return '\n'.join(O)

# ============ 出装推荐总表 ============
def build_summary():
    O=[];W=O.append
    W("# 出装推荐总表（V0-初始）\n")
    W("> 25 英雄 × 3 装备槽一览，配队/BP 时速查。对应游戏内「战术→个人」出装界面，每槽选一个大类。\n")
    W("> 收益算法见各英雄文档第 4 章 / `_模板说明.md`。**第三件多为「看对手」**：对面物理多→护甲，法术多→魔抗/生命；游戏内也可设为「交给选手判断」。\n")
    order=['战士','射手','法师','辅助','刺客']
    W("| 英雄 | 职业 | 伤害 | 第一件 | 第二件 | 第三件 | 一句话依据 |")
    W("|---|---|---|---|---|---|---|")
    for cat in order:
        for nm in sorted([x for x in ROSTER if R[x]['cat']==cat],key=lambda x:x['nm'] if isinstance(x,dict) else x):
            r=R[nm]; role,need=role_need(r); its=item_table(r)
            s1,s2,s3,why=recommend_build(nm,r,need,its)
            short=why.split('；')[0].split('，')[0]
            W(f"| {nm} | {r['cat']} | {'AP' if r['is_ap'] else 'AD'} | **{s1}** | {s2} | {s3} | {short} |")
    return '\n'.join(O)

# 生成全部
for nm in ROSTER:
    open(f"{OUTDIR}/{nm}.md",'w').write(hero_doc(nm))
open(f"{OUTDIR}/同模板对比.md",'w').write(template_doc())
open(f"{OUTDIR}/出装推荐总表.md",'w').write(build_summary())
print(f"已生成 {len(ROSTER)} 个英雄分析 + 同模板对比.md + 出装推荐总表.md")
print("机制集合: 治疗削减",HEALCUT,"| 高爆发",BURST,"| 高射程",len(RANGED),"人")
