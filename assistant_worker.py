"""One private worker for mainline/Abyss on MuMu/PC. No GUI, no supervisor retries."""
from __future__ import annotations
import  hashlib, json, os, subprocess, sys, tempfile, time, traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent/'vendor'))
from ui_text import ChineseArgumentParser,error_text,scene_name
from assistant_config import CODE_ROOT,atomic_json,read_json,validate_run,validate_task_target,reserve_abyss_entry
from task_blockers import TaskAttention,EntryPreparationDeferred
from task_timing import TransitionPacer,next_delay,ScreenStabilityGate,needs_stability_wait,ObservationCycle
from pc_backend import PcSafetyError,InputBusy,FrameExpired,NavigationFrameExpired,NavigationInputDeferred

class StopRun(Exception):pass
class PauseRun(Exception):pass

class Control:
    def __init__(self,request):
        self.request=request;self.folder=Path(request['run_dir']);self.run_id=request['run_id'];self.started=time.monotonic()
        self.audit=None;self.preview_warning=''
        self.last={'mode':'starting','status':'正在连接','scene':'—','wins':0,'task':request['settings']['task'],'client':request['target']['client']}
    def check(self):
        maintenance=self.request.get('arena_maintenance') or self.request.get('daily_maintenance')
        if maintenance:
            # A same-run local reload is not an invisible second worker. A GUI
            # new Start or changed marker revokes this actor before more input.
            current=read_json(Path(self.request['home'])/'active-run.json',{})
            if current!=maintenance['active_marker']:raise StopRun()
        command=read_json(self.folder/'control.json',{})
        if command.get('run_id')!=self.run_id or command.get('action')=='stop':raise StopRun()
        if command.get('action')=='pause':raise PauseRun()
    def status(self,status=None,**values):
        if getattr(self,'audit',None) and 'mode' in values:self.audit.set_mode(values['mode'])
        if values.get('mode')=='blocked':values.setdefault('warning','')
        self.last.update(values)
        if status is not None:self.last['status']=status
        self.last.update(elapsed=int(time.monotonic()-self.started),updated_at=time.time(),run_id=self.run_id)
        # The preview warning is presentation-only; keep it separate from business
        # warnings so a later successful preview cannot clear or retain the wrong one.
        shown=dict(self.last)
        if self.preview_warning and shown.get('mode')!='blocked':
            shown['warning']='\n'.join(filter(None,(shown.get('warning',''),self.preview_warning)))
        persisted=shown
        if self.request['settings']['task']=='mainline':
            persisted={key:value for key,value in shown.items() if key not in ('stage','total_completed')}
        atomic_json(self.folder/'status.json',persisted)
        print(json.dumps(dict(kind='status',**shown),ensure_ascii=False),flush=True)
    def log(self,text):
        print(json.dumps({'kind':'log','text':text},ensure_ascii=False),flush=True)
    def preview(self,image):
        from PIL import Image
        image=image.copy();image.thumbnail((560,315),Image.Resampling.BILINEAR)
        temporary=None;warning=''
        try:
            # Only the GUI thumbnail is best-effort. Never apply this handling to
            # screenshots/evidence, entry intents, progress, or control/status writes.
            with tempfile.NamedTemporaryFile(dir=self.folder,prefix='.preview-',suffix='.png',delete=False) as stream:
                temporary=Path(stream.name);image.save(stream,format='PNG',compress_level=1)
            os.replace(temporary,self.folder/'preview.png')
        except OSError as exc:
            code=getattr(exc,'winerror',None)
            detail='系统错误 '+str(code) if code is not None else '错误码 '+str(exc.errno) if exc.errno is not None else type(exc).__name__
            warning='画面预览暂时无法更新（'+detail+'）；稍后重新更新，不使用旧预览发送输入。'
        finally:
            # Clean up this invocation's temporary only, never a prior preview.
            if temporary is not None:
                try:temporary.unlink(missing_ok=True)
                except OSError:pass
        if warning!=self.preview_warning:
            self.log(warning or '画面预览已恢复更新。')
        self.preview_warning=warning
        return not warning
    def sleep(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:self.check();time.sleep(min(.2,max(0,end-time.monotonic())))
    def paused(self):
        resume_mode=self.last.get('mode','starting')
        self.status('已暂停；继续时重新截图，不重用旧坐标。',mode='paused')
        while True:
            try:self.check();self.status('已恢复，正在刷新当前状态。',mode=resume_mode);return
            except PauseRun:time.sleep(.2)

    def attention(self,exc):
        # Never write the control file: a concurrent Stop must win over this wait.
        self.attention_approval=None
        old=read_json(self.folder/'control.json',{}).get('command_id')
        self.status(exc.title+'；'+exc.reason,mode='attention',attention_code=exc.code)
        while True:
            command=read_json(self.folder/'control.json',{})
            if command.get('run_id')!=self.run_id or command.get('action')=='stop':raise StopRun()
            action=command.get('action')
            approved=exc.code=='secret_refresh_budget' and action=='confirm_secret_budget'
            if (action=='run' or approved) and command.get('command_id') and command['command_id']!=old:
                if approved:self.attention_approval=exc.code
                self.status('已继续，正在重新读取当前画面。',mode='run',attention_code='')
                return dict(run_id=self.run_id,action='run',command_id=command['command_id'],
                            attention_code=exc.code,resumed_at=time.time())
            time.sleep(.2)

class GuardedApi:
    def __init__(self,api,control):self.api=api;self.control=control
    def __getattr__(self,name):return getattr(self.api,name)
    def ready(self,s):self.control.check();return self.api.ready(s)
    def capture(self,s):self.control.check();return self.api.capture(s)
    def point_is_target(self,*args):self.control.check();return self.api.point_is_target(*args)
    def input_block_reason(self,s):
        self.control.check();query=getattr(type(self.api),'input_block_reason',None)
        return query(self.api,s) if query else ''
    def move(self,*args):self.control.check();return self.api.move(*args)
    def button(self,down):
        if down:self.control.check()
        return self.api.button(down)
    def escape(self):self.control.check();return self.api.escape()


def client_attention(exc):
    if isinstance(exc,InputBusy):
        return TaskAttention('client_input','输入冲突，操作已暂停',str(exc)+'；该状态可能来自其他窗口，不等于鼠标移动或游戏被接管。当前操作不能证明可自动重规划，请松开实际按住的鼠标/按键后点继续，重新读取画面；原入场/拖动/按住记录保留，不会再次开战。')
    return TaskAttention('client_input','客户端操作已暂停',str(exc)+'；确认客户端后点继续，重新截图；若窗口/进程已更换，请停止并重选实例。')


def wait_for_input(control,backend,*args):
    """Wait before intents, then force the caller to capture/plan afresh."""
    query=getattr(type(backend),'input_block_reason',None)
    if query is None:return False
    reason=query(backend,*args)
    if not reason:return False
    heartbeat=None
    while reason:
        control.check()
        now=time.monotonic()
        if heartbeat is None or now-heartbeat>=2:
            control.status(reason,mode='waiting_input');heartbeat=now
        control.sleep(.2)
        reason=query(backend,*args)
    control.status('输入已空闲，正在重新截图；不复用等待前的坐标。',mode='run')
    return True


def capture_fresh(capture,control,clock=time.monotonic,blank_budget=10):
    from pc_message_backend import CaptureUnavailable
    since=None;cycle=ObservationCycle()
    while True:
        cycle.begin()
        control.check()
        try:
            result=capture()
            if since is not None:control.status('画面已恢复，继续读取当前界面。',mode='run')
            return result
        except CaptureUnavailable:
            now=clock()
            if since is None:since=now
            if now-since>=blank_budget:
                control.attention(TaskAttention('capture','暂时取不到游戏画面','请保持游戏窗口未最小化，处理后继续；不会抢焦点或在黑帧上点击。'))
                since=None
            else:
                control.status('切屏期间暂未取得画面，正在重新取图；不点击、不切换前台。',mode='recovering')
                cycle.wait(control)


class PlanningFrameGate:
    """Recapture stale frames on every adapter BEFORE planning or journaling."""
    def __init__(self):self.reset()
    def reset(self):self.expired=0
    def ready(self,backend,frame=None):
        captured_at=getattr(frame,'at',None)
        if captured_at is not None and not 0<=time.time()-captured_at<=5:
            self.expired+=1
            return False
        if backend is None:self.reset();return True
        try:backend.ensure()
        except FrameExpired:
            self.expired+=1
            return False
        self.reset();return True

def discover(settings):
    from pc_backend import Win32Api
    from pc_clients import pc_distribution
    api=Win32Api();targets=[]
    for title in ('第七史诗','第七史詩','Epic Seven'):
        for s in api.windows('',title):
            targets.append(dict(client='pc',hwnd=s.hwnd,pid=s.pid,created=s.created,exe=s.exe,title=title,label=f'{pc_distribution(s.exe)} 桌面端（实验性） · 进程 {s.pid} · 窗口 {s.hwnd:X} · {s.width}×{s.height}'))
    targets=list({t['hwnd']:t for t in targets}.values())
    from launcher import find_adb
    cfg=settings.setdefault('mumu',{})
    adb=find_adb(cfg.get('adb',''))
    if adb:
        cfg['adb']=str(adb)
        from mumu_discovery import discover_mumu
        mumu,warnings=discover_mumu(adb,cfg)
        targets.extend(mumu)
        settings['_discovery_warnings']=warnings
    return targets


def read_abyss_observation(image,ocr,bank,captured_at):
    """Normalize OCR only; keep native frame geometry for guarded taps."""
    from PIL import Image
    import numpy as np
    from abyss_core import Observation,Token
    sampled=image if image.size==(1600,900) else image.resize((1600,900),Image.Resampling.LANCZOS)
    results,_=ocr(np.array(sampled)[:,:,::-1].copy())
    sx,sy=image.width/1600,image.height/900
    tokens=[]
    for box,text,score in results or []:
        if score<.65:continue
        x=min(p[0] for p in box);y=min(p[1] for p in box)
        r=max(p[0] for p in box);b=max(p[1] for p in box)
        tokens.append(Token(text,x*sx,y*sy,(r-x)*sx,(b-y)*sy,score=float(score)))
    return bank.apply(image,Observation(image.width,image.height,tokens,captured_at))


def abyss_run(request,control):
    from assistant_instances import abyss_history_path,exclusive_abyss_history
    _,state=validate_run(request['settings'],request['target'],allow_reconcile=True)
    history_path=abyss_history_path(request,state=state)
    with exclusive_abyss_history(history_path):
        return _abyss_run_with_history(request,control,history_path,state)


def _abyss_run_with_history(request,control,history_path,state):
    import copy
    from entry_journal import can_enter,finish_dispatch
    from pc_backend import TapNotSent
    from abyss_core import Session,Scene,classify,PauseRequired
    from abyss_templates import TemplateBank
    from assistant_transport import UnifiedTransport
    from rapidocr_onnxruntime import RapidOCR
    settings,target=request['settings'],request['target']
    transport=UnifiedTransport(settings,target,control.check)
    ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    bank=TemplateBank(CODE_ROOT/'assets/abyss' if (CODE_ROOT/'portable.json').exists() else CODE_ROOT/'.local/assistant/abyss-assets')
    if not bank.entries and not settings['observe']:raise RuntimeError('缺少本机深渊识别模板，已停止；不会盲点或下载素材。')
    session=Session()
    from assistant_instances import abyss_history_key
    history=read_json(history_path,{'schema':1,'clients':{}})
    key=abyss_history_key(request,state)
    ledger=history.setdefault('clients',{}).setdefault(key,{'attempted':{},'completed':{}})
    previous=None;stable=0;cooldown=0;cooldown_scene=None;dialog_stability=ScreenStabilityGate()
    cycle=ObservationCycle()
    while True:
        try:
            cycle.begin()
            control.check();snap=capture_fresh(transport.capture,control);image=snap.image
            obs=read_abyss_observation(image,ocr,bank,snap.captured_at)
            reading=classify(obs,session.normal_verified or settings['observe'])
            floor_text=f' · 第{reading.floor}层' if reading.floor else ''
            control.preview(image)
            if settings['observe']:status='只读观察，不发送点击'
            elif reading.scene==Scene.BATTLE:status='正在自动战斗，等待结算。'
            elif reading.scene in (Scene.VICTORY,Scene.RESULT):status='等待独立结算画面，不重复入场。'
            elif reading.scene==Scene.UNKNOWN:status='正在识别当前画面，暂不操作。'
            else:status='普通深渊推进中'
            control.status(status,mode='observe' if settings['observe'] else 'run',scene=reading.scene.value+floor_text,wins=session.wins,expected_floor=session.expected_floor)
            signature=(reading.scene,reading.floor,reading.available_floor)
            stable=stable+1 if previous==signature else 1
            if previous!=signature:control.log('识别：'+scene_name(reading.scene)+floor_text)
            previous=signature
            if settings['observe']:
                if request.get('once'):return
                cycle.wait(control);continue
            if reading.scene in (Scene.BLOCKED,Scene.CAPACITY):
                if wait_for_input(control,transport,snap):
                    dialog_stability.reset();previous=None;stable=0;continue
                words=[dict(text=t.text,x=t.center[0],y=t.center[1],score=t.score) for t in obs.tokens]
                if dialog_stability.waiting('unknown_dialog',image,words,obs.width,obs.height):
                    control.status('正在等待弹窗稳定；变化期间持续观察，不发送输入。',mode='waiting_scene',scene=reading.scene.value,wins=session.wins)
                    cycle.wait(control);continue
            else:dialog_stability.reset()
            if reading.scene in (Scene.HARD,Scene.DEFEAT,Scene.BLOCKED,Scene.CAPACITY):session.plan(reading,obs)
            if reading.scene==Scene.UNKNOWN:
                # No input is pending. Keep observing instead of treating OCR gaps
                # or long animations as a hung game; Stop/target guards still apply.
                cycle.wait(control);continue
            if stable<2 or (reading.scene==cooldown_scene and time.monotonic()<cooldown):cycle.wait(control);continue
            if reading.scene==Scene.CLEAR and reading.floor is not None:
                ledger['completed'].setdefault(str(reading.floor),{'observed_clear_at':time.time()})
                atomic_json(history_path,history)
            if reading.scene==Scene.NORMAL and reading.available_floor is not None:
                floor=str(reading.available_floor)
                if not can_enter(ledger,floor) and floor not in ledger['completed']:
                    raise TaskAttention('new_floor','请选择下一新层','当前层已有入场记录；请选择游戏中下一可进行层后继续，不回查旧层、不重复入场。')
            if reading.scene==Scene.TEAM and session.phase=='idle' and settings.get('start_policy')=='current_screen':
                # An explicit new Start can use the fully identified current prep page.
                floor=reading.floor
                if floor is None:raise TaskAttention('abyss_floor','准备页层数尚未读清','请停留当前页后继续；不猜测层数或开战。')
                if not can_enter(ledger,str(floor)):
                    raise TaskAttention('new_floor','当前层已有记录','保留原入场/通关记录；请选择未尝试的新层后继续，不重复开战。')
                session.normal_verified=True;session.expected_floor=floor;session.entered_floor=floor
            action=session.plan(reading,obs)
            if action:
                if wait_for_input(control,transport,snap):
                    previous=None;stable=0;cooldown=0;continue
                if request.get('navigation_only') and action.kind=='start_battle':
                    control.status('后台导航验收完成；停在准备页，未开战、未消费体力。',mode='done',scene=reading.scene.value+floor_text,wins=0,navigation_verified=True);return
                if session.last_action_key==action.key and session.action_repeats>=2:raise TaskAttention('navigation','页面尚未切换','已尝试两次普通导航，暂停保留现场；处理后继续会重新截图，不自动重开战斗。')
                if action.kind=='start_battle':
                    floor=str(session.expected_floor)
                    before_entry=copy.deepcopy(session.__dict__)
                    dispatch=reserve_abyss_entry(ledger,session.expected_floor,{'requested_at':time.time(),'client':target['client'],'input_mode':settings.get('pc_input')})
                    atomic_json(history_path,history)
                    session.applied(action)  # Intent is durable even if delivery later fails.
                try:
                    if action.kind=='swipe':transport.swipe(snap)
                    else:transport.tap(snap,action.token,action.ordinary_gate)
                except TapNotSent as exc:
                    if action.kind!='start_battle':raise
                    finish_dispatch(dispatch,'not_sent',str(exc));atomic_json(history_path,history)
                    session.__dict__.update(before_entry)
                    raise TaskAttention('entry_not_sent','开战点击尚未发送','鼠标接管时取消了点击；移出后点继续，重新核对当前层再开战。') from exc
                if action.kind=='start_battle':
                    finish_dispatch(dispatch,'sent');atomic_json(history_path,history)
                if action.kind!='start_battle':session.applied(action)
                control.log('执行：'+action.name);cooldown=time.monotonic()+2;cooldown_scene=reading.scene;stable=0
            cycle.wait(control)
        except TaskAttention as exc:
            control.attention(exc);previous=None;stable=0;cooldown=0;dialog_stability.reset()
            if not session.last_action_key.startswith('start:'):session.action_repeats=0
        except PcSafetyError as exc:
            control.attention(client_attention(exc))
            previous=None;stable=0;cooldown=0;dialog_stability.reset()
        except PauseRequired as exc:
            if reading.scene in (Scene.DEFEAT,Scene.HARD):raise
            control.attention(TaskAttention('abyss_flow','当前步骤等待处理',str(exc)+'；保留本次层数和记录，不自动重复入场。'))
            previous=None;stable=0;cooldown=0;dialog_stability.reset()
        except PauseRun:control.paused();previous=None;stable=0;dialog_stability.reset()


def mainline_run(request,control):
    settings,target=request['settings'],request['target']
    screen_mainline=settings['task']=='mainline'
    if screen_mainline:
        root=Path(request['run_dir']).resolve()
        cfg={}
    else:
        root,_=validate_run(settings,target,allow_reconcile=True)
        cfg=read_json(root/'config.json',{})
    cfg.update(max_battle_seconds=cfg.get('max_battle_seconds',1800),start_policy='current_screen' if screen_mainline else settings.get('start_policy','current_screen'),fast_mode=settings.get('fast_mode',True))
    cfg['new_account_tutorial']=bool(settings.get('new_account_tutorial',False))
    if target['client']=='mumu':
        cfg.update(settings['mumu']);cfg.update(backend='mumu_adb',serial=target['serial'],package=target['package'])
    else:
        cfg.update(backend='stove_pc',pc=dict(game_exe=target['exe'],window_title=target['title'],experimental_input_enabled=True,viewport_mode='auto',authorization_mode='selected_target',selected_window={'hwnd':target['hwnd'],'pid':target['pid'],'created':target['created'],'exe':os.path.normcase(os.path.abspath(target['exe']))}))
    config_file=Path(request['run_dir'])/'runtime-config.json';atomic_json(config_file,cfg)
    os.environ.update(EPIC7_DATA_DIR=str(root),EPIC7_CONFIG_PATH=str(config_file))
    import runner
    runner.ROOT=root
    from runner import Runner,classify,victory_objectives_verified,unknown_scene_diagnostic
    class ControlledRunner(Runner):
        persist_progress=not screen_mainline
        def stop(self,status,reason):
            if status=='安全暂停待修复':raise TaskAttention('flow','当前步骤等待处理',reason)
            return super().stop(status,reason)
        def ensure_game(self):control.check();return super().ensure_game()
        def adb(self,*args,**kwargs):control.check();return super().adb(*args,**kwargs)
    r=ControlledRunner(observe=True)
    r.run_id=request.get('run_id')  # Historical offline/CLI callers have no same-run resend authority.
    from story_open_ack import StoryOpenAcknowledgement
    r.story_open_ack=StoryOpenAcknowledgement(r)
    from free_notices import FreeNoticeController
    r.free_notices=FreeNoticeController(r)
    backend=None
    if target['client']=='pc':
        from pc_backend import PcBackend
        from pc_message_backend import MessageWin32Api
        if settings.get('pc_input')!='messages':raise RuntimeError('前台模式已移除。')
        api=MessageWin32Api()
        backend=PcBackend(cfg['pc'],root/'STOP',api=GuardedApi(api,control),read_only=settings['observe'])
        identity={'hwnd':target['hwnd'],'pid':target['pid'],'created':target['created'],'exe':os.path.normcase(os.path.abspath(target['exe']))}
        if not settings['observe']:backend.authorize_selected_target(identity)
        r.pc=backend
    if request.get('preflight_only'):
        frame=r.capture()
        control.status('已读取所选客户端的当前画面，本次未进入关卡。',mode='done',scene=classify(frame),wins=0,total_completed=len(r.s['completed']))
        return
    if not settings['observe']:
        r.start_current_screen()
    from story_core import StoryController
    r.story=StoryController(r,settings)
    count=lambda:len(r.s['completed'])+r.story.total_wins()
    baseline=count();pacer=TransitionPacer();stability=ScreenStabilityGate();planning=PlanningFrameGate()
    cycle=ObservationCycle()
    while True:
        try:
            cycle.begin()
            control.check();frame=capture_fresh(r.capture,control)
            from PIL import Image
            control.preview(Image.fromarray(frame.image[:,:,::-1]))
            if settings['observe']:
                control.status('只读观察；主线原记录保持不变。',mode='observe',scene=classify(frame),wins=0,total_completed=len(r.s['completed']))
                if request.get('once'):return
                cycle.wait(control);continue
            scene=classify(frame)
            r.story_open_ack.observe_scene(scene,frame)
            r.free_notices.observe_scene(scene,frame)
            if wait_for_input(control,backend):
                pacer.input_wait_finished();stability.reset();r.mode_since=time.time();continue
            if needs_stability_wait(scene,victory_verified=scene=='victory' and victory_objectives_verified(frame)):
                if stability.waiting(scene,frame.image,getattr(frame,'words',())):
                    r.mode_since=time.time()
                    if scene=='unknown':
                        # Motion is not the reason an unidentified page cannot be
                        # used. Explain the current frame without bypassing the
                        # stability gate or authorizing any guessed navigation.
                        diagnostic=unknown_scene_diagnostic(frame)
                        control.status(diagnostic['reason'],mode='waiting_evidence',scene=scene)
                    else:
                        control.status('正在等待画面和控件稳定；变化期间持续观察，不发送输入。',mode='waiting_scene',scene=scene)
                    cycle.wait(control);continue
            else:
                # Known controls and business interrupts outrank background animation,
                # while business vetoes, freshness and target guards still apply.
                stability.reset()
            if pacer.waiting(scene):
                control.status('等待刚才的操作切换界面；不重复点击。',mode='run',scene=scene)
                cycle.wait(control);continue
            if scene not in ('battle','loading','result_transition','capacity_stop','resource_stop','unknown_dialog','defeat') and not planning.ready(backend,frame):
                control.status('识别耗时导致画面过期，正在重新取图；尚未规划操作。',mode='recovering',scene=scene)
                cycle.wait(control);continue
            before=getattr(r,'input_sequence',0)
            keep,delay=r.step(frame)
            acted=getattr(r,'input_sequence',0)!=before
            if acted:
                pacer.applied(scene,entry=bool(r.s.get('active') and scene=='team'));stability.reset()
            delay_scene='natural_resource_wait' if r.story.context and r.s.get('story_waiting_resource') else scene
            delay=next_delay(delay_scene,delay,acted)
            wins=count()-baseline
            control.status(r.s.get('reason','剧情关卡运行中'),mode=('waiting_evidence' if getattr(r,'observation_wait',None) else 'run') if keep else 'blocked',scene=classify(frame),wins=wins,total_completed=count(),stage=r.story.stage_label() or (r.s.get('active') or r.ticket or {}).get('key',''),warning='\n'.join(filter(None,(getattr(r,'report_warning',''),getattr(r,'capture_warning','')))),story_mode=r.story.book.get('mode') if r.story.context else '',farm_runs=r.story.book.get('farm_runs',0) if r.story.context else 0)
            if not keep:return
            if delay_scene in ('network_error','natural_resource_wait'):control.sleep(delay)
            else:cycle.wait(control)
        except TaskAttention as exc:
            control.status(scene=r.s.get('screen',scene))
            receipt=control.attention(exc)
            from entry_preflight import acknowledge_capacity_continue
            acknowledge_capacity_continue(r,exc.code,receipt)
            if exc.code not in ('flow','client_input','entry_not_sent'):r.ticket=None
            if exc.code=='flow':r.mode_since=time.time()
            pacer.reset();stability.reset();planning.reset();r.s.pop('attention',None);r.save()
        except EntryPreparationDeferred as exc:
            control.status(str(exc)+' 仅重新取图，尚未调用入场后端，无需手动继续。',mode='waiting_evidence',scene=r.s.get('screen',scene))
            pacer.reset();stability.reset();planning.reset();cycle.wait(control)
        except NavigationInputDeferred as exc:
            control.status('普通界面点击已在按下前取消；'+str(exc)+' 等待空闲并重新取图核验，不需要手动继续。',
                           mode='waiting_input',scene=r.s.get('screen',scene),attention_code='')
            pacer.reset();stability.reset();planning.reset();r.mode_since=time.time()
            cycle.wait(control)
        except NavigationFrameExpired:
            control.status('普通导航尚未发送，画面已过期；正在重新截图并核对当前页。',
                           mode='recovering',scene=r.s.get('screen',scene))
            pacer.reset();stability.reset();r.mode_since=time.time()
            cycle.wait(control)
        except PcSafetyError as exc:
            control.status(scene=r.s.get('screen',scene))
            control.attention(client_attention(exc))
            pacer.reset();stability.reset();planning.reset();r.mode_since=time.time()
        except PauseRun:control.paused();r.ticket=None;pacer.reset();stability.reset();planning.reset()


def observe_mainline(request,control):
    """Read-only first use works without creating a mainline history."""
    from assistant_transport import UnifiedTransport
    from rapidocr_onnxruntime import RapidOCR
    from runner import Frame,classify
    import numpy as np,cv2
    transport=UnifiedTransport(request['settings'],request['target'],control.check)
    ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    cycle=ObservationCycle()
    while True:
        try:
            cycle.begin()
            control.check();snap=capture_fresh(transport.capture,control);raw=np.array(snap.image)[:,:,::-1].copy()
            raw=cv2.resize(raw,(1600,900));results,_=ocr(raw)
            control.preview(snap.image)
            control.status('只读观察，不发送输入、不创建或修改通关记录。',mode='observe',scene=classify(Frame(raw,results)))
            if request.get('once'):return
            cycle.wait(control)
        except PauseRun:control.paused()


def prepare_selected_profile(request,control):
    """No account OCR/menu navigation. Register first use only after a verified game frame."""
    settings=request['settings']
    from assistant_config import HOME
    from assistant_portable import registered_root,initialize_selected,register_existing
    from assistant_instances import known_target_root
    home=Path(request.get('home',HOME)).resolve()
    base=Path(request.get('instance_base',os.environ.get('EPIC7_ASSISTANT_BASE',HOME))).resolve()
    from assistant_instances import resolve_target_profile
    resolved,routing=resolve_target_profile(settings,request['target'],base)
    if (routing or request.get('profile_resolution')) and not request.get('user_selected_profile'):
        raise RuntimeError('缺少开始指令；不切换原进度关联。')
    settings.update(resolved)
    known=known_target_root(request['target'],base)
    if routing or request.get('profile_resolution'):
        import hashlib
        receipt=dict(run_id=request['run_id'],target=request['target'],resolution=routing or request['profile_resolution'],
                     resolved_data_dir=settings['data_dir'],history_mutated=False)
        original=Path(request['run_dir'])/'request.json'
        if original.is_file():receipt['request_sha256']=hashlib.sha256(original.read_bytes()).hexdigest()
        atomic_json(Path(request['run_dir'])/'profile-resolution.json',receipt)
        # A slot's original managed profile stays registered. Per-client routes
        # are separate and remember_target retains every old endpoint reference.
        if registered_root(home) is None:register_existing(settings['data_dir'],home)
        print(json.dumps({'kind':'profile','run_id':request['run_id'],'data_dir':settings['data_dir']},ensure_ascii=False),flush=True)
    if settings.get('data_dir'):
        from assistant_config import history_gate
        root,_=history_gate(settings)
        if known is not None and known!=root.resolve():
            raise RuntimeError('所选客户端已有不同原进度；不改用另一份记录绕过历史。')
        return root
    if not request.get('user_selected_profile'):raise RuntimeError('缺少开始指令；请重新打开新版界面。')
    from runtime_paths import exclusive_profile
    from assistant_transport import UnifiedTransport
    from rapidocr_onnxruntime import RapidOCR
    import cv2,numpy as np
    from runner import Frame,classify
    with exclusive_profile(home):
        if registered_root(home) is not None:raise RuntimeError('已存在登记；重新打开软件读取原进度，不新建空记录。')
        transport=UnifiedTransport(settings,request['target'],control.check)
        control.status('正在读取当前游戏画面；不读取账号、不打开设置。',mode='checking')
        snap=capture_fresh(transport.capture,control);control.preview(snap.image)
        raw=cv2.resize(np.array(snap.image)[:,:,::-1].copy(),(1600,900))
        ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2);results,_=ocr(raw)
        scene=classify(Frame(raw,results))
        if scene not in ('map','lobby','legacy_story_map'):
            verified_dimension=False;verified_theater=False;verified_penguin=False
            if settings.get('task')=='dimension':
                from abyss_core import Observation,Token
                from dimension_core import classify as dimension_classify
                tokens=[Token(t,min(p[0] for p in b),min(p[1] for p in b),max(p[0] for p in b)-min(p[0] for p in b),max(p[1] for p in b)-min(p[1] for p in b),score=float(s)) for b,t,s in results or []]
                verified_dimension=dimension_classify(Observation(1600,900,tokens)).scene in ('dimension_hub','dimension_summary','dimension_tutorial_skip','dimension_difficulty','dimension_archive_page')
            if settings.get('task')=='theater':
                from theater_worker import read_observation
                from theater_core import classify as theater_classify
                from theater_vision import TheaterVision
                observation=read_observation(snap.image,lambda image:(results,None),snap.captured_at)
                reading=theater_classify(TheaterVision().apply(snap.image,observation))
                verified_theater=reading.scene=='theater_list' and reading.episode is not None
            if settings.get('task')=='penguin':
                from penguin_vision import read_observation as penguin_observation
                from penguin_core import classify as penguin_classify
                verified_penguin=penguin_classify(penguin_observation(snap.image,ocr,snap.captured_at)).scene in ('penguin_lobby','penguin_sanctuary','penguin_forest','penguin_altar','penguin_dialog')
            verified_daily=False
            if settings.get('task') in ('daily','farm','secret_shop'):
                from daily_vision import Screen
                # Reuse this frame's OCR, so a custom lobby never needs a second full OCR pass.
                verified_daily=Screen.read(snap.image,lambda image:(results,None)).lobby
            if not (verified_dimension or verified_theater or verified_penguin or verified_daily):raise RuntimeError('首次使用请停在大厅、主线地图、已识别的次元探查页面、可核实剧目/集数的月光剧场列表或已核实的企鹅购买页面；没有创建进度或发送点击。')
        transport.ensure();control.check()
        root,_=initialize_selected(True,home)
        settings.update(data_dir=str(root),portable_first_use=False)
        print(json.dumps({'kind':'profile','run_id':request['run_id'],'data_dir':str(root)},ensure_ascii=False),flush=True)
        return root


def acknowledge_previous_stop(root,request,control):
    if request['settings'].get('observe'):return
    marker=Path(root)/'STOP'
    if not marker.exists():return
    if request.get('daily_maintenance'):raise StopRun()
    if not request.get('user_selected_profile'):raise StopRun()
    stamp=marker.stat().st_mtime
    if not request.get('requested_at') or stamp>request['requested_at']:raise StopRun()
    control.check()
    # The explicit new Start consumes only the previous stop. Any new STOP still vetoes.
    archive=Path(root)/('STOP.previous-'+request['run_id'])
    if archive.exists():raise RuntimeError('停止标记归档已存在；没有覆盖原记录。')
    marker.rename(archive)
    control.log('新开始已归档上次停止标记；历史和新停止指令保留。')

def run_request(request):
    control=Control(request)
    settings=request['settings']
    screen_mainline=settings['task']=='mainline'
    from task_history import Audit,Store,LABELS
    audit=None
    if not screen_mainline and not settings.get('observe') and request.get('home'):
        audit=Audit(Store(request['home']),request['run_id']);control.audit=audit
        mode=settings['task'];audit.begin('run','mode/'+mode,LABELS.get(mode,mode))
    try:
        from assistant_instances import exclusive_target
        from assistant_config import HOME
        base=Path(request.get('instance_base',os.environ.get('EPIC7_ASSISTANT_BASE',HOME))).resolve()
        with exclusive_target(request['target'],base):
            from runtime_paths import exclusive_profile
            if screen_mainline:
                validate_task_target(settings,request['target'])
                if not settings.get('observe') and not request.get('user_selected_profile'):
                    raise ValueError('请在助手中选择当前游戏客户端后开始主线。')
                root=control.folder
            else:
                root,_=validate_run(settings,request['target'],allow_reconcile=True)
                if settings['observe']:
                    root.mkdir(parents=True,exist_ok=True)
                else:
                    while True:
                        try:
                            root=prepare_selected_profile(request,control);break
                        except PauseRun:control.paused()
                    validate_run(settings,request['target'],allow_reconcile=True)
            with exclusive_profile(root):
                if screen_mainline:
                    if request.get('mainline_maintenance') or (control.folder/'status.json').exists():
                        control.log('主线任务随助手关闭结束，请从游戏当前画面开始。')
                        return
                    control.status('正在读取游戏当前画面。',mode='checking')
                else:
                    from assistant_instances import remember_target
                    if not settings['observe']:remember_target(request['target'],root,request['home'])
                    acknowledge_previous_stop(root,request,control)
                while True:
                    try:
                        if request['settings']['task']=='dimension':
                            from dimension_worker import run as dimension_run
                            dimension_run(request,control)
                        elif request['settings']['task']=='theater':
                            from theater_worker import run as theater_run
                            theater_run(request,control)
                        elif request['settings']['task'] in ('daily','farm'):
                            from daily_worker import run as daily_run
                            if request.get('daily_side_ops'):daily_run(request,control,side=True)
                            daily_run(request,control)
                        elif request['settings']['task']=='secret_shop':
                            from secret_shop import run as secret_shop_run
                            secret_shop_run(request,control)
                        elif request['settings']['task']=='arena':
                            from arena_worker import run as arena_run
                            arena_run(request,control)
                        elif request['settings']['task']=='penguin':
                            from penguin_worker import run as penguin_run
                            penguin_run(request,control)
                        elif request['settings']['task']=='abyss':abyss_run(request,control)
                        elif request['settings']['observe']:observe_mainline(request,control)
                        else:mainline_run(request,control)
                        break
                    except PauseRun:control.paused()
        if control.last.get('mode') in ('starting','observe'):control.status('只读检查完成；未发送输入。',mode='done')
    except StopRun:control.status('本次主线已停止。' if screen_mainline else '已停止；没有关闭游戏或清除历史。',mode='stopped')
    except Exception as exc:
        control.status(error_text(exc),mode='blocked')
        control.log('安全停止：'+error_text(exc))
        with (control.folder/'diagnostic.log').open('a',encoding='utf-8') as f:f.write(traceback.format_exc()+'\n')
    finally:
        if audit:
            mode=control.last.get('mode')
            outcome=('partial' if control.last.get('daily_partial') else 'checked' if control.last.get('daily_effects')==0 else 'complete') if mode=='done' else 'stopped' if mode=='stopped' else 'failed'
            audit.end(outcome)


def main():
    ap=ChineseArgumentParser();ap.add_argument('--request',type=Path);ap.add_argument('--discover',type=Path)
    args=ap.parse_args()
    if args.discover:
        settings=read_json(args.discover);targets=discover(settings)
        print(json.dumps({'targets':targets,'mumu':settings.get('mumu',{}),'warnings':settings.get('_discovery_warnings',[])},ensure_ascii=False));return
    if not args.request:raise RuntimeError('必须提供本机私有任务请求文件。')
    run_request(read_json(args.request))

if __name__=='__main__':main()
