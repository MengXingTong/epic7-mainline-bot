"""Presentation-only activity states. Never infer gameplay from process existence."""
from dataclasses import dataclass
from ui_text import scene_name

@dataclass(frozen=True)
class Activity:
    title: str
    color: str
    moving: bool = False


def activity(mode, task="mainline", observe=True, alive=False):
    task_name = {'daily':'每日任务','farm':'刷取副本','secret_shop':'刷商店','mainline':'剧情关卡','saint_3_7':'圣女3-7','dimension':'次元探查（实验性）','theater':'月光剧场（实验性）','penguin':'买企鹅（实验性）','arena':'竞技场 NPC（实验性）'}.get(task,'普通深渊')
    if mode in ("starting", "checking") and alive:
        return Activity("准备中 · 正在核对页面" if task=="penguin" else "准备中 · 正在核对游戏画面", "#38BDF8", True)
    if mode in ("run", "observe", "waiting_input", "waiting_scene", "waiting_evidence") and not alive:
        return Activity("已停止 · 后台进程已退出", "#F87171")
    states = {
        "idle": Activity("未启动 · 等待开始", "#94A3B8"),
        "recovering": Activity("恢复画面中 · 暂时不操作", "#FBBF24", True),
        "waiting_input": Activity("你在操作键鼠 · 松开后自动继续", "#FBBF24", True),
        "waiting_evidence": Activity("确认结算中 · 识别后自动推进", "#FBBF24", True),
        "waiting_scene": Activity("画面加载中 · 稳定后自动继续", "#FBBF24", True),
        "attention": Activity("等待处理 · 请先查看下方提示", "#F59E0B"),
        "scanning": Activity("正在搜索游戏窗口…", "#38BDF8", True),
        "starting": Activity("未启动 · 正在准备", "#38BDF8"),
        "checking": Activity("未启动 · 正在检查配置", "#38BDF8"),
        "observe": Activity("仅观察 · 不会点击游戏", "#38BDF8", True),
        "run": Activity(("仅观察 · 不会点击游戏" if observe else "正在推进 · " + task_name), "#38BDF8" if observe else "#34D399", True),
        "pausing": Activity("正在暂停 · 等当前动作收尾", "#FBBF24", True),
        "paused": Activity("已暂停 · 当前不会操作游戏", "#FBBF24"),
        "stopping": Activity("正在停止 · 等待安全退出", "#FBBF24", True),
        "stopped": Activity("已停止 · 不再操作游戏", "#94A3B8"),
        "done": Activity("已完成 · 本次任务顺利结束", "#34D399"),
        "blocked": Activity("无法运行 · 请先处理下方提示", "#F87171"),
    }
    return states.get(mode, Activity("状态异常 · 请查看日志", "#F87171"))


def scene_caption(values):
    """Compact progress text; successful farming count never means active entry won."""
    stage=values.get('stage','')
    if values.get('story_mode')=='farm' and stage:
        return f"{stage} · 已成功 {values.get('farm_runs',0)} 次"
    return scene_name(values.get('scene','—'))
