"""Offline tests for the modern WebView2 desktop controller and loopback HTTP/SSE bridge."""
from __future__ import annotations

from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from assistant_controller import AssistantController, TASK_META
from assistant_web_ui import LocalWebServer


def _pc_target(number=1, **changes):
    return dict(
        dict(
            client='pc',
            hwnd=number,
            pid=100 + number,
            created=1000 + number,
            exe='EpicSeven.exe',
            title='第七史诗',
            label=f'PC 客户端 {number}',
        ),
        **changes,
    )


class WebUiServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        prefs = {'client': 'auto', 'task': 'daily', 'pc_input': 'messages', 'observe': False, 'mumu': {}, 'data_dir': ''}
        self.prefs_patch = patch('assistant_controller.load_settings', return_value=prefs)
        self.prefs_patch.start()
        self.addCleanup(self.prefs_patch.stop)
        self.ctrl = AssistantController(home=self.home, base_home=self.home, slot_number=1)
        self.server = LocalWebServer(self.ctrl, folder_picker=lambda: '')
        self.server.start()
        self.addCleanup(self.server.stop)
        self.addCleanup(self.ctrl.close)

    def _req(self, path, *, method='GET', body=None, token=None):
        headers = {}
        if token is not None:
            headers['X-Session-Token'] = token
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        conn = HTTPConnection('127.0.0.1', self.server.port, timeout=5)
        try:
            conn.request(method, path, body=data, headers=headers)
            resp = conn.getresponse()
            return resp.status, resp.getheader('Content-Type', ''), resp.read()
        finally:
            conn.close()

    def test_loopback_session_token_enforced(self):
        status, _, _ = self._req('/api/state')
        self.assertEqual(status, 403)
        status, _, _ = self._req('/api/state', token='wrong-token')
        self.assertEqual(status, 403)

        status, ctype, raw = self._req(f'/?token={self.server.token}')
        self.assertEqual(status, 200)
        self.assertIn('text/html', ctype)
        html = raw.decode('utf-8')
        self.assertIn(self.server.token, html)
        self.assertIn('行动台', html)
        self.assertNotIn('cdn.tailwindcss', html)

    def test_initial_state_respects_guardrails_and_default_options(self):
        status, _, raw = self._req('/api/state', token=self.server.token)
        self.assertEqual(status, 200)
        state = json.loads(raw.decode('utf-8'))
        self.assertEqual(state['task'], 'daily')
        self.assertFalse(state['daily_plan']['friendship_energy'])
        self.assertFalse(state['read_only'])
        self.assertFalse(state['buttons']['can_start'])
        self.assertEqual(set(state['tasks'].keys()), set(TASK_META.keys()))
        self.assertTrue(state['tasks']['arena']['experimental'])
        self.assertTrue(state['tasks']['theater']['experimental'])

    def test_hell_wyvern_uses_managed_count_choices(self):
        token = self.server.token
        _, _, raw = self._req('/api/state', token=token)
        rules = json.loads(raw)['daily_catalog']['managed_count_rules']
        self.assertEqual(rules, [{'category': '讨伐', 'kind': '双足飞龙',
                                 'level': '地狱级', 'counts': list(range(4, 201, 4))}])
        row = {'category': '讨伐', 'kind': '双足飞龙', 'level': '地狱级', 'count': 10}
        plan = {'rows': [row]}
        # A legacy number remains visible; neither validation nor estimates round it.
        self.assertEqual(self.ctrl.daily_plan['rows'][0]['count'], 1)
        status, _, raw = self._req('/api/plan/estimate', method='POST', body={'plan': plan}, token=token)
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(raw)['valid'])
        status, _, raw = self._req('/api/plan/save', method='POST', body={'plan': plan}, token=token)
        self.assertEqual(status, 400)
        self.assertIn('请选', json.loads(raw)['error'])
        row['count'] = 12
        status, _, raw = self._req('/api/plan/save', method='POST', body={'plan': plan}, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)['plan']['rows'][0]['count'], 12)
        row['count'] = '清空体力'
        status, _, raw = self._req('/api/plan/save', method='POST', body={'plan': plan}, token=token)
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(raw)['plan']['rows'][0]['clear_energy'])
        row.update(kind='魔像', count=10)
        status, _, raw = self._req('/api/plan/save', method='POST', body={'plan': plan}, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)['plan']['rows'][0]['count'], 10)

    def test_target_selection_and_plan_save_roundtrip(self):
        self.ctrl.targets = [_pc_target(1), _pc_target(2)]
        self.ctrl.filter_targets()
        status, _, raw = self._req('/api/state', token=self.server.token)
        self.assertEqual(status, 200)
        state = json.loads(raw.decode('utf-8'))
        self.assertFalse(state['buttons']['can_start'])

        status, _, raw = self._req(
            '/api/target',
            method='POST',
            body={'label': 'PC 客户端 2'},
            token=self.server.token,
        )
        self.assertEqual(status, 200)
        state = json.loads(raw.decode('utf-8'))
        self.assertTrue(state['target_ready'])
        self.assertTrue(state['buttons']['can_start'])

        valid_plan = dict(state['daily_plan'], arena_energy=True, friendship_energy=False)
        status, _, raw = self._req(
            '/api/plan/save',
            method='POST',
            body={'plan': valid_plan},
            token=self.server.token,
        )
        self.assertEqual(status, 200)
        saved = json.loads(raw.decode('utf-8'))
        self.assertIn('计划已保存', saved['message'])
        self.assertTrue(saved['plan']['arena_energy'])
        self.assertFalse(saved['plan']['friendship_energy'])

        status, _, _ = self._req('/api/plan/save', method='POST', body={'plan': {'rows': []}}, token=self.server.token)
        self.assertEqual(status, 400)

    def test_secret_budget_attention_requires_explicit_confirmation(self):
        child = Mock(pid=777)
        child.poll.return_value = None
        self.ctrl.process = child
        self.ctrl.run_id = 'secret-run'
        self.ctrl.mode = 'attention'
        self.ctrl.attention_code = 'secret_refresh_budget'
        self.ctrl.command = Mock()

        status, _, _ = self._req('/api/start', method='POST', body={}, token=self.server.token)
        self.assertEqual(status, 400)
        self.ctrl.command.assert_not_called()

        status, _, _ = self._req(
            '/api/start',
            method='POST',
            body={'confirm_secret_budget': True},
            token=self.server.token,
        )
        self.assertEqual(status, 200)
        self.ctrl.command.assert_called_once_with('confirm_secret_budget')

    def test_preview_history_and_window_close_beacon(self):
        status, _, _ = self._req('/api/preview.png', token=self.server.token)
        self.assertEqual(status, 404)

        run_dir = self.home / 'runs' / 'r1'
        run_dir.mkdir(parents=True)
        (run_dir / 'preview.png').write_bytes(b'\x89PNG\r\n\x1a\nfake')
        self.ctrl.run_dir = run_dir
        status, ctype, raw = self._req('/api/preview.png', token=self.server.token)
        self.assertEqual(status, 200)
        self.assertEqual(ctype, 'image/png')
        self.assertTrue(raw.startswith(b'\x89PNG'))

        status, _, raw = self._req('/api/history', token=self.server.token)
        self.assertEqual(status, 200)
        hist = json.loads(raw.decode('utf-8'))
        self.assertEqual(hist['rows'], [])
        self.assertIn('还没有执行记录', hist['note'])

        self.assertFalse(self.server.closed_by_window.is_set())
        status, _, _ = self._req('/api/window-closed', method='POST', body={}, token=self.server.token)
        self.assertEqual(status, 200)
        self.assertTrue(self.server.closed_by_window.is_set())


if __name__ == '__main__':
    unittest.main()
