import unittest
from unittest.mock import patch
from daily_model import CLEAR_ENERGY,DEFAULT_ROW,URGENT,Step,itinerary,profile
from daily_worker import inspect
import daily_urgent as urgent
from test_v2_daily import frame

def row(n=5,level='上级难度'):
    return {'category':URGENT,'kind':URGENT,'level':level,'count':n}

def prep(n=5,stock=200,level='上级难度',cost=None):
    name='上级' if level=='上级难度' else '一般'
    cost=cost if cost is not None else urgent.DIFFICULTIES[level][1]
    return frame([('准备战斗',.080,.050),('限时3天',.050,.128),('剩余5天',.075,.13),('活动1队',.075,.145),
      (URGENT,.78,.12),('紧急任务'+name,.79,.19),('可获得的奖励',.82,.64),
      (f'{n}/5',.763,.829),('一天可完成5次。',.886,.825),(f'{stock}/315',.50,.045),
      (f'{cost}/{stock}',.788,.923),('战斗开始',.887,.921),('托管战斗',.52,.803)])

def active(level='上级难度',**extras):
    return {'urgent_detail':{'level':level,'quota':5},**extras}

STEP=Step('urgent','',0)
class UrgentTests(unittest.TestCase):
    def test_queue_valid_in_both_workspaces_and_off_by_default(self):
        self.assertNotEqual(profile()['rows'][0]['category'],URGENT)
        cfg=profile({'rows':[DEFAULT_ROW,row(2),row(3,'一般难度')]})
        self.assertFalse(cfg['urgent_ordinary'])
        for mode in ('farm','daily'):
            self.assertEqual([(x.op,x.row) for x in itinerary(mode,cfg) if x.op in ('farm','urgent')],[('farm',0),('urgent',1),('urgent',2)])

    def test_validation_rejects_clear_single_or_aggregate_over_five(self):
        for rows in ([row(CLEAR_ENERGY)],[row(6)],[row(True)],[row(2),row(4,'一般难度')]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):
                profile({'rows':rows})

    def test_zero_remaining_in_catalog_never_enters(self):
        cfg=profile({'rows':[row()]})
        s=frame([('战斗',.07,.05),('赛季',.23,.15),('活动',.37,.15),(URGENT,.13,.28),('每日可入场次数',.09,.84),('0/5',.10,.88)])
        d=inspect(s,STEP,cfg,{})
        self.assertEqual(d.kind,'skip')
        self.assertIn('0/5',d.reason)

    def test_exact_native_quota_and_base_fee_required_before_navigation(self):
        cfg=profile({'rows':[row()]})
        self.assertEqual(urgent.quote_from_prep(prep(3,200),row()),dict(before=3,stock=200,cost=30,level='上级难度'))
        self.assertEqual(inspect(prep(3,200),STEP,cfg,active()).key,'managed_open')
        badfee=inspect(prep(cost=50),STEP,cfg,active())
        self.assertEqual(badfee.kind,'wait')
        self.assertEqual(inspect(prep(level='一般难度'),STEP,cfg,active()).kind,'back')
        self.assertEqual(inspect(prep(),STEP,cfg,{}).kind,'back')

    def test_spend_limited_by_current_stock_net_quota_shared_budget(self):
        self.assertEqual(urgent.ceiling(dict(before=3,stock=72,cost=30),row(),dict(urgent_total_done=4)),1)
        self.assertEqual(urgent.ceiling(dict(before=4,stock=200,cost=30),row(),dict(urgent_expect_at_most=3)),-1)
        cfg=profile({'rows':[row()]})
        d=inspect(prep(n=4,stock=200),STEP,cfg,active(urgent_expect_at_most=3))
        self.assertEqual(d.kind,'wait')
        out=inspect(prep(n=2,stock=28),STEP,cfg,active())
        self.assertEqual(out.kind,'skip')

    def test_opt_in_is_required_to_use_ordinary_battle(self):
        cfg=profile({'rows':[row()]})
        self.assertEqual(inspect(prep(),STEP,cfg,active(urgent_manual_fallback=True)).kind,'skip')
        cfg['urgent_ordinary']=True
        self.assertEqual(inspect(prep(),STEP,cfg,active(urgent_manual_fallback=True)).key,'urgent_entry')
        self.assertEqual(inspect(prep(0),STEP,cfg,active(urgent_manual_fallback=True)).kind,'skip')
        self.assertEqual(inspect(prep(stock=29),STEP,cfg,active(urgent_manual_fallback=True)).kind,'skip')

    def test_unverified_precharge_does_not_start(self):
        s=frame([('2/2',.58,.58),('预计完成:约5次·预计时长:约5分钟',.50,.775),('点击关闭',.50,.965)])
        st={'urgent_entry_quote':dict(before=5,stock=200,cost=30,level='上级难度')}
        with patch('daily_urgent.m.stage_id',return_value=True), patch('daily_urgent.m.use_energy_first',return_value=True), patch('daily_urgent.m.amount',side_effect=[160,0,160,0,150,1]):
            d=urgent.managed_plan(s,row(),{},st);self.assertEqual(d.kind,'skip');self.assertIn('预扣 160',d.reason)
            self.assertNotEqual(urgent.managed_plan(s,row(),{'urgent_ordinary':True},st).key,'managed_start')
            d=urgent.managed_plan(s,row(),{},st);self.assertEqual(d.kind,'skip');self.assertIn('生命之叶',d.reason)

    def test_receipt_needs_exact_stage_fee_and_never_replays(self):
        p=dict(key='urgent_entry',urgent={'level':'上级难度','cost':30,'before':5})
        result=frame([('战斗结果',.43,.30),('胜利',.50,.40),('确认',.87,.92)])
        self.assertEqual(urgent.receipt(result,p,{},row()).kind,'wait')
        self.assertEqual(urgent.receipt(result,{**p,'saw_battle':True},{},row()).kind,'settle_battle')
        self.assertEqual(urgent.receipt(result,p,{},row(level='一般难度')).kind,'block')
