"""Native desktop shell hosting the modern WebView2 / Edge App UI."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from assistant_controller import AssistantController, TASK_CODES
from assistant_web_ui import LocalWebServer


def find_edge_executable() -> Path | None:
    """Locate Windows Microsoft Edge without probing outside standard install roots."""
    candidates = []
    for env_key in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA'):
        base = os.environ.get(env_key)
        if base:
            candidates.append(Path(base) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe')
    for path in candidates:
        if path.is_file():
            return path
    found = shutil.which('msedge')
    return Path(found) if found else None


def _autostart_loop(controller: AssistantController, args):
    deadline = time.monotonic() + 90
    time.sleep(0.8)
    while not controller.closing:
        with controller.lock:
            if controller.process is not None:
                return
            if controller.task == 'arena' and args.arena_count is None:
                controller.mode = 'blocked'
                controller.status = '自动开始竞技场时必须提供本次 --arena-count，不能复用旧次数。'
                controller._bump()
                return
            if controller.task == 'penguin' and args.penguin_quantity is None:
                controller.mode = 'blocked'
                controller.status = '自动开始买企鹅时必须提供本次 --penguin-quantity，不能复用旧数量。'
                controller._bump()
                return
            if controller.task == 'secret_shop' and args.secret_refreshes is None:
                controller.mode = 'blocked'
                controller.status = '自动开始刷商店时必须提供 --secret-refreshes。'
                controller._bump()
                return
            ready_count = len(controller.filtered)
            scanning = controller.scanning
        if scanning or ready_count == 0:
            if time.monotonic() < deadline:
                time.sleep(0.5)
                continue
            with controller.lock:
                controller.mode = 'blocked'
                controller.status = '90 秒内未找到唯一可用游戏窗口，已停止自动启动。'
                controller._bump()
            return
        if ready_count != 1:
            with controller.lock:
                controller.mode = 'blocked'
                controller.status = '检测到多个游戏窗口，请手动选择一个，未自动启动。'
                controller._bump()
            return
        try:
            controller.start()
        except ValueError:
            pass
        return


def _run_pywebview(server: LocalWebServer, controller: AssistantController) -> bool:
    try:
        import webview
    except ImportError:
        return False
    title = f'第七史诗 · 行动台 #{controller.slot_number}'
    window = webview.create_window(
        title,
        url=server.url,
        width=1280,
        height=820,
        min_size=(960, 650),
        background_color='#0B0E15',
    )
    window.events.closing += lambda: controller.close()
    webview.start(gui='edgechromium')
    return True


def _run_edge_app(server: LocalWebServer, controller: AssistantController) -> bool:
    edge = find_edge_executable()
    if edge is None:
        return False
    profile_dir = controller.home / 'webview-profile'
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(edge),
        f'--app={server.url}',
        f'--user-data-dir={profile_dir}',
        '--window-size=1280,835',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-extensions',
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    started_at = time.monotonic()
    while not controller.closing:
        if server.closed_by_window.wait(timeout=0.35):
            # Allow a brief window in case the user merely hit F5 refresh.
            time.sleep(0.6)
            with server._state_lock:
                if server.active_clients > 0:
                    server.closed_by_window.clear()
                    continue
            break
        with server._state_lock:
            connected = server.ever_connected
            active = server.active_clients
            disconnected_at = server.last_disconnect_at
        if connected and active == 0 and disconnected_at is not None and time.monotonic() - disconnected_at > 2.5:
            break
        if proc.poll() is not None and not connected and time.monotonic() - started_at > 8.0:
            break
    if proc.poll() is None:
        try:
            proc.terminate()
        except OSError:
            pass
    return True


def launch_web_app(args, *, home: Path, base_home: Path, slot_number: int) -> bool:
    """Run the modern WebView2/Edge desktop console. Returns False if no web host exists."""
    if find_edge_executable() is None:
        try:
            import webview  # noqa: F401
        except ImportError:
            return False

    controller = AssistantController(
        home=home,
        slot_number=slot_number,
        base_home=base_home,
        read_only=bool(args.ui_exercise),
    )
    controller.finish_existing_managed = bool(args.adopt_managed)
    if args.client:
        controller.client = args.client
    if args.task and args.task in TASK_CODES:
        controller.task = args.task
    if args.penguin_quantity is not None:
        controller.penguin_quantity = str(args.penguin_quantity)
    if args.arena_count is not None:
        controller.arena_count = str(args.arena_count)
    if args.secret_refreshes is not None:
        controller.secret_refreshes = str(args.secret_refreshes)

    controller.start_background_loop()
    server = LocalWebServer(controller)
    server.start()
    try:
        if args.resume_run:
            threading.Thread(target=controller.resume_existing, args=(args.resume_run,), daemon=True).start()
        else:
            controller.scan()
        if args.autostart and not args.ui_check and not args.ui_exercise:
            threading.Thread(target=_autostart_loop, args=(controller, args), daemon=True).start()

        if not _run_pywebview(server, controller):
            if not _run_edge_app(server, controller):
                return False
        return True
    finally:
        controller.close()
        server.stop()
