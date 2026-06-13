# 生成脚本

从游戏数据生成本项目所有分析文档。完整方法见根目录 `CLAUDE.md`。

## 运行（即开即用）

路径由 `config.py` 按脚本位置自动定位，**无需任何准备**，在 `scripts/` 下直接运行：

```bash
cd scripts
python3 skill_table.py          # 先跑这个(产出 skill_records.json)
python3 hero_analysis_gen.py
python3 bp_gen.py
python3 gen_v2.py
python3 lane_tier_gen.py        # 分路梯度(依赖 engine + econ_model)
python3 calc_export.py          # 英雄计算器.html(依赖 engine + econ_model)
python3 econ_model.py           # 可单跑：打印5路经济曲线自测
python3 engine.py               # 可单跑：打印面板/DPS/有效生命自测
```

**切换版本**：用环境变量（读写 `<版本>/_data/` 与 `<版本>/`）：

```bash
TFM_VERSION=V1 python3 skill_table.py   # 前提: V1/_data/ 已放好该版本解包的 json
```

## 依赖顺序

```
skill_table.py        # 技能总表+排行 → _data/skill_records.json + 技能数据排行.md (含 hits/aoe 字段)
  ↓
engine.py             # 战斗引擎(等级缩放+可重复出装+DPS/EHP/AOE)，被下面三者共用
econ_model.py         # 经济模拟器(分路→等级/金币/件数曲线)，被 lane_tier/calc 共用
  ↓
hero_analysis_gen.py  # 25英雄文档+同模板对比 (import fillph, 读 skill_records.json + items.json)
bp_gen.py             # BP实战手册 (读 skill_records.json)
lane_tier_gen.py      # 分路梯度.md (engine + econ_model)
calc_export.py        # 英雄计算器.html (engine + econ_model，数据内联自包含)
gen_v2.py             # 数据xlsx+数值分析md (独立)
```

`fillph.py` 是技能描述占位符（`{Damage}`/`{Coef}` 等）回填模块，被 hero_analysis_gen 调用，不单独运行。

**伤害口径（重要）**：`skill_records.json` 的每条技能含 `hits`（多段/DOT/多发段数）与 `aoe`（是否范围伤害）。所有 DPS 计算 = 单段伤害 ×hits，范围技能团战评估再 ×`AOE_N`(engine.py 默认3)。改伤害公式时务必三处同步：`engine.py`、`bp_gen.py`、`hero_analysis_gen.py`、计算器 JS（calc_export.py）。详见 CLAUDE.md「伤害计算的四个系统性陷阱」。

## 数据来源

`_data/*.json` 是从游戏 `bundle.game_data` 解出的该版本原始数据（champion_info=数值、champion_text=中文、items=装备、skill_records=技能总表派生）。版本更新后需按 CLAUDE.md 的「数据来源与提取」重新解包。
