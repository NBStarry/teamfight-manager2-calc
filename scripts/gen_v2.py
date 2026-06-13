# -*- coding: utf-8 -*-
"""团战经理2 英雄数据导出 v2：仅当前进度存在的英雄，中文术语，Excel+MD，按版本目录输出"""
import json, re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data, VERDIR, VERSION
from collections import defaultdict

PATCH_VER = VERSION        # 游戏内补丁版本(默认V0-初始, 可用环境变量TFM_VERSION覆盖)
APP_VER  = "0.4.12"        # 开发者程序版本(仅备注)
SAVE = "save_20260611_182208"
OUTDIR = VERDIR

info = json.load(open(data('champion_info.json')))
TXT  = json.load(open(data('champion_text.json')))['zh-hans']
DESC = TXT['description']

ROSTER = "僧侣 僵尸 剑客 双刀客 吸血鬼 处刑人 寒冰法师 巫女 弓箭手 忍者 快枪手 恶魔 格斗家 棒行者 步枪手 火焰法师 牧师 狂战士 赌徒 重锤手 长枪兵 食人魔 骑兵 骑士 魔剑士".split()
name2key = {v['name']: k for k, v in DESC.items()}
KEYS = [name2key[n] for n in ROSTER]

CATMAP = {'Melee':'战士','Range':'射手','Magician':'法师','Util':'辅助','Assassin':'刺客'}
TAGMAP = {'AD':'物理','AP':'法术','Tank':'坦克','CC':'控制','Heal':'治疗','Shield':'护盾',
          'Magic':'魔法','Dot':'持续伤害','Range':'远程'}
META = {'stat','growth','attack','attaca','category','tags'}

# 技能参数字段 → 中文（时间类字段标 T 自动换算秒）
PARAM_ZH = {
    'attack':('基础伤害',None), 'attack_ratio':('加成比例%',None),
    'magic_ratio':('法强加成%',None),
    'heal':('治疗量',None), 'heal_self':('自疗量',None), 'heal_ratio':('治疗加成%',None),
    'heal_ap_ratio':('治疗法强加成%',None), 'heal_amount':('治疗量',None),
    'heal_attack_ratio':('治疗攻击加成%',None), 'heal_per_stack':('每层治疗',None),
    'heal_range':('治疗范围',None), 'heal_tick':('治疗间隔','T'), 'heal_period':('治疗间隔','T'),
    'heal_duration':('治疗持续','T'),
    'shield':('护盾值',None), 'shield_amount':('护盾值',None), 'shield_ratio':('护盾加成%',None),
    'shield_ap_ratio':('护盾法强加成%',None), 'shield_hp_ratio':('护盾生命加成%',None),
    'shield_attack_ratio':('护盾攻击加成%',None), 'shield_duration':('护盾持续','T'),
    'range':('施法距离',None), 'attack_range':('命中范围',None), 'area_range':('区域范围',None),
    'speed':('弹道速度',None), 'move_speed':('移速加成%',None),
    'stun':('眩晕','T'), 'stun_duration':('眩晕','T'),
    'airborne':('击飞','T'), 'airborne_time':('击飞','T'),
    'slow_speed':('减速幅度%',None), 'slow_duration':('减速持续','T'),
    'bind_duration':('禁锢','T'), 'taunt_duration':('嘲讽','T'),
    'fear_duration':('恐惧','T'), 'charm_duration':('魅惑','T'),
    'silence':('沉默','T'), 'duration':('动作时长','T'),
    'hit_count':('攻击次数',None), 'attack_count':('攻击次数',None),
    'max_hp_ratio':('最大生命比例%',None), 'execute_threshold':('斩杀线%',None),
}
# 控制类字段（用于CC分析）
CC_FIELDS = {'stun':'眩晕','stun_duration':'眩晕','airborne':'击飞','airborne_time':'击飞',
             'bind_duration':'禁锢','taunt_duration':'嘲讽','fear_duration':'恐惧',
             'charm_duration':'魅惑','slow_duration':'减速持续','slow_speed':'减速幅度'}

def clean(s):
    s = re.sub(r'<i#[^>]*>','',s); s = re.sub(r'<#[0-9a-fA-F]{6,8}>','',s)
    return re.sub(r'\s+',' ',s.replace('<>','')).strip()

def sec(v): return round(v/60,2)

def atkblock(h): return h.get('attack') or h.get('attaca') or {}

recs=[]
for k in KEYS:
    h=info[k]; st=h['stat']; gr=h['growth']; d=DESC[k]
    ct=atkblock(h).get('cooltime',0)
    a_spd=round(60/ct,3) if ct else 0
    sblocks=[(sk,sv) for sk,sv in h.items() if sk not in META and isinstance(sv,dict)]
    extra={sk:sv for sk,sv in h.items() if sk not in META and not isinstance(sv,dict)}
    recs.append(dict(key=k,name=d['name'],cat=CATMAP[h['category']],
        tags=[TAGMAP.get(t,t) for t in h['tags']],
        attack=st['attack'],ap=st['magic_power'],hp=st['hp'],defence=st['defence'],
        mr=st['magic_resistance'],ms=st['move_speed'],crit=st.get('crit_chance',0),
        g_atk=gr['attack'],g_ap=gr['magic_power'],g_hp=gr['hp'],g_def=gr['defence'],g_mr=gr['magic_resistance'],
        range=atkblock(h).get('range',0)//1000, aspd=a_spd, dps=round(st['attack']*a_spd,1),
        ehp_p=round(st['hp']*(100+st['defence'])/100), ehp_m=round(st['hp']*(100+st['magic_resistance'])/100),
        sblocks=sblocks, extra=extra, desc=d))

# 满级面板：满级=Lv.12（已用游戏内僧侣面板核对），满级值=初始+成长×11
MAXLV=12; LVUP=MAXLV-1
for r in recs:
    r['hp12']=r['hp']+r['g_hp']*LVUP
    r['def12']=r['defence']+r['g_def']*LVUP
    r['mr12']=r['mr']+r['g_mr']*LVUP
    r['atk12']=r['attack']+r['g_atk']*LVUP
    r['ap12']=r['ap']+r['g_ap']*LVUP
    r['dps12']=round(r['atk12']*r['aspd'],1)
    r['ehp_p12']=round(r['hp12']*(100+r['def12'])/100)
    r['ehp_m12']=round(r['hp12']*(100+r['mr12'])/100)

# ===== 数值模板分组（八维）=====
from collections import defaultdict as _dd, Counter as _C
import itertools as _it
def group_by(keyfn):
    g=_dd(list)
    for r in recs: g[keyfn(r)].append(r['name'])
    return g

# 八维 = 游戏英雄面板的 8 项属性
DIM8 = [('攻击力','attack'),('法术强度','ap'),('攻击速度','aspd'),('生命值','hp'),
        ('护甲','defence'),('魔法抗性','mr'),('攻击距离','range'),('移动速度','ms')]
# 每一维的离散档位（值→英雄名）
DIM_TIERS={}
for label,f in DIM8:
    t=_dd(list)
    for r in recs: t[r[f]].append(r['name'])
    DIM_TIERS[label]=sorted(t.items())

# 维度间皮尔逊相关（揭示设计耦合）
def _pearson(xs,ys):
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    cov=sum((x-mx)*(y-my) for x,y in zip(xs,ys))
    sx=sum((x-mx)**2 for x in xs)**.5; sy=sum((y-my)**2 for y in ys)**.5
    return cov/(sx*sy) if sx*sy else 0
_cols={label:[r[f] for r in recs] for label,f in DIM8}
CORR=[]
for (la,_),(lb,_) in _it.combinations(DIM8,2):
    r=_pearson(_cols[la],_cols[lb])
    if abs(r)>=0.5: CORR.append((la,lb,round(r,2)))
CORR.sort(key=lambda x:-abs(x[2]))

# 防御三件套（生命/护甲/魔抗）档位
BODY = group_by(lambda r:(r['hp'],r['defence'],r['mr']))
def body_name(hp,df,mr):
    return {(1100,40,30):'A 重装',(1000,30,20):'B 重甲',(950,30,20):'B- 准重甲',
            (900,30,15):'C+ 铁炮',(900,25,15):'C 标准战士',(900,20,20):'D 法体',
            (900,20,15):'E 轻甲'}.get((hp,df,mr),f'{hp}/{df}/{mr}')
# 进攻耦合（攻击/攻速）档位
OFFENSE = group_by(lambda r:(r['attack'],r['aspd']))
# 成长档位
GROWTH = group_by(lambda r:(r['g_atk'],r['g_ap'],r['g_hp'],r['g_def'],r['g_mr']))
# 完整八维画像（仅基础八维相同）
PROFILE8 = group_by(lambda r:(r['attack'],r['ap'],r['aspd'],r['hp'],r['defence'],r['mr'],r['range'],r['ms']))
PROFILE8_PAIRS=[v for v in PROFILE8.values() if len(v)>=2]
# 真·孪生（八维 + 成长 全同）
TWIN = group_by(lambda r:(r['attack'],r['ap'],r['aspd'],r['hp'],r['defence'],r['mr'],r['range'],r['ms'],
                          r['g_atk'],r['g_ap'],r['g_hp'],r['g_def'],r['g_mr']))
TWINS=[v for v in TWIN.values() if len(v)>=2]

def skill_rows(r):
    """返回 [(技能位, 冷却秒, 中文描述, 中文参数串)]"""
    rows=[]
    labels={'skill':'一技能','skill2':'二技能','ult':'终极技能'}
    dkeys=[x for x in ('skill','skill2','ult') if x in r['desc']]
    for idx,dk in enumerate(dkeys):
        blk=r['sblocks'][idx][1] if idx<len(r['sblocks']) else {}
        ctt=blk.get('cooltime')
        params=[]
        for f,v in blk.items():
            if f in ('cooltime','start_timing','cancelable','name','action_name','attack_type') : continue
            if isinstance(v,(dict,list)) or v in (0,None): continue
            if f in PARAM_ZH:
                zh,t=PARAM_ZH[f]
                params.append(f"{zh}={sec(v) if t=='T' else v}" + ("秒" if t=='T' else ""))
        rows.append((labels[dk], sec(ctt) if ctt else None, clean(r['desc'][dk]), '；'.join(params)))
    return rows

def cc_summary(r):
    effs=[]
    for sk,sv in r['sblocks']:
        slow_pct=sv.get('slow_speed'); slow_t=sv.get('slow_duration')
        if slow_pct and slow_t: effs.append(f"减速{slow_pct}%持续{sec(slow_t)}秒")
        elif slow_t: effs.append(f"减速持续{sec(slow_t)}秒")
        elif slow_pct: effs.append(f"减速{slow_pct}%")
        for f,zh in CC_FIELDS.items():
            if f.startswith('slow'): continue
            if sv.get(f): effs.append(f"{zh}{sec(sv[f])}秒")
    return '，'.join(dict.fromkeys(effs))

# ============ Excel ============
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb=openpyxl.Workbook()
HEAD_FILL=PatternFill('solid',fgColor='1F4E79'); HEAD_FONT=Font(bold=True,color='FFFFFF',size=11)
TITLE_FONT=Font(bold=True,size=13,color='1F4E79')
THIN=Border(*[Side(style='thin',color='CCCCCC')]*4)

def style_header(ws,row,ncol):
    for c in range(1,ncol+1):
        cell=ws.cell(row=row,column=c); cell.fill=HEAD_FILL; cell.font=HEAD_FONT
        cell.alignment=Alignment(horizontal='center')

def autowidth(ws,widths):
    for i,w in enumerate(widths,1): ws.column_dimensions[get_column_letter(i)].width=w

# --- 工作表1: 说明 ---
ws=wb.active; ws.title="说明"
meta=[("游戏","团战经理 2 (Teamfight Manager 2)"),
      ("游戏内补丁版本",PATCH_VER+"（补丁历史为空，未发生平衡补丁，英雄为初始数值）"),
      ("游戏程序版本",APP_VER+"（开发者版本，仅备注）"),("存档",SAVE),
      ("生成日期","2026-06-12"),("英雄数量(当前进度)",len(recs)),
      ("数据来源","游戏数据包 bundle.game_data 直接解析（非OCR，数值精确）"),
      ("英雄名单来源","游戏内「游戏资料→英雄信息」图鉴截图核对"),
      ("时间单位","游戏内部60帧=1秒，本表已全部换算为秒"),
      ("攻速","攻速(次/秒) = 60 ÷ 普攻间隔帧数"),
      ("普攻每秒伤害","攻击力 × 攻速（不含技能与暴击）"),
      ("物理有效生命","生命 ×(100+护甲)/100，衡量抗物理能力"),
      ("魔法有效生命","生命 ×(100+魔抗)/100，衡量抗魔法能力"),
      ("减伤公式(已验证)","已反汇编游戏代码验证：最终伤害=伤害×100/(100+防御)，与有效生命公式完全一致；穿透按 防御×(100-穿透%)/100 折减防御；任何攻击保底1点伤害"),
      ("射程单位","内部距离值÷1000")]
ws.cell(row=1,column=1,value="《团战经理2》英雄数据 "+PATCH_VER).font=Font(bold=True,size=16,color='1F4E79')
for i,(a,b) in enumerate(meta,3):
    ws.cell(row=i,column=1,value=a).font=Font(bold=True)
    ws.cell(row=i,column=2,value=str(b))
autowidth(ws,[22,70])

# --- 工作表2: 基础属性 ---
ws=wb.create_sheet("基础属性")
cols=["英雄","职业","定位标签","攻击力","法术强度","生命值","护甲","魔法抗性","移动速度",
      "攻击速度","攻击距离","普攻每秒伤害","物理有效生命","魔法有效生命"]
ws.append(cols); style_header(ws,1,len(cols))
order=['战士','射手','法师','辅助','刺客']
for r in sorted(recs,key=lambda x:(order.index(x['cat']),-x['dps'])):
    ws.append([r['name'],r['cat'],'、'.join(r['tags']),r['attack'],r['ap'],r['hp'],r['defence'],
               r['mr'],r['ms'],r['aspd'],r['range'],r['dps'],r['ehp_p'],r['ehp_m']])
autowidth(ws,[12,8,24,8,9,8,7,9,9,9,9,12,12,12])
ws.freeze_panes="B2"
for row in ws.iter_rows(min_row=2):
    for c in row: c.border=THIN

# --- 工作表3: 升级成长 ---
ws=wb.create_sheet("升级成长")
cols=["英雄","职业","攻击力/级","法强/级","生命/级","护甲/级","魔抗/级","综合成长分"]
ws.append(cols); style_header(ws,1,len(cols))
gs=lambda r: r['g_hp']+5*r['g_atk']+5*r['g_ap']
for r in sorted(recs,key=gs,reverse=True):
    ws.append([r['name'],r['cat'],r['g_atk'],r['g_ap'],r['g_hp'],r['g_def'],r['g_mr'],gs(r)])
autowidth(ws,[12,8,10,9,9,9,9,11])
ws.freeze_panes="A2"
for row in ws.iter_rows(min_row=2):
    for c in row: c.border=THIN

# --- 工作表4: 技能详情 ---
ws=wb.create_sheet("技能详情")
cols=["英雄","职业","技能位","冷却(秒)","技能描述","关键参数"]
ws.append(cols); style_header(ws,1,len(cols))
for r in sorted(recs,key=lambda x:(order.index(x['cat']),x['name'])):
    for lab,ctt,txt,params in skill_rows(r):
        ws.append([r['name'],r['cat'],lab,ctt,txt,params])
autowidth(ws,[12,8,10,9,95,55])
ws.freeze_panes="A2"
for row in ws.iter_rows(min_row=2):
    for c in row:
        c.border=THIN
        if c.column in (5,6): c.alignment=Alignment(wrap_text=True,vertical='top')

# --- 工作表5: 数值分析 ---
ws=wb.create_sheet("数值分析")
row=1
def block(title,header,data,widths=None):
    global row
    ws.cell(row=row,column=1,value=title).font=TITLE_FONT; row+=1
    for c,h in enumerate(header,1):
        cell=ws.cell(row=row,column=c,value=h); cell.fill=HEAD_FILL; cell.font=HEAD_FONT
    row+=1
    for d in data:
        for c,v in enumerate(d,1): ws.cell(row=row,column=c,value=v).border=THIN
        row+=1
    row+=1

block("普攻每秒伤害 前10（仅普攻持续输出）",["排名","英雄","职业","攻击力","攻速","每秒伤害"],
      [(i,r['name'],r['cat'],r['attack'],r['aspd'],r['dps']) for i,r in enumerate(sorted(recs,key=lambda x:-x['dps'])[:10],1)])
block("物理坦度 前10",["排名","英雄","生命","护甲","物理有效生命"],
      [(i,r['name'],r['hp'],r['defence'],r['ehp_p']) for i,r in enumerate(sorted(recs,key=lambda x:-x['ehp_p'])[:10],1)])
block("魔法坦度 前10",["排名","英雄","生命","魔抗","魔法有效生命"],
      [(i,r['name'],r['hp'],r['mr'],r['ehp_m']) for i,r in enumerate(sorted(recs,key=lambda x:-x['ehp_m'])[:10],1)])
block("攻击距离 前10",["排名","英雄","职业","攻击距离"],
      [(i,r['name'],r['cat'],r['range']) for i,r in enumerate(sorted(recs,key=lambda x:-x['range'])[:10],1)])
block("后期成长潜力 前10（综合成长分=生命/级+5×攻击/级+5×法强/级）",
      ["排名","英雄","职业","综合成长分","生命/级","攻击/级","法强/级"],
      [(i,r['name'],r['cat'],gs(r),r['g_hp'],r['g_atk'],r['g_ap']) for i,r in enumerate(sorted(recs,key=gs,reverse=True)[:10],1)])
ccdata=[(r['name'],r['cat'],cc_summary(r)) for r in recs if cc_summary(r)]
block(f"控制能力一览（共{len(ccdata)}名英雄带控制）",["英雄","职业","控制效果"],ccdata)
hs=[]
for r in recs:
    if '治疗' in r['tags'] or '护盾' in r['tags']:
        parts=[]
        for lab,ctt,txt,params in skill_rows(r):
            zh=[p for p in params.split('；') if ('治疗' in p or '护盾' in p or '自疗' in p)]
            if zh: parts.append(f"{lab}：{'，'.join(zh)}")
        hs.append((r['name'],r['cat'],'；'.join(parts)))
block("治疗与护盾能力（辅助核心）",["英雄","职业","治疗/护盾参数"],hs)
med_e=sorted(x['ehp_p'] for x in recs)[len(recs)//2]; med_d=sorted(x['dps'] for x in recs)[len(recs)//2]
quad=defaultdict(list)
for r in recs:
    q=('高坦度高输出(全能型)' if r['ehp_p']>=med_e and r['dps']>=med_d else
       '高坦度低输出(肉盾型)' if r['ehp_p']>=med_e else
       '低坦度高输出(脆皮输出型)' if r['dps']>=med_d else '低坦度低输出(功能型/法核)')
    quad[q].append(r['name'])
block(f"定位四象限（中位线：物理有效生命{med_e}，普攻每秒伤害{med_d}）",["象限","英雄"],
      [(q,'、'.join(v)) for q,v in quad.items()])
autowidth(ws,[14,12,14,12,12,12,12])
ws.column_dimensions['B'].width=14; ws.column_dimensions['C'].width=60

# --- 工作表6: 数值模板 ---
ws=wb.create_sheet("数值模板")
row=1
def block2(title,header,data,note=None):
    global row
    ws.cell(row=row,column=1,value=title).font=TITLE_FONT; row+=1
    if note:
        ws.cell(row=row,column=1,value=note).font=Font(italic=True,color='666666'); row+=1
    for c,h in enumerate(header,1):
        cell=ws.cell(row=row,column=c,value=h); cell.fill=HEAD_FILL; cell.font=HEAD_FONT
    row+=1
    for d in data:
        for c,v in enumerate(d,1): ws.cell(row=row,column=c,value=v).border=THIN
        row+=1
    row+=1
block2("八维各自的离散档位",
       ["属性","档位数","取值分布（值×英雄数）"],
       [(label,len(DIM_TIERS[label]),"  ".join(f"{v}×{len(ns)}" for v,ns in DIM_TIERS[label])) for label,_ in DIM8],
       note="每一维只取少数固定值；生命/护甲档位最规整，射程最分散")
block2("维度间相关性（八维不是独立的，|r|≥0.5）",
       ["维度A","维度B","相关r","含义"],
       [(a,b,r,("正相关：绑定联动" if r>0 else "负相关：强制取舍")) for a,b,r in CORR],
       note="三大规律：①防御三件套锁死(生命/护甲/魔抗 r≈+0.9) ②攻防强制取舍(攻击↔魔抗 -0.73) ③射程换机动(射程↔移速 -0.71)")
block2("体格档（防御三维浓缩，生命/护甲/魔抗锁死）",
       ["体格档","生命","护甲","魔抗","物理有效生命","数量","英雄"],
       [(body_name(*k),k[0],k[1],k[2],round(k[0]*(100+k[1])/100),len(v),'、'.join(v))
        for k,v in sorted(BODY.items(),key=lambda x:(-x[0][0],-x[0][1]))])
block2("进攻档（攻击×攻速 → 普攻秒伤）",
       ["攻击","攻速","普攻秒伤","数量","英雄"],
       [(k[0],k[1],round(k[0]*k[1],1),len(v),'、'.join(v)) for k,v in sorted(OFFENSE.items(),key=lambda x:-(x[0][0]*x[0][1]))])
block2("成长档（升级时八维怎么涨）",["攻击/级","法强/级","生命/级","护甲/级","魔抗/级","数量","英雄"],
       [(k[0],k[1],k[2],k[3],k[4],len(v),'、'.join(v)) for k,v in sorted(GROWTH.items(),key=lambda x:-len(x[1]))])
twin_set={frozenset(v) for v in TWINS}
block2("完整八维画像聚类（底子全等的英雄）",
       ["八维相同组","攻击","法强","攻速","生命","护甲","魔抗","射程","移速","成长是否也同"],
       [(' = '.join(v),*(lambda r:(r['attack'],r['ap'],r['aspd'],r['hp'],r['defence'],r['mr'],r['range'],r['ms'],
         "真·孪生(连成长全同)" if frozenset(v) in twin_set else "仅八维同(成长分化)"))(next(x for x in recs if x['name']==v[0])))
        for v in PROFILE8_PAIRS],
       note=f"25英雄共{len(PROFILE8)}种画像；{len(PROFILE8_PAIRS)}组八维全同，其中{len(TWINS)}组连成长也同")
autowidth(ws,[22,9,9,9,12,9,9,9,9,18])
ws.column_dimensions['C'].width=46; ws.column_dimensions['G'].width=40; ws.column_dimensions['J'].width=18

# --- 工作表7: 满级面板 ---
ws=wb.create_sheet("满级面板Lv12")
cols=["英雄","职业","满级攻击","满级法强","满级生命","满级护甲","满级魔抗","满级攻速","满级秒伤","满级物理有效生命","满级魔法有效生命"]
ws.append(cols); style_header(ws,1,len(cols))
for r in sorted(recs,key=lambda x:(order.index(x['cat']),-x['ehp_p12'])):
    ws.append([r['name'],r['cat'],r['atk12'],r['ap12'],r['hp12'],r['def12'],r['mr12'],r['aspd'],r['dps12'],r['ehp_p12'],r['ehp_m12']])
autowidth(ws,[12,8,10,10,10,10,10,9,10,16,16])
ws.freeze_panes="B2"
ws.cell(row=ws.max_row+2,column=1,value="满级=Lv.12，满级面板=初始+成长×11（已用游戏内僧侣面板核对）").font=Font(italic=True,color='666666')
for rr in ws.iter_rows(min_row=2,max_row=len(recs)+1):
    for c in rr: c.border=THIN

xlsx_path=f"{OUTDIR}/团战经理2-英雄数据-{PATCH_VER}.xlsx"
wb.save(xlsx_path)
print("XLSX:",xlsx_path)

# ============ Markdown ============
out=[]; W=out.append
W(f"# 《团战经理 2》英雄数据与数值分析（游戏内版本 {PATCH_VER}）\n")
W(f"> **游戏内补丁版本：{PATCH_VER}**（补丁历史为空——本存档尚未发生平衡补丁，以下均为英雄初始数值，游戏内日期 2026年2月16日）  ")
W(f"> 存档 `{SAVE}` ｜ 游戏程序版本 {APP_VER}（开发者版本，与进度无关，仅备注）｜ 生成日期 2026-06-12  ")
W(f"> 当前进度可用英雄 **{len(recs)} 个**（名单经游戏内「英雄信息」图鉴逐一核对，仅含本存档真实存在的英雄）  ")
W("> 数值来自游戏数据包 `bundle.game_data` 直接解析，非截图识别，100% 准确。")
W("> 表格数据另见同目录 **Excel 文件**（5 个工作表，含筛选/冻结表头，建议用 Excel 查看大表）。\n")
W("**单位说明**：游戏内部 60 帧=1 秒，本文已全部换算；攻速=60÷普攻间隔；"
  "普攻每秒伤害=攻击力×攻速；物理/魔法有效生命=生命×(100+护甲或魔抗)/100；攻击距离=内部值÷1000。  ")
W("**减伤公式已验证**：反汇编游戏伤害函数确认 最终伤害=伤害×100/(100+防御)，与本文有效生命口径完全一致（另：穿透按百分比折减防御，攻击保底1点伤害）。\n")
W("---\n")
W("## 1. 阵容总览\n")
catc=defaultdict(list)
for r in recs: catc[r['cat']].append(r['name'])
W("| 职业 | 数量 | 英雄 |\n|---|--:|---|")
for c in order: W(f"| {c} | {len(catc[c])} | {'、'.join(catc[c])} |")
tagc=defaultdict(int)
for r in recs:
    for t in r['tags']: tagc[t]+=1
W("\n**定位标签分布**：" + "，".join(f"{t}×{n}" for t,n in sorted(tagc.items(),key=lambda x:-x[1])) + "\n")
W("## 2. 基础属性总表（1 级）\n")
W("| 英雄 | 职业 | 攻击 | 法强 | 生命 | 护甲 | 魔抗 | 移速 | 攻速 | 距离 | 秒伤 | 物理有效生命 | 魔法有效生命 | 标签 |")
W("|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|")
for r in sorted(recs,key=lambda x:(order.index(x['cat']),-x['dps'])):
    W(f"| {r['name']} | {r['cat']} | {r['attack']} | {r['ap']} | {r['hp']} | {r['defence']} | {r['mr']} | "
      f"{r['ms']} | {r['aspd']} | {r['range']} | {r['dps']} | {r['ehp_p']} | {r['ehp_m']} | {'、'.join(r['tags'])} |")
W("\n## 3. 升级成长表\n")
W("| 英雄 | 攻击/级 | 法强/级 | 生命/级 | 护甲/级 | 魔抗/级 | 综合成长分 |\n|---|--:|--:|--:|--:|--:|--:|")
for r in sorted(recs,key=gs,reverse=True):
    W(f"| {r['name']} | {r['g_atk']} | {r['g_ap']} | {r['g_hp']} | {r['g_def']} | {r['g_mr']} | {gs(r)} |")
W("\n## 4. 数值分析\n")
W("### 4.1 普攻输出榜（每秒伤害 前10）\n")
W("| 排名 | 英雄 | 职业 | 攻击力 | 攻速 | 每秒伤害 |\n|--:|---|---|--:|--:|--:|")
for i,r in enumerate(sorted(recs,key=lambda x:-x['dps'])[:10],1):
    W(f"| {i} | {r['name']} | {r['cat']} | {r['attack']} | {r['aspd']} | {r['dps']} |")
W("\n### 4.2 坦度榜（有效生命 前8）\n")
W("**抗物理：**\n\n| 排名 | 英雄 | 生命 | 护甲 | 物理有效生命 |\n|--:|---|--:|--:|--:|")
for i,r in enumerate(sorted(recs,key=lambda x:-x['ehp_p'])[:8],1):
    W(f"| {i} | {r['name']} | {r['hp']} | {r['defence']} | {r['ehp_p']} |")
W("\n**抗魔法：**\n\n| 排名 | 英雄 | 生命 | 魔抗 | 魔法有效生命 |\n|--:|---|--:|--:|--:|")
for i,r in enumerate(sorted(recs,key=lambda x:-x['ehp_m'])[:8],1):
    W(f"| {i} | {r['name']} | {r['hp']} | {r['mr']} | {r['ehp_m']} |")
W("\n### 4.3 后期成长潜力 前10\n")
W("| 排名 | 英雄 | 职业 | 综合成长分 | 生命/级 | 攻击/级 | 法强/级 |\n|--:|---|---|--:|--:|--:|--:|")
for i,r in enumerate(sorted(recs,key=gs,reverse=True)[:10],1):
    W(f"| {i} | {r['name']} | {r['cat']} | {gs(r)} | {r['g_hp']} | {r['g_atk']} | {r['g_ap']} |")
W("\n### 4.4 控制能力一览\n")
W("| 英雄 | 职业 | 控制效果 |\n|---|---|---|")
for n,c,e in ccdata: W(f"| {n} | {c} | {e} |")
W(f"\n*共 {len(ccdata)} 名英雄带控制效果。*\n")
W("### 4.5 治疗与护盾\n")
W("| 英雄 | 职业 | 治疗/护盾参数 |\n|---|---|---|")
for n,c,e in hs: W(f"| {n} | {c} | {e} |")
W("\n### 4.6 定位四象限\n")
W(f"（中位线：物理有效生命 {med_e}，普攻每秒伤害 {med_d}）\n")
for q in ['高坦度高输出(全能型)','低坦度高输出(脆皮输出型)','高坦度低输出(肉盾型)','低坦度低输出(功能型/法核)']:
    if quad.get(q): W(f"- **{q}**：{'、'.join(quad[q])}")
W("\n---\n")

# ===== 第5章：数值模板分析（八维）=====
W("## 5. 数值模板分析（八维）\n")
W("> 游戏英雄面板有 **8 项属性**（攻击力、法术强度、攻击速度、生命值、护甲、魔法抗性、攻击距离、移动速度）。"
  "游戏并非逐个英雄手调，而是给每一维定几个**离散档位**，再按规则组合。下面把八维全部拆开看。\n")

W("### 5.1 八维各自的离散档位\n")
W("> 每一维只取少数几个固定值。维度越「靠数值定位」（生命/护甲）档位越少越规整；越「靠机制定位」（射程）档位越散。\n")
W("| 属性 | 档位数 | 取值分布（值×英雄数） |\n|---|--:|---|")
for label,_ in DIM8:
    tiers=DIM_TIERS[label]
    dist="　".join(f"{v}×{len(ns)}" for v,ns in tiers)
    W(f"| {label} | {len(tiers)} | {dist} |")
W("")

W("### 5.2 维度间的设计耦合（八维不是独立的）\n")
W("> 对 25 个英雄的八维做两两相关性分析（皮尔逊 r，|r|≥0.5 才列出），暴露了游戏的核心配数规则：\n")
W("| 维度 A | 维度 B | 相关 r | 含义 |\n|---|---|--:|---|")
def corr_meaning(a,b,r):
    if r>0: return "正相关：同涨同跌，绑定联动"
    return "负相关：此消彼长，强制取舍"
for a,b,r in CORR:
    W(f"| {a} | {b} | {r:+.2f} | {corr_meaning(a,b,r)} |")
W("\n**三条核心设计规律：**\n")
W("1. **防御三件套锁死**：生命↔护甲↔魔抗 三者强正相关（r 高达 +0.94）——肉的英雄三维全肉，脆的三维全脆，不存在「高血薄甲」的拆分。所以可以用单一「体格档」概括防御面（见 5.3）。\n")
W("2. **攻防强制取舍**：攻击/攻速 与 生命/魔抗 显著负相关（攻击↔魔抗 r=−0.73）——高输出必然薄皮，这是游戏强制的「玻璃大炮」原则，杜绝又肉又高伤。\n")
W("3. **射程换机动**：攻击距离↔移动速度 r=−0.71——远程英雄移速慢、近战英雄移速快，射程优势用机动性补偿平衡。\n")

W("### 5.3 体格档（防御三维的浓缩）\n")
W("> 既然防御三件套锁死，就能把生命/护甲/魔抗压成一个「体格档」。全 25 英雄只用 7 种体格：\n")
W("| 体格档 | 生命 | 护甲 | 魔抗 | 物理有效生命 | 数量 | 英雄 |\n|---|--:|--:|--:|--:|--:|---|")
for (hp,df,mr),names in sorted(BODY.items(),key=lambda x:(-x[0][0],-x[0][1])):
    ehp=round(hp*(100+df)/100)
    W(f"| {body_name(hp,df,mr)} | {hp} | {df} | {mr} | {ehp} | {len(names)} | {'、'.join(names)} |")
W("")

W("### 5.4 进攻档（攻击 × 攻速）\n")
W("> 攻击与攻速正相关（r=+0.73），两者组合成进攻档，直接决定普攻每秒伤害（DPS）。\n")
W("| 攻击 | 攻速 | 普攻秒伤 | 数量 | 英雄 |\n|--:|--:|--:|--:|---|")
for (atk,aspd),names in sorted(OFFENSE.items(),key=lambda x:-(x[0][0]*x[0][1])):
    W(f"| {atk} | {aspd} | {round(atk*aspd,1)} | {len(names)} | {'、'.join(names)} |")
W("")

W("### 5.5 成长档（升级时八维怎么涨）\n")
W("> 成长同样是离散模板。同体格的英雄可走不同成长档，区分「越肉」还是「越肿输出」。\n")
W("| 攻击/级 | 法强/级 | 生命/级 | 护甲/级 | 魔抗/级 | 数量 | 英雄 |\n|--:|--:|--:|--:|--:|--:|---|")
for k,names in sorted(GROWTH.items(),key=lambda x:-len(x[1])):
    W(f"| +{k[0]} | +{k[1]} | +{k[2]} | +{k[3]} | +{k[4]} | {len(names)} | {'、'.join(names)} |")
W("")

W("### 5.6 完整八维画像聚类（哪些英雄底子全等）\n")
W(f"> 把八维当成完整画像，25 个英雄共 **{len(PROFILE8)} 种不同画像**，其中 {len(PROFILE8_PAIRS)} 组英雄八维**完全相同**（底子一模一样，差别全在技能）：\n")
W("| 八维相同组 | 攻击 | 法强 | 攻速 | 生命 | 护甲 | 魔抗 | 射程 | 移速 | 成长是否也相同 |")
W("|---|--:|--:|--:|--:|--:|--:|--:|--:|---|")
twin_set={frozenset(v) for v in TWINS}
for v in PROFILE8_PAIRS:
    r=next(x for x in recs if x['name']==v[0])
    same_growth="✅ 真·孪生" if frozenset(v) in twin_set else "❌ 仅八维同"
    W(f"| {' = '.join(v)} | {r['attack']} | {r['ap']} | {r['aspd']} | {r['hp']} | {r['defence']} | {r['mr']} | {r['range']} | {r['ms']} | {same_growth} |")
W(f"\n*其中 {len(TWINS)} 组连成长也完全相同（**真·孪生**，13 项数值全等），另 {len(PROFILE8_PAIRS)-len(TWINS)} 组仅 1 级面板相同、成长分化。*\n")

W("### 5.7 满级面板（Lv.12，= 初始 + 成长×11）\n")
W("> 满级是 Lv.12（已用游戏内僧侣面板核对：攻击 80→146 = 80+6×11）。下表为满级关键面板，"
  "可看出谁是「越打越强」的后期核心。\n")
W("| 英雄 | 职业 | 满级攻击 | 满级法强 | 满级生命 | 满级护甲 | 满级魔抗 | 满级秒伤 | 满级物理有效生命 |")
W("|---|---|--:|--:|--:|--:|--:|--:|--:|")
for r in sorted(recs,key=lambda x:-x['ehp_p12']):
    W(f"| {r['name']} | {r['cat']} | {r['atk12']} | {r['ap12']} | {r['hp12']} | {r['def12']} | {r['mr12']} | {r['dps12']} | {r['ehp_p12']} |")
W("")

W("\n---\n")
W("## 6. 英雄详细资料卡\n")
for cat in order:
    W(f"### ◆ {cat}\n")
    for r in sorted([x for x in recs if x['cat']==cat],key=lambda x:x['name']):
        W(f"#### {r['name']}")
        W(f"**标签** {'、'.join(r['tags'])}\n")
        W("| 攻击 | 法强 | 生命 | 护甲 | 魔抗 | 移速 | 攻速 | 距离 | 秒伤 | 物理有效生命 | 魔法有效生命 |")
        W("|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
        W(f"| {r['attack']} | {r['ap']} | {r['hp']} | {r['defence']} | {r['mr']} | {r['ms']} | "
          f"{r['aspd']} | {r['range']} | {r['dps']} | {r['ehp_p']} | {r['ehp_m']} |")
        W(f"\n*每级成长：攻击+{r['g_atk']}　法强+{r['g_ap']}　生命+{r['g_hp']}　护甲+{r['g_def']}　魔抗+{r['g_mr']}*\n")
        marks={'一技能':'①','二技能':'②','终极技能':'★'}
        for lab,ctt,txt,params in skill_rows(r):
            cd=f"（冷却 {ctt} 秒）" if ctt else ""
            W(f"- **{marks[lab]} {lab}**{cd}：{txt}")
            if params: W(f"  - 参数：{params}")
        W("")

md_path=f"{OUTDIR}/团战经理2-英雄数据与数值分析-{PATCH_VER}.md"
open(md_path,'w').write('\n'.join(out))
print("MD:",md_path)
print("行数:",len(out))
