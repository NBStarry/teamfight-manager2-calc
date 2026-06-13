# -*- coding: utf-8 -*-
"""分路梯度生成器：每条路各排一个 S–D 梯度。

方法 = BP 5维(输出/坦度/控制/功能/可靠) 按分路重算：
- 输出/坦度：用该分路 econ 模拟出的「实际等级+件数」在团战窗口(8–14分)加权积分，含分路战斗加成
  （上单每秒回血、打野处决/移速折算）。这是分路差异的来源——纯数据。
- 控制/可靠：技能结构决定，与分路无关。
- 功能：含治疗/护盾 + 上单续航 + 打野目标控制(处决)。
归一化、权重、专精保底、阈值沿用 BP 手册（已认可），保证同方法论。
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import VERDIR
import engine as E
import econ_model as ECON

ROSTER = E.ROSTER
LANES = ['上单', '打野', '中单', '下路', '辅助']
LANE_EN = ECON.LANE_EN
# 权重：在 BP 5维基础上加「分路契合」第6维(20%)，让每条路按各自位置增益错开（数据驱动）
W = {'输出': .20, '坦度': .15, '控制': .20, '功能': .15, '可靠': .10, '契合': .20}

# ---- 评估窗口：5分钟 → 满级满装(~14分)。比赛长短不一，不按某一局的结束时间设上限；
#      评估覆盖完整成长曲线直到满级+3件。早期捕捉分路差异，后期由「分路契合」维保持区分。----
WIN = [(t, t) for t in range(5 * 60, 14 * 60 + 1, 20)]
def win_weight(t): return 1.0   # 平权：让中期的资源差完整计入，不被后期收敛淹没
FIGHT_SEC = 8                    # 一场团战约8秒（上单续航折算成等效血量用）

# ---- 分路实际状态缓存：lane → {t: (level, items)} ----
def lane_states(lane_en):
    sim = ECON.simulate(lane_en, 14 * 60 + 1, 1)
    by_t = {s['t']: (s['level'], s['items']) for s in sim}
    return by_t

# ---- 控制/可靠（与分路无关，沿用 BP 口径） ----
HARD = {'眩晕', '击飞', '禁锢', '恐惧', '魅惑', '嘲讽', '抓取', '击退', '拉拽'}
def control_raw(nm):
    tot = 0
    for sr in E.R[nm]['sk']:
        aoe = 1.3 if (sr['targeting'] == '非指向性' and '范围' in sr['submech']) else 1.0
        for c in sr['cc']:
            dur = c[1] if c[1] is not None else 0.5
            w = 2 if c[0] in HARD else 1
            tot += dur * w * aoe
    return tot
def reliab_raw(nm):
    sk = E.R[nm]['sk']
    return sum(1 for sr in sk if sr['targeting'] == '指向性') / len(sk) if sk else 0

# ---- 分路实际 输出/坦度/功能 ----
def lane_combat_raw(nm, lane_en, states):
    r = E.R[nm]
    sw = 0.0; out = 0.0; tank = 0.0; func = 0.0
    for t, _ in WIN:
        lv, items = states[t]
        bd = E.tier_build(r, lv, items)
        p = E.panel(r, lv, bd, lane_en)
        w = win_weight(t); sw += w
        out += w * E.effective_output(r, p, E.AOE_N)   # 团战口径：范围技能按多目标放大
        # 坦度：物理/魔法有效生命均值；上单每秒回1%最大生命，折算成一场团战(FIGHT_SEC秒)的等效续航血量
        ehp_avg = (E.ehp(p, True) + E.ehp(p, False)) / 2
        if lane_en == 'top':
            ehp_avg += p['lane_regen'] * FIGHT_SEC   # 高血英雄绝对续航更高 → 上单内部也拉开差距
        tank += w * ehp_avg
        # 功能：治疗/护盾（不再把上单续航塞这里）
        ftot = 0.0
        for sr in r['sk']:
            hs = E.num(sr['heal']) + E.num(sr['shield'])
            if hs > 0: ftot += hs + 0.5 * p['ap']
        func += w * ftot
    out /= sw; tank /= sw; func /= sw
    # 打野：史诗野怪≤700处决 → 抢龙/清野目标控制，价值随英雄爆发(有效输出)放大（爆发高者更能抢龙）
    if lane_en == 'jungle':
        func += 0.04 * out + 150
    return out, tank, func

# ---- 归一化（排名百分位，抗离群） ----
def normalize(values):
    """values: {key: raw} → {key: 0..100 百分位}"""
    keys = list(values); n = len(keys) - 1 if len(keys) > 1 else 1
    return {k: round(100 * sum(1 for x in keys if values[x] < values[k]) / n) for k in keys}

def tier_of(s):
    return 'S' if s >= 56 else 'A' if s >= 51 else 'B' if s >= 45 else 'C' if s >= 36 else 'D'

# ---- 分路契合：每条路的位置增益映射到英雄自己可测的量（全部用 engine 算，数据驱动） ----
def heal_shield_raw(nm, L=12):
    r = E.R[nm]; p = E.panel(r, L, ['Magic'])
    return sum(E.num(sr['heal']) + E.num(sr['shield']) + 0.5 * p['ap'] for sr in r['sk'] if E.num(sr['heal']) + E.num(sr['shield']) > 0)
def burst_raw(nm):
    r = E.R[nm]; mx = 0
    for sr in r['sk']:
        c = E.num(sr['coef'])
        if c and sr['targeting'] == '非指向性' and '范围' in sr['submech']: c *= 1.3  # 范围爆发更利清野/抢龙
        mx = max(mx, c)
    return mx
def fit_raw(nm, en):
    r = E.R[nm]
    if en == 'top':       # 上单回血→利好高有效生命前排
        p = E.panel(r, 12, E.tier_build(r, 12, 3)); return (E.ehp(p, True) + E.ehp(p, False)) / 2
    if en == 'bottom':    # 下路金币→利好出装边际收益高的核心（出3件 vs 裸装的输出增幅）
        base = E.effective_output(r, E.panel(r, 12, []))
        full = E.effective_output(r, E.panel(r, 12, E.tier_build(r, 12, 3)))
        return (full - base) / base if base else 0
    if en == 'mid':       # 中单经验→利好等级scaling大的（Lv6→Lv12 的输出+坦度增幅）
        o6 = E.effective_output(r, E.panel(r, 6, ['Hp'])); o12 = E.effective_output(r, E.panel(r, 12, ['Hp']))
        e6 = E.ehp(E.panel(r, 6, ['Hp'])); e12 = E.ehp(E.panel(r, 12, ['Hp']))
        return ((o12 - o6) / o6 if o6 else 0) + ((e12 - e6) / e6 if e6 else 0)
    if en == 'support':   # 辅助资源少→利好价值在控制/治疗护盾(不吃装备)的英雄
        return control_raw(nm) * 2 + heal_shield_raw(nm) * 0.03
    if en == 'jungle':    # 打野→利好爆发/范围(清野抢龙处决)
        return burst_raw(nm)
    return 0

# ============ 计算所有 (英雄,分路) 原始维 ============
CTRL = {nm: control_raw(nm) for nm in ROSTER}
RELI = {nm: reliab_raw(nm) for nm in ROSTER}
RAW = {}  # (nm,lane_en) -> dict(输出,坦度,控制,功能,可靠,契合)
STATES = {en: lane_states(en) for en in LANE_EN.values()}
for nm in ROSTER:
    for zh, en in LANE_EN.items():
        out, tank, func = lane_combat_raw(nm, en, STATES[en])
        RAW[(nm, en)] = dict(输出=out, 坦度=tank, 控制=CTRL[nm], 功能=func, 可靠=RELI[nm], 契合=fit_raw(nm, en))

# 1) 每条路内部归一化 → 分路梯度
LANE_SCORE = {}  # lane_en -> {nm: score}
LANE_NDIM = {}   # lane_en -> dim -> {nm: 0..100}
for en in LANE_EN.values():
    ndim = {}
    for d in W:
        ndim[d] = normalize({nm: RAW[(nm, en)][d] for nm in ROSTER})
    LANE_NDIM[en] = ndim
    sc = {}
    for nm in ROSTER:
        ws = sum(ndim[d][nm] * W[d] for d in W)
        spec = max(ndim[d][nm] for d in ['输出', '坦度', '控制', '功能']) * 0.55
        sc[nm] = round(max(ws, spec), 1)
    LANE_SCORE[en] = sc

# 2) 最佳分路 = 该英雄在各路「组内相对身位」(LANE_SCORE) 最高的路。
#    组内归一化抵消了「人人都有」的 flat 位置加成，留下的是真正的分路契合差异 →
#    回答「这英雄相对其他可选英雄，在哪条路最具价值」（drafting 视角）。
# 平局(常见于专精保底封顶的英雄)用「分路契合百分位」破——回到契合本意
BEST_LANE = {nm: max(LANE_EN.values(), key=lambda en: (LANE_SCORE[en][nm], LANE_NDIM[en]['契合'][nm])) for nm in ROSTER}
EN_ZH = {en: zh for zh, en in LANE_EN.items()}

# ============ 写文档 ============
O = []; Wr = O.append
Wr("# 《团战经理 2》分路梯度（V0-初始）\n")
Wr("> **每条路各排一个 S–D 梯度**。同一英雄在不同路强度不同——因为每条路的「位置增益」不同：\n")
Wr("> 上单(每秒回1%最大生命)、打野(脱战+移速20%/史诗野怪≤700处决)、中单(经验+20%升级快)、下路(金币+20%出装快)、辅助(经验−30%金币−15%但补刀代获喂下路)。\n")
Wr("> 方法：用经济模拟器算出**每条路在团战窗口(8–14分钟)的实际等级与件数**，再用战斗引擎按那一刻面板算输出/坦度，叠加分路战斗加成；控制/可靠由技能结构决定（与路无关）。归一化/权重/阈值沿用 BP 手册。\n")

Wr("## 经济底座（5 条路在关键时间点的实际等级/件数）\n")
Wr("| 分路 | 6分钟 | 10分钟 | 14分钟 | 满级时间 | 三件时间 |\n|---|---|---|---|---|---|")
for zh, en in LANE_EN.items():
    cells = []
    for m in (6, 10, 14):
        lv, it, _ = ECON.state_at(en, m * 60)
        cells.append(f"Lv{lv}/{it}件")
    lvl_at, item_at = ECON.timeline(en)
    def fmt(s): return f"{s // 60}:{s % 60:02d}" if s else "—"
    Wr(f"| {zh} | {cells[0]} | {cells[1]} | {cells[2]} | {fmt(lvl_at.get(12))} | {fmt(item_at.get(3))} |")
Wr("\n> 中单升级最快、下路出装最快、辅助资源最少（靠技能而非面板）、打野略逊单人路但握处决/抢龙、上单自带续航。\n")

Wr("## 一、各分路梯度榜\n")
for zh, en in LANE_EN.items():
    sc = LANE_SCORE[en]; ndim = LANE_NDIM[en]
    Wr(f"### {zh}\n")
    bonus = {'上单': '每秒回1%最大生命（续航，利好高血前排）',
             '打野': '脱战移速+20%、史诗野怪≤700处决（抢龙/清野目标控制）',
             '中单': '经验+20%（升级最快，利好高成长/法师scaling）',
             '下路': '金币+20%（出装最快，利好出装边际收益高的核心）',
             '辅助': '经验−30%金币−15%、补刀代获喂下路（资源换站场，利好控制/功能型）'}[zh]
    Wr(f"- **位置增益**：{bonus}")
    Wr("\n| 梯队 | 英雄（分） |\n|---|---|")
    for t in ['S', 'A', 'B', 'C', 'D']:
        members = sorted([nm for nm in ROSTER if tier_of(sc[nm]) == t], key=lambda x: -sc[x])
        if members:
            Wr(f"| **{t}** | {'，'.join(f'{nm}({sc[nm]})' for nm in members)} |")
    # 该路前6名的维度明细，体现可证伪
    Wr("\n<details><summary>该路前 6 名五维明细（点开看为什么）</summary>\n")
    Wr("\n| 英雄 | 分 | 输出 | 坦度 | 控制 | 功能 | 可靠 | 分路契合 |\n|---|--:|--:|--:|--:|--:|--:|--:|")
    for nm in sorted(ROSTER, key=lambda x: -sc[x])[:6]:
        Wr(f"| {nm} | {sc[nm]} | {ndim['输出'][nm]} | {ndim['坦度'][nm]} | {ndim['控制'][nm]} | {ndim['功能'][nm]} | {ndim['可靠'][nm]} | {ndim['契合'][nm]} |")
    Wr("\n</details>\n")

Wr("## 二、每个英雄的最佳分路（组内身位对比）\n")
Wr("> 每个英雄在 5 条路各自的**组内得分**（同路 25 人归一化后的分），取最高者为最佳分路。\n")
Wr("> 组内归一化抵消了「人人都有」的位置加成，剩下的是真正的契合差异——回答「相对其他可选英雄，这英雄在哪条路最具价值」。\n")
Wr("| 英雄 | 职业 | 最佳分路 | 各路组内分(上/野/中/下/辅) | 一句话 |\n|---|---|---|---|---|")
order_en = ['top', 'jungle', 'mid', 'bottom', 'support']
def why_lane(nm, en):
    return {'top': '高血前排吃续航', 'jungle': '目标控制/清野', 'mid': '高成长/法师吃快速升级',
            'bottom': '出装收益高的核心吃快速成型', 'support': '控制/功能型用资源换站场'}[en]
for nm in sorted(ROSTER, key=lambda x: E.R[x]['cat']):
    r = E.R[nm]
    best = BEST_LANE[nm]
    scores = '/'.join(str(LANE_SCORE[e][nm]) for e in order_en)
    Wr(f"| {nm} | {r['cat']} | **{EN_ZH[best]}** | {scores} | {why_lane(nm, best)} |")
Wr("")
Wr("---\n*梯度为数据层理论模型：输出/坦度来自各路实际等级件数下的已验证DPS/有效生命公式，"
   "控制/功能/可靠来自技能结构。打钱效率等假设旋钮见 econ_model.py，只影响绝对时间不影响同路相对排名。*")

os.makedirs(VERDIR, exist_ok=True)
open(f"{VERDIR}/团战经理2-分路梯度.md", 'w').write('\n'.join(O))
print("已生成 团战经理2-分路梯度.md\n")
for zh, en in LANE_EN.items():
    sc = LANE_SCORE[en]
    print(f"【{zh}】")
    for t in ['S', 'A', 'B', 'C', 'D']:
        ms = sorted([nm for nm in ROSTER if tier_of(sc[nm]) == t], key=lambda x: -sc[x])
        if ms: print(f"  {t}: {'，'.join(ms)}")
