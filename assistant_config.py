"""Shared settings/selection policy. No game input and no empty-history migration."""
from __future__ import annotations
import json, os, sys
from pathlib import Path
APP_VERSION='3.0.0'
CODE_ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ.get('EPIC7_ASSISTANT_HOME',str(CODE_ROOT/'.local'/'assistant'))).resolve()


def read_json(path,default=None):
    path=Path(path)
    if not path.exists():return default
    value=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value,dict):raise ValueError('JSON 内容不是有效对象：'+str(path))
    return value


def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    os.replace(tmp,path)


def load_settings(home=HOME, *, inherit_legacy=True, require_profile=True):
    saved=read_json(Path(home)/'settings.json')
    from assistant_portable import enabled,registered_root
    portable=enabled()
    try:
        registered=registered_root(home) if portable or saved is None else None
    except (OSError, ValueError):
        if require_profile:raise
        registered=None
    if portable:
        result={'client':'auto','task':'mainline','pc_input':'messages','observe':False,'data_dir':'','mumu':{}}
        if saved is not None:result.update(saved)
        root=registered
        if root:result['data_dir']=str(root)
        elif result.get('data_dir'):
            root=Path(result['data_dir'])
            if not root.is_absolute():root=CODE_ROOT/root
            if require_profile and not (root/'state.json').is_file():raise ValueError('原进度丢失；不初始化替代。')
            result['data_dir']=str(root.resolve())
        result.update(observe=False,pc_input='messages',start_policy='current_screen',fast_mode=True)
        result['portable_first_use']=not bool(result.get('data_dir'))
        result['worker_python']=str(CODE_ROOT/'runtime'/'python.exe')
        result.pop('limit',None);return result
    if saved is not None:
        result={**saved,'observe':False,'pc_input':'messages','start_policy':'current_screen','fast_mode':True}
        result.pop('limit',None);return result
    prefs=read_json(CODE_ROOT/'.local/pc/preferences.json',{}) if inherit_legacy else {}
    root=(str(registered) if registered else '') or prefs.get('data_dir','')
    # Existing history is referenced in place, never copied/reset by the GUI.
    result={'client':'auto','task':'mainline','pc_input':'messages','observe':False,
            'data_dir':root,'worker_python':'','mumu':{},'start_policy':'current_screen','fast_mode':True}
    hint=CODE_ROOT/'.local/python-path.txt'
    if hint.exists():result['worker_python']=hint.read_text(encoding='utf-8-sig').strip()
    if root:
        if (Path(root)/'state.json').is_file():
            cfg=read_json(Path(root)/'config.json',{})
            result['mumu']={k:cfg[k] for k in ('adb','serial','package') if k in cfg}
        elif require_profile:raise ValueError('原主线进度丢失；未创建空记录替代。')
    return result


def select_target(client,targets):
    if client not in ('auto','mumu','pc'):raise ValueError('未知的客户端选项。')
    rows=[t for t in targets if client=='auto' or t['client']==client]
    if len(rows)!=1:raise ValueError('未找到唯一客户端；请选择客户端和具体实例，不自动切换。')
    return rows[0]


def history_gate(settings):
    root=Path(settings.get('data_dir',''))
    if not root.is_absolute() or not (root/'state.json').is_file():raise ValueError('未找到原主线进度，不能新建空记录绕过历史。')
    state=read_json(root/'state.json')
    if not isinstance(state.get('attempted'),dict) or not isinstance(state.get('completed'),dict):raise ValueError('原主线记录损坏，已阻止启动。')
    return root,state


def gate_mainline(state,stop_exists=False):
    active=state.get('active')
    if active:raise ValueError('主线已有战败或未结算记录：'+str(active.get('key',''))+'；先手动过关并补记，不自动重试。')
    if state.get('terminal') or stop_exists:
        raise ValueError('主线保留停止状态：'+str(state.get('status',''))+'；不会自动清除停止记录。')


def validate_task_target(settings,target):
    if settings.get('task') not in ('mainline','abyss','saint_3_7','dimension','theater','penguin','arena','daily','farm','secret_shop'):raise ValueError('未知的任务类型。')
    if target.get('client') not in ('mumu','pc'):raise ValueError('所选客户端目标无效。')
    if settings.get('task') in ('farm','daily'):
        from daily_model import profile
        profile(settings.get('daily_plan'))
        if target.get('client')!='mumu':raise ValueError('2.0 的每日任务和刷取副本仅启用 MuMu。')
    if settings.get('task')=='secret_shop':
        from secret_shop import count
        count(settings.get('secret_refreshes',''))
        if target.get('client')!='mumu' or settings.get('observe'):
            raise ValueError('刷商店仅支持在 MuMu 上明确开始。')
    if settings.get('task')=='arena':
        from arena_core import count
        count(settings.get('arena_count',''))
        if settings.get('observe'):raise ValueError('竞技场必须明确指定次数开始，不从观察任务发送入场。')
    if settings.get('task')=='penguin':
        from penguin_core import quantity
        quantity(settings.get('penguin_quantity',''))
        if target['client']!='pc':raise ValueError('买企鹅目前仅接入实验性 PC 后台模式；MuMu未验收。')
        if settings.get('observe'):raise ValueError('买企鹅必须通过明确数量任务启动；不能从只读模式发送购买。')
    if settings.get('task')=='theater' and target['client']!='pc':raise ValueError('月光剧场目前仅接入实验性 PC 后台模式；MuMu尚未验收。')
    if target['client']=='pc' and settings.get('pc_input')!='messages':raise ValueError('桌面端输入模式无效；请使用后台窗口消息。')


def validate_run(settings,target,allow_reconcile=False,*,home=HOME):
    validate_task_target(settings,target)
    from assistant_portable import registered_root
    if not settings.get('data_dir') and registered_root(home) is None:
        return Path(home)/'observations',{'attempted':{},'completed':{}}
    root,state=history_gate(settings)
    if settings['task']=='mainline' and not settings.get('observe',False):
        if settings.get('start_policy')=='current_screen':
            return root,state
        from mainline_reconcile import pending_reconciliation
        if not (allow_reconcile and pending_reconciliation(state) and not (root/'STOP').exists()):
            gate_mainline(state,(root/'STOP').exists())
    return root,state


def reserve_abyss_entry(ledger,floor,details):
    """Durable intent must be saved before the one permitted entry input."""
    if not isinstance(floor,int) or floor<1:raise ValueError('深渊层数无效。')
    key=str(floor)
    from entry_journal import reserve_entry
    return reserve_entry(ledger,key,details)


def window_layout(workarea,screen_size):
    """Tk coordinates, with space reserved for the title bar and taskbar."""
    left,top,right,bottom=workarea
    aw=max(1,min(right-left,screen_size[0]));ah=max(1,min(bottom-top,screen_size[1]))
    width=max(1,min(640,aw-40));height=max(1,min(850,ah-70))
    return dict(width=width,height=height,x=left+max(0,aw-width-25),y=top+min(20,max(0,ah-height-30)),
                min_width=min(560,width),min_height=min(460,height),max_width=max(width,aw-30),max_height=max(height,ah-60))


def process_is_alive(pid):
    """Read-only liveness check; access errors never mean safe to replace."""
    import ctypes
    from ctypes import wintypes as w
    if not isinstance(pid, int) or pid <= 0:
        raise ValueError('原工作进程编号无效；不重载。')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    kernel.GetExitCodeProcess.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.CloseHandle.restype = w.BOOL
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:
            return False
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        code = w.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
            raise ctypes.WinError(ctypes.get_last_error())
        return code.value == 259
    finally:
        kernel.CloseHandle(handle)


def daily_expired_checkpoint(folder, status, state):
    """Recover the legacy exception raised before a new action was reserved."""
    diagnostic=folder/'diagnostic.log'
    if status.get('status')!="'pending'" or state.get('work',{}).get('pending') or not diagnostic.is_file():
        return False
    trace=diagnostic.read_text(encoding='utf-8').rstrip()
    original,separator,cleanup=trace.rpartition('During handling of the above exception, another exception occurred:')
    return bool(separator and original.rstrip().endswith('pc_backend.FrameExpired: 画面已过期；不发送输入。')
                and 'in _fresh' in original and 'in clear_pending' in cleanup
                and 'st.pop(\'pending\')' in cleanup and cleanup.endswith("KeyError: 'pending'"))


def load_theater_resume_request(run_id, home=HOME, *, recheck_free_summon=False):
    """Explicit maintenance only: reuse an exited run, never create a new one.

    The normal Start/restart paths are unchanged. Caller must launch through
    the standard entry, after the old GUI exits; the new worker still takes
    the exclusive profile locks and revalidates the original target/fresh frame.
    """
    import re
    if not isinstance(run_id, str) or not re.fullmatch(r'[0-9a-f]{32}', run_id):
        raise ValueError('原任务编号无效；不新建任务替代。')
    home = Path(home).resolve()
    folder = (home/'runs'/run_id).resolve()
    if folder.parent != (home/'runs').resolve():
        raise ValueError('原任务目录不在受管理路径内。')
    active = read_json(home/'active-run.json', {})
    request = read_json(folder/'request.json', {})
    status = read_json(folder/'status.json', {})
    control = read_json(folder/'control.json', {})
    if (active.get('run_id') != run_id or Path(active.get('run_dir', '')).resolve() != folder
            or request.get('run_id') != run_id or Path(request.get('run_dir', '')).resolve() != folder
            or Path(request.get('home', '')).resolve() != home
            or status.get('run_id') != run_id or not (status.get('mode')=='stopped' or
                  (status.get('mode')=='done' and (status.get('daily_partial') is True or recheck_free_summon) and request.get('settings',{}).get('task')=='daily') or
                (status.get('mode')=='blocked' and request.get('settings',{}).get('task') in ('mainline','arena','daily','farm')))
            or control.get('run_id') != run_id or control.get('action') not in (('run','stop') if status.get('mode')=='done' else ('stop',))):
        raise ValueError('原任务尚未确认停止或身份不一致；不重载、不换run。')
    if process_is_alive(active.get('worker_pid')):
        raise ValueError('原工作进程尚未退出；不启动第二个写入者。')
    settings = request.get('settings', {})
    if recheck_free_summon and (settings.get('task')!='daily' or status.get('mode')!='done'):
        raise ValueError('仅从已结束的原每日任务补查免费召唤。')
    if settings.get('task') in ('daily','farm'):
        import hashlib,time
        from daily_model import deferred_farm,itinerary
        if status.get('mode') not in ('stopped','done','blocked') or settings.get('observe') is not False or request.get('target',{}).get('client')!='mumu':
            raise ValueError('每日维修仅重载明确已停止的同一 MuMu 计划。')
        pstate=read_json(folder/'plan-state.json',{})
        idx=pstate.get('index')
        steps=itinerary(settings['task'],settings.get('daily_plan'),preserve_legacy=True)
        size=len(steps)+bool(deferred_farm(steps,read_json(folder/'daily-farm-followup.json',{}),run_id,pstate))
        already=read_json(folder/'daily-maintenance-request.json',{})
        extra=already.get('daily_recheck_only',[]) if already.get('run_id')==run_id else []
        if not isinstance(extra,list) or any(x not in ('起源拉斯','召唤支援','免费召唤') for x in extra):extra=[]
        if type(idx) is not int or not 0<=idx<=size+len(extra) or not isinstance(pstate.get('records'),list) or not isinstance(pstate.get('work'),dict):
            raise ValueError('日常检查点缺失或已结束；不重开旧计划。')
        if status.get('mode')=='blocked' and not daily_expired_checkpoint(folder,status,pstate):
            raise ValueError('日常故障未证实发生在新操作意图建立前；不从此状态重载。')
        pending=pstate['work'].get('pending')
        if pending:
            from daily_receipts import RISK
            if pending.get('run_id')!=run_id or pending.get('key') not in RISK:
                raise ValueError('原日常未结算意图不属于本次计划；不加载。')
        root,_=validate_run(settings,request['target'],allow_reconcile=True,home=home)
        if (root/'STOP').exists():raise ValueError('存在停止标记，维修不会绕过。')
        if recheck_free_summon:
            summon=[r for r in pstate['records'] if r.get('item')=='免费召唤' and r.get('action')]
            drew=any(r.get('item')=='免费召唤' and r.get('resolved')=='draw' for r in pstate['records'])
            guard=root/'daily-ledger'/(hashlib.sha256('summon/免费召唤'.encode()).hexdigest()+'.json')
            prior=read_json(guard,{})
            unclear={'没有同时显示免费余额与免费的单抽；不点付费或十连','已检查标注免费的召唤栏，仍未同时核实免费按钮与余额'}
            if (idx!=size or already or pending or drew or not any(s.op=='summon' for s in steps) or len(summon)!=1
                    or summon[0].get('reason') not in unclear
                    or (prior and (prior.get('run_id')==run_id or prior.get('resolved') is not True))):
                raise ValueError('补查需要原计划已启用免费召唤、此次无抽取意图且未补查。')
            request=dict(request,daily_recheck_only=['免费召唤'])
            atomic_json(folder/'daily-maintenance-request.json',request)
        elif status.get('mode')=='done':
            previous={a.get('item'):a.get('action') for a in pstate['records'] if a.get('action') in ('done','skip')}
            only=[name for name in ('起源拉斯','召唤支援') if previous.get(name)=='skip']
            if idx!=size or pending or not only or set(only)!={i for i,d in previous.items() if d=='skip'}:
                raise ValueError('只补核本次剩余的活动，不重复日常或游戏资源操作。')
            request=dict(request,daily_recheck_only=only)
            atomic_json(folder/'daily-maintenance-request.json',request)
        elif idx>=size:
            recovery=read_json(folder/'daily-maintenance-request.json',{})
            if recovery.get('run_id')!=run_id or not recovery.get('daily_recheck_only') or idx>=size+len(recovery['daily_recheck_only']):
                raise ValueError('原日常已结束，不重新执行已处理项目。')
            request=recovery
        atomic_json(folder/('daily-maintenance-'+str(time.time_ns())+'.json'),
            dict(run_id=run_id,state_sha256=hashlib.sha256((folder/'plan-state.json').read_bytes()).hexdigest(),purpose='仅重载同一每日run，保留全部未结算、领用和队列位置'))
        return request
    if settings.get('task')=='arena':
        import hashlib,time
        from arena_journal import ArenaJournal
        root,_=validate_run(settings,request['target'],allow_reconcile=True)
        if (root/'STOP').exists():raise ValueError('STOP仍否决竞技场重载。')
        if run_id not in read_json(root/'arena/state.json',{}).get('runs',{}):
            raise ValueError('原竞技场批次不存在；维护重载不能新建空批次。')
        journal=ArenaJournal(root,run_id,settings['arena_count'],persist=False)
        entry=journal.active
        if status.get('mode')=='blocked':
            own=[a for a in journal.state['actions'] if a['run_id']==run_id]
            if (entry or any(v.get('pending_result') for v in journal.state['runs'].values())
                or any(k not in journal.state['completed'] for k in journal.state['attempted'])
                or status.get('scene') not in ('arena_npc','arena_team') or status.get('wins')!=journal.run['wins']
                or status.get('arena_requested')!=journal.run['requested'] or not own
                or own[-1]['kind'] not in ('select','challenge') or own[-1]['status']!='unknown'):
                raise ValueError('原竞技场blocked不是可审计的入场前普通导航故障；不恢复未知资源入场。')
        if entry:
            rows=journal.state['entry_dispatches'].get(entry['key'],[])
            if entry['run_id']!=run_id or len(rows)!=1 or rows[0]['status']!='sent':
                raise ValueError('原竞技场入场不是唯一已发送链；不重载。')
        atomic_json(folder/('arena-maintenance-'+str(time.time_ns())+'.json'),dict(run_id=run_id,at=time.time(),request_sha256=hashlib.sha256((folder/'request.json').read_bytes()).hexdigest(),state_sha256=hashlib.sha256(journal.path.read_bytes()).hexdigest(),purpose='只加载新代码，保留同run/attempted/active/sent；不重发入场'))
        return request
    if settings.get('task')=='mainline':
        raise ValueError('主线任务随助手关闭结束。请从游戏当前画面开始。')
    if (settings.get('task') != 'theater' or settings.get('observe') is not False
            or request.get('target', {}).get('client') != 'pc'):
        raise ValueError('原run维护重载目前仅限实验性PC月光剧场。')
    root, _ = validate_run(settings, request['target'], allow_reconcile=True)
    if (root/'STOP').exists():
        raise ValueError('存在停止标记；原run重载不能归档或绕过STOP。')
    state = read_json(root/'theater'/'state.json', {})
    entry = state.get('active')
    actions = [a for a in state.get('actions', []) if a.get('run_id') == run_id]
    # A user-started run may stop on identity recognition before its first
    # dispatch. Maintenance may reload that exact untouched run, but must not
    # resurrect an archived story or infer that a missing active means no input.
    def mentions_run(value):
        if isinstance(value, dict):
            return any(mentions_run(v) for v in value.values())
        if isinstance(value, list):
            return any(mentions_run(v) for v in value)
        return value == run_id
    # A sole standalone already-claimed notice dismissal is also zero-entry
    # maintenance. It never permits recovering archived entries or payment.
    standalone = (len(actions) == 1 and actions[0].get('kind') == 'close_reward_notice'
                  and actions[0].get('status') in ('sent', 'not_sent')
                  and actions[0].get('key') is None and actions[0].get('episode') is None
                  and isinstance(actions[0].get('evidence'), str) and actions[0]['evidence'])
    remaining = dict(state)
    remaining['actions'] = [a for a in state.get('actions', []) if a.get('run_id') != run_id]
    if (state.get('schema') == 1 and isinstance(state.get('registration_id'), str)
            and state['registration_id'] and 'active' in state and entry is None
            and all(isinstance(state.get(k), dict) for k in ('attempted', 'completed', 'entry_dispatches'))
            and all(isinstance(state.get(k), list) for k in ('actions', 'unresolved_entries'))
            and (not actions or standalone) and not mentions_run(remaining)):
        return request
    from theater_journal import current_pending_ticket
    if (entry and entry.get('phase') == 'await_ticket' and current_pending_ticket(state, run_id)
            and actions and all(a.get('status') in ('sent', 'not_sent') for a in actions)):
        return request
    if (not entry or entry.get('run_id') != run_id
            or entry.get('phase') not in ('await_guide', 'story')
            or not actions or any(a.get('status') not in ('sent', 'not_sent') for a in actions)):
        raise ValueError('原观览链缺失或存在发送结果未明的意图；不维护重载。')
    return request
