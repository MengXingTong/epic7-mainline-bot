"""Official Background Battle only. Never operates ordinary battles or Quick Battle."""
import re
from daily_vision import Decision, HEADER, norm, skip, tap, wait

SETTINGS=(.23,.16,.50,.25)
VIEW_TITLE=(.38,.045,.62,.14)
BUTTON=(.47,.73,.56,.85)
AGG=(.46,.739,.75,.811)
FINISH=(.32,.77,.68,.92)
CLOSE=(.41,.92,.60,1)

def amount(s,rect,zoom=None):
    pat=r'(?:\d{1,3}(?:,\d{3}){1,2}|\d{1,6})'
    value=s.one(r'[^\d,]{0,2}'+pat,rect,.85)
    if value is not None:return int(re.search(pat,norm(value.text))[0].replace(',',''))
    if zoom and hasattr(s,'native'):
        import numpy as np
        chip=s.crop(zoom);data=np.array(chip.resize((chip.width*3,chip.height*3)))[:,:,::-1].copy()
        _,_,ocr=s.native;words,_=ocr(data)
        found=[norm(t) for _,t,score in words or [] if score>=.90 and re.fullmatch(pat,norm(t))]
        if len(found)==1:return int(found[0].replace(',',''))
    return None

def settings(s):
    return s.has('托管战斗设置',SETTINGS) and s.has('货币说明',(.42,.27,.51,.34))

def no_record(s):
    return s.has('无记录',(.86,.105,.99,.25)) or s.has('.*需先留下1次通关记录.*',(.30,.875,.72,.97))

def stage_id(s,row):
    if row['category']=='紧急任务':
        from daily_urgent import DIFFICULTIES
        return s.has('紧急任务',(.25,.49,.41,.59)) and s.has(DIFFICULTIES[row['level']][0],(.25,.42,.41,.53))
    from daily_farm import kind_pattern
    kind=kind_pattern(row);level=row['level']
    return s.has(kind,(.25,.45,.41,.59)) and s.has('(?:讨伐|精灵祭坛|祭坛|异界之隙)?'+level,(.25,.42,.41,.57))

def use_energy_first(s):
    import numpy as np
    a=np.asarray(s.crop((.438,.433,.461,.463))).astype('int16')
    if not a.size:return False
    r,g,b=a.transpose(2,0,1)
    return ((g>90)&(g>r+35)&(g>b+30)).mean()>.09

def plan(s,row,st,cfg):
    if s.has(r'是否开始托管战斗[?？]',(.37,.37,.63,.55)):
        return skip('发现并非由本计划建立的托管确认；不会确认或再次发起')

    if not stage_id(s,row):return skip('托管设置中的副本/难度未可靠识别，不开始；不会转用普通或快速战斗')
    clear=row.get('clear_energy',False)
    goal=row['count']
    if not s.has('预计使用生命之叶',(.42,.49,.585,.55)):
        return skip('托管费用形态未核实，未发起；不自动兑换核心或转用普通战斗')
    if row['category']=='异界之隙' or row['level']=='异界':
        return skip('此关托管核心费用尚未核实，不从普通/快速战斗代打')
    choose=s.one('优先使用持有的行动力',(.45,.415,.64,.473))
    if not choose:return skip('不能确认「优先使用持有的行动力」控件，未发起托管')
    if not use_energy_first(s):
        if st.get('managed_priority'):return skip('未能核实行动力优先设置已生效，未发起托管')
        return tap(s.point(.447,.447,'已核实的行动力优先复选框'),'优先使用已有行动力','managed_priority')
    if clear:
        # Confirm this is the verified official per-run Action Power price.
        from daily_energy import unit_cost
        unit=unit_cost(s,row)
        stock=amount(s,(.674,.077,.704,.120),(.668,.075,.709,.128))
        if not unit or stock is None:return wait('还未核实每场行动力和实时余额，不开战')
        goal=stock//unit
        if goal==0:
            proof={'balance':stock,'per_run':unit}
            if st.get('drain_stop')!=proof:
                st['drain_stop']=proof;return wait('等待复读余额低于一场费用')
            return Decision('done',f'清空体力：还剩 {stock} 行动力，不足再打 1 场（需 {unit}）')
        st.pop('drain_stop',None)
    plan_text=s.one(r'预计完成:约\d+次[·•・.]预计时长:约(?:\d+天)?(?:\d+小时)?\d+分钟',AGG,.93)
    counter=s.one(r'\d{1,3}/\d{1,3}',(.54,.54,.66,.64),.96)
    if not (plan_text and counter):
        return wait('无法核实托管档位或预计场次，未发起')
    n=int(re.search(r'约(\d+)次',norm(plan_text.text)).group(1))
    budget,cap=map(int,norm(counter.text).split('/'))
    if not 1<=budget<=cap or n<=0:return skip('托管预算档位无效，未发起')
    lower=bool(clear and n<goal and (budget==cap or st.get('drain_lower_budget')==budget))
    if n!=goal and not lower:
        direction=1 if n<goal else -1
        prev=st.get('managed_budget_direction')
        # Always re-read the preview after a single +/- change. An overshoot
        # proves the exact requested count does not exist in the active granularity.
        if not clear and (prev and prev!=direction or n<goal and budget>=cap or n>goal and budget<=1):
            return skip(f'官方托管预算档位不能精确设为 {goal} 场；不往上凑、不代打')
        if clear and n>goal and budget<=1:
            return skip(f'行动力能打 {goal} 场，但官方托管最小档预估 {n} 场；不动叶子或额外资源')
        if clear and n>goal and prev==1:
            st['drain_lower_budget']=budget-1

        # Each press only adjusts the in-game estimate; it cannot start or spend.
        sign='+' if direction>0 else '-'
        box=(.674,.552,.730,.643) if direction>0 else (.467,.552,.533,.643)
        btn=s.one(re.escape(sign)+'1',box,.91) or s.template('managed_plus' if direction>0 else 'managed_minus',box,.88)
        if btn is None:return wait('等待对应托管预算调整按钮；不碰快速战斗的加减')
        if st.get('managed_budget_last')==budget:return wait('等待托管预算更新，不重复点击')
        st['managed_budget_direction']=direction;st['managed_budget_candidate']=budget
        return tap(btn,f'调整托管预算；当前预计 {n}/{goal} 场','managed_adjust')
    unit=amount(s,(.640,.343,.685,.396))
    energy=amount(s,(.535,.680,.594,.739),(.544,.689,.603,.737))
    leaves=amount(s,(.628,.679,.697,.738),(.632,.689,.676,.738))
    ein=s.template('managed_energy',(.523,.68,.561,.742))
    lin=s.template('managed_leaf',(.602,.68,.643,.742))
    stock=amount(s,(.674,.077,.704,.120),(.668,.075,.709,.128))
    leaf_stock=amount(s,(.732,.078,.760,.120),(.728,.075,.763,.128)) if leaves else 0
    if not (unit and energy is not None and leaves is not None and ein and lin and stock is not None and leaf_stock is not None):
        return wait('托管设置已找到，但币种、额度或费用未能核实，未发起')
    if clear:
        if leaves or n>goal or energy!=n*unit or energy>stock:
            return skip('清空体力的游戏报价包含补充、非行动力货币或超过现有余额，未发起')
        goal=n
    need=(max(0,unit*goal-stock)+79)//80
    if energy>stock or leaves>leaf_stock or leaves>need:
        return skip('客户端报价超过合理短缺或现有额度；不会多用生命之叶')
    if unit*goal!=energy+80*leaves:
        return skip('托管报价与每场行动力成本不一致或将包含非目标预算，未发起')
    if leaves and not cfg['leaf']:
        return skip('达到所需托管场次必须用生命之叶，但未勾选，未发起')
    hours=re.search(r'(\d+)小时',norm(plan_text.text));days=re.search(r'(\d+)天',norm(plan_text.text));minutes=re.search(r'(\d+)分钟',norm(plan_text.text))
    secs=3600*int(hours.group(1) if hours else 0)+86400*int(days.group(1) if days else 0)+60*int(minutes.group(1))
    sig=dict(count=n,energy=energy,leaf=leaves,expected_seconds=secs)
    if clear:sig.update(clear_energy=True,balance=stock,per_run=unit)
    if st.get('managed_quote')!=sig:
        st['managed_quote']=sig;return wait('等待第二帧确认相同的托管场次和费用')
    start=s.one('开始',(.427,.81,.57,.93),.97)
    if not start or not s.accent(start):return wait('没有看清启用的托管开始按钮，未发起')
    return tap(start,f'官方托管 {n} 场，{energy} 行动力＋{leaves} 叶；游戏报价约 {secs//60} 分钟','managed_start')

def clock_target(s):
    clock_box=(.722,.011,.768,.081)
    return s.template('managed_clock_active',clock_box,.91) or s.template('managed_clock_core',clock_box,.84) or s.template('managed_clock',(.66,0,.80,.086),.79)

def award_receipt(s):
    if s.one('结算完毕',(.38,.165,.62,.26),.97) and s.one(r'托管战斗结算完毕[,，]已发放道具[。.]?',(.32,.255,.68,.345),.93):
        label=s.one('(?:×)?点击关闭',(.41,.715,.60,.819),.90)
        # This modal's actual hit target is the lower chevron, not the label.
        if label:
            return s.point(label.center[0]/s.w,label.center[1]/s.h+.044,'结算到账通知的关闭箭头')
    return None

def receipt(s,p,st,row):
    quote=p.get('quote') or {}
    count=quote.get('count')
    if row.get('clear_energy'):
        u,b=quote.get('per_run'),quote.get('balance')
        congruent=(quote.get('clear_energy') is True and type(count) is int and count>0
                   and type(u) is int and u>0 and type(b) is int and quote.get('leaf')==0
                   and quote.get('energy')==count*u<=b)
    else:congruent=count==row['count']
    if not congruent:return Decision('block','缺少原托管费用和场次回执；未再次提交')
    if s.has(r'是否开始托管战斗[?？]',(.37,.37,.63,.55)):
        yes=s.one('确认',(.53,.56,.63,.71),.97)
        no=s.has('取消',(.37,.55,.46,.71))
        if yes and no and s.has('托管战斗设置',SETTINGS) and not p.get('confirmed'):
            return Decision('confirm','仅确认已核实的官方托管订单',yes)
        return wait('等待已提交的托管确认结果，绝不重复确认')
    if p.get('settlement_sent'):
        got=award_receipt(s)
        if got:
            if p.get('award_ack_sent'):return wait('已认到同一已发放回执，等待弹窗关闭')
            return Decision('managed_award_ack','托管「结算完毕」，道具已发放；只关闭到账弹窗',got)
        if p.get('award_ack_sent') and s.has('托管战斗',VIEW_TITLE) and not s.has('中断|结算',FINISH):
            close=s.one('关闭',FINISH,.93) or s.one('(?:×)?轻触后关闭',CLOSE,.88)
            if close:return Decision('settle_managed','已发放道具，关闭已完成的历史托管摘要',close)
        modal=s.has('获得奖励|获得道具|托管战斗结果|托管战斗结算|结算完成',(.30,.09,.70,.39))
        close=s.one('(?:×)?(?:点击|轻触后)?关闭|确认|确定',(.30,.50,.71,.99),.93)
        if modal and close and not s.has('取消|购买|重新开始',(.25,.43,.75,.92)):
            return Decision('settle_managed','托管结算回执已出现，关闭已确认的奖励',close)
        # Native results disappear and the toolbar loses the independent job clock.
        # Require two consecutive clean confirmations, never an opaque screen.
        clean=(s.lobby or s.has('准备战斗',HEADER)) and not s.has('托管战斗',VIEW_TITLE) \
            and not clock_target(s)
        st['managed_closed_frames']=st.get('managed_closed_frames',0)+1 if clean else 0
        if st['managed_closed_frames']>=2:
            return Decision('managed_complete','同一托管已完成且结算窗口和活动时钟已关闭')
        return wait('已发送一次结算，等待出现到账回执或明确返回，绝不重发')
    progress=s.one(r'战斗进度:\d+/\d+',(.35,.31,.65,.42),.95)
    if s.has(r'托管战斗(?:结果|结束)?',VIEW_TITLE) and progress:
        clears,total=map(int,re.findall(r'\d+',norm(progress.text)))
        level=row['level']
        if row['category']=='紧急任务':
            from daily_urgent import DIFFICULTIES
            level_pattern=DIFFICULTIES[level][0]
        else:level_pattern='(?:讨伐|精灵祭坛|祭坛|异界之隙)?'+level
        if total!=quote['count'] or not s.has(level_pattern,(.31,.125,.69,.24)):
            return Decision('block','托管进度的场次或难度与原请求不一致，未再发送')
        st['managed_progress']=clears
        if clears==total and not s.has('中断',FINISH):
            result=s.one('结算|领取奖励',FINISH,.96)
            if result and s.accent(result):return Decision('managed_settlement',f'已看到官方托管 {clears}/{total} 场完成并可结算',result)
        return wait(f'官方托管进行中/待结算：{clears}/{total}；不启动下一批')
    if p.get('confirmed') and (s.lobby or s.has('准备战斗',HEADER)) and not settings(s):
        clock=clock_target(s)
        if clock:return Decision('tap','只打开当前官方托管进度，不中断、不再次开战',clock,'managed_status')
    return wait('等待当前官方托管的进度或结算，不再次提交')
