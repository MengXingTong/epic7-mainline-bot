"""2.0 plan executor, using one bound MuMu viewport and timed inputs."""
from pathlib import Path
import hashlib,json,os,time
from daily_model import Step,profile,itinerary,deferred_farm
from daily_vision import Screen,Decision,tap,wait,back,block,done,skip,HEADER,MIDDLE,norm
from daily_farm import farm,battle_catalog,BATTLE_CATALOG_OPEN
from daily_events import events,epic_task_panel,epic_task_close
from daily_shop import purchase
from daily_extra import summon,summon_page,SUMMON_OPEN,guide,guide_chest,guide_complete,npc
from daily_guild import guild,landing as guild_landing,donation_page,GUILD_CLOSE,MENU_OPEN,menu_view
from daily_receipts import pending,RISK,summon_result_back,summon_storage_note
from daily_refill import leaves,tickets
from daily_event_navigation import catalog_entry,directory_ready,failure_summary,overlay_visible,recover_entry,reserve_navigation
from daily_support import record_settled,reward_collected
import daily_managed as managed

LOBBY_NAVIGATION={MENU_OPEN:('大厅快捷菜单',menu_view),BATTLE_CATALOG_OPEN:('战斗目录',battle_catalog),
                  SUMMON_OPEN:('召唤目录',summon_page)}
LOBBY_RESPONSE_SECONDS=8
NATIVE_RETURN='daily_native_return'
FRIENDSHIP_NOTICE='daily_friendship_notice'
FRIENDSHIP_TITLE='辅助英雄友情点数抵达'
GUIDE_CLOSE='daily_guide_close'
EPIC_TASK_CLOSE='daily_epic_task_close'
PASSIVE_CLOSES={FRIENDSHIP_NOTICE:'友情点通知关闭',GUIDE_CLOSE:'指南关闭',EPIC_TASK_CLOSE:'史诗之路任务面板关闭'}

def navigation_response(decision,records,now,label,exhausted):
    usable=[r for r in records if r['navigation']==decision.key and r['dispatch']!='not_sent']
    if not usable:return decision
    latest=usable[-1]
    if latest['dispatch']!='sent' or latest.get('observed'):
        return exhausted(label+'已有响应或发送结果不明，保留原导航记录')
    if now-latest['sent_at']<LOBBY_RESPONSE_SECONDS:return wait('等待'+label+'响应')
    if len(usable)>=2:return exhausted(label+'两次均未响应')
    return decision

def lobby_navigation(s,decision,records,now):
    if decision.key not in LOBBY_NAVIGATION:return decision
    label,_=LOBBY_NAVIGATION[decision.key]
    if not s.lobby or overlay_visible(s):return wait('等待可核实的大厅入口')
    return navigation_response(decision,records,now,label,skip)

def native_return(s,decision,page,records,now):
    if overlay_visible(s):return wait('等待当前覆盖层消失后核实返回入口')
    arrow=s.template('back',(.006,.012,.055,.089),.85)
    if not arrow:return wait('等待读到当前页的原生返回箭头')
    return navigation_response(tap(arrow,decision.reason,NATIVE_RETURN),
                               [r for r in records if r.get('page')==page],now,page+'原生返回',block)

def friendship_notice(s):
    if not s.has(FRIENDSHIP_TITLE,(.34,.12,.66,.22)):return None
    title=s.one(FRIENDSHIP_TITLE,(.34,.12,.66,.22),.94)
    received=s.one(r'以下辅助英雄已协助好友,因此获得友情点数[。.]?',(.25,.23,.75,.28),.94)
    rule=s.one(r'友情点数最多可累积1000点,每8个小时可领取一次累积的奖励[。.]?',(.22,.28,.78,.32),.94)
    close=s.one(r'(?:×)?点击关闭',(.43,.78,.57,.85),.94)
    if title and received and rule and close and not s.has('确认|确定|购买|充值|复活',MIDDLE):
        return tap(close,'关闭已到账的辅助英雄友情点通知',FRIENDSHIP_NOTICE)
    return wait('等待核实辅助英雄友情点通知及其关闭控件')

def guide_retry_target(s,st,p,guard,now):
    x=st.get('chest_x')
    if type(x) not in (int,float) or p.get('key')!='claim' or p.get('guide_recovery') or now-p['intent_time']<LOBBY_RESPONSE_SECONDS:
        return None
    if guard!={**p,'resolved':False}:return None
    chest=guide_chest(s,x)
    if chest and chest[0]==st.get('chest_milestone',chest[0]):return chest

def inspect(s,step,cfg,st):
    last=st.get('pending') or {}
    if last.get('key')=='managed_start' and last.get('settlement_sent') and managed.award_receipt(s):
        return pending(s,last,st,step,cfg)
    from task_blockers import capacity_blocker
    capacity=capacity_blocker([t.text for t in s.tokens])
    if s.has('战斗失败|defeat|战败|连接中断|网络错误'):return block('战败或连接中断；不重新提交')
    if capacity:
        if step.op=='summon' and last.get('key')=='draw' and summon_storage_note(s,capacity_blocker):
            d=pending(s,last,st,step,cfg)
            if d.key in ('draw_reveal','draw_result_back'):
                return d
        if not last and summon_storage_note(s,capacity_blocker):
            close=summon_result_back(s)
            if close:return tap(close,'退出已结束的召唤结果（临时保管提示）；不记入本轮次数','draw_previous_back')
        return block(capacity.reason)
    if last:return pending(s,last,st,step,cfg)
    close=summon_result_back(s)
    if close:return tap(close,'退出已结束的召唤结果；不记入本轮次数','draw_previous_back')
    if s.lobby and s.has('增[益盒]效果',(.10,.12,.29,.24)) and s.has('知识的祝福',(.12,.19,.46,.43)):
        close=s.one(r'(?:×)?点击关闭',(.40,.93,.60,1),.90)
        if close:return tap(close,'只关闭已获得的增益说明，不重复领奖')
    if managed.settings(s):
        if st.get('returning'):
            close=s.one('(?:×)?点击关闭',managed.CLOSE,.88)
            return tap(close,'退出未提交的托管设置') if close else wait('等待可核实的托管设置关闭入口')
        if step.op=='farm':return farm(s,step,cfg,st)
    if s.has('获得登录奖励',(.35,.1,.65,.24)) and s.has('已获得以下登录奖励[!！]?',(.33,.20,.67,.29)):
        close=s.one('(?:×)?点击关闭',(.43,.93,.57,1),.88)
        if close:return tap(close,'已获得的登录奖励通知，只关闭不重复领取')
    if s.has('获得奖励|购买成功|领取成功|召唤结果',(.19,.06,.82,.59)) and s.has('确认|确定|点击关闭',(.25,.50,.95,1)):
        return wait('等待已核实的结果窗口消失，不点透下方控件')
    if s.has('购买旗帜',(.37,.15,.64,.32)):
        if step.op=='npc' and st.get('ticket_menu'):
            return tickets(s,st) or block('未核实票券选择页，绝不使用钻石')
        return block('没有原清票上下文，不操作旗帜弹窗')
    if s.has('补充行动力|购买行动力|行动力补充|恢复行动力',(.30,.12,.70,.35)):
        if step.op=='farm' and st.get('open_leaf'):
            return leaves(s,st,cfg) or block('无法核实补充方式')
        return block('没有原补充意图，未操作')
    if s.has('取消',(.16,.38,.75,.91)) or s.has('购买次数|购买快速对战次数|复活|充值|是否购买',MIDDLE):return block('未知确认或购买窗口；未操作')
    notice=friendship_notice(s)
    if notice:return notice
    if st.get('returning') and step.op=='npc' and st.get('battle_wins') and s.has('竞技场|新手竞技场|普通竞技场',HEADER):
        st['returning']=False
    if st.get('returning'):
        if s.lobby:st['returning']=False
        elif donation_page(s):
            btn=s.one(r'(?:×)?点击关闭',GUILD_CLOSE,.92)
            if btn:return tap(btn,'关闭骑士团活动，返回大厅')
            return wait('等待骑士团活动底栏关闭入口')
        elif s.has('托管战斗',managed.VIEW_TITLE) and s.has(r'战斗进度:\d+/\d+',(.35,.31,.65,.42)):
            close=s.one(r'(?:[×xX?？])?轻触后关闭',managed.CLOSE,.875)
            return tap(close,'只关闭托管面板，不中断战斗') if close else wait('等待核实托管面板底部关闭入口')
        elif s.has('(?:欧|歐).{1,3}(?:毕|畢)斯指南',(.025,.035,.26,.18)):
            close=s.regional_one('(?:[×xX?？])?(?:点击|轻触后)关闭',(.40,.926,.60,.995),.90)
            if close:return tap(close,'点击官方指南底栏关闭，返回原大厅',GUIDE_CLOSE)
            return wait('等待读清指南底栏关闭控件，不点透')
        elif epic_task_panel(s):
            close=epic_task_close(s)
            return tap(close,'关闭史诗之路任务列表，继续活动',EPIC_TASK_CLOSE) if close else wait('等待读到任务面板底栏关闭控件')
        elif (guild_landing(s) or donation_page(s) or s.has('活动|战斗|准备战斗|可进入的地下城|竞技场|新手竞技场|普通竞技场|商店|召唤|圣约召唤|起源拉斯|圣域|精灵之森|欧勒毕斯之心|炼金术师之塔|紧急任务|.{2,8}指南',HEADER) or s.has('可进入的地下城|可进入的祭坛',(.76,.06,1,.22))) and s.template('back',(.006,.012,.055,.089),.85):
            return back('返回大厅，开始下一项')
        else:return wait('等待读到已知页面的返回入口')
    if step.op=='return_managed_lobby':return done('已返回大厅，由原托管步骤核对并结算') if s.lobby else wait('等待核实返回大厅')
    if step.op=='restore_managed':
        progress=s.one(r'战斗进度:[0-9]+/[0-9]+',(.35,.31,.65,.42),.93)
        if s.has('托管战斗',managed.VIEW_TITLE) and progress and int(norm(progress.text).split('/')[-1])==cfg.get('managed_count'):
            return done('重新打开同一笔托管进度；没有结算、中断或再次下单')
        if not s.lobby:return wait('等待读取可返回的已知页面；不停止托管')
        clock=managed.clock_target(s)
        return tap(clock,'只打开原托管进度') if clock else wait('等待可核实的原托管时钟，不再次下单')
    if step.op=='sanctuary':
        from daily_sanctuary import sanctuary
        return sanctuary(s,st)
    if step.op=='event':
        if step.name=='召唤支援':
            recovery=recover_entry(s,step,st)
            if recovery is not None:return recovery
        return events(s,step,st)
    if step.op=='guild':return guild(s,st)
    if step.op=='farm':return farm(s,step,cfg,st)
    if step.op=='urgent':
        from daily_urgent import plan
        return plan(s,cfg['rows'][step.row],cfg,st)
    if step.op=='shop':return purchase(s,step,st)
    if step.op=='npc':return npc(s,st,cfg)
    if step.op=='summon':return summon(s,st)
    if step.op=='guide':return guide(s,st)
    return block('未知任务类型')

def arena_during_managed(request,cfg,steps,index,step,work,side_state,*,observed=False):
    """Run at most one arena side plan; never issue another managed order."""
    p=work.get('pending') or {}
    count=(p.get('quote') or {}).get('count')
    if (request['settings']['task']!='daily' or request['settings'].get('observe')
        or request.get('daily_side_ops') or not cfg['npc'] or step.op!='farm'
        or not any(x.op=='npc' for x in steps[index+1:]) or side_state.get('complete')
        or p.get('key')!='managed_start' or p.get('run_id')!=request['run_id']
        or not p.get('confirmed') or p.get('settlement_sent') or type(count) is not int):
        return None
    if side_state:
        if side_state.get('managed_intent_time')!=p.get('intent_time'):return None
    else:
        progress=work.get('managed_progress')
        if not observed or type(progress) is not int or not 0<=progress<count:return None
    return dict(npc_target=cfg['npc_target'],npc_friend=cfg['npc_friend'],npc_weekly=cfg['npc_weekly'])

def side_arena_result(state):
    if not state.get('complete'):return None
    return next((r for r in reversed(state.get('records',[]))
                 if r.get('item')=='竞技场 NPC' and r.get('action') in ('done','skip')),None)

def run(request,control,*,side=False):
    from assistant_worker import capture_fresh,StopRun
    from assistant_transport import UnifiedTransport
    from assistant_config import read_json,atomic_json
    from pc_backend import FrameExpired
    from rapidocr_onnxruntime import RapidOCR
    from task_blockers import TaskAttention
    settings=request['settings'];raw_plan=settings.get('daily_plan');cfg=profile(raw_plan)
    steps=itinerary(settings['task'],raw_plan,preserve_legacy=True)
    folder=Path(request['run_dir']);mainfile=folder/'plan-state.json';rid=request['run_id']
    statefile=mainfile
    if side:
        directive=request.get('daily_side_ops')
        if settings['task']!='daily' or settings.get('observe') or type(directive) is not dict or set(directive)-{'npc_target','npc_friend','sanctuary','npc_weekly'}:
            raise ValueError('附加日常只允许本次尚未结算托管的已授权项目。')
        statefile=folder/'side-state.json'
        oldside=read_json(statefile,{})
        if oldside.get('complete'):return
        main=read_json(mainfile,{})
        p=main.get('work',{}).get('pending') or {}
        if p.get('key')!='managed_start' or not p.get('confirmed') or p.get('run_id')!=rid:
            raise ValueError('没有同一计划已确认的托管；不执行附加日常或重开。')
        cap=p.get('quote',{}).get('count')
        if type(cap) is not int or cap<1:raise ValueError('未核实原托管数量。')
        cfg=profile({**cfg,'sanctuary':False,**{k:v for k,v in directive.items() if k!='npc_weekly'}})
        cfg['managed_count']=cap;cfg['npc_weekly']=directive.get('npc_weekly','')
        steps=[]
        if 'npc_target' in directive:steps.append(Step('npc','竞技场 NPC'))
        if cfg['sanctuary']:steps.append(Step('sanctuary','圣域奖励'))
        if not steps:raise ValueError('附加日常没有项目。')
        if request.get('daily_side_auto'):steps.append(Step('return_managed_lobby','回到托管入口'))
        else:steps.append(Step('restore_managed','回到原托管进度'))
    adopt=not side and request.get('finish_existing_managed') is True
    if adopt:
        if any(row.get('clear_energy') for row in cfg['rows']):raise ValueError('未知固定场数的清空体力计划不能接续旧托管；不会重复下单')
        rows=[t for t in steps if t.op=='farm']
        if settings['task']!='daily' or len(rows)!=1 or settings.get('observe'):raise ValueError('接续已有托管要求明确的一项每日副本计划')
        steps=rows+[t for t in steps if t.op!='farm']
    if not side and settings['task']=='daily' and not settings.get('observe'):
        followup=deferred_farm(steps,read_json(folder/'daily-farm-followup.json',{}),rid,read_json(statefile,{}))
        if followup:steps.append(followup)
    base_len=len(steps);recheck=[] if side else request.get('daily_recheck_only') or []
    if recheck:
        if settings['task']!='daily' or settings.get('observe') or not isinstance(recheck,list) or len(set(recheck))!=len(recheck) or set(recheck)-{'起源拉斯','召唤支援','免费召唤'} or ('免费召唤' in recheck and not cfg['summon']):
            raise ValueError('只核对已授权的末尾活动；不重新开启任何资源环节。')
        steps+= [Step('summon' if name=='免费召唤' else 'event',name) for name in recheck]
    if request['target']['client']!='mumu':raise ValueError('该模式仅启用 MuMu。')
    root=Path(settings['data_dir']) if settings.get('data_dir') else Path(request['run_dir'])
    def check():
        control.check()
        if (root/'STOP').exists():raise StopRun()
    tr=UnifiedTransport(settings,request['target'],check);bound=tr.ensure()
    def capture():
        snap=tr.capture()
        if snap.binding!=bound:raise ValueError('绑定实例发生变化，未发送操作。')
        return snap
    state=read_json(statefile,{'index':0,'wins':0,'row_wins':0,'records':[],'work':{'returning':True} if side else {},'prechecks_v1':not side})
    if recheck and not base_len<=state['index']<len(steps):
        raise ValueError('核查只从原计划结束位置继续，不能重做原子任务。')
    if side:state.setdefault('managed_intent_time',p.get('intent_time'))
    st=state['work']
    def save():atomic_json(statefile,state)
    def announce(msg,mode='run'):
        phase=None
        if state['index']<len(steps):
            subject=steps[state['index']]
            phase=0 if subject.name in ('召唤支援','完成记录') else 1 if subject.op in ('shop','guild','sanctuary') else 2 if subject.op in ('farm','urgent','npc','summon') else 3 if subject.op=='guide' else 4
        quote=st.get('managed_quote') or (st.get('pending') or {}).get('quote')
        control.status(msg,mode=mode,scene=steps[state['index']].name if state['index']<len(steps) else '计划结束',
                       wins=state['wins'],daily_phase=phase,managed_quote=quote,settled_previous=state.get('settled_previous',0),energy_check=(state.get('energy_preflight') or {}).get('message'))
    def mark(d):
        state['records'].append({'at':time.time(),'item':step.name,'action':d.kind,'reason':d.reason,'event_remaining':st.get('event_time')})
        if callable(getattr(control,'log',None)):control.log(step.name+'：'+d.reason)
    def next_step(d, *, unresolved=None):
        audit=getattr(control,'audit',None)
        if audit:
            actual=state['row_wins'] if step.op in ('farm','urgent') else st.get('battle_wins',0) if step.op=='npc' else st.get('effects',0)
            result='skipped' if d.kind=='skip' else 'checked' if adopt and step.op=='farm' else 'complete' if actual else 'checked'
            units=state['row_wins'] if result=='complete' and step.op in ('farm','urgent') else 0 if step.op in ('farm','urgent') else 1 if result in ('complete','checked') else 0
            audit.finish(('side:' if side else 'step:')+str(state['index']),result,units)
        mark(d)
        if unresolved is not None:state['records'][-1]['unresolved_shop']=unresolved
        if step.op in ('farm','urgent'):
            state['records'][-1]['wins']=state['row_wins']
        if step.op=='npc':
            state['records'][-1]['wins']=st.get('battle_wins',0)
            state['records'][-1]['friend_tickets']=st.get('npc_friendly_tickets',0)
        state['index']+=1;state['row_wins']=0
        nxt=steps[state['index']] if state['index']<len(steps) else None
        stay=bool(nxt and ((step.op==nxt.op=='event' and nxt.name!='起源拉斯' and directory_ready(s)) or (step.op==nxt.op=='shop' and s.has('商店',HEADER))))
        state['work']={'returning':not stay};save()
    def resume_drain():
        keep={k:st[k] for k in ('effects',) if k in st}
        st.clear();st.update(keep,returning=True)
        save()
    def account_urgent(n,p):
        prior=p.get('urgent') or {}
        if step.op!='urgent' or type(n) is not int or type(prior.get('before')) is not int or not 1<=n<=prior['before']<=5:
            raise ValueError('紧急任务完成回执和原有配额不符，不继续。')
        all_done=state.get('urgent_wins',0)+n
        if all_done>5:raise ValueError('紧急任务本轮合计不得超过 5 场。')
        state['urgent_wins']=all_done
        state['urgent_expect_at_most']=prior['before']-n

    def resume_urgent():
        if state['row_wins']>=row['count']:
            next_step(done(f'紧急任务已核实 {state["row_wins"]} 场，未超过实际配额'))
        else:
            keep={k:st[k] for k in ('effects',) if k in st}
            st.clear();st.update(keep,returning=False);save()

    def clear_pending(safe_note):
        old=st.pop('pending')
        if step.op=='guide' and old['key']=='claim':
            st.pop('chest_x',None);st.pop('chest_milestone',None)
        if not safe_note.startswith('已证实画面过期'):
            st['effects']=st.get('effects',0)+1;state['effects']=state.get('effects',0)+1
            if step.name=='召唤支援':record_settled(st,old['key'])
            if old['key']=='npc_entry':st['battle_wins']=st.get('battle_wins',0)+1
            if old['key']=='ticket_buy':st['ticket_used']=True;st['npc_friendly_tickets']=5
            if old['key']=='sanct_claim':
                name=(st.get('sanct_proof') or {}).get('name')
                if name:st.setdefault('sanct_claimed',[]).append(name)
            if old['key']=='guild_attend':st['guild_attended']=True
            if old['key']=='guild_request':st['guild_requested']=True
            if old['key']=='guild_donate':
                st['guild_donations']=st.get('guild_donations',0)+1
                who=(st.get('guild_donate_proof') or {}).get('recipient')
                if who:st.setdefault('guild_given_to',[]).append(who)
                st.pop('guild_scroll_finger',None)
        state['records'].append({'at':time.time(),'item':old.get('item',step.name),'resolved':old['key'],'proof':safe_note,
                                 **({'quote':old['quote']} if 'quote' in old else {}),
                                 **({'urgent':old['urgent']} if 'urgent' in old else {}),
                                 **({'guide_recovery':old['guide_recovery']} if 'guide_recovery' in old else {})})
        # Keep history. Non-empty pending on any crash still safely prevents retransmission.
        save();atomic_json(guard,{'run_id':rid,'resolved':True,'proof':safe_note})
    ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    from daily_aux import View
    from daily_prechecks import energy_check,shop_check
    aux=View(tr,capture,ocr,control)
    if settings['task']=='daily' and state.get('prechecks_v1') and not state['index'] and not recheck and not adopt and not settings.get('observe'):
        shop_check(aux,state,root,rid,save)
    from battle_settings import AutoObserver,auto_field
    from battle_auto_control import hud
    from runner import Frame
    auto_observer=AutoObserver()
    start=time.monotonic();last_nav=None;last_sent=0;view_since=time.monotonic();last_view=None
    while state['index']<len(steps):
        check();st=state['work'];step=steps[state['index']]
        row=cfg['rows'][step.row] if step.op in ('farm','urgent') else None
        if step.op=='urgent':
            st.update(urgent_done=state['row_wins'],urgent_total_done=state.get('urgent_wins',0),
                      urgent_expect_at_most=state.get('urgent_expect_at_most'))
        scope=('urgent/紧急任务' if step.op=='urgent' else '/'.join((row['category'],row['kind'],row['level'])) if row else step.op+'/'+step.name)
        guard=root/'daily-ledger'/(hashlib.sha256(scope.encode('utf-8')).hexdigest()+'.json')
        audit=getattr(control,'audit',None)
        old=read_json(guard,{})
        if not old and step.name=='购买竞技场商店体力':
            legacy=root/'daily-ledger'/(hashlib.sha256('shop/竞技场行动力'.encode('utf-8')).hexdigest()+'.json')
            # Keep the old transaction guard path while old plans/receipts exist.
            if legacy.is_file():guard=legacy;old=read_json(legacy,{})
        if step.op=='farm' and not adopt and not settings.get('observe') and state.get('prechecks_v1') and not st.get('pending'):
            # Before the first actual battle, after any proven shop arrivals.
            # Never scope a formerly sent/adopted row into a new mail budget.
            if energy_check(aux,state,steps,cfg,root,rid,save):
                last_nav=None
        if audit:
            from task_history import key_for
            audit.begin(('side:' if side else 'step:')+str(state['index']),key_for(step,cfg)[0],step.name)
        if step.op=='summon' and state['index']>=base_len:st['summon_recheck']=True
        snap=capture_fresh(capture,control);s=Screen.read(snap.image,ocr);control.preview(snap.image)
        if not settings.get('observe') and not st.get('pending') and st.get('returning') and state['index'] and steps[state['index']-1].op=='guide':
            prior=steps[state['index']-1]
            record=next((r for r in reversed(state['records']) if r.get('item')==prior.name and r.get('action')),None)
            if record and record['action']=='skip' and guide_complete(s):
                proof=f'guide-complete-{time.time_ns()}.png'
                s.image.save(folder/proof)
                state['records'].append(dict(at=time.time(),item=prior.name,action='done',reason='当前指南明确显示已获得所有每日成就奖励',evidence=proof));save()
        support_check=state['index']>=base_len and step.name=='召唤支援'
        if state['index']>=base_len and step.name=='起源拉斯' and s.has('起源拉斯',HEADER):
            st['returning']=False
        if old and not old.get('resolved') and (old.get('run_id')!=rid or not st.get('pending')) and not support_check:
            if settings.get('observe'):announce('原操作未结算；只读，不重发。','done');return
            # An outstanding arena receipt must not freeze shop or other dungeons.
            # Keep the immutable run receipt and its scope; never create a fresh allowance.
            next_step(skip('原操作尚无结果，保留记录并跳过同项，其他项目继续'))
            last_nav=None;continue
        if adopt and step.op=='farm' and not st.get('pending'):
            q={'count':row['count'],'expected_seconds':0,'existing':True}
            intent={'key':'managed_start','confirmed':True,'intent_time':time.time(),'item':step.name,'run_id':rid,'quote':q}
            check_existing=managed.receipt(s,intent,{},row)
            if check_existing.kind!='managed_settlement':
                raise ValueError('接续只结算当前游戏已存在且场次与难度匹配的完整托管；未发起新托管。当前未确认：'+check_existing.reason)
            tr._fresh(snap);st['pending']=intent;st['managed_quote']=q
            save();atomic_json(guard,dict(intent,resolved=False))
        d=inspect(s,step,cfg,st)
        if step.op in ('guild','farm','summon') and not settings.get('observe') and not st.get('pending'):
            nav_records=[r for r in state['records'] if r.get('step_index')==state['index'] and r.get('navigation') in LOBBY_NAVIGATION]
            if nav_records:
                last=nav_records[-1]
                _,observed=LOBBY_NAVIGATION[last['navigation']]
                if last['dispatch']=='sent' and not last.get('observed') and observed(s):
                    last['observed']=time.time();save()
            d=lobby_navigation(s,d,nav_records,time.time())
        if support_check:
            have=reward_collected(s)
            if have:
                if old and not old.get('resolved') and old.get('key')=='claim_support':
                    atomic_json(guard,dict(old,resolved=True,proof='同号活动页的 +20 已领绿勾已重新核实；从未重发'))
                d=done('已核实当天 +20 免费次数此前已经领取；只核查，不重领、不抽取')
            elif d.key in RISK or d.kind=='done':
                d=skip('未读到独立的 +20 已领绿勾；此补核不发送任何领取')
        live=st.get('pending') or {}
        if d.kind=='wait' and step.op=='guide' and live and not settings.get('observe'):
            chest=guide_retry_target(s,st,live,old,time.time())
            if chest:d=Decision('retry_guide_chest',f'原 {chest[0]} 点宝箱仍可领取，核实后补发一次',chest[2])
        if d.kind=='wait' and live.get('key') in ('entry','urgent_entry'):
            arr,raw,engine=s.native;native=Frame(arr,raw)
            if hud(native):
                if not live.get('saw_battle'):live['saw_battle']=True;save()
                if not live.get('auto'):
                    field=auto_field(native,engine)
                    state_read=auto_observer.observe(native,field,(rid,state['index'],state['row_wins']))
                    if field and state_read.get('state')=='off':
                        tgt=field['target'];d=Decision('auto','核实当前副本的 AUTO 已关闭，打开自动战斗',s.point(tgt['x']/1600,tgt['y']/900,'AUTO'))
            else:auto_observer.clear()
        else:auto_observer.clear()
        if settings.get('observe'):
            announce('只读：'+d.reason+'；未发送操作。','done');return
        if st.get('returning') and s.lobby:st['returning']=False
        now=time.monotonic()
        return_page=None
        if d.kind=='back':
            title=s.one('活动|战斗|准备战斗|竞技场|新手竞技场|普通竞技场|商店|召唤|圣约召唤|起源拉斯|骑士团|圣域|精灵之森|欧勒毕斯之心|炼金术师之塔|紧急任务',HEADER)
            return_page=norm(title.text) if title else ('副本目录' if s.has('可进入的地下城|可进入的祭坛',(.76,.06,1,.22)) else None)
        if not live:
            returns=[r for r in state['records'] if r.get('step_index')==state['index'] and r.get('navigation')==NATIVE_RETURN]
            if returns and (s.lobby or return_page) and not overlay_visible(s):
                last_return=returns[-1]
                if last_return['dispatch']=='sent' and not last_return.get('observed') and last_return['page']!=return_page:
                    last_return['observed']=time.time();save()
            if return_page and st.get('returning') and d.reason=='返回大厅，开始下一项':
                d=native_return(s,d,return_page,returns,time.time())
            notices=[r for r in state['records'] if r.get('step_index')==state['index']
                     and r.get('navigation') in PASSIVE_CLOSES and not r.get('observed')]
            if d.key in PASSIVE_CLOSES:
                d=navigation_response(d,notices,time.time(),PASSIVE_CLOSES[d.key],block)
            elif notices and (s.lobby or s.has('召唤|圣约召唤',HEADER) or directory_ready(s)) and not overlay_visible(s):
                for notice in notices:notice['observed']=time.time()
                save()
        signature=(state['index'],d.kind,d.reason,(round(d.target.center[0]/s.w,2),round(d.target.center[1]/s.h,2)) if d.target else None,return_page)
        if d.key=='draw_reveal':
            card=tuple(norm(t.text) for t in s.matches('.{2,18}',(.018,.085,.25,.152),.92))
            signature+= (card,)
        if signature!=last_view:view_since=now;last_view=signature
        announce(f'{state["index"]+1}/{len(steps)} · {step.name}：{d.reason}')
        if not side and step.op=='npc':
            result=side_arena_result(read_json(folder/'side-state.json',{}))
            if result:
                st['battle_wins']=result.get('wins',0)
                st['npc_friendly_tickets']=result.get('friend_tickets',0)
                next_step((skip if result['action']=='skip' else done)(result['reason']))
                last_nav=None;continue
        if not side and step.op=='farm':
            side_state=read_json(folder/'side-state.json',{})
            # Only the official progress screen can start a new side plan.
            receipt=d.kind=='wait' and d.reason.startswith('官方托管进行中/待结算：')
            side_ops=arena_during_managed(request,cfg,steps,state['index'],step,st,side_state,observed=receipt)
            if side_ops is not None:
                save()
                run({**request,'daily_side_ops':side_ops,'daily_side_auto':True},control,side=True)
                last_nav=None;last_view=None;continue
        if d.kind=='defer_shop':
            # Current affordability is known; the old charge still lacks a receipt.
            if (old.get('run_id'),old.get('key'),old.get('intent_time'),old.get('resolved'))!=(rid,'shop_buy',live['intent_time'],False):
                control.attention(TaskAttention('daily_guard','等待处理','原购买意图与本地记录不符；请核对。'));continue
            proof=f'shop-shortfall-{state["index"]}-{time.time_ns()}.png'
            s.image.save(folder/proof)
            next_step(skip(d.reason),unresolved={'intent':live,'evidence':proof,
                'currency':st['currency'],'price':st['max_price'],'stock_before':st['stock_before']})
            last_nav=None;continue
        if d.kind=='retry_guide_chest':
            try:tr._fresh(snap)
            except FrameExpired:continue
            proof=f'guide-chest-{time.time_ns()}.png'
            with (folder/proof).open('xb') as f:
                s.image.save(f,format='PNG');f.flush();os.fsync(f.fileno())
            recovery={'at':time.time(),'dispatch':'reserved','milestone':chest[0],'evidence':proof}
            live['guide_recovery']=recovery;save();atomic_json(guard,dict(live,resolved=False))
            try:tr.tap(snap,d.target)
            except FrameExpired:
                recovery['dispatch']='not_sent';save();atomic_json(guard,dict(live,resolved=False));continue
            recovery['dispatch']='sent';save();atomic_json(guard,dict(live,resolved=False))
            last_nav=None;control.sleep(.42);continue
        if d.kind in ('skip','done'):
            next_step(d);last_nav=None;continue
        if d.kind=='wait':
            if step.op=='event' and not st.get('pending') and not st.get('returning') and now-view_since>8:
                reason='活动页面或奖励未能完整核实；未发送新的奖励操作'
                if step.name=='召唤支援':
                    s.image.save(folder/'summon-support-navigation-timeout.png')
                    atomic_json(folder/'summon-support-navigation-timeout.json',failure_summary(s,step.name,reason))
                next_step(skip(reason));last_nav=None;continue
            if step.op=='farm' and not live and not st.get('returning') and now-view_since>18:
                next_step(skip('未可靠识别官方托管设置/费用或入口响应，跳过；不等同于无首通记录'))
                last_nav=None;continue
            if step.op=='summon' and not live and not st.get('returning') and st.get('seen_free_banners'):
                if now-view_since>25:
                    next_step(skip('已检查标注免费的召唤栏，仍未同时核实免费按钮与余额'))
                    last_nav=None;continue
                control.sleep(.32);continue
            if live.get('key')=='managed_start':
                quote=live.get('quote') or {}
                grace=max(180,quote.get('expected_seconds',0)+240)
                if time.time()-live['intent_time']>grace and now-view_since>30:
                    control.attention(TaskAttention('daily_managed','等待核对托管','已保留原托管订单，请在进度页核对结算；不会加单或中断。'))
                    view_since=time.monotonic()
                save();control.sleep(4 if live.get('confirmed') else .6);continue
            wait_limit={'entry':300,'npc_entry':300,'urgent_entry':300,'draw':90}.get(live.get('key'),12)
            if now-view_since>wait_limit:
                control.attention(TaskAttention('daily_pending','等待处理',d.reason+'；可在游戏处理后点继续核实，不重发。'));view_since=time.monotonic()
            control.sleep(.32);continue
        if d.kind=='block':
            control.attention(TaskAttention('daily_guard','等待处理',d.reason));last_nav=None;continue
        if d.kind=='settled':
            if st['pending']['key']=='ticket_buy':st['ticket_used']=True
            if st['pending']['key']=='pet':st['pet_checked']=True
            clear_pending(d.reason);last_nav=None;continue
        if d.kind=='managed_award_ack':
            cur=st['pending']
            try:
                tr._fresh(snap)
            except FrameExpired:
                continue
            cur['award_ack_sent']=True;save()
            atomic_json(guard,dict(cur,resolved=False))
            try:
                tr.tap(snap,d.target)
            except FrameExpired:
                cur.pop('award_ack_sent');save()
                atomic_json(guard,dict(cur,resolved=False))
                continue
            control.sleep(.62);last_nav=None;continue
        if d.kind=='managed_settlement':
            p=st['pending']
            p['settlement_sent']=True;save()
            atomic_json(guard,dict(p,resolved=False));tr.tap(snap,d.target)
            control.sleep(.7);last_nav=None;continue
        if d.kind=='managed_complete':
            p=st['pending'];quote=p['quote'];n=quote['count']
            if quote.get('existing'):state['settled_previous']=n
            else:state['wins']+=n
            state['row_wins']+=n
            if step.op=='urgent':account_urgent(n,p)
            clear_pending(d.reason)
            if step.op=='urgent':resume_urgent()
            elif row.get('clear_energy'):resume_drain()
            else:next_step(done(('接续已打完的托管并结算 ' if quote.get('existing') else '已核实托管结算，完成 ')+str(n)+' 场'))
            last_nav=None;continue
        if d.kind in ('settle_battle','settle_close','settle_managed'):
            p=st['pending'];k=p['key']
            # Dismiss this exact observed result only. Never press replay.
            try:
                tr.tap(snap,d.target)
            except FrameExpired:
                # Transport rejects age before sending input; keep the pending receipt.
                last_nav=None
                continue
            if d.kind=='settle_managed':
                quote=st['pending']['quote'];n=quote['count']
                if quote.get('existing'):state['settled_previous']=n
                else:state['wins']+=n
                state['row_wins']+=n
            if d.kind=='settle_battle':
                state['wins']+=1
                if step.op in ('farm','urgent'):state['row_wins']+=1
            if step.op=='urgent' and k in ('managed_start','urgent_entry'):
                account_urgent(st['pending']['quote']['count'] if k=='managed_start' else 1,p)
            if k=='shop_buy':st['shop_receipt_stock']=st.get('stock_before')
            if k=='ticket_buy':st['ticket_used']=True
            if k=='pet':st['pet_checked']=True
            clear_pending(d.reason)
            if step.op=='urgent' and k in ('managed_start','urgent_entry'):resume_urgent()
            elif step.op=='farm' and row.get('clear_energy') and k=='managed_start':resume_drain()
            elif step.op=='farm' and not row.get('clear_energy') and state['row_wins']>=row['count']:next_step(done(('已接续并结算此前 '+str(state['row_wins'])+' 场' if state.get('settled_previous') else '本行托管已完成') if k=='managed_start' else '本行通关次数已完成'))
            elif k=='entry':st['returning']=True;st.pop('chosen',None);save()
            control.sleep(.7);last_nav=None;continue
        if d.kind in ('confirm','auto'):
            p=st['pending'];field='confirmed' if d.kind=='confirm' else 'auto'
            if p.get(field):raise ValueError('重复意图已拒绝')
            p[field]=True;save();tr.tap(snap,d.target);control.sleep(.55);continue
        if d.kind=='finish_close':
            tr.tap(snap,d.target)
            if step.op=='npc' and st.get('ticket_menu'):
                st['ticket_declined']=True;st.pop('ticket_menu',None);save();last_nav=None
                control.sleep(.8);continue
            next_step(done(d.reason));continue
        if d.kind not in ('tap','back','scroll'):raise ValueError('未知执行结果：'+d.kind)
        if d.key in LOBBY_NAVIGATION or d.key==NATIVE_RETURN or d.key in PASSIVE_CLOSES:
            try:
                tr._fresh(snap)
            except FrameExpired:
                continue
            at=time.time();proof=f'{d.key}-{time.time_ns()}.png'
            with (folder/proof).open('xb') as f:
                s.image.save(f,format='PNG');f.flush();os.fsync(f.fileno())
            nav={'at':at,'item':step.name,'step_index':state['index'],'navigation':d.key,'dispatch':'reserved','evidence':proof,
                 'target':list(d.target.center)}
            if d.key==NATIVE_RETURN:nav['page']=return_page
            state['records'].append(nav);save()
            try:
                tr.tap(snap,d.target)
            except FrameExpired:
                nav['dispatch']='not_sent';save();continue
            nav.update(dispatch='sent',sent_at=time.time());save()
            last_nav=None;control.sleep(.42);continue
        if d.kind=='scroll' and last_nav==signature and now-last_sent<.8:control.sleep(.3);continue
        if d.kind!='scroll' and last_nav==signature:
            # Custom lobbies can take longer than five seconds to show the
            # requested page. Wait, but do not replay a stale navigation tap.
            nav_timeout=18 if s.lobby or step.op=='guild' else 8
            if step.op=='event' and not st.get('returning') and now-last_sent>nav_timeout:
                retry=catalog_entry(s,st,retry=True) if step.name=='召唤支援' and d.key=='event_catalog_open' else None
                if retry is not None and retry.kind=='tap':
                    d=retry
                else:
                    reason='活动入口无响应，跳过本期检查'
                    if step.name=='召唤支援':
                        s.image.save(folder/'summon-support-navigation-timeout.png')
                        atomic_json(folder/'summon-support-navigation-timeout.json',failure_summary(s,step.name,reason))
                    next_step(skip(reason));last_nav=None;continue
            if d.key=='managed_status':
                control.sleep(3);last_nav=None;continue
            if step.op=='farm' and not live and not st.get('returning') and now-last_sent>nav_timeout:
                next_step(skip('托管入口或调整未响应，跳过而不改走普通战斗'));last_nav=None;continue
            if d.key!='event_catalog_retry':
                if now-last_sent>nav_timeout:control.attention(TaskAttention('daily_transition','等待处理','已发送但界面没有变化；不按旧位置重复点击。'));last_nav=None
                else:control.sleep(.35)
                continue
        reserved=False
        try:
            if d.key in ('event_nav_return','event_catalog_open','event_catalog_retry'):
                tr._fresh(snap)
                reserve_navigation(st,d);save()
            if d.key in RISK:
                tr._fresh(snap)
                st['pending']={'key':d.key,'intent_time':time.time(),'item':step.name,'run_id':rid,'energy_before':st.get('energy_before',0)}
                if d.key=='managed_start':st['pending']['quote']=st['managed_quote'].copy()
                if step.op=='urgent':
                    if d.key not in ('managed_start','urgent_entry') or not st.get('urgent_entry_quote'):
                        raise ValueError('紧急任务缺少本次可核实的费用与当日配额。')
                    st['pending']['urgent']=st['urgent_entry_quote'].copy()
                save();atomic_json(guard,dict(st['pending'],resolved=False))
                reserved=True
            if d.kind=='back':
                arrow=s.template('back',(.006,.012,.055,.089),.85)
                if not arrow:
                    control.attention(TaskAttention('daily_back','等待处理','未识别到本页的原生返回箭头，不发送系统返回。'));continue
                tr.tap(snap,arrow)
            elif d.kind=='scroll':
                paths={'right':(.86,.60,.28,.60),'left':(.28,.60,.84,.60),'kinds':(.90,.86,.90,.27),'events':(.11,.84,.11,.24),'events_up':(.11,.24,.11,.84),'guide':(.61,.82,.61,.36),'epic':(.52,.81,.52,.34),'guild_list':(.767,.835,.767,.345)}
                tr.scroll_daily(snap,paths[d.key]);st['scroll']=st.get('scroll',0)+1
            else:tr.tap(snap,d.target)
        except FrameExpired:
            if reserved:clear_pending('已证实画面过期，发送前拒绝')
            last_nav=None;continue
        if d.key=='select_kind':st['chosen']=True
        elif d.key=='event_tab':st['event_open']=step.name
        elif d.key=='free_tab':st.setdefault('seen_free_banners',[]).append(st['next_free_banner'])
        elif d.key=='managed_adjust':st['managed_budget_last']=st.pop('managed_budget_candidate')
        elif d.key=='urgent_adjust':st['urgent_last_budget']=st.pop('urgent_next_budget')
        elif d.key and d.key not in RISK:st[d.key]=True
        if d.kind=='back' and not st.get('returning'):st.pop('chosen',None)
        save();last_nav=signature;last_sent=now;control.sleep(.42)
    outcomes={r['item']:r['action'] for r in state['records'] if r.get('action') in ('skip','done')}
    skipped=[k for k,v in outcomes.items() if v=='skip']
    if side:
        state['complete']=True;save()
        control.log('附加日常已记录；切回同一托管计划，不开新轮日常。')
        return
    control.status('计划已结束。'+('未执行：'+'、'.join(skipped) if skipped else '所有已配置步骤已检查。'),mode='done',wins=state['wins'],scene='计划结束',daily_partial=bool(skipped),daily_effects=state.get('effects',0),settled_previous=state.get('settled_previous',0),daily_phase=None,energy_check=(state.get('energy_preflight') or {}).get('message'))
