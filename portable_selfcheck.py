"""Offline checks only: never discover clients, navigate accounts or send game input."""
import importlib.metadata,json,os,subprocess,sys,tempfile
from http.client import HTTPConnection
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from ui_text import ChineseArgumentParser

def worker_check():
    import daily_farm,daily_managed,daily_events,daily_guild,daily_sanctuary,daily_urgent,daily_extra,daily_model,daily_shop,daily_refill,daily_receipts,daily_worker,daily_vision
    import daily_aux,daily_energy,daily_prechecks,secret_shop
    assert not daily_model.profile()['mail_energy']
    assert secret_shop.count(0)==0 and secret_shop.count('30')==30
    assert daily_energy.choose_subset([daily_energy.Mail('one',40),daily_energy.Mail('two',60)],35)[0].amount==40
    assert all((ROOT/'assets'/'daily'/(n+'.png')).is_file() for n in ('mail_lobby','secret_gold','secret_gem'))
    from task_history import Store,Audit,caption,prediction
    with tempfile.TemporaryDirectory(prefix='epic7-timing-check-') as scratch:
        test=Store(scratch);plan=daily_model.profile();assert '尚无' in caption(prediction(plan,test.samples())) and not test.path.exists()
        key='farm/托管/讨伐/双足飞龙/中级';test.start('offline','s',key,'离线自检',1);test.finish('offline','s','complete',65.,60.,2)
        assert prediction(plan,Store(scratch).samples())['seconds']==30.
    from daily_vision import Screen
    from PIL import Image
    img=Image.new('RGB',(960,540));one=Screen(img,[])
    for text,x,y in [('准备战斗',.09,.05),('讨伐双足飞龙',.77,.13),('讨伐异界',.76,.19),('无记录',.94,.18),('可获得的奖励',.8,.65),('战斗开始',.9,.92)]:
        one.tokens.append(one.point(x,y,text))
    config=daily_model.profile({'rows':[{'category':'讨伐','kind':'双足飞龙','level':'异界','count':3}]})
    result=daily_worker.inspect(one,daily_model.Step('farm','',0),config,{})
    assert result.kind=='skip' and '通关记录' in result.reason, '官方托管未首通时不能改用普通战斗。'
    assert all((ROOT/'assets'/'daily'/(n+'.png')).is_file() for n in ('managed_clock','managed_clock_active','managed_clock_core','arena_mystic_reward','friend_offer_five','managed_plus','managed_minus','managed_energy','managed_leaf','guild_menu'))
    urgent={'category':daily_model.URGENT,'kind':daily_model.URGENT,'level':'上级难度','count':5}
    up=daily_model.profile({'rows':[daily_model.DEFAULT_ROW,urgent]})
    assert not up['urgent_ordinary'] and daily_model.itinerary('farm',up)[-1].op=='urgent'
    screen=Screen(img,[])
    for t,x,y in [('战斗',.07,.05),('赛季',.23,.15),('活动',.37,.15),('紧急任务',.13,.28),('每日可入场次数',.09,.84),('0/5',.10,.88)]:
        screen.tokens.append(screen.point(x,y,t))
    disabled=daily_urgent.plan(screen,urgent,up,{})
    assert disabled.kind=='skip' and '0/5' in disabled.reason
    import cv2,numpy
    from rapidocr_onnxruntime import RapidOCR
    from abyss_templates import TemplateBank
    import task_blockers,task_overlays,task_timing,mainline_map,story_core,windows_elevation
    from theater_vision import TheaterVision
    import penguin_core,penguin_vision,penguin_journal,penguin_worker
    import progression_evidence,progression_facts,map_identity,entry_preparation,entry_preflight
    import runner,free_notices,story_open_ack,free_story_handoff,mainline_maintenance,mainline_story_results,story_reopen
    import tutorial_core,tutorial_ocr,tutorial_navigation,tutorial_entry_handoff
    import tutorial_control_templates,tutorial_team_dialog,tutorial_battle_confirmation
    import mumu_discovery,assistant_instances,pc_clients
    assert pc_clients.pc_distribution('EpicSeven_Steam.exe')=='Steam'
    import ui_control_guard,chat_recovery,battle_auto_control,battle_settings,walking_map
    import arena_core,arena_worker,arena_journal,arena_vision,arena_recovery
    import theater_core,theater_journal,theater_worker,theater_directory
    import theater_ticket_ocr,theater_pending_confirmation
    import dimension_core,dimension_journal,dimension_worker
    theater=TheaterVision()
    assert set(theater.templates)=={'story','battle'},'月光剧场识别资源不完整。'
    from pc_message_backend import CaptureUnavailable
    ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    bank=TemplateBank(ROOT/'assets'/'abyss')
    assert len(bank.entries)==19,'深渊字形资源不完整。'
    assert story_core.SAINT_STAGE=='3-7'
    assert (ROOT/'assets'/'lock.png').is_file(),'缺少主线安全识别模板。'
    assert all(Path(p).resolve().is_relative_to(ROOT) for p in sys.path if p),'运行库路径越出软件包目录。'
    return {'python':sys.version.split()[0],'opencv':cv2.__version__,'numpy':numpy.__version__,'rapidocr':importlib.metadata.version('rapidocr-onnxruntime'),'abyss_glyphs':len(bank.entries),'ocr_models_loaded':True,'isolated_timing_check':True,'managed_first_clear_check':True,'mail_budget_check':True,'secret_shop_check':True,'urgent_quota_check':True}

def web_check(home):
    from assistant_config import APP_VERSION
    from assistant_controller import AssistantController
    from assistant_web_shell import find_edge_executable
    from assistant_web_ui import LocalWebServer

    controller = AssistantController(home=home, base_home=home, slot_number=1, read_only=True)
    server = LocalWebServer(controller)
    server.start()
    connection = HTTPConnection('127.0.0.1', server.port, timeout=5)
    headers = {'X-Session-Token': server.token}
    try:
        connection.request('GET', '/', headers=headers)
        response = connection.getresponse()
        assert response.status == 200
        assert f'id="verBadge">v{APP_VERSION}</span>' in response.read().decode('utf-8')

        connection.request('GET', '/api/state', headers=headers)
        response = connection.getresponse()
        assert response.status == 200
        state = json.loads(response.read())
        assert state['version'] == APP_VERSION and not state['buttons']['can_start']

        connection.request('GET', '/api/events', headers=headers)
        response = connection.getresponse()
        assert response.status == 200 and response.getheader('Content-Type').startswith('text/event-stream')
        event = response.readline()
        assert event.startswith(b'data: ') and json.loads(event[6:])['version'] == APP_VERSION
    finally:
        connection.close()
        controller.close()
        server.stop()
    return {'version': APP_VERSION, 'loopback': True, 'event_stream': True,
            'edge_detected': find_edge_executable() is not None}

def main():
    ap=ChineseArgumentParser();ap.add_argument('--worker',action='store_true');args=ap.parse_args()
    if args.worker:print(json.dumps(worker_check()));return
    out=subprocess.run([str(ROOT/'runtime'/'python.exe'),'-B','-X','utf8',str(__file__),'--worker'],capture_output=True,text=True,encoding='utf-8',timeout=90)
    if out.returncode:raise RuntimeError(out.stderr or out.stdout)
    result={'worker':json.loads(out.stdout)}
    with tempfile.TemporaryDirectory(prefix='epic7-ui-check-') as folder:
        env=os.environ.copy();env['EPIC7_ASSISTANT_HOME']=folder
        check=subprocess.run([str(ROOT/'gui'/'python.exe'),'-B','-X','utf8',str(ROOT/'portable_entry.py'),'--ui-check'],env=env,capture_output=True,text=True,encoding='utf-8',timeout=30)
        if check.returncode:raise RuntimeError(check.stderr)
        ui=json.loads((Path(folder)/'ui-check.json').read_text(encoding='utf-8'))
        assert ui['controls_visible'] and ui['direct_start'] and ui['urgent_queue_check']
        assert not ui['observation_switch_present'] and not ui['account_check_required'] and not ui['foreground_selector_present']
        assert not ui['count_limit_present'] and ui['continuous_run']
        assert ui['footer_bottom']<=ui['workarea'][3]
        assert ui['tasks']==['farm','daily','secret_shop','mainline','abyss','saint_3_7','dimension','theater','penguin','arena']
        result['gui']=ui
        result['web']=web_check(Path(folder)/'web')
    result['result']='检查通过：仅验证离线运行库、界面和资源；未发送游戏输入，也未创建账号历史。'
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
