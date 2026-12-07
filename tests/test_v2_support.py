"""Offline only: current-frame event navigation and Summon Support receipts."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from PIL import Image
from daily_model import Step
from daily_vision import Screen, Token
from daily_event_navigation import (
    directory_ready, recover_entry, catalog_entry, reserve_navigation,
    failure_summary, MAX_RETURN_ATTEMPTS,
)
from daily_support import (
    support_page, support_action, support_receipt, reward_collected,
    record_settled, SUPPORT_REWARD_CHECK, SUPPORT_PET_CHECK,
)


def frame(words=(), features=()):
    image = Image.new('RGB', (960, 540), (35, 45, 55))
    tokens = [Token(t, x * 960 - 5, y * 540 - 4, 10, 8, score=.998)
              for t, x, y in words]
    s = Screen(image, tokens)
    s.template = lambda n, r, threshold=.84: s.point((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, n) if n in features else None
    s.red_dot = lambda r: False
    return s


def lobby(extra=()):
    return frame([('episode', .91, .25), ('战斗', .91, .41), ('竞技场', .91, .51),
                  ('召唤', .91, .61), ('商店', .91, .71), ('活动', .08, .46), *extra])


def support(extra=(), features=('back', 'support_pet')):
    return frame([('活动', .07, .04), ('召唤支援', .82, .28),
                  ('免费圣约召唤+20次', .82, .77), *extra], features)


def checks(reward=False, pet=False):
    return lambda s, r: (reward if r == SUPPORT_REWARD_CHECK else pet if r == SUPPORT_PET_CHECK else False)


class DirectoryTests(unittest.TestCase):
    def test_existing_activity_header(self):
        self.assertTrue(directory_ready(frame([('活动', .07, .04)])))

    def test_header_missing_requires_back_two_known_rows_and_content(self):
        s = frame([('史诗之路', .08, .40), ('召唤支援', .08, .78),
                   ('特别活动', .07, .30)], ('back',))
        self.assertTrue(directory_ready(s))
        s.tokens = [t for t in s.tokens if t.text != '特别活动']
        self.assertFalse(directory_ready(s))
        s.tokens += frame([('王宫女仆的日常', .72, .27)]).tokens
        self.assertTrue(directory_ready(s))
        s.template = lambda *a, **k: None
        self.assertFalse(directory_ready(s))

    def test_one_left_label_and_unknown_word_are_not_directory(self):
        s = frame([('召唤支援', .08, .78), ('随便一个标签', .08, .50),
                   ('特别活动', .07, .30)], ('back',))
        self.assertFalse(directory_ready(s))

    def test_modal_never_becomes_directory_or_navigation(self):
        s = frame([('活动', .07, .04), ('商店', .08, .04), ('一般', .08, .25),
                   ('取消', .42, .70)], ('back',))
        self.assertFalse(directory_ready(s))
        self.assertIsNone(recover_entry(s, Step('event', '召唤支援'), {}))
        self.assertIsNone(catalog_entry(lobby([('取消', .45, .71)]), {}))

    def test_known_initial_shop_returns_not_waits_forever(self):
        s = frame([('商店', .08, .04), ('一般', .08, .25)], ('back',))
        d = recover_entry(s, Step('event', '召唤支援'), {})
        self.assertEqual((d.kind, d.key), ('back', 'event_nav_return'))

    def test_title_alone_unknown_or_live_battle_cannot_return(self):
        for s in (frame([('商店', .08, .04)], ('back',)),
                  frame([('战斗', .08, .04), ('AUTO', .9, .1)], ('back',)),
                  frame([('未知界面', .08, .04)], ('back',))):
            self.assertIsNone(recover_entry(s, Step('event', '召唤支援'), {}))

    def test_pending_and_returning_are_owned_by_caller(self):
        s = frame([('商店', .08, .04), ('一般', .08, .25)], ('back',))
        for state in ({'pending': {'key': 'claim_support'}}, {'returning': True}):
            self.assertIsNone(recover_entry(s, Step('event', '召唤支援'), state))
        self.assertIsNone(recover_entry(s, Step('shop', '免费礼包'), {}))

    def test_return_budget_counts_dispatch_intent_not_observations(self):
        s = frame([('商店', .08, .04), ('一般', .08, .25)], ('back',))
        st = {}
        for i in range(MAX_RETURN_ATTEMPTS):
            d = recover_entry(s, Step('event', '召唤支援'), st)
            self.assertEqual(st.get('event_nav_return_attempts', 0), i)
            self.assertEqual(d.kind, 'back')
            reserve_navigation(st, d)
        self.assertEqual(recover_entry(s, Step('event', '召唤支援'), st).kind, 'wait')
        with self.assertRaises(ValueError):
            reserve_navigation(st, d)

    def test_catalog_once_then_one_fresh_lobby_retry(self):
        st = {}; s = lobby()
        self.assertIsNone(catalog_entry(s, st, retry=True))
        d = catalog_entry(s, st)
        self.assertEqual(d.key, 'event_catalog_open')
        reserve_navigation(st, d)
        d = catalog_entry(s, st, retry=True)
        self.assertEqual(d.key, 'event_catalog_retry')
        reserve_navigation(st, d)
        self.assertIsNone(catalog_entry(s, st, retry=True))
        self.assertEqual(catalog_entry(s, st).kind, 'wait')

    def test_retry_never_uses_old_lobby_or_pending_reward(self):
        self.assertIsNone(catalog_entry(frame(), {'event_catalog_attempts': 1}, retry=True))
        self.assertIsNone(catalog_entry(lobby(), {'event_catalog_attempts': 1, 'pending': {'key': 'claim_support'}}, retry=True))

    def test_summary_reports_unknown_not_absent_reward(self):
        facts = failure_summary(frame(), '召唤支援', '等待目录超时')
        self.assertFalse(facts['directory_verified'])
        self.assertIsNone(facts['known_return_page'])
        self.assertNotIn('claimed', facts)


class SupportTests(unittest.TestCase):
    def test_selection_cannot_be_inferred_from_left_menu(self):
        s = frame([('活动', .07, .04), ('召唤支援', .08, .6),
                   ('免费圣约召唤+20次', .82, .77)], ('back',))
        self.assertFalse(support_page(s))

    def test_grant_requires_full_page_and_dot(self):
        s = support(); s.red_dot = lambda r: r == (.72, .50, .86, .75)
        with patch('daily_support._check', side_effect=checks()):
            d = support_action(s, {})
        self.assertEqual(d.key, 'claim_support')
        self.assertAlmostEqual(d.target.center[1] / s.h, .683, places=4)

    def test_missing_fields_or_dot_never_means_done(self):
        with patch('daily_support._check', side_effect=checks()):
            self.assertEqual(support_action(support(), {}).kind, 'wait')
            self.assertEqual(support_action(frame([('活动', .07, .04), ('召唤支援', .82, .28)]), {}).kind, 'wait')

    def test_both_positive_checks_finish_without_grant(self):
        st = {}
        with patch('daily_support._check', side_effect=checks(True, True)):
            d = support_action(support(), st)
        self.assertEqual(d.kind, 'done')
        self.assertTrue(st['support_reward_verified'])

    def test_already_collected_plus_20_checks_pet_separately(self):
        s = support(); s.red_dot = lambda r: r == (.648, .80, .75, .87)
        with patch('daily_support._check', side_effect=checks(True, False)):
            self.assertEqual(support_action(s, {}).key, 'pet')

    def test_pending_reward_cannot_regrant(self):
        s = support(); s.red_dot = lambda r: True
        self.assertEqual(support_action(s, {'pending': {'key': 'claim_support'}}).kind, 'wait')

    def test_settled_receipt_then_stale_dot_never_regrants(self):
        st = {}; record_settled(st, 'claim_support')
        s = support(); s.red_dot = lambda r: True
        with patch('daily_support._check', side_effect=checks()):
            d = support_action(s, st)
        self.assertEqual(d.kind, 'wait')
        self.assertNotEqual(d.key, 'claim_support')

    def test_no_red_dot_is_not_receipt(self):
        with patch('daily_support._check', side_effect=checks()):
            d = support_receipt(support(), {'key': 'claim_support'}, {})
        self.assertEqual(d.kind, 'wait')

    def test_positive_current_page_check_resolves_original_only(self):
        with patch('daily_support._check', side_effect=checks(True, False)):
            d = support_receipt(support(), {'key': 'claim_support', 'item': '召唤支援'}, {})
            other = support_receipt(support(), {'key': 'pet', 'item': '召唤支援'}, {})
        self.assertEqual(d.kind, 'settled')
        self.assertEqual(other.kind, 'wait')

    def test_green_check_on_wrong_page_cannot_resolve(self):
        s = support(); s.tokens = [t for t in s.tokens if t.text != '召唤支援']
        with patch('daily_support._check', return_value=True):
            self.assertFalse(reward_collected(s))
            self.assertEqual(support_receipt(s, {'key': 'claim_support'}, {}).kind, 'wait')

    def test_observed_reward_receipt_closes_front_only(self):
        s = frame([('获得奖励', .5, .23), ('已获得奖励。', .5, .33), ('点击关闭', .5, .75)])
        d = support_receipt(s, {'key': 'claim_support'}, {})
        self.assertEqual(d.kind, 'settle_close')
        self.assertAlmostEqual(d.target.center[1] / s.h, .75)
        self.assertEqual(d.key, '')

    def test_named_plus20_receipt_compatible(self):
        s = frame([('获得奖励', .5, .23), ('免费圣约召唤+20次', .5, .45), ('点击关闭', .5, .75)])
        self.assertEqual(support_receipt(s, {'key': 'claim_support'}, {}).kind, 'settle_close')
        self.assertEqual(support_receipt(s, {'key': 'pet'}, {}).kind, 'wait')

    def test_incomplete_or_duplicate_close_receipt_waits(self):
        s = frame([('获得奖励', .5, .23), ('点击关闭', .5, .75)])
        self.assertEqual(support_receipt(s, {'key': 'claim_support'}, {}).kind, 'wait')
        s = frame([('获得奖励', .5, .23), ('已获得奖励。', .5, .33),
                   ('点击关闭', .5, .75), ('点击关闭', .6, .78)])
        self.assertEqual(support_receipt(s, {'key': 'claim_support'}, {}).kind, 'wait')

    def test_purchase_modal_precedes_underlying_reward_check(self):
        s = support([('取消', .4, .72), ('购买', .6, .72)])
        with patch('daily_support._check', return_value=True):
            self.assertEqual(support_receipt(s, {'key': 'claim_support'}, {}).kind, 'block')
            self.assertFalse(reward_collected(s))

    def test_foreign_intent_cannot_be_resolved(self):
        for p in ({'key': 'draw'}, {'key': 'claim_support', 'item': '其它活动'}):
            self.assertEqual(support_receipt(support(), p, {}).kind, 'block')



class SourceIntegrationTests(unittest.TestCase):
    def test_inspector_recovers_known_shop_for_support(self):
        from daily_worker import inspect
        from daily_model import profile
        s = frame([('商店', .08, .04), ('一般', .08, .25)], ('back',))
        self.assertEqual(inspect(s, Step('event', '召唤支援'), profile(), {}).key, 'event_nav_return')

    def test_current_events_use_positive_receipt_not_no_red_dot(self):
        from daily_worker import inspect
        from daily_model import profile
        s = support([('剩余20天10小时45分', .88, .05)])
        with patch('daily_support._check', side_effect=checks()):
            d = inspect(s, Step('event', '召唤支援'), profile(), {})
            p = inspect(s, Step('event', '召唤支援'), profile(), {'pending': {'key': 'claim_support'}})
        self.assertEqual((d.kind, p.kind), ('wait', 'wait'))
        with patch('daily_support._check', side_effect=checks(True, True)):
            self.assertEqual(inspect(s, Step('event', '召唤支援'), profile(), {}).kind, 'done')

    def test_current_inspector_modal_guard_precedes_recovery(self):
        from daily_worker import inspect
        from daily_model import profile
        s = frame([('商店', .08, .04), ('一般', .08, .25), ('取消', .4, .72)], ('back',))
        self.assertEqual(inspect(s, Step('event', '召唤支援'), profile(), {}).kind, 'block')

    def test_failure_summary_contains_current_ocr_not_just_status(self):
        s = frame([('加载中', .5, .5)])
        facts = failure_summary(s, '召唤支援', '等待目录超时')
        self.assertEqual(facts['words'][0]['text'], '加载中')
        self.assertEqual(len(facts['words'][0]['box']), 4)

class PrivateDirectoryReplay(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('EPIC7_EVENT_DIRECTORY_FIXTURES'),
                         'private directory images not configured; no live validation implied')
    def test_saved_directories_with_production_ocr(self):
        from rapidocr_onnxruntime import RapidOCR
        ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=2)
        from daily_events import events
        for raw in os.environ['EPIC7_EVENT_DIRECTORY_FIXTURES'].split(os.pathsep):
            path = Path(raw)
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file())
                s = Screen.read(Image.open(path), ocr)
                self.assertTrue(directory_ready(s))
                self.assertIsNone(recover_entry(s, Step('event', '召唤支援'), {}))
                d = events(s, Step('event', '召唤支援'), {})
                self.assertEqual((d.kind, d.key), ('tap', 'event_tab'))
                # Drop only the OCR header in memory. Pixels remain untouched.
                s.tokens = [t for t in s.tokens if t.text != '活动']
                self.assertTrue(directory_ready(s))
                d = events(s, Step('event', '召唤支援'), {})
                self.assertEqual((d.kind, d.key), ('tap', 'event_tab'))


if __name__ == '__main__':
    unittest.main()
