"""Daily-work configuration and deterministic itinerary. No UI or game input."""
from dataclasses import dataclass
import re

URGENT='紧急任务'
URGENT_LIMIT=5

CATEGORIES = {
    '讨伐': (('双足飞龙','魔像','报丧妖','阿吉玛纳克','卡戴斯','食人魔'), ('中级','上级','地狱级','异界')),
    '精灵祭坛': (('火','水','木','光','暗'), ('初级','中级','上级','地狱级')),
    '异界之隙': (('异界之隙',), ('中级','上级','地狱级')),
    URGENT: ((URGENT,), ('一般难度','上级难度')),
}
FRIENDSHIP_ENERGY = '友情行动力'
ARENA_ENERGY = '购买竞技场商店体力'
OPTIONS = {'leaf':'消耗生命之叶补充体力','friendship_energy':'购买友情商店体力',
           'arena_energy':ARENA_ENERGY,
           'mail_energy':'体力不足时按需领取邮件',
           'npc':'竞技场 NPC','summon':'免费召唤','guild':'骑士团签到／百花支援／捐赠白花',
           'sanctuary':'领取圣域奖励','urgent_ordinary':'紧急任务允许普通单场补齐（默认关闭）'}
EVENTS_PRE = ('召唤支援','完成记录')
EVENTS_POST = ('史诗之路','一起收集胡萝卜','世界竞技场出战准备','起源拉斯','王宫女仆的日常')
CLEAR_ENERGY = '清空体力'
DEFAULT_ROW = {'category':'讨伐','kind':'双足飞龙','level':'中级','count':1}
# Verified official 20-energy Wyvern Hell: one budget unit buys 4 runs; 50 units maximum.
WYVERN_HELL_COUNTS = tuple(range(4, 201, 4))


def managed_counts(category, kind, level):
    return WYVERN_HELL_COUNTS if (category, kind, level) == ('讨伐','双足飞龙','地狱级') else ()


def profile(value=None, *, allow_empty=False, enforce_managed_counts=False):
    """Validate at both UI and worker boundary. Never coerce strings to opt-ins."""
    if value is None: value={}
    if not isinstance(value,dict): raise ValueError('每日计划格式错误。')
    rows=value.get('rows',[dict(DEFAULT_ROW)])
    if not isinstance(rows,list) or (not rows and not allow_empty):
        raise ValueError('请至少添加一项副本。')
    result={'rows':[]}
    for idx,r in enumerate(rows,1):
        if not isinstance(r,dict):raise ValueError(f'第 {idx} 项配置不完整。')
        c,k,d=r.get('category'),r.get('kind'),r.get('level')
        n=r.get('count')
        if c not in CATEGORIES or k not in CATEGORIES[c][0] or d not in CATEGORIES[c][1]:
            raise ValueError(f'第 {idx} 项的副本或难度不属于所选类别。')
        clear=r.get('clear_energy',False)
        if type(clear) is not bool:raise ValueError(f'第 {idx} 项的清空体力设置无效。')
        clear=clear or n==CLEAR_ENERGY
        if clear:
            if c==URGENT:
                raise ValueError(f'第 {idx} 项的紧急任务只接受 1 至 {URGENT_LIMIT} 场，不使用「清空体力」。')
            if c=='异界之隙' or d=='异界':
                raise ValueError(f'第 {idx} 项消耗的不是行动力，不能选择「清空体力」。')
            result['rows'].append(dict(category=c,kind=k,level=d,count=1,clear_energy=True))
        elif type(n) not in (int,str) or not re.fullmatch(r'[1-9]\d{0,5}',str(n)):
            raise ValueError(f'第 {idx} 项请选择「清空体力」或输入 1 至 999999 的整数。')
        else:
            if c==URGENT and int(n)>URGENT_LIMIT:
                raise ValueError(f'第 {idx} 项的紧急任务最多 {URGENT_LIMIT} 场。')
            choices=managed_counts(c,k,d)
            if enforce_managed_counts and choices and int(n) not in choices:
                raise ValueError(f'第 {idx} 项地狱级双足飞龙请选 4、8、12…200 场，或清空体力。')
            result['rows'].append(dict(category=c,kind=k,level=d,count=int(n)))
    if sum(row['count'] for row in result['rows'] if row['category']==URGENT)>URGENT_LIMIT:
        raise ValueError(f'一般和上级紧急任务合计最多 {URGENT_LIMIT} 场。')
    for name in OPTIONS:
        flag=value.get(name,False)
        if type(flag) is not bool:raise ValueError('开关值无效：'+OPTIONS[name])
        result[name]=flag
    raw_target=value.get('npc_target',0)
    if raw_target in ('清票','0'):raw_target=0
    if type(raw_target) is str and re.fullmatch(r'[1-9][0-9]?',raw_target):raw_target=int(raw_target)
    if type(raw_target) is not int or not 0<=raw_target<=50:
        raise ValueError('竞技场场数请选择「清票」或 1 至 50。')
    friend=value.get('npc_friend',True)
    if type(friend) is not bool:raise ValueError('竞技场友情点选项格式无效。')
    weekly=value.get('npc_weekly','')
    if weekly not in ('','mystic'):raise ValueError('每周奖励只能留给本人，或选择神秘奖牌。')
    result.update(npc_target=raw_target,npc_friend=friend,npc_weekly=weekly)
    return result


@dataclass(frozen=True)
class Step:
    op:str
    name:str
    row:int=-1


def itinerary(mode, value, *, preserve_legacy=False):
    if mode not in ('daily','farm'):raise ValueError('无效的计划模式。')
    cfg=profile(value)
    seq=[]
    if mode=='daily':
        seq.extend(Step('event',n) for n in EVENTS_PRE)
        seq.append(Step('shop','免费礼包'))
        # Old run requests already numbered this step; saved editor settings opt in explicitly.
        if cfg['friendship_energy'] or (preserve_legacy and 'friendship_energy' not in (value or {})):
            seq.append(Step('shop',FRIENDSHIP_ENERGY))
        if cfg['arena_energy']:seq.append(Step('shop',ARENA_ENERGY))
    if mode=='daily' and cfg['guild']:seq.append(Step('guild','骑士团签到与支援'))
    if mode=='daily' and cfg['sanctuary']:seq.append(Step('sanctuary','圣域奖励'))
    summon_before=mode=='daily' and cfg['summon'] and any(r.get('clear_energy') for r in cfg['rows'])
    if summon_before:seq.append(Step('summon','免费召唤'))
    for ix,r in enumerate(cfg['rows']):
        quantity=CLEAR_ENERGY if r.get('clear_energy') else '× '+str(r['count'])
        seq.append(Step('urgent' if r['category']==URGENT else 'farm',f"{r['kind']} · {r['level']} {quantity}",ix))
    if mode=='daily':
        if cfg['npc']:seq.append(Step('npc','竞技场 NPC'))
        if cfg['summon'] and not summon_before:seq.append(Step('summon','免费召唤'))
        seq.append(Step('guide','欧勒比斯指南'))
        seq.extend(Step('event',n) for n in EVENTS_POST)
    return seq


def deferred_farm(steps, record, run_id, state):
    """Return the original queue item after a documented pre-entry navigation failure."""
    if not record:return None
    if not isinstance(record,dict):raise ValueError('补查记录格式错误。')
    index=record.get('original_index');source=record.get('source_record')
    if (record.get('run_id')!=run_id or type(index) is not int or not 0<=index<len(steps)
            or index>=state.get('index',0) or steps[index].op!='farm' or not isinstance(source,dict)
            or source.get('item')!=steps[index].name or source.get('action')!='skip' or source.get('wins')!=0
            or source not in state.get('records',[])):
        raise ValueError('补查副本与原未入场记录不符。')
    return steps[index]
