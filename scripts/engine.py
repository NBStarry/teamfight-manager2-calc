# -*- coding: utf-8 -*-
"""战斗引擎：等级 + 出装(可重复) + 分路 感知的面板/DPS/有效生命计算。

被 lane_tier_gen.py（分路梯度）、calc_export.py（计算器数据）、hero_analysis_gen.py（出装收益）共用，
保证全项目用同一套已反汇编验证的公式，不分叉。

口径：stat(L)=base+growth×(L−1)，L∈[1,12]；60帧=1秒；
减伤 最终伤害=伤害×100/(100+有效防御)，有效防御=防御×(100−穿透%)/100；
有效生命=生命×(100+护甲或魔抗)/100 ÷(1−减伤%)。
普攻 DPS 对所有英雄计入（游戏内法师也普攻）。技能系数按描述文本 AD/AP 归属。
"""
import os, sys, json, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data

INFO = json.load(open(data('champion_info.json')))
DESC = json.load(open(data('champion_text.json')))['zh-hans']['description']
ITEMS = json.load(open(data('items.json')))
SK = json.load(open(data('skill_records.json')))

ROSTER = "僧侣 僵尸 剑客 双刀客 吸血鬼 处刑人 寒冰法师 巫女 弓箭手 忍者 快枪手 恶魔 格斗家 棒行者 步枪手 火焰法师 牧师 狂战士 赌徒 重锤手 长枪兵 食人魔 骑兵 骑士 魔剑士".split()
n2k = {v['name']: k for k, v in DESC.items()}
CATMAP = {'Melee': '战士', 'Range': '射手', 'Magician': '法师', 'Util': '辅助', 'Assassin': '刺客'}
META = {'stat', 'growth', 'attack', 'attaca', 'category', 'tags'}
MAX_LEVEL = 12

# 装备大类 ↔ 中文
CATS = ['AD', 'AttackSpeed', 'Defense', 'MagicResistance', 'Magic', 'Hp']
CAT_ZH = {'AD': '攻击力', 'AttackSpeed': '攻击速度', 'Defense': '护甲',
          'MagicResistance': '魔抗', 'Magic': '法强', 'Hp': '生命'}
ZH_CAT = {v: k for k, v in CAT_ZH.items()}
COST = 5200

def ab(h): return h.get('attack') or h.get('attaca') or {}
def num(x): return x if isinstance(x, (int, float)) else 0
def skof(nm): return [r for r in SK if r['hero'] == nm]

def _t4(cat): return max((v for v in ITEMS.values() if v['category'] == cat), key=lambda x: x['tier'])
T4 = {c: _t4(c) for c in CATS}

# ---------- 英雄基础记录（含成长，未缩放） ----------
def build_record(nm):
    h = INFO[n2k[nm]]; s = h['stat']; g = h['growth']; a = ab(h)
    ct = a.get('cooltime', 0)
    return dict(
        nm=nm, key=n2k[nm], cat=CATMAP[h['category']], tags=h['tags'],
        is_ap=('AP' in h['tags'] or 'Magic' in h['tags']),
        base=dict(attack=s['attack'], magic_power=s['magic_power'], hp=s['hp'],
                  defence=s['defence'], magic_resistance=s['magic_resistance'],
                  move_speed=s['move_speed']),
        growth=dict(attack=g['attack'], magic_power=g['magic_power'], hp=g['hp'],
                    defence=g['defence'], magic_resistance=g['magic_resistance'],
                    move_speed=g.get('move_speed', 0)),
        aspd=round(60 / ct, 3) if ct else 0, range=a.get('range', 0) // 1000,
        sk=skof(nm))
R = {nm: build_record(nm) for nm in ROSTER}

# 典型敌人抗性（全英雄1级中位，穿透折算用）
ENEMY_AR = int(statistics.median(R[nm]['base']['defence'] for nm in ROSTER))
ENEMY_MR = int(statistics.median(R[nm]['base']['magic_resistance'] for nm in ROSTER))

# ---------- 等级缩放 ----------
def scaled(r, L):
    """L 级时的基础面板（base + growth×(L−1)）。攻速、射程不随级。"""
    k = max(0, min(L, MAX_LEVEL) - 1)
    b, g = r['base'], r['growth']
    return dict(attack=b['attack'] + g['attack'] * k, magic_power=b['magic_power'] + g['magic_power'] * k,
                hp=b['hp'] + g['hp'] * k, defence=b['defence'] + g['defence'] * k,
                magic_resistance=b['magic_resistance'] + g['magic_resistance'] * k,
                move_speed=b['move_speed'] + g['move_speed'] * k)

# ---------- 出装属性汇总（支持重复） ----------
def item_stats(build):
    """build = T4 大类 key 列表（可重复，长度0..3）→ 汇总属性 dict（含二/三/四级 + 特效字段）。"""
    agg = {}
    for cat in build:
        st = T4[cat]['stat']
        for k, v in st.items():
            agg[k] = agg.get(k, 0) + v
        # 特效（passive 顶层字段，如反伤/范围伤/回血）按件累加
        for k, v in T4[cat].get('passive', {}).items():
            if isinstance(v, (int, float)):
                agg['_p_' + k] = agg.get('_p_' + k, 0) + v
    return agg

# ---------- 面板 ----------
def panel(r, L, build, lane=None):
    """L 级 + build 的完整面板（基础缩放 + 装备叠加 + 分路战斗加成标注）。"""
    s = scaled(r, L); it = item_stats(build)
    p = dict(
        atk=s['attack'] + it.get('attack', 0),
        ap=s['magic_power'] + it.get('magic_power', 0),
        hp=s['hp'] + it.get('hp', 0),
        ar=s['defence'] + it.get('defence', 0),
        mr=s['magic_resistance'] + it.get('magic_resistance', 0),
        aspd=r['aspd'] * (1 + it.get('attack_speed_mult', 0) / 100),
        crit=it.get('crit_chance', 0),
        cdr=it.get('skill_cooldown_mult', 0),
        pen_ar=it.get('defence_penetration', 0),
        pen_mr=it.get('magic_resistance_penetration', 0),
        dr_base=it.get('base_attack_damaged_reduce', 0),
        dr_skill=it.get('skill_damaged_reduce', 0),
        vamp=it.get('vamp', 0),
        toughness=it.get('toughness', 0),
        ms_mult=it.get('move_speed_mult', 0),
    )
    # 分路战斗加成（不是经济，是直接战斗效果）
    p['lane_regen'] = round(p['hp'] * 0.01) if lane in ('top', '上单') else 0  # 上单每秒回1%最大生命
    p['lane'] = lane
    return p

# ---------- DPS / 输出 ----------
def auto_dps(p):
    """普攻 DPS（裸，未减伤）。所有英雄计入。"""
    return p['atk'] * p['aspd'] * (1 + p['crit'] / 100)

# 团战 AOE 平均命中目标数（假设旋钮：范围技能在团战里平均打到几个目标，可调）
AOE_N = 3.0

def skill_dps(r, p, aoe_n=1.0):
    """技能 DPS（裸，未减伤），返回 (物理, 法术)。aoe_n>1 时范围技能按命中多目标放大（团战口径）。"""
    phys = mag = 0.0
    cdm = 1 - p['cdr'] / 100
    for sr in r['sk']:
        if not sr['cd'] or not sr['scale']:
            continue
        scl = p['ap'] if sr['scale'] == 'AP' else p['atk']
        d = (num(sr['base_dmg']) + num(sr['coef']) / 100 * scl) * sr.get('hits', 1)  # 多段/DOT/多发
        if d <= 0:
            continue
        if sr.get('aoe') and aoe_n > 1:
            d *= aoe_n  # 范围伤害命中多目标（团战）
        dps = d / (sr['cd'] * cdm)
        if sr['scale'] == 'AP':
            mag += dps
        else:
            phys += dps
    return phys, mag

def effective_output(r, p, aoe_n=1.0):
    """对典型敌人的有效输出（普攻+技能，物理/法术分别按敌抗减免、穿透折算）。
    aoe_n=1 为单体；团战评估传 aoe_n=AOE_N，范围技能按多目标放大。"""
    sp, sm = skill_dps(r, p, aoe_n)
    phys = auto_dps(p) + sp  # 普攻=物理
    mag = sm
    ear = ENEMY_AR * (1 - p['pen_ar'] / 100)
    emr = ENEMY_MR * (1 - p['pen_mr'] / 100)
    return phys * 100 / (100 + ear) + mag * 100 / (100 + emr)

# ---------- 有效生命 ----------
def ehp(p, phys=True):
    res = p['ar'] if phys else p['mr']
    dr = p['dr_base'] if phys else p['dr_skill']
    base = p['hp'] * (100 + res) / 100
    return base / (1 - dr / 100)

def func_output(r, p):
    """治疗+护盾产出（含当前法强加成，典型0.5系数）。"""
    tot = 0.0
    for sr in r['sk']:
        hs = num(sr['heal']) + num(sr['shield'])
        if hs > 0:
            tot += hs + 0.5 * p['ap']
    if p.get('lane_regen'):
        tot += p['lane_regen']  # 上单续航算入功能/续航
    return tot

# ---------- 角色与推荐出装(可重复) ----------
def role_of(r):
    s1 = scaled(r, 1)
    ehp_p1 = s1['hp'] * (100 + s1['defence']) / 100
    if '坦克' in r['tags'] or ehp_p1 >= 1400:
        return 'tank'
    if r['cat'] == '辅助':
        ally = any(('友方' in sr['text'] or '己方' in sr['text'] or '队友' in sr['text']) and (sr['heal'] or sr['shield']) for sr in r['sk'])
        return 'healer' if ally else 'tank'
    if r['is_ap']:
        return 'ap'
    if r['cat'] in ('射手', '刺客'):
        return 'carry'
    return 'bruiser'

def best_output_cat(r, L):
    """攻击力 vs 攻击速度，对本英雄哪个有效输出增益高。"""
    base = effective_output(r, panel(r, L, []))
    ad = effective_output(r, panel(r, L, ['AD'])) - base
    asp = effective_output(r, panel(r, L, ['AttackSpeed'])) - base
    return 'AD' if ad >= asp else 'AttackSpeed'

def tier_build(r, L, n):
    """该英雄在 n 件装时的代表性出装（大类 key 列表，可重复）。供分路梯度统一口径。"""
    if n <= 0:
        return []
    role = role_of(r)
    oc = best_output_cat(r, L)
    if role == 'carry':       # 物理核心：堆输出 + 1件保命
        return ([oc] * n) if n == 1 else [oc] * (n - 1) + ['Hp']
    if role == 'ap':          # 法师：法强 + 保命
        return ['Magic'] * n if n == 1 else ['Magic'] * (n - 1) + ['Hp']
    if role == 'tank':        # 坦克：生命 + 双抗
        seq = ['Hp', 'Defense', 'MagicResistance']
        return seq[:n]
    if role == 'healer':      # 治疗辅助：法强放大功能 + 生命
        seq = ['Magic', 'Hp', 'Defense']
        return seq[:n]
    # bruiser 半肉战士：攻击 + 生命 + 护甲
    seq = [oc, 'Hp', 'Defense']
    return seq[:n]

if __name__ == '__main__':
    print(f"典型敌人 护甲{ENEMY_AR}/魔抗{ENEMY_MR}　满级{MAX_LEVEL}")
    print("\n校验：僧侣各档")
    r = R['僧侣']
    for L, bd in [(1, []), (12, []), (12, ['Magic', 'Hp', 'Defense'])]:
        p = panel(r, L, bd, '上单')
        sp, sm = skill_dps(r, p)
        print(f" Lv{L} {([CAT_ZH[c] for c in bd]) or '裸装'}: 攻{p['atk']} 法{p['ap']} 命{p['hp']} 甲{p['ar']} 抗{p['mr']}"
              f" | 普攻DPS{round(auto_dps(p),1)} 技能(物{round(sp,1)}/法{round(sm,1)})"
              f" 物EHP{round(ehp(p,True))} 魔EHP{round(ehp(p,False))} 续航{p['lane_regen']}/s")
    print("\n各英雄 Lv12 推荐出装(可重复) + 有效输出/物EHP：")
    for nm in ROSTER:
        r = R[nm]; bd = tier_build(r, 12, 3); p = panel(r, 12, bd)
        print(f" {nm}({role_of(r)}): {'+'.join(CAT_ZH[c] for c in bd)} → 输出{round(effective_output(r,p),1)} 物EHP{round(ehp(p,True))}")
