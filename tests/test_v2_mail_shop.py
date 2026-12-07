import tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from test_v2_daily import frame
from daily_model import profile,Step,itinerary
from daily_farm import farm
from daily_energy import Mail,remaining,total_cost,choose_subset,eligible,replenish,unit_cost,balance
import secret_shop as shop

def lobby():
    return frame([('EPISODE',.91,.25),('战斗',.92,.45),('召唤',.92,.63),('商店',.92,.73),
                  ('秘密商店',.05,.481),('行动力70/255',.638,.048),('邮箱',.879,.048)])

def inbox(*rows,energy=70,mixed=False,other=True):
    out=[('邮箱',.35,.12),('普通',.2,.20),('全部领取',.84,.20),('行动力'+str(energy)+'/255',.640,.048)]
    for y,title,n in rows:
        out += [(title,.28,y),('附件：1件',.41,y),('行动力×'+str(n),.59,y),('领取',.86,y)]
        if mixed:out += [('金币',.66,y+.022)]
    if other:out += [('未分类礼包',.32,.77),('领取',.86,.77)]
    return frame(out)

def storefront(entries=(),gold=1000000,gem=100,fee=3,other='一只怪物',paused=False):
    words=[('秘密商店',.09,.05),('商店等级',.17,.17),('刷新',.124,.832),('下次刷新剩余48分',.14,.788),
           ('金币'+str(gold),.62,.048),('天空石'+str(gem),.75,.05),('天空石'+str(fee),.157,.87),
           (other,.50,.24),('购买',.91,.24),('没有更多商品',.72,.91)]
    for name,qty,price,y,kind in entries:
        words.append((name if qty is None else name+'×'+str(qty),.52,y))
        words.append((('天空石' if kind=='gem' else '金币')+str(price),.87,y+.017))
        words.append(('已售出' if kind=='sold' else '购买',.91,y+.037))
    if paused:words.append(('取消',.40,.72))
    return frame(words)

class Simulation:
    def __init__(self,frames,permission=False):
        self.frames=list(frames);self.taps=[];self.moves=[]
        self.snap=object();self.screen=None
        self.tr=SimpleNamespace(_fresh=lambda *_:True)
        self.control=SimpleNamespace(approval=None,status=lambda *_,**__:None)
        self.control.attention=lambda note:setattr(self.control,'attention_approval',note.code if permission else None)
    def read(self):
        if self.frames:self.screen=self.frames.pop(0)
        if self.screen is None:raise AssertionError('模拟画面耗尽')
        return self.screen
    def until(self,fn):
        for _ in range(4):
            s=self.read();r=fn(s)
            if r is not None:return r,s
        return None,self.screen
    def tap(self,t):self.taps.append(t.text)
    def scroll(self,p):self.moves.append(p)
    def lobby(self):return True

class MailBudgetTest(unittest.TestCase):
    def test_old_config_defaults_off_preserves_arena(self):
        cfg=profile({'arena_energy':True})
        self.assertFalse(cfg['mail_energy']);self.assertFalse(cfg['leaf'])
        self.assertIn('购买竞技场商店体力',[s.name for s in itinerary('daily',cfg)])
        with self.assertRaises(ValueError):profile({'mail_energy':'true'})
    def test_remaining_only_energy(self):
        rows=[dict(category='讨伐',level='地狱级',count=20),dict(category='讨伐',level='异界',count=5),
              dict(category='异界之隙',level='地狱级',count=6),dict(category='精灵祭坛',level='地狱级',count=2)]
        work=remaining(rows,0,18)
        self.assertEqual([(i,n) for i,_,n in work],[(0,2),(3,2)])
        self.assertEqual(total_cost(work,{0:20,3:24}),88)
        self.assertIsNone(total_cost(work,{0:20,3:None}))
        self.assertEqual(total_cost(work,{0:20,3:0}),40)
        self.assertEqual([i for i,*_ in remaining(rows,0,adopt=True)],[3])
    def test_select_minimum_number_or_excess(self):
        rows=[Mail('a',40),Mail('b',20),Mail('c',75),Mail('d',17),Mail('e',60)]
        self.assertEqual([m.fingerprint for m in choose_subset(rows,60)],['e'])
        self.assertEqual([m.fingerprint for m in choose_subset(rows,74)],['c'])
        self.assertEqual([m.fingerprint for m in choose_subset(rows,77)],['d','e'])
        self.assertEqual(choose_subset(rows,999),[])
        self.assertEqual(choose_subset(rows,0),[])
    def test_require_unique_pure_attachments_no_bulk(self):
        self.assertEqual([m.amount for m in eligible(inbox((.38,'纯体力甲',80)))],[80])
        self.assertEqual(eligible(inbox((.38,'混合活动',80),mixed=True)),[])
        self.assertEqual(eligible(inbox((.34,'同一活动',80),(.53,'同一活动',80))),[])
        self.assertEqual(eligible(frame([('邮箱',.42,.12),('全部领取',.85,.2),('行动力领取',.53,.43)])),[])
    def test_native_stamina_icon_with_stamina_subject_and_one_amount(self):
        s=inbox(other=False)
        row=frame([('[签到]每日行动力奖励',.31,.40),('40',.654,.413),('领取',.86,.40)])
        s.tokens.extend(row.tokens)
        s.template=lambda n,r,threshold=.92:s.point(.601,.407,n) if n=='energy' else None
        self.assertEqual([m.amount for m in eligible(s)],[40])
        s.tokens.extend(frame([('20',.72,.42)]).tokens)
        self.assertFalse(eligible(s))
    def test_single_claim_verified_and_stops_without_second(self):
        start=lobby()
        mail1=inbox((.38,'活动体力',40),(.55,'额外体力',80))
        new=inbox((.55,'额外体力',80),energy=110)
        post=lobby();post.tokens=[t for t in post.tokens if not t.text.startswith('行动力')]
        post.tokens += frame([('行动力110/255',.638,.048)]).tokens
        v=Simulation([start,mail1,mail1,mail1,mail1,mail1,mail1,new,post]);st={};events=[]
        result=replenish(v,110,70,st,lambda:events.append('pending' if st.get('pending') else 'done'))
        self.assertEqual(v.taps,['邮箱','领取'])
        self.assertEqual(events,['pending','done']);self.assertNotIn('pending',st)
        self.assertIn('实际到账 40',result)
    def test_uncertain_claim_does_not_retry_on_resume(self):
        start=lobby();mail=inbox((.38,'活动体力',40));v=Simulation([start,mail,mail,mail,mail,mail]);st={}
        self.assertIn('不补发',replenish(v,110,70,st,lambda:None))
        self.assertTrue(st['pending'])
        self.assertIn('不重复领取',replenish(v,110,70,st,lambda:None))
        self.assertEqual(v.taps,['邮箱','领取'])
    def test_no_deficit_does_not_open_inbox(self):
        v=Simulation([lobby()])
        self.assertIn('已停止',replenish(v,70,70,{},lambda:None))
        self.assertFalse(v.taps)
    def test_real_currency_label_and_actual_unit(self):
        row=profile()['rows'][0]
        fs=frame([('托管战斗设置',.37,.211),('货币说明',.472,.300),('双足飞龙',.30,.49),('讨伐中级',.31,.52),('行动力20',.65,.37)])
        self.assertEqual(unit_cost(fs,row),20)
        wrong=frame([('托管战斗设置',.37,.211),('货币说明',.472,.300),('双足飞龙',.30,.49),('讨伐中级',.31,.52),('光谱核心20',.65,.37)])
        self.assertIsNone(unit_cost(wrong,row))
        self.assertEqual(balance(lobby()),70)

class ShopTest(unittest.TestCase):
    def test_aliases_and_amount_currency_binding(self):
        s=storefront([('誓约书签',5,184000,.35,'gold'),('神秘奖牌',50,280000,.52,'gem'),('企鹅',2,123,.65,'gold')])
        first,second=shop.items(s)
        self.assertEqual(first.identity,('圣约书签',5,184000));self.assertTrue(first.button)
        self.assertEqual(second.identity,('神秘书签',50,None))
        self.assertIsNone(second.button)
    def test_scan_across_pages_without_double_count_when_quantity_changes(self):
        corner=storefront([('圣约书签',None,184000,.75,'gold')])
        top=storefront([('圣约书签',5,184000,.75,'gold')])
        bottom=storefront([('圣约书签',5,184000,.29,'gold'),('神秘奖牌',50,280000,.63,'gold')])
        v=Simulation([corner,corner,top,bottom,bottom])
        bag,rows,full=shop.scan(v)
        self.assertTrue(full)
        self.assertEqual(bag,{('圣约书签',5,184000):1,('神秘书签',50,280000):1})
        st={};shop.add_page(st,bag)
        self.assertIn('神秘书签 1 次商品出现，50 个',shop.status_text(st))
        self.assertIn(shop.DOWN,v.moves);self.assertIn(shop.UP,v.moves)
    def test_ignored_scroll_never_asserts_a_complete_shelf(self):
        s=storefront();s.tokens=[t for t in s.tokens if t.text!='没有更多商品']
        v=Simulation([s])
        self.assertFalse(shop.scan(v)[2])
        self.assertIn(shop.DOWN,v.moves)
    def test_zero_refresh_or_generic_continue_never_spends(self):
        s=storefront();v=Simulation([s]);st={}
        self.assertIsNone(shop.run_refresh(v,0,st,lambda:None))
        self.assertEqual(v.taps,[]);self.assertEqual(st['pages'],1)
        self.assertIn('没有获得',shop.run_refresh(v,1,{},lambda:None))
        self.assertEqual(v.taps,[])
    def test_confirmed_exact_spend_and_independent_page(self):
        base=storefront()
        paid=storefront([('圣约书签',5,184000,.7,'gold')],gem=97)
        v=Simulation([base,base,base,base,base,base,base,paid,paid,paid,paid,paid],permission=True);st={}
        self.assertIsNone(shop.run_refresh(v,1,st,lambda:None))
        self.assertEqual(v.taps,['刷新'])
        self.assertEqual(st['refreshed'],1);self.assertEqual(st['pages'],2)
        self.assertEqual(st['tally']['圣约书签']['qty'],5)
    def test_changed_cost_and_pending_do_not_resend(self):
        s=storefront();bad=storefront(fee=4)
        v=Simulation([s,s,s,s,s,s,bad],permission=True)
        self.assertIn('单价',shop.run_refresh(v,1,{},lambda:None))
        self.assertEqual(v.taps,[])
        self.assertIn('不重新',shop.run_refresh(v,1,{'pending':{} or {'fee':3}},lambda:None))
    def test_daily_red_dot_gate_and_no_gold_purchase(self):
        s=lobby();s.red_dot=lambda _:False
        v=Simulation([s]);self.assertIn('没有核实到红点',shop.daily(v,{},lambda:None))
        self.assertEqual(v.taps,[])
        s=lobby();s.red_dot=lambda _:True
        f=storefront([('圣约书签',5,184000,.63,'gold')],gold=10)
        v=Simulation([s,f]);out=shop.daily(v,{},lambda:None)
        self.assertIn('金币不足',out);self.assertEqual(v.taps,['秘密商店'])
    def test_daily_gold_purchase_removes_only_named_item(self):
        s=lobby();s.red_dot=lambda _:True
        book=storefront([('圣约书签',5,184000,.65,'gold')])
        after=storefront([('圣约书签',5,184000,.65,'sold')],gold=816000)
        v=Simulation([s,book,book,book,book,book,book,after]);st={}
        out=shop.daily(v,st,lambda:None)
        self.assertIn('已用金币买到 圣约书签 5 个',out)
        self.assertEqual(v.taps,['秘密商店','购买'])
        self.assertNotIn('pending',st)
    def test_reject_explicit_sky_stone_on_confirmation(self):
        s=frame([('圣约书签×5',.5,.30),('天空石184000',.55,.53),('取消',.37,.70),('购买',.60,.70)])
        self.assertIsNone(shop.matching_confirm(s,shop.GOLD,184000,title=shop.BOOKS,qty=5))
    def test_no_paid_reset_when_fee_unknown_or_balance_too_low(self):
        got=shop.run_refresh(Simulation([storefront(gem=1)]),2,{},lambda:None)
        self.assertIn('没有刷新',got)
        f=storefront();f.tokens=[t for t in f.tokens if t.text!='天空石3']
        self.assertIn('未刷新',shop.run_refresh(Simulation([f]),1,{},lambda:None))

class AltarVision(unittest.TestCase):
    def stage(self):
        cfg=profile();cfg['rows'][0].update(category='精灵祭坛',kind='火',level='中级')
        return cfg,Step('farm','火焰',0)
    def test_uses_text_when_positions_shuffle(self):
        cfg,step=self.stage()
        for a,b in ((.27,.75),(.75,.27)):
            f=frame([('可进入的祭坛',.89,.15),('精灵祭坛',.08,.23),('寒气精灵祭坛',.88,a),
                     ('火焰精灵祭坛',.88,b),('额外奖励',.66,.23)])
            d=farm(f,step,cfg,{})
            self.assertEqual(d.key,'select_kind');self.assertAlmostEqual(d.target.center[1]/f.h,b)
    def test_bounded_crop_succeeds_after_whole_frame_label_has_hint_noise(self):
        cfg,step=self.stage()
        f=frame([('可进入的祭坛',.89,.15),('精灵祭坛',.08,.23),('奖励提高火焰精灵祭坛',.88,.71),('限时提示',.88,.59)])
        def crop(bits):
            self.assertLessEqual(bits.shape[1],960//2)
            return [([(20,120),(80,120),(80,142),(20,142)],'火焰精灵祭坛',.99)],None
        f.native=(None,None,crop)
        d=farm(f,step,cfg,{})
        self.assertEqual(d.key,'select_kind');self.assertGreater(d.target.center[0]/f.w,.785)
    def test_obscured_or_ambiguous_never_guesses(self):
        cfg,step=self.stage()
        s=frame([('可进入的祭坛',.89,.15),('精灵祭坛',.08,.23),('火焰精灵祭坛',.88,.46),('火焰精灵祭坛',.88,.67)])
        self.assertEqual(farm(s,step,cfg,{}).kind,'scroll')

if __name__=='__main__':unittest.main()
