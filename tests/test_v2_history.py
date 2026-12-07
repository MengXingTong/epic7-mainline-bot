import tempfile,unittest
from pathlib import Path
from daily_model import profile,itinerary
from task_history import Audit,Store,key_for,prediction,caption

class FakeClock:
    def __init__(self):self.t=100.
    def __call__(self):return self.t
    def advance(self,seconds):self.t+=seconds

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name);self.clock=FakeClock();self.store=Store(self.home)
    def add(self,run,key,seconds,status='complete',units=1,uid='step:0'):
        a=Audit(self.store,run,self.clock,self.clock)
        a.begin(uid,key,key);self.clock.advance(seconds);a.finish(uid,status,units)
    def test_cold_queries_are_empty_and_read_only(self):
        p=prediction(profile(),self.store.samples())
        self.assertEqual(p['known'],0);self.assertTrue(p['missing'])
        self.assertIn('尚无',caption(p));self.assertFalse(self.store.path.exists())
    def test_pause_attention_not_counted_as_active(self):
        a=Audit(self.store,'one',self.clock,self.clock);a.begin('step:1','event/完成记录','签到')
        self.clock.advance(10);a.set_mode('paused');self.clock.advance(40)
        a.set_mode('attention');self.clock.advance(5);a.set_mode('run');self.clock.advance(3)
        a.finish('step:1','complete',1)
        self.assertEqual(self.store.recent()[0][3:5],(13,58))
    def test_restart_reuses_completed_dungeon_and_updates_quantity(self):
        cfg=profile();key,n=key_for(next(x for x in itinerary('daily',cfg) if x.op=='farm'),cfg)
        self.add('farm-run',key,120,units=4)
        store=Store(self.home);self.assertEqual(store.samples()[key],[30])
        self.assertEqual(prediction(cfg,store.samples())['seconds'],30)
        cfg['rows'][0]['count']=7;self.assertEqual(prediction(cfg,store.samples())['seconds'],210)
        cfg['rows'][0]['level']='地狱级';self.assertEqual(prediction(cfg,store.samples())['known'],0)
    def test_reordered_and_repeated_rows_never_lost(self):
        cfg=profile();one=cfg['rows'][0];two={**one,'kind':'魔像','count':2};cfg['rows']=[two,one,{**two,'count':3}]
        self.add('one','farm/托管/讨伐/双足飞龙/中级',11);self.add('two','farm/托管/讨伐/魔像/中级',20)
        p=prediction(cfg,self.store.samples());self.assertEqual((p['seconds'],p['known']), (111,3))
    def test_checkbox_changes_totals_and_unperformed_arena_never_estimated(self):
        self.add('no-ticket','npc/竞技场 NPC',20,'checked',1);c=profile()
        a=prediction(c,self.store.samples());c['npc']=True;b=prediction(c,self.store.samples())
        self.assertEqual(a['total']+1,b['total']);self.assertEqual(b['known'],0)
        self.add('actual','npc/竞技场 NPC',114);self.assertEqual(prediction(c,self.store.samples())['seconds'],114)
    def test_no_credit_for_failure_interruption_skip_or_zero_units(self):
        k='farm/托管/讨伐/双足飞龙/中级'
        for s in ('failed','stopped','skipped','partial','running'):self.add(s,k,10000,s,3)
        self.add('zero',k,900,'complete',0);self.add('good',k,60,'complete',2)
        self.assertEqual(self.store.samples()[k],[30]);self.assertGreater(len(self.store.recent()),1)
    def test_crashed_process_does_not_create_runtime_from_downtime(self):
        a=Audit(self.store,'original',self.clock,self.clock);a.begin('step:0','shop/免费礼包','礼包')
        self.clock.advance(86400);self.assertEqual(self.store.samples(),{})
        b=Audit(self.store,'original',self.clock,self.clock);b.begin('step:0','shop/免费礼包','礼包')
        b.finish('step:0','complete',1)
        self.assertEqual(self.store.samples(),{});self.assertEqual(self.store.recent()[0][2:5],('stopped',None,None))
    def test_checks_stay_separate_and_estimate_declares_them(self):
        self.add('check','event/完成记录',7,'checked');s=self.store.samples()
        self.assertNotIn('event/完成记录',s);p=prediction(profile(),s)
        self.assertEqual((p['known'],p['checks'],p['seconds']),(1,1,7));self.assertIn('仅有检查',caption(p))
        self.add('claimed','event/完成记录',14);p=prediction(profile(),self.store.samples())
        self.assertEqual((p['checks'],p['seconds']),(0,14))
    def test_median_and_legacy_top_level_not_sampled(self):
        for i,n in enumerate((10,20,999)):self.add(str(i),'event/完成记录',n)
        self.add('legacy','mode/mainline',26,uid='run')
        self.assertEqual(prediction(profile(),self.store.samples())['seconds'],20);self.assertNotIn('mode/mainline',self.store.samples())
    def test_one_completion_cannot_be_rewritten_by_duplicate_finish(self):
        self.add('same','shop/免费礼包',12);self.add('same','shop/免费礼包',96)
        self.assertEqual(self.store.samples()['shop/免费礼包'],[12])
