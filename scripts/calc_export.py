# -*- coding: utf-8 -*-
"""导出英雄计算器：把英雄/装备/分路/经济数据内联进自包含 HTML。
JS 用与 engine.py 完全相同的公式（缩放+叠装+减伤），口径一致。用户选 英雄/分路/等级/3件装备(可重复) 实时看数值。"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import VERDIR
import engine as E
import econ_model as ECON

# 金币价值（仅6主属性，金币效率用）
GPV = {'attack': 33.3, 'hp': 5, 'defence': 25, 'magic_power': 16.7, 'attack_speed_mult': 50, 'magic_resistance': 8.3}
STAT_ZH = {'attack': '攻击', 'magic_power': '法强', 'defence': '护甲', 'hp': '生命', 'magic_resistance': '魔抗',
           'attack_speed_mult': '攻速%', 'move_speed_mult': '移速%', 'crit_chance': '暴击%', 'vamp': '吸血%',
           'defence_penetration': '物穿%', 'magic_resistance_penetration': '法穿%', 'skill_cooldown_mult': '冷却%',
           'toughness': '韧性', 'base_attack_damaged_reduce': '普攻减伤%', 'skill_damaged_reduce': '技能减伤%'}

def clean(s):
    s = re.sub(r'<i#[^>]*>', '', s); s = re.sub(r'<#[0-9a-fA-F]{6,8}>', '', s)
    return re.sub(r'\s+', ' ', s.replace('<>', '')).strip()

# ---- 英雄 ----
heroes = {}
for nm in E.ROSTER:
    r = E.R[nm]
    sk = []
    for sr in r['sk']:
        sk.append(dict(slot=sr['slot'], scale=sr['scale'] or '', coef=E.num(sr['coef']), base_dmg=E.num(sr['base_dmg']),
                       hits=sr.get('hits', 1), aoe=bool(sr.get('aoe')), cd=sr['cd'] or 0,
                       heal=E.num(sr['heal']), shield=E.num(sr['shield']),
                       targeting=sr['targeting'], submech=sr['submech'],
                       cc=[[c[0], c[1] or 0.5] for c in sr['cc']]))
    heroes[nm] = dict(cat=r['cat'], is_ap=r['is_ap'], role=E.role_of(r),
                      base=r['base'], growth=r['growth'], aspd=r['aspd'], range=r['range'], sk=sk)

# ---- 装备（T4 各大类完整属性 + 特效） ----
items = {}
for cat, it in E.T4.items():
    P = it.get('passive', {})
    eff = ''
    if it.get('option'):
        m = {'Flat': P.get('flat_damage', P.get('flat_regen', 0)), 'Ratio': P.get('defence_ratio', P.get('max_hp_regen_ratio', 0)),
             'RegenFlat': P.get('flat_regen', 0), 'Range': P.get('aoe_range', 0) // 1000,
             'DmgFlat': P.get('flat_aoe_damage', 0), 'DmgRatio': P.get('max_hp_aoe_ratio', 0)}
        eff = re.sub(r'\{([A-Za-z]+)\}', lambda x: str(m.get(x.group(1), x.group(0))), clean(it['option']))
    items[cat] = dict(zh=E.CAT_ZH[cat], name=it['name'], stat=it['stat'],
                      statzh='、'.join(f"{STAT_ZH.get(k, k)}+{v}" for k, v in it['stat'].items()), effect=eff)

# ---- 分路（加成 + 经济时间线） ----
lanes = {}
LANE_BONUS = {'上单': '每秒回复1%最大生命（续航）', '打野': '脱战移速+20%、史诗野怪≤700处决（抢龙/清野）',
              '中单': '经验+20%（升级最快）', '下路': '金币+20%（出装最快）',
              '辅助': '经验−30%金币−15%、补刀代获喂下路（资源换站场）'}
for zh, en in ECON.LANE_EN.items():
    sim = ECON.simulate(en, 900, 30)
    lanes[zh] = dict(en=en, bonus=LANE_BONUS[zh], regen_top=(en == 'top'),
                     timeline=[dict(t=s['t'], level=s['level'], items=s['items']) for s in sim])

DATA = dict(heroes=heroes, items=items, lanes=lanes, cats=E.CATS, cat_zh=E.CAT_ZH,
            consts=dict(enemy_ar=E.ENEMY_AR, enemy_mr=E.ENEMY_MR, max_level=E.MAX_LEVEL, item_cost=E.COST, gpv=GPV, aoe_n=E.AOE_N))

HTML = r'''<!DOCTYPE html>
<html lang="zh-hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>团战经理2 英雄计算器（V0-初始）</title>
<style>
:root{--bg:#0f1320;--card:#1a2032;--line:#2a3450;--fg:#e6ebf5;--mut:#8b98b8;--acc:#5b9cff;--good:#3ecf8e;--warn:#ffb454}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;padding:16px}
h1{font-size:18px;margin:0 0 4px}.sub{color:var(--mut);font-size:12px;margin-bottom:16px}
.wrap{max-width:980px;margin:0 auto}
.controls{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px;margin-bottom:14px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:4px}
select,input[type=range]{width:100%;background:#0c0f1a;color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:7px}
.slot{border-left:3px solid var(--acc);padding-left:8px}
.panel{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.box{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.box h2{font-size:13px;color:var(--acc);margin:0 0 10px;letter-spacing:.5px}
.row{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px dashed var(--line)}
.row:last-child{border:0}.row .k{color:var(--mut)}.row .v{font-weight:600;font-variant-numeric:tabular-nums}
.big{font-size:22px;color:var(--good)}.tag{display:inline-block;font-size:11px;background:#243; color:var(--good);padding:1px 7px;border-radius:10px;margin-left:6px}
.warn{color:var(--warn)}.muted{color:var(--mut);font-size:12px}
.bar{height:6px;background:#0c0f1a;border-radius:3px;overflow:hidden;margin-top:3px}.bar>i{display:block;height:100%;background:var(--acc)}
table{width:100%;border-collapse:collapse;font-size:12px}td,th{padding:4px 6px;border-bottom:1px solid var(--line);text-align:right}th:first-child,td:first-child{text-align:left}
.note{font-size:11px;color:var(--mut);margin-top:12px;line-height:1.7}
@media(max-width:680px){.panel{grid-template-columns:1fr}}
</style></head>
<body><div class="wrap">
<h1>团战经理2 · 英雄计算器 <span class="muted">V0-初始</span></h1>
<div class="sub">选 英雄 / 分路 / 等级 / 3件装备(可重复) → 实时算 DPS·有效生命·分路加成·金币效率·出装增益。公式与 engine.py 同口径（已反汇编验证的减伤公式）。</div>
<div class="controls">
  <div><label>英雄</label><select id="hero"></select></div>
  <div><label>分路</label><select id="lane"></select></div>
  <div><label>等级 <span id="lvlbl"></span></label><input type="range" id="lvl" min="1" max="12" value="12"></div>
  <div class="slot"><label>装备槽1</label><select id="s0"></select></div>
  <div class="slot"><label>装备槽2</label><select id="s1"></select></div>
  <div class="slot"><label>装备槽3</label><select id="s2"></select></div>
</div>
<div id="econtip" class="muted" style="margin:-6px 2px 12px"></div>
<div class="panel">
  <div class="box"><h2>输出</h2><div id="out"></div></div>
  <div class="box"><h2>生存</h2><div id="surv"></div></div>
  <div class="box"><h2>面板（等级缩放 + 叠装）</h2><div id="stat"></div></div>
  <div class="box"><h2>出装收益（每槽边际 + 金币效率）</h2><div id="gain"></div></div>
</div>
<div class="note" id="note"></div>
</div>
<script>
const DATA = __DATA__;
const C = DATA.consts, GPV = C.gpv;
const $ = id => document.getElementById(id);
const num = x => (typeof x === 'number' ? x : 0);

function scaled(h, L){const k=Math.max(0,Math.min(L,C.max_level)-1),b=h.base,g=h.growth;
  return {attack:b.attack+g.attack*k, magic_power:b.magic_power+g.magic_power*k, hp:b.hp+g.hp*k,
    defence:b.defence+g.defence*k, magic_resistance:b.magic_resistance+g.magic_resistance*k, move_speed:b.move_speed+g.move_speed*k};}
function itemStats(build){const a={};for(const cat of build){if(!cat)continue;const st=DATA.items[cat].stat;
  for(const k in st)a[k]=(a[k]||0)+st[k];}return a;}
function panel(h,L,build,laneIsTop){const s=scaled(h,L),it=itemStats(build);
  const p={atk:s.attack+(it.attack||0), ap:s.magic_power+(it.magic_power||0), hp:s.hp+(it.hp||0),
    ar:s.defence+(it.defence||0), mr:s.magic_resistance+(it.magic_resistance||0),
    aspd:h.aspd*(1+(it.attack_speed_mult||0)/100), crit:it.crit_chance||0, cdr:it.skill_cooldown_mult||0,
    pen_ar:it.defence_penetration||0, pen_mr:it.magic_resistance_penetration||0,
    dr_base:it.base_attack_damaged_reduce||0, dr_skill:it.skill_damaged_reduce||0,
    vamp:it.vamp||0, tough:it.toughness||0, msm:it.move_speed_mult||0};
  p.regen = laneIsTop ? Math.round(p.hp*0.01) : 0; return p;}
function autoDps(p){return p.atk*p.aspd*(1+p.crit/100);}
function skillDps(h,p,aoeN){aoeN=aoeN||1;let ph=0,mg=0;const cdm=1-p.cdr/100;
  for(const sr of h.sk){if(!sr.cd||!sr.scale)continue;const scl=sr.scale==='AP'?p.ap:p.atk;
    let d=(num(sr.base_dmg)+num(sr.coef)/100*scl)*(sr.hits||1); if(d<=0)continue;
    if(sr.aoe&&aoeN>1)d*=aoeN; const dps=d/(sr.cd*cdm);
    if(sr.scale==='AP')mg+=dps; else ph+=dps;}return [ph,mg];}
function effOut(h,p,aoeN){const[sp,sm]=skillDps(h,p,aoeN);const phys=autoDps(p)+sp,mag=sm;
  const ear=C.enemy_ar*(1-p.pen_ar/100),emr=C.enemy_mr*(1-p.pen_mr/100);
  return phys*100/(100+ear)+mag*100/(100+emr);}
function ehp(p,phys){const res=phys?p.ar:p.mr,dr=phys?p.dr_base:p.dr_skill;return p.hp*(100+res)/100/(1-dr/100);}
function funcOut(h,p){let t=0;for(const sr of h.sk){const hs=num(sr.heal)+num(sr.shield);if(hs>0)t+=hs+0.5*p.ap;}return t+(p.regen||0);}
function goldEff(cat){const st=DATA.items[cat].stat;let v=0;for(const k in st)v+=(GPV[k]||0)*st[k];return Math.round(100*v/C.item_cost);}
const r1=x=>Math.round(x*10)/10, ri=x=>Math.round(x);

function build(){return [$('s0').value,$('s1').value,$('s2').value];}
function render(){
  const h=DATA.heroes[$('hero').value], L=+$('lvl').value, laneZh=$('lane').value, lane=DATA.lanes[laneZh];
  $('lvlbl').textContent='Lv'+L;
  const isTop=lane.regen_top, bd=build();
  const p=panel(h,L,bd,isTop), [sp,sm]=skillDps(h,p);
  // 输出
  let o='';
  o+=row('普攻 DPS', r1(autoDps(p)));
  o+=row('技能 DPS（物理）', r1(sp));
  o+=row('技能 DPS（法术）', r1(sm));
  o+=row('裸 DPS 合计 <span class="muted">(单体)</span>', '<span class="big">'+r1(autoDps(p)+sp+sm)+'</span>');
  o+=row('单体有效输出 <span class="muted">(对护甲'+C.enemy_ar+'/魔抗'+C.enemy_mr+')</span>', r1(effOut(h,p,1)));
  const aoeSkills=h.sk.filter(s=>s.aoe&&s.coef);
  if(aoeSkills.length){o+=row('团战有效输出 <span class="tag">AOE×'+C.aoe_n+'目标</span>', '<b>'+r1(effOut(h,p,C.aoe_n))+'</b>');
    o+=row('AOE 范围技能', aoeSkills.map(s=>s.slot).join('、')+' <span class="muted">命中多目标</span>');}
  if(p.pen_ar||p.pen_mr)o+=row('穿透','物穿'+p.pen_ar+'% 法穿'+p.pen_mr+'%');
  if(p.crit)o+=row('暴击率',p.crit+'%');if(p.cdr)o+=row('冷却缩减',p.cdr+'%');
  $('out').innerHTML=o;
  // 生存
  let s='';
  s+=row('物理有效生命','<span class="big">'+ri(ehp(p,true))+'</span>');
  s+=row('魔法有效生命','<span class="big">'+ri(ehp(p,false))+'</span>');
  s+=row('生命 / 护甲 / 魔抗', p.hp+' / '+p.ar+' / '+p.mr);
  if(isTop)s+=row('上单续航','每秒回 '+p.regen+' 生命 <span class="tag">续航</span>');
  if(p.vamp)s+=row('吸血', p.vamp+'% ≈ '+ri(effOut(h,p)*p.vamp/100)+' 生命/秒');
  if(p.dr_base||p.dr_skill)s+=row('减伤','普攻'+p.dr_base+'% 技能'+p.dr_skill+'%');
  if(funcOut(h,p)>0)s+=row('治疗/护盾产出', ri(funcOut(h,p))+' <span class="muted">(含法强)</span>');
  $('surv').innerHTML=s;
  // 面板
  let st='';
  const sc=scaled(h,L);
  st+=row('攻击力', sc.attack+(p.atk>sc.attack?' → <b>'+p.atk+'</b>':''));
  st+=row('法术强度', sc.magic_power+(p.ap>sc.magic_power?' → <b>'+p.ap+'</b>':''));
  st+=row('攻击速度', r1(h.aspd)+(p.aspd>h.aspd?' → <b>'+r1(p.aspd)+'</b>':''));
  st+=row('攻击距离', h.range);
  st+=row('职业 / 伤害', h.cat+' / '+(h.is_ap?'AP法术':'AD物理'));
  $('stat').innerHTML=st;
  // 出装收益：每槽边际 + 各大类金币效率
  let g='';
  const baseP=panel(h,L,[],isTop), baseOut=effOut(h,baseP), baseEhpP=ehp(baseP,true), baseEhpM=ehp(baseP,false);
  // 逐槽边际（在前序槽基础上加这一件）
  for(let i=0;i<3;i++){const cat=bd[i];if(!cat){g+=row('装备槽'+(i+1),'<span class="muted">空</span>');continue;}
    const before=panel(h,L,bd.slice(0,i),isTop), after=panel(h,L,bd.slice(0,i+1),isTop);
    const dOut=effOut(h,after)-effOut(h,before), dEp=ehp(after,true)-ehp(before,true), dEm=ehp(after,false)-ehp(before,false);
    let parts=[];if(dOut>0.5)parts.push('输出+'+r1(dOut)); if(dEp>1)parts.push('物EHP+'+ri(dEp)); if(dEm>1)parts.push('魔EHP+'+ri(dEm));
    g+=row('槽'+(i+1)+' '+DATA.items[cat].zh+' <span class="muted">金效'+goldEff(cat)+'%</span>', parts.join('，')||'—');}
  // 各大类对本英雄的总输出/坦度增益%（满3件同属性 vs 裸装，直观看叠哪类最赚）
  g+='<div style="margin-top:8px" class="muted">各大类「叠1件」对本英雄的增益：</div>';
  g+='<table><tr><th>大类</th><th>金币效率</th><th>有效输出</th><th>物EHP</th><th>魔EHP</th></tr>';
  for(const cat of DATA.cats){const p1=panel(h,L,[cat],isTop);
    const og=baseOut>0?Math.round(100*(effOut(h,p1)/baseOut-1)):0;
    const pp=Math.round(100*(ehp(p1,true)/baseEhpP-1)), mp=Math.round(100*(ehp(p1,false)/baseEhpM-1));
    g+='<tr><td>'+DATA.items[cat].zh+'</td><td>'+goldEff(cat)+'%</td><td>'+(og>0?'+'+og+'%':'—')+'</td><td>'+(pp>0?'+'+pp+'%':'—')+'</td><td>'+(mp>0?'+'+mp+'%':'—')+'</td></tr>';}
  g+='</table>';
  $('gain').innerHTML=g;
  // 经济提示：该分路这个等级大概第几分钟、几件装
  const tl=lane.timeline; let near=tl[0];
  for(const s2 of tl){if(s2.level<=L)near=s2;}
  $('econtip').innerHTML='📈 '+laneZh+'（'+lane.bonus+'）：按经济模拟，约 <b>'+Math.floor(near.t/60)+':'+String(near.t%60).padStart(2,'0')+'</b> 到 Lv'+L+'，此时通常 <b>'+near.items+' 件</b>装备。';
  $('note').innerHTML='说明：有效输出对「典型敌人(护甲'+C.enemy_ar+'/魔抗'+C.enemy_mr+')」折算；普攻DPS对所有英雄计入（游戏内法师也普攻）；技能系数按描述AD/AP归属。'
    +'装备可重复出（同槽选同属性即叠加，攻速/法强等线性叠加）。金币效率仅按6主属性，二级属性(穿透/冷却/吸血等)的价值体现在上方增益%与生存项里。';
}
function row(k,v){return '<div class="row"><span class="k">'+k+'</span><span class="v">'+v+'</span></div>';}
// init
(function(){
  const hs=$('hero');for(const nm in DATA.heroes){const o=document.createElement('option');o.value=o.textContent=nm;hs.appendChild(o);}
  const ls=$('lane');for(const zh in DATA.lanes){const o=document.createElement('option');o.value=o.textContent=zh;ls.appendChild(o);}
  for(const id of ['s0','s1','s2']){const sel=$(id);let o=document.createElement('option');o.value='';o.textContent='（空）';sel.appendChild(o);
    for(const cat of DATA.cats){o=document.createElement('option');o.value=cat;o.textContent=DATA.cat_zh[cat];sel.appendChild(o);}}
  for(const id of ['hero','lane','lvl','s0','s1','s2'])$(id).addEventListener('input',render);
  render();
})();
</script>
</body></html>'''

out_html = HTML.replace('__DATA__', json.dumps(DATA, ensure_ascii=False))
os.makedirs(VERDIR, exist_ok=True)
path = os.path.join(VERDIR, '团战经理2-英雄计算器.html')
open(path, 'w').write(out_html)
print(f"已生成 {path}（{len(out_html)//1024} KB，自包含，双击浏览器打开即用）")
print(f"内含 {len(heroes)} 英雄 / {len(items)} 装备大类 / {len(lanes)} 分路")
