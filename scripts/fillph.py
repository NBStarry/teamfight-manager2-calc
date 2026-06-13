# -*- coding: utf-8 -*-
import re
def sec(v): return round(v/60,2)
def num(x): return x if isinstance(x,(int,float)) else None
PMAP={
 'Coef':('attack_ratio|shield_ap_ratio|heal_ap_ratio|magic_ratio','pct'),'AttackRatio':('attack_ratio','pct'),'DamageCoef':('attack_ratio','pct'),
 'HealCoef':('attack_ratio','pct'),'ShieldCoef':('shield_ap_ratio|attack_ratio','pct'),'HitCoef':('attack_ratio','pct'),
 'BurnCoef':('attack_ratio','pct'),'DotCoef':('attack_ratio','pct'),'BleedCoef':('bleed_ratio|attack_ratio','pct'),
 'SplashCoef':('attack_ratio','pct'),'ReturnCoef':('attack_ratio','pct'),'DeathCoef':('attack_ratio','pct'),
 'HealRatio':('heal_ratio|attack_ratio','pct'),'HpCoef':('hp_ratio|max_hp_ratio','pct'),'HpRatio':('hp_ratio|max_hp_ratio','pct'),
 'StackCoef':('attack_ratio','pct'),'SpeedCoef':('attack_ratio','pct'),'BonusCoef':('attack_ratio','pct'),
 'TickCoef':('attack_ratio','pct'),'SelfHealCoef':('attack_ratio','pct'),'MrCoef':('attack_ratio','pct'),'DefCoef':('attack_ratio','pct'),
 'Damage':('attack|damage','raw'),'Attack':('attack|attack_boost|damage','raw'),'HitDmg':('attack|damage','raw'),
 'BurnDamage':('attack|damage','raw'),'DotDamage':('attack|damage','raw'),'BleedDamage':('bleed|attack','raw'),
 'TickDamage':('attack|damage','raw'),'SplashDamage':('attack|damage','raw'),'DeathDamage':('attack|damage','raw'),
 'ReturnDamage':('attack|damage','raw'),'BonusDamage':('attack|damage','raw'),
 'Time':('stun|stun_duration|airborne|bind_duration|buff_duration|duration','sec'),
 'Stun':('stun|stun_duration','sec'),'StunTime':('stun|stun_duration','sec'),
 'Airborne':('airborne|airborne_time','sec'),'AirborneTime':('airborne|airborne_time','sec'),
 'BindTime':('bind_duration','sec'),'FearTime':('fear_duration|fear_tick','sec'),'SilenceTime':('silence','sec'),
 'TauntDuration':('taunt_duration','sec'),'BanishTime':('banish_duration','sec'),'SlowTime':('slow_duration','sec'),
 'SlowDuration':('slow_duration','sec'),'PoisonDuration':('poison_duration','sec'),'BurnTime':('buff_duration|duration','sec'),
 'Duration':('buff_duration|shield_duration|duration','sec'),'BlockDuration':('block_duration','sec'),
 'InvisibleDuration':('invisible_duration','sec'),'DebuffTime':('debuff_duration','sec'),
 'Slow':('slow_speed|slow','pct'),'Heal':('heal|heal_self','raw'),'Value':('heal|attack','raw'),
 'HealValue':('heal','raw'),'Amount':('heal|shield','raw'),'SelfHeal':('heal_self','raw'),'SingleValue':('heal_self','raw'),
 'Shield':('shield','raw'),'Range':('range|attack_range','range'),'AttackRange':('attack_range','range'),
 'Count':('hit_count|total_shots|charge_count|attack_count|small_jiangshi_attack_count','raw'),
 'ChargeCount':('charge_count','raw'),'MaxCount':('max_count','raw'),'MaxBounce':('max_bounce','raw'),
 'MoveSpeed':('move_speed','raw'),'Move':('move_speed|slow_speed','raw'),'SpeedUp':('move_speed','raw'),
 'Vamp':('vamp','pct'),'Lifesteal':('vamp','pct'),'Speed':('speed|projectile_speed','raw'),
 'Defense':('attack_boost|defence','raw'),'DefDown':('defence','raw'),'DefenceReduce':('defence','raw'),
 'AttackSpeed':('attack_speed','raw'),'AttackSpeedReduce':('attack_speed_reduce','raw'),
 'MrDown':('magic_resistance','raw'),'MagicResistanceReduce':('magic_resistance','raw'),
 'Threshold':('execute_threshold','pct'),'Increase':('attack_boost|move_speed','raw'),
'GrowthRange':('growth_range','range'),'RangeIncrease':('range_increase|growth_range','range'),
 'Tick':('heal_tick|attack_tick|tick|heal_period|attack_period','sec'),'ShieldCoef':('shield_ap_ratio|attack_ratio','pct'),
}
NEUTRAL={'Duration':'数','Time':'短暂','Count':'数','Range':'一定','Tick':'每跳','Bonus':'额外',
         'Buff':'增益','Debuff':'减益','Max':'最多','Percent':'一定比例','Reduce':'一定','Stack':'每层','StackCoef':'每层'}
def resolve(ph,blk):
    if ph in PMAP:
        fields,kind=PMAP[ph]
        for f in fields.split('|'):
            v=num(blk.get(f))
            if v is not None:
                if kind=='sec': return (str(sec(v)),'秒')
                if kind=='range': return (str(v//1000),'')
                if kind=='pct': return (str(v),'%')
                return (str(v),'')
    return None
def clean(s):
    s=re.sub(r'<i#[^>]*>','',s); s=re.sub(r'<#[0-9a-fA-F]{6,8}>','',s); s=s.replace('<>','')
    return re.sub(r'\s+',' ',s).strip()
def fillph(txt,blk):
    t=clean(txt)
    out=[]; i=0
    for m in re.finditer(r'\{([A-Za-z]+)\}',t):
        out.append(t[i:m.start()]); ph=m.group(1); nextc=t[m.end():m.end()+1]
        r=resolve(ph,blk)
        if r:
            val,unit=r
            # 单位感知: 模板后面已有该单位就不重复
            if unit and nextc==unit: out.append(val)
            else: out.append(val+unit)
        else:
            out.append(NEUTRAL.get(ph,''))
        i=m.end()
    out.append(t[i:])
    t=''.join(out)
    # 清理未解析系数残片: "+%攻击力"(%前无数字) → 删
    t=re.sub(r'(?<![0-9])\+?\s*%\s*(攻击力|法术强度)\s*点?','',t)
    t=re.sub(r'(?<![0-9])\+\s*(?=[，。、])','',t)  # 悬空的+
    t=re.sub(r'(\d)\s*\+\s*(?=(护盾|生命值|魔法伤害|物理伤害|真实伤害))',r'\1',t)  # base后悬空+
    t=t.replace('点物理','物理').replace('点魔法','魔法').replace('点真实','真实').replace('法术强度点','法术强度')
    t=re.sub(r'\s+',' ',t).replace('（）','')
    return t.strip()
