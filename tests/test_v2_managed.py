import unittest
from unittest.mock import patch
from daily_managed import plan,receipt
from daily_model import Step,profile
from daily_worker import inspect
from test_v2_daily import frame

BASE = dict(category='讨伐',kind='双足飞龙',level='地狱级',count=20)
GLYPHS=('managed_energy','managed_leaf','managed_plus','managed_minus')
def cfg(**opts):return profile({'rows':[dict(BASE,count=opts.pop('count',20))],'leaf':opts.pop('leaf',True),**opts})
def quote(n=20,budget='5/75',energy=160,leaves=3,stock=232,leaf_stock=100,features=GLYPHS):
    return frame([('托管战斗设置',.35,.21),('货币说明',.46,.3),('讨伐双足飞龙',.315,.53),('讨伐地狱级',.31,.48),('预计使用生命之叶',.49,.525),
        ('优先使用持有的行动力',.53,.446),('20',.662,.37),(str(energy),.568,.715),(str(leaves),.655,.715),
        (str(stock),.689,.102),(str(leaf_stock),.747,.105),(budget,.605,.58),('开始',.50,.87),
        (f'预计完成：约{n}次·预计时长：约0小时28分钟',.60,.773)],features)

class ManagedTests(unittest.TestCase):
    @patch('daily_managed.use_energy_first',return_value=True)
    def test_exact_twenty_after_two_quote_frames(self,_):
        s=quote();c=cfg();st={};r=c['rows'][0]
        self.assertEqual(plan(s,r,st,c).kind,'wait')
        result=plan(s,r,st,c)
        self.assertEqual(result.key,'managed_start')
        self.assertEqual(st['managed_quote'],{'count':20,'energy':160,'leaf':3,'expected_seconds':1680})
    @patch('daily_managed.use_energy_first',return_value=True)
    def test_default_missing_leaf_permission_refuses(self,_):
        c=cfg(leaf=False)
        self.assertIn('未勾选',plan(quote(),c['rows'][0],{},c).reason)
    @patch('daily_managed.use_energy_first',return_value=True)
    def test_no_extra_leaf_when_energy_covers(self,_):
        c=cfg()
        self.assertEqual(plan(quote(stock=402),c['rows'][0],{},c).kind,'skip')
    @patch('daily_managed.use_energy_first',return_value=True)
    def test_zero_leaf_and_no_currency_misread(self,_):
        c=cfg(count=4,leaf=False);r=c['rows'][0];st={}
        self.assertEqual(plan(quote(4,'1/75',80,0),r,st,c).kind,'wait')
        self.assertEqual(plan(quote(4,'1/75',80,0),r,st,c).key,'managed_start')
        self.assertEqual(plan(quote(4,'1/75',80,0,features=()),r,{},c).kind,'wait')
    @patch('daily_managed.use_energy_first',return_value=True)
    def test_no_rounded_or_unreachable_batches(self,_):
        c=cfg(count=3)
        self.assertEqual(plan(quote(4,'1/75',80,0),c['rows'][0],{},c).kind,'skip')
        c=cfg(count=19);r=c['rows'][0];st={}
        self.assertEqual(plan(quote(16,'4/75'),r,st,c).key,'managed_adjust')
        self.assertEqual(plan(quote(20,'5/75'),r,st,c).kind,'skip')
        c=cfg(count=99999)
        self.assertEqual(plan(quote(300,'75/75'),c['rows'][0],{},c).kind,'skip')
    def test_only_current_order_confirmed_and_no_automatic_interrupt(self):
        p={'quote':{'count':20},'confirmed':False}
        s=frame([('托管战斗设置',.35,.21),('是否开始托管战斗？',.5,.45),('确认',.584,.64),('取消',.418,.64)])
        self.assertEqual(receipt(s,p,{},BASE).kind,'confirm')
        self.assertEqual(receipt(s,dict(p,confirmed=True),{},BASE).kind,'wait')
        s=frame([('托管战斗',.5,.1),('讨伐地狱级',.5,.18),('战斗进度：20/20',.5,.354),('中断',.5,.869)])
        self.assertEqual(receipt(s,p,{},BASE).kind,'wait')
        s=frame([('托管战斗',.5,.1),('讨伐地狱级',.5,.18),('战斗进度：0/200',.5,.354),('中断',.5,.869)])
        self.assertEqual(receipt(s,p,{},BASE).kind,'block')
    def test_terminal_prepares_one_settlement_only(self):
        p={'quote':{'count':20},'confirmed':True};st={}
        s=frame([('托管战斗',.5,.096),('讨伐地狱级',.5,.18),('战斗进度：20/20',.5,.354),('结算',.50,.87)])
        self.assertEqual(receipt(s,p,st,BASE).kind,'managed_settlement')
        p['settlement_sent']=True
        self.assertEqual(receipt(s,p,st,BASE).kind,'wait')
        clean=frame([('Episode',.92,.25),('战斗',.94,.45),('竞技场',.94,.55),('商店',.94,.72)])
        self.assertEqual(receipt(clean,p,st,BASE).kind,'wait')
        self.assertEqual(receipt(clean,p,st,BASE).kind,'managed_complete')
    def test_external_confirmation_is_never_accepted(self):
        p=cfg();s=frame([('托管战斗设置',.35,.21),('货币说明',.46,.3),('是否开始托管战斗？',.5,.45),('确认',.584,.64),('取消',.418,.64)])
        self.assertEqual(inspect(s,Step('farm','',0),p,{}).kind,'skip')
    def test_normal_and_quick_never_triggered(self):
        s=frame([('准备战斗',.08,.046),('可获得的奖励',.80,.265),('讨伐双足飞龙',.774,.126),('讨伐地狱级',.77,.18),
                 ('托管战斗',.514,.804),('快速战斗',.883,.918),('战斗开始',.95,.92)])
        c=cfg();step=Step('farm','',0)
        self.assertEqual(inspect(s,step,c,{}).key,'managed_open')
        s.tokens=[t for t in s.tokens if t.text!='托管战斗']
        self.assertEqual(inspect(s,step,c,{}).kind,'wait')
    def test_exact_award_over_capacity_words_only_for_own_settlement(self):
        s=frame([('结算完毕',.5,.168),('托管战斗结算完毕，已发放道具。',.5,.275),
                 ('装备道具将直接发放至背包，可前往背包内查看。',.5,.308),
                 ('点击关闭',.50,.793),('装备背包已满',.37,.50)])
        v=cfg();step=Step('farm','',0)
        self.assertEqual(inspect(s,step,v,{}).kind,'block')
        p={'key':'managed_start','settlement_sent':True,'quote':{'count':20}}
        ack=inspect(s,step,v,{'pending':p})
        self.assertEqual(ack.kind,'managed_award_ack')
        self.assertAlmostEqual(ack.target.center[1]/s.h,.837,places=2)
        self.assertEqual(inspect(s,step,v,{'pending':dict(p,award_ack_sent=True)}).kind,'wait')
    def test_guide_footer_prefix_after_purchase(self):
        s=frame([('欧勒毕斯指南',.117,.11),('×点击关闭',.50,.966)])
        d=inspect(s,Step('event','史诗之路'),cfg(),{'returning':True})
        self.assertEqual(d.kind,'tap')
        self.assertIn('指南底栏',d.reason)
    def test_epic_reward_front_layer_does_not_click_task_footer(self):
        s=frame([('获得奖励',.5,.233),('已获得奖励。',.5,.337),
                 ('点击关闭',.5,.734),('×点击关闭',.5,.958)])
        q=inspect(s,Step('event','史诗之路'),cfg(),{'pending':{'key':'claim'}})
        self.assertEqual(q.kind,'settle_close')
        self.assertLess(q.target.center[1]/s.h,.81)
    def test_click_to_close_is_actual_reward_not_a_new_intent(self):
        s=frame([('获得奖励',.5,.233),('已获得奖励。',.50,.337),('点击关闭',.5,.735),('查看详情',.84,.903)])
        self.assertEqual(inspect(s,Step('event','召唤支援'),profile(),{'pending':{'key':'claim_support'}}).kind,'settle_close')
