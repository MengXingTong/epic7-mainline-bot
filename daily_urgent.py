"""Explicit, capped Urgent Tasks in the Battle -> Activities queue.

This lane owns its own route, quota/entry proof and battle evidence. It never
uses market exchange, core, quick combat, leaves or premium replenishment.
"""
import re
from daily_model import URGENT,URGENT_LIMIT
from daily_vision import HEADER,MIDDLE,Decision,block,back,done,norm,skip,tap,wait
import daily_managed as m

DIFFICULTIES={
    '一般难度': ('紧急任务一般(?:难度)?',15,(.72,.488,.84,.562),(.716,.480,.985,.605)),
    '上级难度': ('紧急任务上级(?:难度)?',30,(.72,.621,.84,.701),(.716,.614,.985,.744)),
}
COUNTER=r'[×x]?\(?([0-5])/5\)?'
CAT_CARD=(.031,.216,.22,.351)
CAT_CAP=(.033,.848,.178,.917)
DETAIL_CAP=(.838,.850,.93,.956)
PREP_CAP=(.711,.781,.816,.870)
PREP_LEVEL=(.710,.143,.894,.238)
FEE=(.747,.876,.827,.965)
ENERGY_HEADER=(.43,.013,.565,.077)

def quota(s,region):
    t=s.regional_one(COUNTER,region,.91)
    return int(re.search(COUNTER,norm(t.text))[1]) if t else None

def catalog(s):
    return s.has('战斗',HEADER) and s.has('赛季',(.17,.09,.32,.235)) and s.has('活动',(.30,.09,.47,.235))

def detail(s):
    return s.has(URGENT,HEADER) and s.has('选择难度',(.685,.37,.85,.49)) and s.has(URGENT,(.727,.14,.98,.30))

def prep(s,row):
    pattern=DIFFICULTIES[row['level']][0]
    return (s.has('准备战斗',HEADER) and s.has(URGENT,(.701,.09,.87,.158))
            and s.has(pattern,PREP_LEVEL) and s.has('可获得的奖励',(.711,.585,.95,.699))
            and s.has(r'活动[1-9][0-9]*队',(.006,.08,.12,.20)))

def expired(s):
    return s.has(r'活动已结束|紧急任务已结束|已结束|剩余0(?:天|小时|分)(?:钟)?',(.73,.71,.994,.91))

def selected(s,level):
    import numpy as np
    box=DIFFICULTIES[level][3]
    a=np.asarray(s.crop(box)).astype('int16')
    if min(a.shape[:2])<12:return False
    r,g,b=a.transpose(2,0,1)
    yellow=(r>145)&(g>119)&(g>=r*.75)&(r>b+16)
    height,width=yellow.shape
    edge=max(3,round(height*.10))
    # Selected outline must cover both horizontal edges, not an isolated
    # difficulty label, icon or neighboring highlighted control.
    span=yellow[:,width//8:width-width//8]
    return max(span[:edge].mean(axis=1))>.70 and max(span[-edge:].mean(axis=1))>.70

def current_stock(s):
    t=s.regional_one(r'[^0-9/]{0,3}(?:[0-9]{1,3}(?:,[0-9]{3}){1,2}|[0-9]{1,6})/[1-9][0-9]{0,3}',ENERGY_HEADER,.92)
    if not t:return None
    return int(re.search(r'[0-9][0-9,]*',norm(t.text))[0].replace(',',''))

def quote_from_prep(s,row):
    if not prep(s,row):return None
    total=quota(s,PREP_CAP)
    if total is None or not s.has(r'一天可完成5次[。.]?',(.805,.785,.982,.870)):return None
    price=DIFFICULTIES[row['level']][1]
    t=s.regional_one(rf'{price}/(?:[0-9]{{1,3}}(?:,[0-9]{{3}}){{1,2}}|[0-9]{{1,6}})',FEE,.95)
    left=current_stock(s)
    if not t or left is None or int(norm(t.text).split('/')[-1].replace(',',''))!=left:return None
    # The footer and the independent top Action Power display must agree.
    return {'before':total,'stock':left,'cost':price,'level':row['level']}

def limited_result(st,row,why):
    n=st.get('urgent_done',0)
    return (done if n else skip)(f'紧急任务 {n}/{row["count"]} 场；{why}')

def ceiling(q,row,st):
    cap=min(q['before'],q['stock']//q['cost'],row['count']-st.get('urgent_done',0),URGENT_LIMIT-st.get('urgent_total_done',0))
    expected=st.get('urgent_expect_at_most')
    if isinstance(expected,int) and q['before']>expected:return -1
    return max(0,cap)

def managed_fallback(s,row,cfg,st,why):
    if not cfg.get('urgent_ordinary'):
        return limited_result(st,row,why+'；未启用单场普通补齐')
    close=s.one(r'(?:×)?点击关闭',m.CLOSE,.89)
    if not close:return wait('等待退出原托管报价；不进入战斗')
    st['urgent_fallback_reason']=why
    return tap(close,why+'；关闭托管后按显式授权核实单场普通费用','urgent_manual_fallback')

def managed_plan(s,row,cfg,st):
    previous=st.get('urgent_entry_quote')
    if not previous or not m.stage_id(s,row):return block('无法核实这个紧急任务托管报价属于当前队列及难度')
    allowed=ceiling(previous,row,st)
    if allowed<1:return limited_result(st,row,'剩余次数或行动力不允许开启托管')
    base={**row,'count':allowed}
    safe_cfg={**cfg,'leaf':False}
    if not m.use_energy_first(s):return m.plan(s,base,st,safe_cfg)
    counter=s.one(r'[1-9][0-9]*/[1-9][0-9]*',(.54,.54,.66,.64),.95)
    summary=s.one(r'预计完成:约[1-9][0-9]*次[·•・.]预计时长:约(?:\d+天)?(?:\d+小时)?\d+分钟',m.AGG,.93)
    if not counter or not summary:return wait('没有核实紧急任务的原生报价档位，不开战')
    budget,cap=map(int,norm(counter.text).split('/'))
    n=int(re.search(r'约([0-9]+)次',norm(summary.text))[1])
    if not 1<=budget<=cap or n>URGENT_LIMIT:return block('紧急任务报价档位超出 5 场安全边界')
    direction=0
    if n>allowed:
        if budget==1:return managed_fallback(s,row,cfg,st,f'最小托管档 {n} 场，大于这次可打的 {allowed} 场')
        if st.get('urgent_direction')==1:st['urgent_budget_ceiling']=budget-1
        direction=-1
    elif n<allowed and budget<cap and budget<st.get('urgent_budget_ceiling',cap):
        direction=1
    if direction:
        rect=(.674,.552,.730,.643) if direction>0 else (.467,.552,.533,.643)
        label=r'\+1' if direction>0 else '-1'
        icon='managed_plus' if direction>0 else 'managed_minus'
        btn=s.one(label,rect,.91) or s.template(icon,rect,.88)
        if not btn:return wait('未核实相应托管加减控件；不使用其他按键')
        if st.get('urgent_last_budget')==budget:return wait('等待该报价调整生效，不重复点击')
        st['urgent_next_budget']=budget;st['urgent_direction']=direction
        return tap(btn,f'按紧急任务上限 {allowed} 场调整原生托管当前的 {n} 场报价','urgent_adjust')
    direct=m.amount(s,(.535,.680,.594,.739),(.544,.689,.603,.737))
    leaves=m.amount(s,(.628,.679,.697,.738),(.632,.689,.676,.738))
    if direct is None or leaves is None:return wait('托管预扣读不清，不开战')
    if leaves:return managed_fallback(s,row,cfg,st,'托管报价会扣生命之叶')
    if direct!=n*previous['cost']:
        return managed_fallback(s,row,cfg,st,f'托管 {n} 场报预扣 {direct}，单场核算应为 {n*previous["cost"]}；差额返还未核实')
    action=m.plan(s,{**row,'count':n},st,safe_cfg)
    if action.key=='managed_start':
        sealed=st.get('managed_quote') or {}
        if sealed.get('count')!=n or sealed.get('energy')!=direct or sealed.get('leaf')!=0 or n>allowed:
            return block('紧急任务托管报价与原可打次数或费用不符')
    return action

def plan(s,row,cfg,st):
    if st.get('urgent_done',0)>=row['count']:return done(f'紧急任务已核实 {row["count"]} 场，不再追加')
    if st.get('urgent_total_done',0)>=URGENT_LIMIT:return limited_result(st,row,'本轮两种难度合计已达 5 场')
    if m.settings(s):return managed_plan(s,row,cfg,st)
    if s.has(r'快速战斗进行中.*|正在进行托管战斗.*',(.15,.145,.88,.72)):
        return wait('已有正在进行的战斗，不操作')
    if detail(s):
        left=quota(s,DETAIL_CAP)
        if expired(s):return limited_result(st,row,'活动已结束')
        if left==0:return limited_result(st,row,'游戏显示今日 0/5')
        if left is None or not s.has(r'剩余[1-9][0-9]*(?:天|小时|小時|分钟|分鐘).*',(.75,.72,.982,.86)):
            return wait('等待同一紧急任务活动期限和剩余次数')
        expected=st.get('urgent_expect_at_most')
        if isinstance(expected,int) and left>expected:return wait('任务剩余次数未反映之前的消耗；不执行新的入场')
        _,_,bounds,_=DIFFICULTIES[row['level']]
        label=s.one(re.escape(row['level']),bounds,.94)
        if not label:return wait('未核实目标难度，不自动改选')
        y=label.center[1]/s.h
        if not s.has('可进行',(.718,y+.012,.86,y+.074)):return limited_result(st,row,'所选难度未显示可进行')
        if not selected(s,row['level']):return tap(label,'选择紧急任务 '+row['level'])
        enter=s.one('战斗准备',(.73,.850,.853,.942),.96)
        if not enter or not s.accent(enter):return wait('等待已核实活动的战斗准备按钮')
        st['urgent_detail']={'level':row['level'],'quota':left}
        return tap(enter,f'核实今日剩余 {left}/5；只进入 {row["level"]} 准备页','urgent_prep')
    if s.has('准备战斗',HEADER):
        if not prep(s,row):return back('从已知准备页返回，不在非目标副本入场')
        if not st.get('urgent_detail') or st['urgent_detail']['level']!=row['level']:
            return back('从现有准备页返回核对当日配额与难度，不直接开战')
        entry=quote_from_prep(s,row)
        if not entry:return wait('未同时核实准备页的剩余次数和原生单场行动力')
        n=ceiling(entry,row,st)
        if n<0:return wait('配额在结算后尚未更新，暂不入场')
        if not n:return limited_result(st,row,'剩余次数或现有行动力不足')
        if m.clock_target(s):return block('已有托管，不能另开紧急任务')
        st['urgent_entry_quote']=entry
        if st.get('urgent_manual_fallback'):
            if not cfg.get('urgent_ordinary'):return limited_result(st,row,'未启用单场普通补齐')
            start=s.one('战斗开始',(.829,.865,.943,.969),.967)
            if not start or not s.accent(start):return wait('单场普通按钮不可用或费用不明，不开战')
            return tap(start,f'显式许可单场：消耗 {entry["cost"]} 行动力，剩余 {entry["before"]}/5','urgent_entry')
        start=s.one('托管战斗',m.BUTTON,.96)
        if start and not st.get('managed_open'):
            return tap(start,'进入紧急任务官方托管设置，暂不下单','managed_open')
        if m.no_record(s):
            if not cfg.get('urgent_ordinary'):return limited_result(st,row,'官方托管缺少首通记录；不改走普通')
            choice=s.one('战斗开始',(.829,.865,.943,.969),.967)
            return tap(choice,f'显式许可单场：消耗 {entry["cost"]} 行动力','urgent_entry') if choice and s.accent(choice) else wait('等待可用的单场准备页')
        return wait('等待该紧急任务的托管设置窗口')
    if s.lobby:
        t=s.one('战斗',(.85,.35,1,.52),.94) or s.template('battle_label',(.902,.418,.987,.495),.84)
        return tap(t,'打开战斗目录') if t else wait('等待战斗目录入口')
    if catalog(s):
        card=s.one(URGENT,CAT_CARD,.95)
        if not card:
            t=s.one('活动',(.31,.085,.47,.235),.94)
            return tap(t,'选择战斗目录的活动页') if t else wait('没有核实战斗活动入口')
        cap=quota(s,CAT_CAP)
        if cap==0:return limited_result(st,row,'游戏显示今日 0/5')
        if cap is None or not s.has('每日可入场次数',(.018,.805,.21,.90)):return wait('等待重新读取紧急任务卡显示的剩余次数')
        return tap(card,'打开紧急任务目录（不入场）','urgent_catalog')
    return wait('等待读取已知紧急任务目录、详情或队伍界面')

def receipt(s,p,st,row):
    a=p.get('urgent') or {}
    if a.get('level')!=row['level'] or a.get('cost')!=DIFFICULTIES[row['level']][1] or type(a.get('before')) is not int or not 1<=a['before']<=URGENT_LIMIT:
        return block('缺紧急任务原难度、配额或费用；不重发')
    if p['key']=='managed_start':
        q=p.get('quote') or {};n=q.get('count')
        if type(n) is not int or not 1<=n<=a['before'] or q.get('leaf')!=0 or q.get('energy')!=n*a['cost']:
            return block('缺少紧急任务原托管的精确场数与费用，不重发')
        return m.receipt(s,p,st,{**row,'count':n})
    if s.has(r'.*(?:复活|重新挑战|购买|充值).*',MIDDLE) and s.has('取消',MIDDLE):
        return block('紧急任务出现消费、重试或复活提示，不确认')
    exact_result=s.has(r'战斗结果|获得的道具|获得的奖励',(.238,.135,.99,.99))
    title=s.has(DIFFICULTIES[row['level']][0],(.05,.035,.95,.665))
    victory=s.has(r'victory|战斗胜利|胜利|战斗成功|通关成功',(.09,.035,.95,.81))
    confirm=s.one(r'确认|确定|完成|返回',(.76,.80,.987,.99),.96)
    if exact_result and victory and confirm and (p.get('saw_battle') or title):
        return Decision('settle_battle','紧急任务同一场有独立胜利回执，返回复读剩余次数',confirm)
    if s.has(r'取消|是否重新|确定放弃',MIDDLE):return block('紧急任务出现未识别确认框，不确认或重发')
    return wait('等待同一已提交紧急任务的明确战斗结算；不重发')
