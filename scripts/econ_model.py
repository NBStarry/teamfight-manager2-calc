# -*- coding: utf-8 -*-
"""经济模拟器：给定分路，模拟 等级(t)/累计金币(t)/装备件数(t) 三条曲线。

口径全部来自 game_setting.json（数据，非假设）。唯一的假设是「打钱效率 EFF」与
「打野每分钟清营地数 CAMP_PER_MIN」「场均击杀率 KILL_PER_MIN」——均为透明可调旋钮，
默认值保守，且只影响绝对时间轴，不影响同一条路内英雄的相对排名。

分路收入差异（mid 经验快 / bottom 金币快 / support 几乎只有被动 / top 含续航 / jungle 含处决）
来自分路自身的金/经验%与 CS 来源，这些是数据。
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import data

GS = json.load(open(data('game_setting.json')))

TPS          = GS['tick_per_second']           # 60
START_GOLD   = GS['start_gold']                # 500
GPS          = GS['gold_per_second']           # 7
NEED_EXP     = GS['need_exp']                   # [150,250,...] Lv1→2 ... 11→12
MAX_LEVEL    = len(NEED_EXP) + 1                # 12
ITEM_COST    = 5200                             # T4 单件
MAX_ITEMS    = 3                                # 3 个装备槽

# 小兵波（game_setting.minion_wave_setting + melee/range_minion）
WV           = GS['minion_wave_setting']
WAVE_SEC     = WV['tick_per_wave'] / TPS        # 11s/波
MELEE_N      = WV['melee_count']                # 2
RANGE_N      = WV['range_count']                # 1
GROW_START   = WV['growth_start_tick'] / TPS    # 30s 起涨
GROW_TERM    = WV['growth_tick'] / TPS          # 每 30s 涨一档
ME           = GS['melee_minion']; RA = GS['range_minion']

# 分路加成（独立字段）
MID_EXP   = GS['mid_exp_bonus'] / 100           # +0.20
BOT_GOLD  = GS['bottom_gold_bonus'] / 100       # +0.20
SUP_GOLD  = GS['support_gold_reduction'] / 100  # -0.15
SUP_EXP   = GS['support_exp_reduction'] / 100   # -0.30
TOP_REGEN = GS['top_hp_regen_percent'] / 100    # 每秒回 1% 最大生命
JUNGLE_EXECUTE = GS['jungle_execute_threshold'] # 700
JUNGLE_MS      = GS['jungle_move_speed_bonus']  # +20%

# ---- 可调旋钮（透明假设） ----
EFF          = 0.4    # farm 效率（真实吃到的 CS÷理论满清线）。金币和经验来自同一波farm，统一用此系数。
                      # 标定到存档实测：10人平均等级曲线(L7→9.8@5-10分) + 橙边T4件数(典型~1件@10分)同时吻合。
                      # 满波清线是理论上限，真实约40%(CS实测仅~50-79/10分，远低于满清~160)。
CAMP_PER_MIN = 6.0    # 打野每分钟清营地数（营地farm也乘 EFF；真实~10分钟的局打野本就不满级，符合实测宽等级跨度）
KILL_PER_MIN = 0.0    # 场均每分钟击杀数（默认 0：保守，团战收益另算）

LANES = ['上单', '打野', '中单', '下路', '辅助']
LANE_EN = {'上单': 'top', '打野': 'jungle', '中单': 'mid', '下路': 'bottom', '辅助': 'support'}


def wave_rate(t):
    """t 秒时单人路吃满一波的 金币/秒、经验/秒（瞬时率 = 单波价值 / 波间隔）。"""
    g = max(0, int((t - GROW_START) // GROW_TERM)) if t >= GROW_START else 0
    m_gold = min(ME['max_gold'], ME['gold'] + ME['growth_gold'] * g)
    r_gold = min(RA['max_gold'], RA['gold'] + RA['growth_gold'] * g)
    m_exp = ME['exp'] + ME['growth_exp'] * g
    r_exp = RA['exp'] + RA['growth_exp'] * g
    wave_gold = MELEE_N * m_gold + RANGE_N * r_gold
    wave_exp = MELEE_N * m_exp + RANGE_N * r_exp
    return wave_gold / WAVE_SEC, wave_exp / WAVE_SEC


JUNGLE_CAMPS = ['rhino_jungle', 'mushroom_jungle', 'tree_jungle', 'bee_jungle']
def jungle_rate(t):
    """打野营地的 金币/秒、经验/秒（按 CAMP_PER_MIN 清线，营地同样随时间成长）。"""
    g = max(0, int((t - GROW_START) // GROW_TERM)) if t >= GROW_START else 0
    golds = []; exps = []
    for c in JUNGLE_CAMPS:
        cc = GS[c]
        golds.append(cc['gold'] + cc['growth_gold'] * g)
        exps.append(cc['exp'] + cc['growth_exp'] * g)
    avg_gold = sum(golds) / len(golds); avg_exp = sum(exps) / len(exps)
    return CAMP_PER_MIN * avg_gold / 60, CAMP_PER_MIN * avg_exp / 60


def income_rate(lane, t):
    """t 秒时该分路的 金币/秒、经验/秒（含被动 + CS/野怪 + 分路%加成 + 击杀）。"""
    wg, we = wave_rate(t)
    wg *= EFF; we *= EFF
    kill_g = KILL_PER_MIN * GS['kill_gold'] / 60
    kill_e = KILL_PER_MIN * GS['kill_exp'] / 60
    if lane == 'top':
        g, e = GPS + wg, we
    elif lane == 'mid':
        g, e = GPS + wg, we * (1 + MID_EXP)
    elif lane == 'bottom':
        g, e = GPS + wg * (1 + BOT_GOLD), we              # decay2=100% → 下路吃满兵线经验
    elif lane == 'support':
        g, e = GPS * (1 - SUP_GOLD), we * (1 - SUP_EXP)   # CS 经「补刀代获」给下路，自身≈只有被动
    elif lane == 'jungle':
        jg, je = jungle_rate(t)
        g, e = GPS + jg * EFF, je * EFF        # 营地farm同样按 EFF 回调
    else:
        raise ValueError(lane)
    return g + kill_g, e + kill_e


def level_at(total_exp):
    """累计经验 → 等级（1..12）。"""
    lv = 1
    for need in NEED_EXP:
        if total_exp >= need:
            total_exp -= need; lv += 1
        else:
            break
    return lv


def simulate(lane, dur_sec=900, step=1):
    """模拟 0..dur_sec 秒，返回每步 dict(t, level, gold, items)。lane 可传中文或英文。"""
    lane = LANE_EN.get(lane, lane)
    gold = float(START_GOLD); exp = 0.0; out = []
    for t in range(0, dur_sec + 1, step):
        if t > 0:
            g, e = income_rate(lane, t)
            gold += g * step; exp += e * step
        lv = level_at(exp)
        items = min(MAX_ITEMS, int(gold // ITEM_COST))  # 金币全变装备, 逐件合成到T4(橙边)
        out.append(dict(t=t, level=lv, gold=round(gold), items=items))
    return out


def state_at(lane, t):
    """便捷：取某分路 t 秒时的 (level, items, gold)。"""
    s = simulate(lane, dur_sec=t, step=1)[-1]
    return s['level'], s['items'], s['gold']


def timeline(lane):
    """返回关键节点：到达每一级 / 出每一件装备 的时间(秒)。"""
    sim = simulate(lane, 900)
    lvl_at = {}; item_at = {}
    for s in sim:
        lvl_at.setdefault(s['level'], s['t'])
        item_at.setdefault(s['items'], s['t'])
    return lvl_at, item_at


if __name__ == '__main__':
    print(f"满级 {MAX_LEVEL}　单件 {ITEM_COST}金　旋钮 EFF={EFF} CAMP/min={CAMP_PER_MIN} KILL/min={KILL_PER_MIN}\n")
    mark = [(6, '6分'), (10, '10分'), (14, '14分')]
    print("分路 | " + " | ".join(f"{lab}(级/件/金)" for _, lab in mark))
    for zh, en in LANE_EN.items():
        cells = []
        for m, _ in mark:
            lv, it, g = state_at(en, m * 60)
            cells.append(f"Lv{lv}/{it}件/{g}")
        print(f"{zh} | " + " | ".join(cells))
    print("\n到达节点(分:秒)：")
    for zh, en in LANE_EN.items():
        lvl_at, item_at = timeline(en)
        def fmt(s): return f"{s//60}:{s%60:02d}"
        l12 = fmt(lvl_at[12]) if 12 in lvl_at else '—'
        i1 = fmt(item_at[1]) if 1 in item_at else '—'
        i2 = fmt(item_at[2]) if 2 in item_at else '—'
        i3 = fmt(item_at[3]) if 3 in item_at else '—'
        print(f"{zh}: 满级12@{l12}　1件@{i1} 2件@{i2} 3件@{i3}")
