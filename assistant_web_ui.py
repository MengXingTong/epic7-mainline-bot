"""Local loopback HTTP + SSE API server for the WebView2 desktop UI."""
from __future__ import annotations

import hmac
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
import time
from urllib.parse import parse_qs, urlparse

from assistant_web_assets import render_html
from ui_text import error_text


def _default_folder_picker() -> str:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    try:
        root.withdraw()
        root.attributes('-topmost', True)
        return filedialog.askdirectory(
            parent=root,
            title='选择原进度目录（包含 state.json）；不会清空或复制',
        ) or ''
    finally:
        root.destroy()


class LocalWebServer:
    """Thread-safe 127.0.0.1 HTTP+SSE bridge between AssistantController and WebView."""

    def __init__(self, controller, *, folder_picker=None):
        self.controller = controller
        self.token = secrets.token_hex(24)
        self.folder_picker = folder_picker or _default_folder_picker
        self._state_lock = threading.Lock()
        self.active_clients = 0
        self.ever_connected = False
        self.last_disconnect_at = None
        self.closed_by_window = threading.Event()
        self._html = render_html(self.token)

        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, format, *args):
                return

            def _authorized(self, query) -> bool:
                provided = self.headers.get('X-Session-Token') or (query.get('token') or [''])[0]
                return bool(provided) and hmac.compare_digest(provided, owner.token)

            def _send_bytes(self, status: int, content_type: str, data: bytes):
                self.send_response(status)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                self.wfile.write(data)

            def _send_json(self, status: int, payload: dict):
                raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
                self._send_bytes(status, 'application/json; charset=utf-8', raw)

            def _read_json(self) -> dict:
                length = int(self.headers.get('Content-Length') or '0')
                if length > 2 * 1024 * 1024:
                    raise ValueError('请求体过大，已拒绝处理。')
                raw = self.rfile.read(length) if length > 0 else b'{}'
                data = json.loads(raw.decode('utf-8'))
                if not isinstance(data, dict):
                    raise ValueError('请求参数格式错误。')
                return data

            def do_GET(self):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if not self._authorized(query):
                    self._send_json(HTTPStatus.FORBIDDEN, {'error': '本地会话令牌无效。'})
                    return
                if parsed.path == '/':
                    self._send_bytes(HTTPStatus.OK, 'text/html; charset=utf-8', owner._html)
                    return
                if parsed.path == '/api/state':
                    self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                    return
                if parsed.path == '/api/history':
                    self._send_json(HTTPStatus.OK, owner.controller.timing_history())
                    return
                if parsed.path == '/api/preview.png':
                    img = owner.controller.preview_bytes()
                    if img is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {'error': '当前暂无画面预览。'})
                    else:
                        self._send_bytes(HTTPStatus.OK, 'image/png', img)
                    return
                if parsed.path == '/api/events':
                    self._stream_events()
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {'error': '接口不存在。'})

            def _stream_events(self):
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Connection', 'keep-alive')
                self.end_headers()
                with owner._state_lock:
                    owner.active_clients += 1
                    owner.ever_connected = True
                    owner.last_disconnect_at = None
                try:
                    last_rev = -1
                    while not owner.controller.closing:
                        snap = owner.controller.snapshot()
                        rev = snap['revision']
                        if rev != last_rev:
                            last_rev = rev
                            chunk = ('data: ' + json.dumps(snap, ensure_ascii=False) + '\n\n').encode('utf-8')
                            self.wfile.write(chunk)
                            self.wfile.flush()
                        with owner.controller.cond:
                            if owner.controller.revision == last_rev and not owner.controller.closing:
                                owner.controller.cond.wait(timeout=12.0)
                            if owner.controller.revision == last_rev and not owner.controller.closing:
                                self.wfile.write(b': keepalive\n\n')
                                self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    with owner._state_lock:
                        owner.active_clients = max(0, owner.active_clients - 1)
                        if owner.active_clients == 0:
                            owner.last_disconnect_at = time.monotonic()

            def do_POST(self):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if not self._authorized(query):
                    self._send_json(HTTPStatus.FORBIDDEN, {'error': '本地会话令牌无效。'})
                    return
                try:
                    body = self._read_json() if parsed.path != '/api/window-closed' else {}
                    if parsed.path == '/api/window-closed':
                        owner.closed_by_window.set()
                        self._send_json(HTTPStatus.OK, {'ok': True})
                        return
                    if parsed.path == '/api/scan':
                        owner.controller.scan()
                        self._send_json(HTTPStatus.OK, {'ok': True})
                        return
                    if parsed.path == '/api/client':
                        owner.controller.set_client(str(body.get('client', '')))
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/target':
                        owner.controller.choose_target(str(body.get('label', '')))
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/task':
                        owner.controller.set_task(str(body.get('task', '')))
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/params':
                        owner.controller.set_params(body)
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/plan/estimate':
                        est = owner.controller.estimate_daily_plan(body.get('plan'))
                        self._send_json(HTTPStatus.OK, est)
                        return
                    if parsed.path == '/api/plan/save':
                        res = owner.controller.save_daily_plan(body.get('plan'))
                        self._send_json(HTTPStatus.OK, res)
                        return
                    if parsed.path == '/api/start':
                        owner.controller.start(
                            confirm_secret_budget=bool(body.get('confirm_secret_budget', False)),
                            plan_override=body.get('plan'),
                        )
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/pause':
                        owner.controller.pause()
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/stop':
                        owner.controller.stop()
                        self._send_json(HTTPStatus.OK, owner.controller.snapshot())
                        return
                    if parsed.path == '/api/import-profile':
                        folder = owner.folder_picker()
                        res = owner.controller.import_profile_dir(folder)
                        self._send_json(HTTPStatus.OK, res)
                        return
                    self._send_json(HTTPStatus.NOT_FOUND, {'error': '接口不存在。'})
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {'error': error_text(exc)})

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self._thread = None

    @property
    def url(self) -> str:
        return f'http://127.0.0.1:{self.port}/?token={self.token}'

    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self.httpd.serve_forever, kwargs={'poll_interval': 0.25}, daemon=True)
        self._thread.start()

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except OSError:
            pass
