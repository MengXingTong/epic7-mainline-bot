"""UI-agnostic desktop controller shared by the modern WebView2 shell and tests."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import uuid

from assistant_config import (
    APP_VERSION,
    CODE_ROOT,
    HOME,
    atomic_json,
    load_settings,
    read_json,
    validate_run,
    validate_task_target,
)
from assistant_selection import TargetSelection
from assistant_status import activity, scene_caption
from daily_model import CATEGORIES, CLEAR_ENERGY, DEFAULT_ROW, URGENT, URGENT_LIMIT, WYVERN_HELL_COUNTS, profile
from ui_text import error_text

CLIENTS = {'自动识别': 'auto', 'MuMu 模拟器': 'mumu', '电脑客户端': 'pc'}
CLIENT_CODES = {v: k for k, v in CLIENTS.items()}

TASKS = {
    '刷取副本': 'farm',
    '每日任务': 'daily',
    '刷商店': 'secret_shop',
    '推进剧情关卡': 'mainline',
    '普通深渊': 'abyss',
    '圣女3-7': 'saint_3_7',
    '次元探查（实验性）': 'dimension',
    '月光剧场（实验性）': 'theater',
    '买企鹅（实验性）': 'penguin',
    '竞技场 NPC（实验性）': 'arena',
}
TASK_CODES = {v: k for k, v in TASKS.items()}

PHASES = ('签到与活动前置', '一般与竞技商店', '托管副本与NPC', '欧勒比斯指南', '活动收尾与结算')

TASK_META = {
    'daily': {
        'code': 'daily',
        'name': '每日任务',
        'short': '每日任务',
        'subtitle': '按顺序清日常、买体力、托管副本并领取指南和活动奖励',
        'group': 'core',
        'badge': '推荐',
        'experimental': False,
        'policy': '按队列顺序执行 · 缺币自动跳过',
        'wins_label': '已完成场次',
        'guards': [
            '仅在核实当前页面、单价与余额后执行商店兑换，缺币自动跳过不卡住',
            '缺体力时按你勾选的策略领邮件或吃生命之叶，绝不自动花天空石买体力',
            '遇到装备/英雄容量满、战败或未知弹窗自动暂停，处理完点「处理后继续」即可',
        ],
    },
    'farm': {
        'code': 'farm',
        'name': '刷取副本',
        'short': '刷取副本',
        'subtitle': '专注按顺序挂机讨伐、精灵祭坛、异界之隙或紧急任务',
        'group': 'core',
        'badge': '托管',
        'experimental': False,
        'policy': '按队列顺序挂机 · 普通副本支持清空体力',
        'wins_label': '已通关场次',
        'guards': [
            '开打前核对剩余场次与体力，紧急任务一般/上级合计最多 5 场',
            '自动保持战斗内 AUTO 开启与 2× 倍速，以独立结算画面计次',
            '容量满或战败自动暂停留证，绝不自动复活或花钻石买体力',
        ],
    },
    'secret_shop': {
        'code': 'secret_shop',
        'name': '刷商店',
        'short': '刷商店',
        'subtitle': '自动滚动统计圣约书签与神秘书签，刷新前先算清天空石预算',
        'group': 'core',
        'badge': '统计',
        'experimental': False,
        'policy': '完整滚动扫描 · 只统计书签不自动购买',
        'wins_label': '已扫描页数',
        'param': {'key': 'secret_refreshes', 'label': '计划刷新次数', 'min': 0, 'max': 999999, 'hint': '填 0 只看当前页；填大于 0 会先弹窗让你确认天空石总预算'},
        'guards': [
            '填 0 时只检查当前货架，不花任何天空石',
            '填大于 0 时，先算清需要多少天空石并等你明确点确认才会开始刷新',
            '只统计圣约书签和神秘书签数量，不会擅自买书签或充值',
        ],
    },
    'mainline': {
        'code': 'mainline',
        'name': '推进剧情关卡',
        'short': '推进剧情关卡',
        'subtitle': '主线与同布局支线通用推进，直接从当前画面续推，无需关联旧进度',
        'group': 'regular',
        'badge': '持续推进',
        'experimental': False,
        'policy': '持续推进 · 不设次数上限',
        'wins_label': '本次通关',
        'guards': [
            '直接从游戏当前画面判断通关与解锁，启动前无需导入旧进度',
            '自动跳过剧情与无害教学提示，误触聊天侧栏会自动返回恢复',
            '战败、容量满或没见过的弹窗立即暂停，不重试战败、不花资源复活',
        ],
    },
    'abyss': {
        'code': 'abyss',
        'name': '普通深渊',
        'short': '普通深渊',
        'subtitle': '逐层自动推进普通深渊，不设层数上限，打不过自动停',
        'group': 'regular',
        'badge': '持续推进',
        'experimental': False,
        'policy': '持续推进 · 不设次数上限',
        'wins_label': '本次通关',
        'guards': [
            '仅推进普通深渊，不买挑战书、不复活、战败绝不重试',
            '自动保持战斗内 AUTO 与 2× 速度，独立结算通过才继续下一层',
            'MuMu 深渊仍在陆续测试中，遇到识别不清的画面会自动停下等你处理',
        ],
    },
    'saint_3_7': {
        'code': 'saint_3_7',
        'name': '圣女 3-7 循环',
        'short': '圣女3-7',
        'subtitle': '自动推到《圣女追悼文》3-7 后持续循环刷取，体力不足自动停',
        'group': 'regular',
        'badge': '循环例外',
        'experimental': False,
        'policy': '推到 3-7 后循环刷取 · 每次独立核实结算',
        'wins_label': '本次通关',
        'guards': [
            '当前已打开圣女支线时自动推到 3-7，通关后仅循环刷取 3-7',
            '每把开打前检查体力，不购买体力、不复活，战败或结果不明立即停止',
            '保留全部原主线与入场记录，绝不清空历史',
        ],
    },
    'arena': {
        'code': 'arena',
        'name': '竞技场 NPC 对战',
        'short': '竞技场 NPC',
        'subtitle': '按指定场次挑战首位 NPC，遇到快速对战自动切回普通模式',
        'group': 'experimental',
        'badge': '实验性',
        'experimental': True,
        'policy': '按指定次数完成 NPC 对战 · 独立结算计数',
        'wins_label': '已完成 / 目标',
        'param': {'key': 'arena_count', 'label': 'NPC 对战次数', 'min': 1, 'max': 9999, 'hint': '本次要打的 NPC 场数（仅消耗现有挑战书）'},
        'guards': [
            '自动进入新手竞技场 → NPC 对战，每把挑战首位对手，仅消耗 1 张现有挑战书',
            '如果页面停在「快速对战」，会自动切回普通战斗再开打',
            '不买票、不复活、战败不重试；PC 后台已部分测试，MuMu 尚未实机验收',
        ],
    },
    'theater': {
        'code': 'theater',
        'name': '月光剧场',
        'short': '月光剧场',
        'subtitle': '自动翻页观看剧场剧情与领取观览奖励（仅 PC 后台）',
        'group': 'experimental',
        'badge': '实验性',
        'experimental': True,
        'policy': '逐帧翻页观览 · 每集最多确认 1 张现有门票',
        'wins_label': '本次观览',
        'guards': [
            '请先手动打开月光剧场列表界面，再点开始',
            '每集只确认 1 张现有门票，绝不购买门票；遇到战斗会自动等待',
            '剧目/集数或完成状态识别不全时自动暂停；整集与跨剧目仍在测试中',
        ],
    },
    'penguin': {
        'code': 'penguin',
        'name': '圣域买企鹅',
        'short': '买企鹅',
        'subtitle': '按目标总只数自动前往企鹅巢穴分批购买（仅 PC 后台）',
        'group': 'experimental',
        'badge': '实验性',
        'experimental': True,
        'policy': '按总只数精确分批购买 · 不超买、不补料',
        'wins_label': '已购企鹅',
        'param': {'key': 'penguin_quantity', 'label': '企鹅总只数', 'min': 1, 'max': 999999, 'hint': '填写要买的总只数（不是点几次），尾批自动调准数量'},
        'guards': [
            '自动走圣域 → 精灵之森 → 成长祭坛 → 企鹅巢穴，每批按当前上限买，尾批精准调数',
            '仅购买企鹅，不补买材料；扣费结果未确认时不重复点击',
            '导航与数量弹窗已测试，实际扣费闭环仍在测试中',
        ],
    },
    'dimension': {
        'code': 'dimension',
        'name': '次元探查',
        'short': '次元探查',
        'subtitle': '部分入口导航已跑通，遇到新界面会自动截图暂停交给你',
        'group': 'experimental',
        'badge': '实验性',
        'experimental': True,
        'policy': '持续探索 · 遇未知界面安全暂停',
        'wins_label': '本次推进',
        'guards': [
            '目前仅跑通部分入口导航，路线抉择、招募与通关仍在测试中',
            '遇到尚未适配的新画面会自动留证并暂停，绝不乱点',
            '战败或异常不自动重打，完整保留历史记录',
        ],
    },
}

DAILY_TOGGLES = [
    {'key': 'friendship_energy', 'title': '购买友情商店体力', 'desc': '100 友情点换 40 体力 · 默认关闭，缺币自动跳过'},
    {'key': 'arena_energy', 'title': '购买竞技场商店体力', 'desc': '30 征服点换 40 体力 · 核实余额后兑换'},
    {'key': 'summon', 'title': '每日免费召唤', 'desc': '只领每天 1 次免费圣约召唤，不动书签'},
    {'key': 'sanctuary', 'title': '领取圣域奖励', 'desc': '欧勒毕斯之心、精灵之森与指挥总部派遣'},
    {'key': 'guild', 'title': '骑士团签到与支援', 'desc': '每日签到、百花支援与捐赠白花'},
    {'key': 'npc', 'title': '竞技场 NPC 对战', 'desc': '普通模式清票，战败不重试、不花钻买票'},
]

FARM_POLICY_TOGGLES = [
    {'key': 'leaf', 'title': '缺体力时自动吃生命之叶'},
    {'key': 'mail_energy', 'title': '缺体力时自动领邮箱体力'},
    {'key': 'urgent_ordinary', 'title': '紧急任务用单场普通模式补齐（默认关）'},
]


def _classify_log_level(text: str) -> str:
    low = text or ''
    if any(k in low for k in ('失败', '错误', '拒绝', '异常', '无响应', '不存在', '无法', '未通过')):
        return 'error'
    if any(k in low for k in ('跳过', '警告', '等待', '暂停', '不足', '未执行', '未找到', '实验性')):
        return 'warn'
    if any(k in low for k in ('完成', '通过', '确认', '已保存', '已关联', '已连接', '购入', '核实', '已重载')):
        return 'ok'
    return 'info'


class AssistantController:
    """Thread-safe controller owning discovery, settings, worker lifecycle, and live state."""

    def __init__(self, *, home=HOME, slot_number=1, base_home=HOME, read_only=False):
        self.home = Path(home).resolve()
        self.base_home = Path(base_home).resolve()
        self.slot_number = slot_number
        self.read_only = bool(read_only)
        self.lock = threading.RLock()
        self.cond = threading.Condition(self.lock)
        self.revision = 0

        self.settings = load_settings(self.home, inherit_legacy=slot_number == 1, require_profile=False)
        if slot_number != 1 and not self.settings.get('worker_python'):
            primary = read_json(self.base_home / 'settings.json', {})
            self.settings['worker_python'] = primary.get('worker_python', '')

        self.targets = []
        self.filtered = []
        self.selection = TargetSelection()
        self.client = 'auto'
        saved_task = self.settings.get('task', 'daily')
        self.task = saved_task if saved_task in TASK_CODES else 'daily'
        self.penguin_quantity = str(self.settings.get('penguin_quantity', '') or '')
        self.arena_count = str(self.settings.get('arena_count', '') or '')
        self.secret_refreshes = str(self.settings.get('secret_refreshes', 0))
        try:
            self.daily_plan = profile(self.settings.get('daily_plan'))
            self.plan_error = ''
        except ValueError:
            self.daily_plan = profile(None)
            self.plan_error = '之前保存的计划格式有误，已恢复默认模板，请确认后再开始。'

        self.scanning = False
        self.worker_warning = ''
        self.status = '还没开始。确认游戏窗口和任务后，点右侧开始按钮即可。'
        self.scene = '—'
        self.wins = '0'
        self.elapsed = '00:00'
        self.budget = {'time': '开打后同步游戏预计耗时', 'energy': '—', 'leaf': '—', 'existing': False}
        self.preflight_status = '开打前会自动核对剩余场次与当前体力。'
        self.daily_phase = None

        self.process = None
        self.run_dir = None
        self.run_id = None
        self.mode = 'idle'
        self.attention_code = ''
        self.events = queue.Queue()
        self.preview_stamp = None
        self.started = None
        self.last_heartbeat = time.monotonic()
        self.closing = False
        self.pending_restart = None
        self.gui_command_id = None
        self.finish_existing_managed = False

        self.logs = []
        self._log_seq = 0
        self._pump_thread = None

        from task_history import Store
        self.history_store = Store(self.home)
        self.estimate = self._compute_estimate(self.daily_plan)

    def _bump(self):
        self.revision += 1
        self.cond.notify_all()

    def start_background_loop(self):
        if self._pump_thread is not None:
            return
        self._pump_thread = threading.Thread(target=self._loop, daemon=True)
        self._pump_thread.start()

    def _loop(self):
        while not self.closing:
            try:
                self.pump()
            except Exception:
                pass
            time.sleep(0.2)

    def log(self, text: str, level: str | None = None):
        with self.lock:
            self._log_seq += 1
            self.logs.append({
                'id': self._log_seq,
                'time': time.strftime('%H:%M:%S'),
                'level': level or _classify_log_level(text),
                'text': str(text),
            })
            if len(self.logs) > 200:
                self.logs = self.logs[-170:]
            self._bump()

    def is_alive(self) -> bool:
        return bool(self.process and self.process.poll() is None)

    def _compute_estimate(self, plan_dict):
        from task_history import caption, prediction
        try:
            plan_dict = profile(plan_dict, enforce_managed_counts=True)
            samples = self.history_store.samples()
            p = prediction(plan_dict, samples)
            missing = p['missing']
            head = '、'.join(missing[:3]) + (' 等' if len(missing) > 3 else '')
            detail = (f'暂无历史：{head}。' if missing else '') + '按相同副本/难度历史中位数估算，不计人工暂停。'
            return {'title': caption(p), 'detail': detail, 'valid': True}
        except ValueError as exc:
            return {'title': str(exc), 'detail': '队列填写正确后会自动重新计算。', 'valid': False}

    def estimate_daily_plan(self, plan_dict):
        with self.lock:
            return self._compute_estimate(plan_dict)

    def save_daily_plan(self, plan_dict):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，请先暂停或停止后再修改计划。')
            cfg = profile(plan_dict, enforce_managed_counts=True)
            from assistant_portable import save_settings
            updated = dict(self.settings, daily_plan=cfg)
            save_settings(updated, self.home)
            self.settings = updated
            self.daily_plan = cfg
            self.plan_error = ''
            self.estimate = self._compute_estimate(cfg)
            msg = f'计划已保存（共 {len(cfg["rows"])} 项副本），任务尚未启动。'
            self.log(msg, 'ok')
            self._bump()
            return {'message': msg, 'plan': cfg, 'estimate': self.estimate}

    def set_client(self, client_code: str):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，请先停止后再切换客户端筛选。')
            if client_code not in CLIENT_CODES:
                raise ValueError('不支持的客户端筛选类型。')
            self.client = client_code
            self.filter_targets()

    def choose_target(self, label: str):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，不能在运行中更换游戏窗口。')
            if self.scanning:
                raise ValueError('正在搜索游戏窗口，请等几秒钟。')
            self.selection.choose(label)
            self.mode = 'idle'
            self.status = self.selection.message
            self._bump()

    def set_task(self, task_code: str):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，请先停止后再切换任务。')
            if task_code not in TASK_CODES:
                raise ValueError('未知的任务类型。')
            self.task = task_code
            self._bump()

    def set_params(self, payload: dict):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，不能修改数量参数。')
            if 'arena_count' in payload:
                self.arena_count = str(payload['arena_count'])
            if 'penguin_quantity' in payload:
                self.penguin_quantity = str(payload['penguin_quantity'])
            if 'secret_refreshes' in payload:
                self.secret_refreshes = str(payload['secret_refreshes'])
            if 'daily_plan' in payload and isinstance(payload['daily_plan'], dict):
                try:
                    self.daily_plan = profile(payload['daily_plan'], enforce_managed_counts=True)
                    self.plan_error = ''
                    self.estimate = self._compute_estimate(self.daily_plan)
                except ValueError as exc:
                    self.plan_error = str(exc)
            self._bump()

    def filter_targets(self):
        with self.lock:
            self.selection.refresh(self.targets, self.client)
            self.filtered = self.selection.rows
            if not self.is_alive():
                self.status = self.selection.message
            self._bump()

    def selected_target(self):
        if self.scanning:
            raise ValueError('正在搜索游戏窗口，请等检测完成后再开始。')
        return self.selection.target()

    def scan(self):
        with self.lock:
            if self.scanning or self.is_alive():
                return
            self.scanning = True
            self.status = '正在搜索本机运行中的游戏窗口，请稍候…'
            self._bump()
            try:
                self.home.mkdir(parents=True, exist_ok=True)
                settings_path = self.home / 'discovery-settings.json'
                atomic_json(settings_path, self.settings)
                py = self.settings.get('worker_python', '')
            except Exception as exc:
                self.events.put(('scan_error', error_text(exc)))
                return

        def work():
            try:
                if not Path(py).is_file():
                    raise ValueError('找不到后台运行库，请先运行自检或完整解压离线包。')
                r = subprocess.run(
                    [py, '-B', '-X', 'utf8', str(CODE_ROOT / 'assistant_worker.py'), '--discover', str(settings_path)],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    timeout=25,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                )
                if r.returncode:
                    raise ValueError(r.stderr.strip()[-500:] or '检测程序异常退出。')
                result = json.loads(r.stdout)
                if (
                    not isinstance(result, dict)
                    or not isinstance(result.get('targets'), list)
                    or not isinstance(result.get('mumu', {}), dict)
                    or not isinstance(result.get('warnings', []), list)
                    or any(not isinstance(w, str) for w in result.get('warnings', []))
                ):
                    raise ValueError('检测结果格式异常，请点「刷新」重试。')
                self.events.put(('targets', result))
            except Exception as exc:
                self.events.put(('scan_error', error_text(exc)))

        threading.Thread(target=work, daemon=True).start()

    def current_settings(self):
        value = dict(self.settings)
        value.pop('limit', None)
        value.update(
            client=self.client,
            task=self.task,
            pc_input='messages',
            start_policy='current_screen',
            fast_mode=True,
            observe=self.read_only,
        )
        if value['task'] == 'penguin':
            from penguin_core import quantity
            value['penguin_quantity'] = quantity(self.penguin_quantity)
        if value['task'] == 'arena':
            from arena_core import count
            value['arena_count'] = count(self.arena_count)
        if value['task'] in ('daily', 'farm'):
            value['daily_plan'] = profile(self.daily_plan, enforce_managed_counts=True)
        if value['task'] == 'secret_shop':
            from secret_shop import count
            value['secret_refreshes'] = count(self.secret_refreshes)
        return value

    def import_profile_dir(self, folder: str):
        with self.lock:
            if self.is_alive():
                raise ValueError('任务正在运行，不能切换进度目录。')
            if not folder:
                return {'cancelled': True}
            from assistant_instances import history_key
            from assistant_portable import register_existing, save_settings

            root, state = register_existing(folder, self.home)
            self.settings.update(data_dir=str(root), portable_first_use=False)
            try:
                chosen_key = history_key(self.selected_target())
            except ValueError:
                chosen_key = None
            self.settings['profile_choice'] = dict(kind='explicit_import', target_key=chosen_key, data_dir=str(root))
            cfg = read_json(root / 'config.json', {})
            self.settings['mumu'].update({k: cfg[k] for k in ('adb', 'serial', 'package') if k in cfg})
            save_settings(self.settings, self.home)
            self.mode = 'idle'
            msg = f'已关联原进度目录（包含 {len(state["completed"])} 关历史记录），原记录未作任何修改。'
            self.status = msg
            self.log(msg, 'ok')
            self._bump()
        self.scan()
        return {'cancelled': False, 'message': msg, 'data_dir': str(root)}

    def start(self, *, confirm_secret_budget=False, plan_override=None):
        with self.lock:
            if self.scanning:
                self.status = '正在搜索游戏窗口，请等检测完成后再开始。'
                self._bump()
                return
            if self.is_alive():
                if self.mode in ('paused', 'attention'):
                    action = 'run'
                    if self.mode == 'attention' and self.attention_code == 'secret_refresh_budget':
                        if not confirm_secret_budget:
                            raise ValueError('请先在预算确认弹窗中核对天空石消耗并点确认。')
                        action = 'confirm_secret_budget'
                    self.command(action)
                    self.mode = 'starting'
                    self.last_heartbeat = time.monotonic()
                    self._bump()
                    return
                self.status = '当前任务还在运行中，请先暂停或停止。'
                self._bump()
                return
            try:
                if plan_override is not None and self.task in ('daily', 'farm'):
                    self.daily_plan = profile(plan_override, enforce_managed_counts=True)
                    self.plan_error = ''
                    self.estimate = self._compute_estimate(self.daily_plan)
                settings = self.current_settings()
                target = self.selected_target()
                screen_mainline = settings['task'] == 'mainline'
                if screen_mainline:
                    validate_task_target(settings, target)
                    profile_resolution = None
                else:
                    from assistant_instances import resolve_target_profile
                    from assistant_portable import enabled, registered_root
                    if enabled():
                        registered_root(self.home)
                    settings, profile_resolution = resolve_target_profile(settings, target, self.base_home)
                    validate_run(settings, target, allow_reconcile=True, home=self.home)
                py = settings.get('worker_python', '')
                if not Path(py).is_file():
                    raise ValueError('后台运行库不存在，已停止启动。')
                from assistant_portable import save_settings
                self.settings = settings
                save_settings(settings, self.home)
                self.preflight_status = '开打前会自动核对剩余场次与当前体力。'
                self.attention_code = ''
                self.daily_phase = None
                self.run_id = uuid.uuid4().hex
                self.run_dir = self.home / 'runs' / self.run_id
                self.run_dir.mkdir(parents=True)
                request = {
                    'run_id': self.run_id,
                    'run_dir': str(self.run_dir),
                    'home': str(self.home),
                    'instance_base': str(self.base_home),
                    'instance_number': self.slot_number,
                    'settings': settings,
                    'target': target,
                    'user_selected_profile': not self.read_only,
                    'requested_at': time.time(),
                }
                if screen_mainline:
                    request['current_screen_mainline'] = True
                    request['settings'] = {
                        k: v for k, v in settings.items() if k not in ('data_dir', 'profile_choice', 'portable_first_use')
                    }
                if profile_resolution:
                    request['profile_resolution'] = profile_resolution
                if self.finish_existing_managed:
                    request['finish_existing_managed'] = True
                    self.finish_existing_managed = False
                atomic_json(self.run_dir / 'request.json', request)
                self.command('run')
                self.launch_worker(request)
            except Exception as exc:
                self.mode = 'blocked'
                self.status = error_text(exc)
                self.log(str(exc), 'error')
                self._bump()
                raise ValueError(self.status) from exc

    def launch_worker(self, request):
        py = request['settings']['worker_python']
        request_path = self.run_dir / (
            'daily-maintenance-request.json' if request.get('daily_recheck_only') else 'request.json'
        )
        env = os.environ.copy()
        env['EPIC7_ASSISTANT_HOME'] = str(self.home)
        env['EPIC7_ASSISTANT_BASE'] = str(self.base_home)
        self.process = subprocess.Popen(
            [py, '-B', '-X', 'utf8', str(CODE_ROOT / 'assistant_worker.py'), '--request', str(request_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            bufsize=1,
            cwd=str(CODE_ROOT),
            env=env,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        atomic_json(
            self.home / 'active-run.json',
            {'run_id': self.run_id, 'run_dir': str(self.run_dir), 'worker_pid': self.process.pid},
        )
        self.worker_warning = ''
        self.mode = 'starting'
        self.started = time.monotonic()
        self.last_heartbeat = time.monotonic()
        self.status = '正在连接游戏并核对当前画面，还没开始点击。'
        self.preview_stamp = None
        self.log(f'启动任务：{TASK_META[self.task]["name"]}', 'info')
        self._bump()
        child = self.process

        def reader():
            with (self.run_dir / 'worker.log').open('a', encoding='utf-8') as logf:
                for line in child.stdout:
                    logf.write(line)
                    logf.flush()
                    try:
                        self.events.put(('worker', json.loads(line)))
                    except ValueError:
                        if line.strip():
                            self.events.put(('log', line.strip()))
            child.wait()
            self.events.put(('exit', child.pid))

        threading.Thread(target=reader, daemon=True).start()

    def resume_existing(self, run_id: str):
        with self.lock:
            try:
                if self.read_only or self.is_alive():
                    raise ValueError('当前状态无法重载原任务。')
                from assistant_config import load_theater_resume_request
                request = load_theater_resume_request(run_id, self.home)
                if not Path(request['settings'].get('worker_python', '')).is_file():
                    raise ValueError('原后台运行库不存在，已停止重载。')
                self.settings = dict(request['settings'])
                self.client = self.settings.get('client', 'auto')
                self.task = self.settings.get('task', self.task)
                self.targets = [request['target']]
                self.filter_targets()
                self.run_id = request['run_id']
                self.run_dir = Path(request['run_dir'])
                if request.get('mainline_maintenance'):
                    atomic_json(
                        self.run_dir / 'control.json',
                        dict(run_id=self.run_id, action='run', command_id=request['mainline_maintenance']['nonce']),
                    )
                else:
                    self.command('run')
                self.launch_worker(request)
                self.log('已按维护指令重载原任务，保留原有进度与记录。', 'ok')
            except Exception as exc:
                self.mode = 'blocked'
                self.status = error_text(exc)
                self.log(str(exc), 'error')
                self._bump()

    def command(self, action: str):
        if self.run_dir:
            atomic_json(
                self.run_dir / 'control.json',
                {'run_id': self.run_id, 'action': action, 'command_id': uuid.uuid4().hex},
            )

    def pause(self):
        with self.lock:
            if self.is_alive():
                self.command('pause')
                self.mode = 'pausing'
                self.status = '正在安全暂停，不会丢失当前进度。'
                self.log('已发送暂停指令。', 'warn')
                self._bump()

    def stop(self):
        with self.lock:
            if self.is_alive():
                self.command('stop')
                self.mode = 'stopping'
                self.status = '正在安全停止操作…'
                self.log('已发送停止指令。', 'warn')
                self._bump()

    def _worker_exited(self, pid: int) -> bool:
        child = self.process
        if child is None or child.pid != pid or child.poll() is None:
            return False
        self.process = None
        if self.mode not in ('done', 'blocked', 'stopped'):
            self.mode = 'blocked'
            self.status = '后台任务已退出（未自动重启）。'
        self._bump()
        return True

    def _update_quote(self, data: dict):
        quote = data.get('managed_quote')
        if isinstance(quote, dict):
            if quote.get('existing'):
                self.budget = {'time': '接续已有托管', 'energy': '不新增', 'leaf': '不新增', 'existing': True}
            elif all(isinstance(quote.get(k), int) for k in ('expected_seconds', 'energy', 'leaf')):
                self.budget = {
                    'time': f'约 {math.ceil(quote["expected_seconds"] / 60)} 分钟',
                    'energy': str(quote['energy']),
                    'leaf': str(quote['leaf']),
                    'existing': False,
                }
        if data.get('energy_check'):
            self.preflight_status = data['energy_check']
        if 'daily_phase' in data:
            self.daily_phase = data.get('daily_phase')

    def pump(self):
        with self.lock:
            changed = False
            try:
                for _ in range(50):
                    kind, data = self.events.get_nowait()
                    changed = True
                    if kind == 'targets':
                        self.scanning = False
                        self.targets = data['targets']
                        self.settings['mumu'] = data.get('mumu', self.settings.get('mumu', {}))
                        self.selection.refresh(self.targets, self.client)
                        self.filtered = self.selection.rows
                        self.mode = 'idle'
                        warn = ('\n' + '；'.join(data['warnings'])) if data.get('warnings') else ''
                        self.status = self.selection.message + warn
                    elif kind == 'scan_error':
                        self.scanning = False
                        self.targets = []
                        self.selection.fail(data)
                        self.filtered = []
                        self.mode = 'blocked'
                        self.status = self.selection.message
                        self.log(data, 'error')
                    elif kind in ('error', 'log'):
                        self.log(data, 'error' if kind == 'error' else None)
                        if kind == 'error':
                            self.status = data
                    elif kind == 'worker':
                        if data.get('kind') == 'profile':
                            if data.get('run_id') != self.run_id:
                                continue
                            self.settings.update(data_dir=data['data_dir'], portable_first_use=False)
                            from assistant_portable import save_settings
                            save_settings(self.settings, self.home)
                        elif data.get('kind') == 'status':
                            if data.get('run_id') != self.run_id:
                                continue
                            incoming = data['mode']
                            if self.mode == 'stopping' and incoming not in ('stopped', 'done', 'blocked'):
                                continue
                            if self.mode == 'pausing' and incoming not in ('paused', 'stopped', 'done', 'blocked'):
                                continue
                            self.mode = incoming
                            self.attention_code = data.get('attention_code', '')
                            self.worker_warning = data.get('warning', '')
                            self.status = data['status']
                            self.scene = scene_caption(data)
                            prior = data.get('settled_previous', 0)
                            new = data.get('wins', 0)
                            self.wins = f'接续 {prior} 场 / 新开 {new}' if prior else str(new)
                            self.last_heartbeat = time.monotonic()
                            self._update_quote(data)
                        elif data.get('kind') == 'log':
                            self.log(data['text'])
                    elif kind == 'exit':
                        self._worker_exited(data)
            except queue.Empty:
                pass

            if self.process is not None and self._worker_exited(self.process.pid):
                changed = True

            try:
                cmd = read_json(self.home / 'gui-command.json', {})
                if cmd.get('command_id') and cmd['command_id'] != self.gui_command_id:
                    self.gui_command_id = cmd['command_id']
                    if cmd.get('expected_run_id') == self.run_id and cmd.get('task') in TASK_CODES and cmd.get('action') == 'restart':
                        if cmd['task'] in ('penguin', 'arena', 'daily', 'farm', 'secret_shop'):
                            raise ValueError('带次数/数量的任务不能通过维护指令自动重跑，请停止后手动确认再开。')
                        self.pending_restart = cmd['task']
                        if self.is_alive():
                            self.stop()
                if self.pending_restart and not self.closing and not self.is_alive():
                    next_task = self.pending_restart
                    self.pending_restart = None
                    self.task = next_task
                    self.mode = 'idle'
                    try:
                        self.start()
                    except ValueError:
                        pass
            except Exception as exc:
                self.log('维护指令未执行：' + error_text(exc), 'warn')

            if self.started and self.is_alive():
                seconds = int(time.monotonic() - self.started)
                new_elapsed = f'{seconds // 60:02d}:{seconds % 60:02d}'
                if new_elapsed != self.elapsed:
                    self.elapsed = new_elapsed
                    changed = True
                if self.mode not in ('paused', 'attention') and time.monotonic() - self.last_heartbeat > 65:
                    self.command('stop')
                    self.process.terminate()
                    self.status = '后台超过 65 秒没有响应，已自动停止助手进程（不会关闭你的游戏）。'
                    self.mode = 'blocked'
                    self.log(self.status, 'error')
                    changed = True

            if self.run_dir:
                path = self.run_dir / 'preview.png'
                try:
                    stamp = path.stat().st_mtime_ns
                    if stamp != self.preview_stamp:
                        self.preview_stamp = stamp
                        changed = True
                except OSError:
                    pass

            if changed:
                self._bump()

    def preview_bytes(self):
        with self.lock:
            run_dir = self.run_dir
        if not run_dir:
            return None
        path = run_dir / 'preview.png'
        try:
            return path.read_bytes()
        except OSError:
            return None

    def timing_history(self):
        from task_history import OUTCOMES, duration
        rows = self.history_store.recent()
        items = [
            {
                'date': time.strftime('%m-%d %H:%M:%S', time.localtime(started)),
                'label': label,
                'status': status,
                'outcome': OUTCOMES.get(status, status),
                'active': duration(active),
                'wall': duration(wall),
            }
            for started, label, status, active, wall, _units in rows
        ]
        note = (
            '仅统计实际执行耗时（不计人工暂停）；失败、中止和跳过仅保留记录，不影响预估。'
            if items
            else ('读取历史记录失败，不影响正常游戏任务。' if self.history_store.error else '还没有执行记录，跑完一次后这里会自动记录真实用时。')
        )
        return {'rows': items, 'note': note}

    def _channel_note(self) -> str:
        try:
            chosen = self.selected_target()
            client = chosen['client']
        except ValueError:
            client = self.client
        if client == 'mumu':
            return 'MuMu 走 ADB 后台通道，完全不占鼠标和窗口焦点；保持模拟器里的游戏开着即可。'
        return 'PC 后台模式无需窗口置顶，但请勿最小化游戏；鼠标移过去不会暂停，按住键鼠时会自动让行，松开后继续。'

    def _button_state(self):
        alive = self.is_alive()
        label = '继续观察' if self.mode == 'paused' and self.read_only else (
            '继续推进' if self.mode == 'paused' else ('开始观察' if self.read_only else '开始推进')
        )
        if self.task == 'daily' and not alive and not self.read_only:
            label = '开始每日任务'
        elif self.task == 'farm' and not alive and not self.read_only:
            label = '开始刷取副本'
        elif self.task == 'secret_shop' and not alive:
            label = '开始扫描书签'
        elif self.task == 'penguin' and not self.read_only:
            label = '继续购买' if self.mode == 'paused' else '开始购买'
        elif self.task == 'arena' and not alive and self.arena_count.isdigit():
            label = f'开始推进（{self.arena_count} 场）'
        if alive and self.mode not in ('paused', 'attention'):
            label = {
                'starting': '准备中…',
                'checking': '核对画面中…',
                'recovering': '恢复画面中…',
                'waiting_input': '等你松开键鼠…',
                'waiting_scene': '等画面稳定…',
                'waiting_evidence': '确认结算中…',
                'pausing': '暂停中…',
                'stopping': '停止中…',
                'observe': '观察中…',
                'run': '观察中…' if self.read_only else '正在推进…',
            }.get(self.mode, '等待退出…')
        if self.mode == 'attention' and alive:
            label = '确认刷新预算' if self.attention_code == 'secret_refresh_budget' else '处理后继续'
        if self.scanning:
            label = '正在搜索游戏…'
        selected = self.selection.ready
        can_start = not (self.scanning or (alive and self.mode not in ('paused', 'attention')) or (not alive and not selected))
        can_pause = alive and self.mode in ('run', 'observe', 'starting', 'checking', 'recovering', 'waiting_input', 'waiting_scene', 'waiting_evidence')
        can_stop = alive and self.mode not in ('stopping', 'stopped', 'done', 'blocked')
        return {'start_label': label, 'can_start': can_start, 'can_pause': can_pause, 'can_stop': can_stop}

    def snapshot(self) -> dict:
        with self.lock:
            alive = self.is_alive()
            view = activity('scanning' if self.scanning else self.mode, self.task, self.read_only, alive)
            target_info = None
            if self.selection.ready and not self.scanning:
                chosen = self.selection.target()
                target_info = {
                    'client': chosen['client'],
                    'label': self.selection.display,
                    'detail': (
                        f"{chosen.get('serial', '')} · ADB 后台"
                        if chosen['client'] == 'mumu'
                        else 'PC 后台消息 · 请勿最小化'
                    ),
                    'experimental': chosen['client'] == 'pc',
                }
            age = int(time.monotonic() - self.last_heartbeat) if alive else 0
            if alive:
                if self.mode in ('paused', 'attention'):
                    meta = '已暂停，处理完直接点继续，不需要重开'
                elif self.mode == 'waiting_input':
                    meta = '松开鼠标/键盘后自动继续，无需重开'
                elif self.mode == 'waiting_evidence':
                    meta = '正在确认结算画面，通过后自动推进'
                elif self.mode == 'waiting_scene':
                    meta = '等页面加载稳定后自动继续'
                else:
                    meta = f'刚刚更新（{age} 秒前）' + (' · 等待游戏响应中，并未卡死' if age > 15 else '')
            else:
                meta = '启动后可在「执行实况」实时查看画面与日志'

            return {
                'revision': self.revision,
                'version': APP_VERSION,
                'slot': self.slot_number,
                'alive': alive,
                'scanning': self.scanning,
                'mode': self.mode,
                'attention_code': self.attention_code,
                'read_only': self.read_only,
                'client': self.client,
                'clients': [{'code': code, 'label': name} for name, code in CLIENTS.items()],
                'target_labels': list(self.selection.labels),
                'target_display': self.selection.display,
                'target_ready': self.selection.ready,
                'target_info': target_info,
                'task': self.task,
                'tasks': TASK_META,
                'params': {
                    'arena_count': self.arena_count,
                    'penguin_quantity': self.penguin_quantity,
                    'secret_refreshes': self.secret_refreshes,
                },
                'daily_plan': self.daily_plan,
                'plan_error': self.plan_error,
                'daily_catalog': {
                    'categories': {k: {'kinds': list(v[0]), 'levels': list(v[1])} for k, v in CATEGORIES.items()},
                    'urgent': URGENT,
                    'urgent_limit': URGENT_LIMIT,
                    'managed_count_rules': [{'category':'讨伐','kind':'双足飞龙','level':'地狱级','counts':list(WYVERN_HELL_COUNTS)}],
                    'clear_energy': CLEAR_ENERGY,
                    'default_row': DEFAULT_ROW,
                    'daily_toggles': DAILY_TOGGLES,
                    'farm_toggles': FARM_POLICY_TOGGLES,
                },
                'estimate': self.estimate,
                'budget': self.budget,
                'preflight_status': self.preflight_status,
                'phases': list(PHASES),
                'daily_phase': self.daily_phase,
                'activity': {'title': view.title, 'color': view.color, 'moving': view.moving, 'meta': meta},
                'status': self.status,
                'warning': self.worker_warning,
                'scene': self.scene,
                'wins': self.wins,
                'elapsed': self.elapsed,
                'preview_stamp': self.preview_stamp,
                'buttons': self._button_state(),
                'channel_note': self._channel_note(),
                'data_dir': self.settings.get('data_dir', ''),
                'logs': self.logs[-100:],
            }

    def close(self):
        with self.lock:
            self.closing = True
            self.command('stop')
            child = self.process
        deadline = time.monotonic() + 10
        while child is not None and child.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        if child is not None and child.poll() is None:
            child.terminate()
        with self.lock:
            self._bump()
