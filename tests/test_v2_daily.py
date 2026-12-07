import unittest
from unittest.mock import patch
from PIL import Image
from daily_model import ARENA_ENERGY,CATEGORIES,FRIENDSHIP_ENERGY,profile,itinerary,Step
from daily_vision import Screen,Token
from daily_worker import inspect
from daily_refill import tickets
from daily_farm import farm

def frame(words,features=()):
    im=Image.new('RGB',(960,540),(35,45,55))
    ts=[Token(t,x*960-5,y*540-4,10,8,score=.998) for t,x,y in words]
    s=Screen(im,ts)
    s.template=lambda n,r,threshold=.84:s.point((r[0]+r[2])/2,(r[1]+r[3])/2,n) if n in features else None
    s.accent=lambda t,**kw:True
    return s

class SummonOverflowTests(unittest.TestCase):
    note=[('背包空间不足，已',.15,.786),('移至临时藏书库，',.145,.815)]
    result=[('召唤结果',.083,.073),('点击已召唤的英雄/神器',.103,.133),
            ('返回',.128,.916),('再召唤一次',.904,.92),('免费',.79,.92)]

    def test_committed_overflow_returns_then_reconciles_exact_balance(self):
        step=Step('summon','免费召唤')
        state={'pending':{'key':'draw'},'draw_before':20,'draw_count':10}
        d=inspect(frame(self.result+self.note),step,profile(),state)
        self.assertEqual((d.kind,d.key,d.target.text),('tap','draw_result_back','返回'))
        self.assertIn('pending',state)
        for count,expected in ((20,'wait'),(10,'settled'),(9,'wait')):
            banner=frame([('召唤',.083,.07),(f'可免费召唤{count}/21！',.79,.82)])
            self.assertEqual(inspect(banner,step,profile(),state).kind,expected)

    def test_storage_note_also_allows_verified_card_reveal_to_continue(self):
        step=Step('summon','免费召唤')
        state={'pending':{'key':'draw'},'draw_count':10,'draw_before':21}
        card=[('跳过',.944,.052),('拉农的备忘录',.115,.122),('详细信息',.124,.257),('下一页',.877,.918)]
        notice=[('背包空间不足，已',.147,.897),('移至临时保管库。',.143,.924)]
        d=inspect(frame(card+notice),step,profile(),state)
        self.assertEqual((d.kind,d.key,d.target.text),('tap','draw_reveal','跳过'))
        self.assertIn('pending',state)
        self.assertEqual(inspect(frame(card+notice),step,profile(),{}).kind,'block')
        self.assertEqual(inspect(frame(card+notice+[('确认',.50,.55)]),step,profile(),state).kind,'block')

    def test_stale_result_is_closed_without_claiming_a_new_draw(self):
        state={}
        d=inspect(frame(self.result+self.note),Step('event','召唤支援'),profile(),state)
        self.assertEqual((d.key,d.target.text),('draw_previous_back','返回'))
        self.assertEqual(state,{})

    def test_real_capacity_notice_and_extra_confirm_still_block(self):
        step=Step('summon','免费召唤')
        state={'pending':{'key':'draw'}}
        for words in (self.note,self.result+[self.note[0]],
                      self.result+self.note+[('英雄栏已满',.50,.25)],
                      self.result+self.note+[('确认',.50,.55)]):
            self.assertEqual(inspect(frame(words),step,profile(),state).kind,'block')
        d=inspect(frame(self.result+self.note),Step('farm','讨伐'),profile(),
                  {'pending':{'key':'managed_start'}})
        self.assertEqual(d.kind,'block')


class ManagedAwardLayoutTests(unittest.TestCase):
    def test_deposited_rewards_are_recognized_before_capacity_ocr(self):
        words=[('结算完毕',.50,.233),('托管战斗结算完毕，已发放道具',.50,.321),
               ('装备道具将直接发放至背包，可前往背包内查看。',.50,.351),
               ('点击关闭',.50,.734),('关闭',.50,.870),('神器背包已满',.50,.51)]
        step=Step('farm','test',0);cfg=profile()
        st={'pending':{'key':'managed_start','settlement_sent':True,
                       'quote':{'count':cfg['rows'][0]['count']}}}
        d=inspect(frame(words),step,cfg,st)
        self.assertEqual(d.kind,'managed_award_ack')
        self.assertAlmostEqual(d.target.center[1]/540,.778)
        self.assertEqual(inspect(frame(words[1:]),step,cfg,st).kind,'block')


class ModelTests(unittest.TestCase):
    def test_requested_combinations(self):
        for cat,(kinds,levels) in CATEGORIES.items():
            for kind in kinds:
                for level in levels:
                    r=dict(category=cat,kind=kind,level=level,count=3)
                    self.assertEqual(profile({'rows':[r]})['rows'],[r])
    def test_invalid_rows(self):
        base=profile()['rows'][0]
        for change in ({'kind':'暗'},{'count':0},{'count':'0.5'},{'count':True},{'category':'其他'},{'count':'-1'}):
            with self.assertRaises(ValueError):profile({'rows':[{**base,**change}]})
        with self.assertRaises(ValueError):profile({'leaf':'false'})
        with self.assertRaises(ValueError):profile({'rows':[]})
    def test_daily_order_and_unchecked_options(self):
        cfg=profile();cfg['rows']*=2
        steps=itinerary('daily',cfg)
        self.assertEqual([s.name for s in steps[:3]],['召唤支援','完成记录','免费礼包'])
        self.assertNotIn(FRIENDSHIP_ENERGY,[s.name for s in steps])
        self.assertEqual([s.row for s in steps if s.op=='farm'],[0,1])
        self.assertFalse(any(s.op in ('npc','summon') for s in steps))
        self.assertEqual(steps[-6].op,'guide')
        self.assertEqual(steps[-1].name,'王宫女仆的日常')
        self.assertTrue(all(s.op=='farm' for s in itinerary('farm',cfg)))
    def test_optional_sequence(self):
        ss=itinerary('daily',{**profile(),'npc':True,'summon':True,'arena_energy':True,'friendship_energy':True})
        self.assertEqual([s.name for s in ss[3:5]],[FRIENDSHIP_ENERGY,ARENA_ENERGY])
        self.assertEqual([s.op for s in ss[5:9]],['farm','npc','summon','guide'])
        legacy={'arena_energy':True}
        self.assertEqual([s.name for s in itinerary('daily',legacy,preserve_legacy=True)[3:5]],
                         [FRIENDSHIP_ENERGY,ARENA_ENERGY])
        self.assertEqual(itinerary('daily',profile(legacy),preserve_legacy=True)[3].name,ARENA_ENERGY)
        with self.assertRaises(ValueError):profile({'friendship_energy':'false'})

class ShopEnergyTests(unittest.TestCase):
    def shelf(self,step,stock=None,quota='1/1',*,currency_icon=True,extra=()):
        arena=step.name==ARENA_ENERGY
        currency='conquest' if arena else 'friendship'
        fields=[('商店',.074,.045),('礼包',.072,.31),('交易所',.08,.64),
                ('竞技场' if arena else '一般',.314,.152),
                ('上级装备强化石' if arena else '光谱核心',.475,.242),
                ('40点行动力',.315,.242),(quota,.36,.285),
                ('30' if arena else '100',.32,.498),('978/320',.45,.046)]
        if stock is not None:fields.append((str(stock),.375,.046))
        s=frame([*fields,*extra],(currency,))
        original=s.template
        def template(name,region,threshold=.84):
            if name==currency and region[3]<.09:
                return s.point(.35,.047,name) if currency_icon else None
            return original(name,region,threshold)
        s.template=template
        return s

    def test_independent_balances_even_for_a_green_price_button(self):
        for name,price in ((FRIENDSHIP_ENERGY,100),(ARENA_ENERGY,30)):
            step=Step('shop',name)
            for amount in (0,price-1,None):
                work={}
                d=inspect(self.shelf(step,amount),step,profile(),work)
                self.assertEqual(d.kind,'skip')
                self.assertFalse(work)
            self.assertEqual(inspect(self.shelf(step,price),step,profile(),{}).key,'shop_buy')
            for page in (self.shelf(step,price,currency_icon=False),
                         self.shelf(step,price,extra=[('200',.402,.046)])):
                self.assertEqual(inspect(page,step,profile(),{}).kind,'skip')

    def test_pending_shortfall_needs_same_clean_shelf_and_original_quota(self):
        step=Step('shop',FRIENDSHIP_ENERGY)
        p={'key':'shop_buy','item':step.name,'confirmed':True}
        st={'pending':p,'currency':'friendship','max_price':100,'item_title':'40点行动力','stock_before':1}
        def decide(s):return inspect(s,step,profile(),st)
        self.assertEqual(decide(self.shelf(step,17)).kind,'defer_shop')
        self.assertEqual(decide(self.shelf(step,17,quota='0/1')).kind,'settled')
        self.assertEqual(decide(self.shelf(step,17,extra=[('确定',.5,.75)])).kind,'wait')
        self.assertEqual(decide(self.shelf(step,100)).kind,'wait')
        self.assertEqual(decide(self.shelf(step,None)).kind,'wait')
        self.assertIs(st['pending'],p)

    def test_old_pending_shortfall_preserves_fence_and_advances_to_next_shop(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock
        from assistant_config import atomic_json,read_json
        from daily_worker import run

        steps=[Step('shop',FRIENDSHIP_ENERGY),Step('shop',ARENA_ENERGY)]
        screens=[self.shelf(steps[0],17),self.shelf(steps[1],9)]
        intent={'key':'shop_buy','item':FRIENDSHIP_ENERGY,'confirmed':True,'run_id':'daily-current','intent_time':123}
        work={'pending':intent,'currency':'friendship','max_price':100,'item_title':'40点行动力','stock_before':1}
        with TemporaryDirectory() as temp:
            folder=Path(temp);statefile=folder/'plan-state.json'
            atomic_json(statefile,{'index':0,'wins':0,'row_wins':0,'work':work,'records':[{'item':'免费礼包','action':'done'}]})
            ledger=folder/'daily-ledger'/(sha256(f'shop/{FRIENDSHIP_ENERGY}'.encode()).hexdigest()+'.json')
            atomic_json(ledger,{**intent,'resolved':False});original=ledger.read_bytes()
            transport=Mock();transport.ensure.return_value='bound'
            transport.capture.return_value=SimpleNamespace(image=screens[0].image,binding='bound')
            control=Mock(audit=None)
            request={'run_id':intent['run_id'],'run_dir':temp,'target':{'client':'mumu'},'settings':{'task':'daily'}}
            with patch('daily_worker.itinerary',return_value=steps), patch('daily_worker.Screen.read',side_effect=screens), \
                 patch('assistant_transport.UnifiedTransport',return_value=transport), patch('rapidocr_onnxruntime.RapidOCR'):
                run(request,control)
            state=read_json(statefile)
            self.assertEqual(state['index'],2)
            gift,friend,arena=state['records']
            self.assertEqual(gift,{'item':'免费礼包','action':'done'})
            self.assertEqual((friend['item'],friend['action']),(FRIENDSHIP_ENERGY,'skip'))
            self.assertEqual(friend['unresolved_shop']['intent'],intent)
            self.assertTrue((folder/friend['unresolved_shop']['evidence']).is_file())
            self.assertEqual((arena['item'],arena['action']),(ARENA_ENERGY,'skip'))
            self.assertEqual(ledger.read_bytes(),original)
            transport.tap.assert_not_called()
            control.attention.assert_not_called()

class GuildMenuTests(unittest.TestCase):
    def setUp(self):
        self.lobby=frame([('Episode',.94,.26),('战斗',.94,.44),('竞技场',.94,.54),
                          ('召唤',.94,.64),('商店',.94,.72)],('guild_menu',))
        self.step=Step('guild','骑士团签到与支援')

    def test_only_verified_lobby_shortcut_gets_one_retry(self):
        from daily_guild import MENU_OPEN
        from daily_worker import LOBBY_RESPONSE_SECONDS,lobby_navigation
        original=inspect(self.lobby,self.step,profile(),{})
        self.assertEqual(original.key,MENU_OPEN)
        sent={'navigation':MENU_OPEN,'dispatch':'sent','sent_at':100}
        deadline=100+LOBBY_RESPONSE_SECONDS
        self.assertEqual(lobby_navigation(self.lobby,original,[sent],deadline-1).kind,'wait')
        self.assertEqual(lobby_navigation(self.lobby,original,[sent],deadline),original)
        retry={**sent,'sent_at':deadline}
        self.assertEqual(lobby_navigation(self.lobby,original,[sent,retry],deadline+LOBBY_RESPONSE_SECONDS).kind,'skip')
        for prior in ({**sent,'dispatch':'reserved'},{**sent,'observed':101}):
            self.assertEqual(lobby_navigation(self.lobby,original,[prior],deadline).kind,'skip')
        self.assertEqual(lobby_navigation(self.lobby,original,[{**sent,'dispatch':'not_sent'}],deadline),original)
        guarded=inspect(self.lobby,self.step,profile(),{'pending':{'key':'guild_attend'}})
        self.assertEqual(lobby_navigation(self.lobby,guarded,[sent],deadline),guarded)

    def test_lobby_under_close_overlay_cannot_open_shortcuts(self):
        from daily_guild import guild
        from daily_worker import lobby_navigation
        covered=frame([(t.text,t.center[0]/self.lobby.w,t.center[1]/self.lobby.h) for t in self.lobby.tokens]
                      +[('点击关闭',.5,.94)],('guild_menu',))
        self.assertEqual(lobby_navigation(covered,guild(covered,{}),[],0).kind,'wait')

    def test_battle_catalog_uses_the_same_bounded_lobby_rule(self):
        from daily_farm import BATTLE_CATALOG_OPEN
        from daily_worker import LOBBY_RESPONSE_SECONDS,lobby_navigation
        decision=inspect(self.lobby,Step('farm','讨伐',0),profile(),{})
        self.assertEqual(decision.key,BATTLE_CATALOG_OPEN)
        record={'navigation':BATTLE_CATALOG_OPEN,'dispatch':'sent','sent_at':30}
        self.assertEqual(lobby_navigation(self.lobby,decision,[record],30+LOBBY_RESPONSE_SECONDS),decision)
        self.assertEqual(lobby_navigation(self.lobby,decision,[{**record,'observed':31}],60).kind,'skip')

    def test_native_return_retries_only_a_verified_current_page(self):
        from daily_vision import back
        from daily_worker import LOBBY_RESPONSE_SECONDS,NATIVE_RETURN,native_return

        page=frame([('新手竞技场',.09,.046)],('back',))
        decision=back('返回大厅，开始下一项')
        record={'navigation':NATIVE_RETURN,'dispatch':'sent','sent_at':30,'page':'新手竞技场'}
        deadline=30+LOBBY_RESPONSE_SECONDS
        self.assertEqual(native_return(page,decision,'新手竞技场',[record],deadline-1).kind,'wait')
        self.assertEqual(native_return(page,decision,'新手竞技场',[record],deadline).key,NATIVE_RETURN)
        self.assertEqual(native_return(page,decision,'新手竞技场',[record,{**record,'sent_at':deadline}],60).kind,'block')
        self.assertEqual(native_return(page,decision,'竞技场',[record],30).key,NATIVE_RETURN)
        modal=frame([('取消',.45,.7)],('back',))
        self.assertIsNone(native_return(modal,decision,'新手竞技场',[record],60).target)

    def test_friendship_notice_needs_full_body_and_unique_close(self):
        from daily_worker import FRIENDSHIP_NOTICE

        words=[('辅助英雄友情点数抵达',.50,.165),('以下辅助英雄已协助好友，因此获得友情点数。',.50,.26),
               ('友情点数最多可累积1000点，每8个小时可领取一次累积的奖励。',.50,.29),('点击关闭',.50,.814)]
        step=Step('summon','免费召唤')
        self.assertEqual(inspect(frame(words),step,profile(),{}).key,FRIENDSHIP_NOTICE)
        for unsafe in (words[:2]+words[3:],words+[('点击关闭',.52,.81)],words+[('取消',.40,.70)]):
            self.assertIsNone(inspect(frame(unsafe),step,profile(),{}).target)

    def test_guide_retry_requires_same_unclaimed_milestone_and_ledger(self):
        from daily_worker import guide_retry_target

        words=[('欧勒毕斯指南',.12,.11),('三姐妹日记',.13,.19),('130',.29,.18),('10',.39,.21),('20',.45,.21)]
        s=frame(words);s.red_dot=lambda rect:True
        work={'chest_x':.39,'chest_milestone':10};old={'key':'claim','intent_time':20}
        guard={**old,'resolved':False}
        self.assertEqual(guide_retry_target(s,work,old,guard,40)[0],10)
        self.assertIsNone(guide_retry_target(s,work,old,guard,23))
        self.assertIsNone(guide_retry_target(s,{**work,'chest_x':.45},old,guard,40))
        self.assertIsNone(guide_retry_target(s,work,old,{**guard,'resolved':True},40))
        retried={**old,'guide_recovery':{'dispatch':'reserved'}}
        self.assertIsNone(guide_retry_target(s,work,retried,{**retried,'resolved':False},60))
        s.red_dot=lambda rect:False
        self.assertIsNone(guide_retry_target(s,work,old,guard,40))

    def test_guide_already_collected_and_regional_close(self):
        from daily_worker import GUIDE_CLOSE

        page=frame([('欧勒毕斯指南',.12,.11),('三姐妹日记',.13,.19),('已获得所有每日成就奖励。',.61,.54)])
        self.assertEqual(inspect(page,Step('guide','欧勒比斯指南'),profile(),{}).kind,'done')
        page.local_matches=lambda *args:[page.point(.51,.96,'点击关闭')]
        self.assertEqual(inspect(page,Step('event','史诗之路'),profile(),{'returning':True}).key,GUIDE_CLOSE)

    def test_event_task_overlay_closes_before_next_event_navigation(self):
        from daily_worker import EPIC_TASK_CLOSE

        words=[('每日任务',.24,.184),('赛季任务',.39,.184),('在暗影商会使用暗影硬币(0/1200)',.28,.34),
               ('消耗光谱核心(45/45)',.24,.676),('?点击关闭',.49,.96)]
        step=Step('event','一起收集胡萝卜')
        self.assertEqual(inspect(frame(words),step,profile(),{'returning':True}).key,EPIC_TASK_CLOSE)
        for bad in (words[:3]+words[4:],words+[('确认',.5,.75)]):
            self.assertIsNone(inspect(frame(bad),step,profile(),{'returning':True}).target)

    def test_known_battle_catalog_rechecks_a_split_tab_as_one_label(self):
        from unittest.mock import Mock

        words=[('战斗',.07,.045),('赛季',.24,.167),('活动',.39,.167),('般',.104,.167)]
        page=frame(words);engine=Mock(return_value=([['一般',.999]],None));page.native=(None,None,engine)
        step=Step('farm','双足飞龙',0)
        decision=inspect(page,step,profile(),{})
        self.assertEqual((decision.reason,decision.target.source),('打开一般副本目录','fixed_field_ocr'))
        self.assertEqual(engine.call_args.kwargs,{'use_det':False,'use_cls':False})
        engine.return_value=([['般',.999]],None)
        self.assertIsNone(inspect(page,step,profile(),{}).target)

    def test_summon_waits_for_new_banner_before_concluding(self):
        from daily_extra import SUMMON_OPEN,summon

        lobby_words=[(t.text,t.center[0]/self.lobby.w,t.center[1]/self.lobby.h) for t in self.lobby.tokens]
        lobby=frame([*lobby_words,('免费21次！',.94,.60)])
        self.assertEqual(summon(lobby,{}).key,SUMMON_OPEN)
        self.assertEqual(summon(lobby,{}).target.text,'免费21次！')
        transitioning=frame([('召唤',.07,.05),('召唤1次',.74,.92),('召唤10次',.94,.92)])
        decision=summon(transitioning,{'seen_free_banners':['圣约召唤']})
        self.assertEqual(decision.kind,'wait')
        self.assertIsNone(decision.target)

class DailyFreshnessTests(unittest.TestCase):
    def test_expiration_before_reservation_preserves_previous_receipt(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock
        from assistant_config import atomic_json,read_json
        from daily_vision import done,tap
        from daily_worker import run
        from pc_backend import FrameExpired

        step=Step('sanctuary','圣域奖励')
        screen=frame([])
        claim=tap(screen.point(.8,.5,'领取奖励'),'领取当前可见奖励','sanct_claim')
        with TemporaryDirectory() as directory:
            folder=Path(directory)
            old={'item':step.name,'resolved':'sanct_claim','proof':'独立的企鹅奖励回执'}
            statefile=folder/'plan-state.json'
            atomic_json(statefile,{'index':0,'wins':0,'row_wins':0,'work':{'effects':1},'records':[old],'effects':1})
            ledger=folder/'daily-ledger'/(sha256('sanctuary/圣域奖励'.encode()).hexdigest()+'.json')
            atomic_json(ledger,{'run_id':'original','resolved':True,'proof':old['proof']})
            before=ledger.read_bytes()
            transport=Mock();transport.ensure.return_value='bound'
            transport.capture.return_value=SimpleNamespace(image=screen.image,binding='bound')
            transport._fresh.side_effect=FrameExpired('过期')
            control=Mock(audit=None)
            request={'run_id':'original','run_dir':directory,'target':{'client':'mumu'},'settings':{'task':'daily'}}
            with patch('daily_worker.itinerary',return_value=[step]), patch('daily_worker.Screen.read',return_value=screen), \
                 patch('daily_worker.inspect',side_effect=[claim,done('重新取图后完成检查')]) as plan, \
                 patch('assistant_transport.UnifiedTransport',return_value=transport), patch('rapidocr_onnxruntime.RapidOCR'):
                run(request,control)
            saved=read_json(statefile)
            self.assertEqual(plan.call_count,2)
            self.assertEqual((saved['index'],saved['effects'],saved['records'][0]),(1,1,old))
            self.assertEqual(ledger.read_bytes(),before)
            transport.tap.assert_not_called()

    def test_legacy_exception_is_a_recoverable_checkpoint_only_without_pending(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from assistant_config import daily_expired_checkpoint

        with TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'diagnostic.log').write_text(
                '  File "assistant_transport.py", line 86, in _fresh\n'
                'pc_backend.FrameExpired: 画面已过期；不发送输入。\n\n'
                'During handling of the above exception, another exception occurred:\n\n'
                '  File "daily_worker.py", line 224, in clear_pending\n'
                "    old=st.pop('pending')\nKeyError: 'pending'\n",encoding='utf-8')
            status={'status':"'pending'"}
            self.assertTrue(daily_expired_checkpoint(folder,status,{'work':{}}))
            self.assertFalse(daily_expired_checkpoint(folder,status,{'work':{'pending':{'key':'sanct_claim'}}}))
            self.assertFalse(daily_expired_checkpoint(folder,{'status':'连接中断'},{'work':{}}))

    def test_deferred_farm_appends_only_the_original_skipped_item(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from assistant_config import atomic_json,read_json
        from assistant_control import reserve_daily_farm_followup
        from daily_model import deferred_farm
        import json

        with TemporaryDirectory() as directory:
            folder=Path(directory);rid='original';value=profile();steps=itinerary('daily',value)
            index=next(i for i,s in enumerate(steps) if s.op=='farm');step=steps[index];row=value['rows'][step.row]
            reason='托管入口或调整未响应，跳过而不改走普通战斗'
            original={'at':110,'item':step.name,'action':'skip','wins':0,'reason':reason}
            state={'index':index+1,'records':[original],'work':{}}
            request={'run_id':rid,'run_dir':directory,'settings':{'task':'daily','daily_plan':value}}
            atomic_json(folder/'request.json',request);atomic_json(folder/'plan-state.json',state)
            events=[dict(kind='status',run_id=rid,scene=step.name,status='副本：打开战斗目录',updated_at=at) for at in (90,109)]
            log=folder/'worker.log'
            log.write_text('\n'.join(json.dumps(e) for e in [*events,{'kind':'log','text':step.name+'：'+reason}]),encoding='utf-8')
            path=(folder/'daily-ledger'/ (sha256('/'.join(row[k] for k in ('category','kind','level')).encode()).hexdigest()+'.json'))
            atomic_json(path,{'run_id':rid,'resolved':False})
            with self.assertRaisesRegex(ValueError,'未结算意图'):
                reserve_daily_farm_followup(request,folder,index)
            atomic_json(path,{'run_id':'previous','resolved':True})
            followup=reserve_daily_farm_followup(request,folder,index)
            self.assertEqual(deferred_farm(steps,read_json(followup),rid,state),step)
            self.assertEqual(read_json(folder/'plan-state.json'),state)
            with self.assertRaisesRegex(ValueError,'已登记'):
                reserve_daily_farm_followup(request,folder,index)

    def test_free_summon_recheck_keeps_original_queue_and_declines_an_old_draw(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from assistant_config import atomic_json,load_theater_resume_request

        with TemporaryDirectory() as directory:
            home=Path(directory);rid='a'*32;folder=home/'runs'/rid
            plan=profile({'summon':True});settings={'observe':False,'task':'daily','daily_plan':plan}
            request={'run_id':rid,'run_dir':str(folder),'home':directory,'settings':settings,'target':{'client':'mumu'}}
            state={'index':len(itinerary('daily',plan)),'work':{},'records':[
                {'item':'免费召唤','navigation':'summon_open'},
                {'item':'免费召唤','action':'done','reason':'没有同时显示免费余额与免费的单抽；不点付费或十连'},
                {'item':'紧急任务','action':'skip'}]}
            atomic_json(folder/'request.json',request);original=(folder/'request.json').read_bytes()
            atomic_json(home/'active-run.json',{'run_id':rid,'run_dir':str(folder),'worker_pid':101})
            atomic_json(folder/'status.json',{'run_id':rid,'mode':'done','daily_partial':True})
            atomic_json(folder/'control.json',{'run_id':rid,'action':'run'})
            with patch('assistant_config.process_is_alive',return_value=False), patch('assistant_config.validate_run',return_value=(home,{})):
                atomic_json(folder/'plan-state.json',{**state,'records':[*state['records'],{'item':'免费召唤','resolved':'draw'}]})
                with self.assertRaisesRegex(ValueError,'无抽取意图'):
                    load_theater_resume_request(rid,home,recheck_free_summon=True)
                atomic_json(folder/'plan-state.json',state)
                result=load_theater_resume_request(rid,home,recheck_free_summon=True)
                self.assertEqual(result['daily_recheck_only'],['免费召唤'])
                self.assertEqual((folder/'request.json').read_bytes(),original)

class DrainFeatureTests(unittest.TestCase):
    def setup_quote(self,n=4,budget=1,energy=80,leaf=0,stock=97,features=('managed_energy','managed_leaf','managed_minus','managed_plus','energy')):
        return frame([('托管战斗设置',.35,.21),('货币说明',.465,.31),('讨伐双足飞龙',.34,.48),
                      ('讨伐地狱级',.34,.535),('优先使用持有的行动力',.51,.45),
                      ('预计使用生命之叶',.49,.52),('1次消耗货币',.49,.365),('20',.661,.369),
                      (str(stock),.688,.103),('9',.746,.104),(f'{budget}/50',.603,.59),
                      (str(energy),.57,.718),(str(leaf),.666,.713),('开始',.50,.88),
                      (f'预计完成:约{n}次·预计时长:约6分钟',.605,.78)],features)

    def record(self):
        return profile({'rows':[dict(category='讨伐',kind='双足飞龙',level='地狱级',count='清空体力')],'summon':True,'guild':True})

    def test_drain_only_action_power_and_before_farm(self):
        from daily_energy import remaining
        cfg=self.record()
        self.assertTrue(cfg['rows'][0]['clear_energy'])
        self.assertEqual(remaining(cfg['rows'],0),[])
        ops=[s.op for s in itinerary('daily',cfg)]
        self.assertLess(ops.index('guild'),ops.index('summon'))
        self.assertLess(ops.index('summon'),ops.index('farm'))
        with self.assertRaises(ValueError):
            profile({'rows':[{**cfg['rows'][0],'level':'异界'}]})

    def test_drain_verifies_quote_or_never_starts(self):
        from daily_managed import plan
        cfg=self.record();row=cfg['rows'][0];st={}
        with patch('daily_managed.use_energy_first',return_value=True):
            s=self.setup_quote()
            self.assertEqual(plan(s,row,st,cfg).kind,'wait')
            self.assertEqual(plan(s,row,st,cfg).key,'managed_start')
            self.assertEqual(st['managed_quote'],dict(count=4,energy=80,leaf=0,expected_seconds=360,clear_energy=True,balance=97,per_run=20))
            self.assertEqual(plan(self.setup_quote(leaf=1),row,{},cfg).kind,'skip')
            self.assertEqual(plan(self.setup_quote(stock=77),row,{},cfg).kind,'skip')
            less=self.setup_quote(stock=17);sl={}
            self.assertEqual(plan(less,row,sl,cfg).kind,'wait')
            self.assertEqual(plan(less,row,sl,cfg).kind,'done')

    def test_maid_requires_reached_item_with_own_orange_claim_marker(self):
        from tests.test_maid_rewards import maid_frame
        from daily_events import maid_event
        st={};s=maid_frame(current=100,states={(50,0):'claimed'})
        decision=maid_event(s,st)
        self.assertEqual((decision.key,st.get('maid_pending_milestone')),('claim_maid',100))
        self.assertEqual(st['maid_pending_item']['identity'],'3:100:0')
        unavailable=maid_frame(current=100,states={(50,0):'claimed',(100,0):'unknown'})
        self.assertEqual(maid_event(unavailable,{}).kind,'wait')
        missing=maid_frame(missing=(200,300,400))
        self.assertEqual(maid_event(missing,{}).kind,'wait')

    def test_guild_does_not_touch_unrelated_material(self):
        from daily_guild import guild
        head=[('骑士团活动',.11,.113),('资源支援',.290,.126),('今日支援上限',.686,.114),('0/200',.67,.147)]
        own=[('本人',.87,.276),('下级精灵之花',.34,.253)]
        other=[('团员名字',.68,.40),('持有：2,719',.875,.396),('支援1个',.875,.457)]
        white=('下级精灵之花',.34,.438)
        self.assertEqual(guild(frame(head+own+other+[white]),{}).key,'guild_donate')
        unrelated=('强化石',.34,.438)
        d=guild(frame(head+own+other+[unrelated]),{})
        self.assertNotEqual(d.key,'guild_donate')
        self.assertNotEqual(d.key,'guild_request')

class ExtraDailyTests(unittest.TestCase):
    def test_bounded_npc_and_no_safety_override(self):
        from daily_extra import npc,weekly_arena
        cfg=profile({'npc':True,'npc_target':'10','sanctuary':True,'npc_weekly':'mystic'})
        self.assertEqual(cfg['npc_target'],10)
        self.assertIn('sanctuary',[entry.op for entry in itinerary('daily',cfg)])
        self.assertEqual(npc(frame([]),{'battle_wins':10},cfg).kind,'done')
        with self.assertRaises(ValueError):profile({'npc_target':51})
        with self.assertRaises(ValueError):profile({'npc_weekly':'sky'})
        reward=frame([('每周排名选择奖励',.50,.258),('110',.562,.591),('持有：13',.560,.626),('领取选择的奖励',.50,.738)],('arena_mystic_reward',))
        self.assertEqual(weekly_arena(reward,{},'').kind,'block')
        d=weekly_arena(reward,{},'mystic')
        self.assertEqual(d.key,'weekly_mystic_selected')
        self.assertGreater(d.target.center[0]/reward.w,.52)

    def test_sanct_claim_requires_same_card_reward_and_dot(self):
        from daily_sanctuary import sanctuary
        common=[('精灵之森',.11,.045),('企鹅巢穴',.812,.331),('精灵之泉',.812,.493),('魔罗戈拉种植地',.815,.65)]
        page=frame(common+[('+领取奖励+',.812,.366),('重新种植',.812,.526)])
        page.red_dot=lambda _:False
        self.assertEqual(sanctuary(page,{}).kind,'back')
        page.red_dot=lambda _:True
        st={}
        self.assertEqual(sanctuary(page,st).key,'sanct_claim')
        self.assertEqual(st['sanct_proof']['name'],'企鹅巢穴')
        heart=frame([('欧勒毕斯之心',.11,.04),('保管箱',.662,.382),('净化次数',.65,.727),('31/40',.954,.727),('690/10',.167,.917),('净化',.253,.914),('获得奖励',.803,.916)])
        self.assertEqual(sanctuary(heart,{}).kind,'back')

class SafetyTests(unittest.TestCase):
    def ticket(self,features=('friend_big','flag_big'),balance=235):
        return frame([('购买旗帜',.5,.223),('可利用以下货币立即购买旗帜。',.5,.338),
          ('100',.337,.55),('5',.439,.55),('30',.562,.55),('5',.663,.55),
          ('持有：'+str(balance),.387,.59),('持有：99999',.612,.59),
          ('取消',.416,.765),('购买',.584,.765)],features)
    def test_ticket_popup_without_own_navigation(self):
        self.assertEqual(inspect(self.ticket(),Step('npc',''),profile(),{}).kind,'block')
    def test_zero_friendship_never_diamond(self):
        self.assertEqual(tickets(self.ticket(balance=0),{}).kind,'finish_close')
    def test_unavailable_left_currency(self):
        for features in ((),('diamond','flag_big'),('friend_big',)):
            self.assertEqual(tickets(self.ticket(features),{}).kind,'finish_close')
    def test_never_confirm_if_right_tile_selected(self):
        with patch('daily_refill.selected_outline',return_value=False):
            self.assertEqual(tickets(self.ticket(),{}).key,'select_friend')
        with patch('daily_refill.selected_outline',return_value=True):
            self.assertEqual(tickets(self.ticket(),{}).key,'ticket_buy')
            self.assertEqual(tickets(self.ticket(),{'ticket_used':True}).kind,'finish_close')
    def test_summon_paid_next_to_free(self):
        s=frame([('召唤',.07,.04),('可免费召唤1/1！',.69,.85),('免费',.65,.92),
                 ('召唤1次',.73,.92),('召唤10次',.93,.92)])
        d=inspect(s,Step('summon',''),profile(),{});self.assertEqual(d.key,'draw');self.assertLess(d.target.center[0]/960,.8)
        s.tokens=[t for t in s.tokens if t.text!='免费']
        self.assertNotEqual(inspect(s,Step('summon',''),profile(),{}).key,'draw')
    def test_verified_first_clear_gate_is_not_unknown_ocr(self):
        r=profile();r['rows'][0]['level']='异界'
        words=[('准备战斗',.09,.045),('可获得的奖励',.80,.65),('讨伐双足飞龙',.78,.13),('讨伐异界',.75,.19),('战斗开始',.90,.92),('1/6',.79,.92)]
        step=Step('farm','',0)
        self.assertEqual(farm(frame(words,['core']),step,r,{}).kind,'wait')
        d=farm(frame(words+[('无记录',.944,.188)],['core']),step,r,{})
        self.assertEqual(d.kind,'skip');self.assertIn('通关记录',d.reason)
    def test_unknown_and_expired_event_never_claim(self):
        s=frame([('活动',.075,.046),('世界竞技场出战准备',.78,.20),('领取',.60,.84),('剩余0分',.88,.06)])
        self.assertEqual(inspect(s,Step('event','世界竞技场出战准备'),profile(),{}).kind,'skip')
    def test_ambiguous_modal_over_lobby(self):
        s=frame([('Episode',.92,.25),('召唤',.93,.64),('战斗',.93,.45),('商店',.93,.72),('取消',.4,.75)])
        self.assertEqual(inspect(s,Step('farm','',0),profile(),{}).kind,'block')
    def test_double_click_target_is_ambiguous(self):
        s=frame([('免费',.62,.918),('免费',.64,.922)])
        self.assertIsNone(s.one('免费',(.61,.86,.68,.97)))
    def test_zero_quick_uses_normal_not_purchase(self):
        s=frame([('新手竞技场',.09,.045),('NPC对战',.69,.77),('队伍战斗力',.43,.742),
                 ('快速对战',.66,.92),('1/4',.584,.92),('0/10',.43,.946),('本日快速对战剩余次数',.43,.895)])
        with patch('arena_vision.normal_mode_toggle',return_value=True):
            d=inspect(s,Step('npc',''),profile(),{})
            self.assertEqual(d.key,'normal_mode')
    def test_unresolved_claim_is_not_resent(self):
        s=frame([('活动',.07,.046),('世界竞技场出战准备',.78,.20),('领取',.60,.84),('剩余1天',.89,.06)])
        d=inspect(s,Step('event','世界竞技场出战准备'),profile(),{'pending':{'key':'claim'}})
        self.assertEqual(d.kind,'wait')

    def test_leaf_requires_enablement_ownership_and_choice(self):
        from daily_refill import leaves
        words=[('购买行动力',.5,.22),('持有：100',.39,.59),('1',.336,.55),('80',.438,.55),('购买',.585,.76)]
        f=frame(words,('leaf_big',))
        with patch('daily_refill.selected_outline',return_value=True):
            self.assertEqual(leaves(f,{},profile()).kind,'block')
            self.assertEqual(leaves(f,{},{**profile(),'leaf':True}).key,'leaf_buy')
            f.tokens=[t for t in f.tokens if t.text!='80']
            self.assertEqual(leaves(f,{},{**profile(),'leaf':True}).kind,'block')
    def test_claim_result_overlay_does_not_tap_through(self):
        f=frame([('商店',.07,.04),('获得奖励',.5,.28),('确认',.52,.72),('免费',.32,.49)])
        self.assertEqual(inspect(f,Step('shop','免费礼包'),profile(),{}).kind,'wait')
    def test_locked_row_may_not_be_entered(self):
        f=frame([('可进入的祭坛',.89,.15),('精灵祭坛',.08,.23),('火焰精灵祭坛中级',.66,.405),('无法入场',.65,.44)])
        c=profile();c['rows'][0].update(category='精灵祭坛',kind='火',level='中级')
        self.assertEqual(farm(f,Step('farm','',0),c,{'chosen':True}).kind,'skip')
    def test_wrong_altar_never_enters(self):
        c=profile();c['rows'][0].update(category='精灵祭坛',kind='火',level='初级')
        f=frame([('准备战斗',.09,.04),('可获得的奖励',.8,.65),('暗黑精灵祭坛',.78,.13),
                 ('暗黑精灵祭坛初级',.78,.19),('战斗开始',.9,.92),('9/80',.79,.92)],('energy',))
        self.assertNotEqual(farm(f,Step('farm','',0),c,{}).key,'entry')
    def test_epic_road_never_navigates_instead_of_claiming(self):
        import time
        f=frame([('每日任务',.24,.18),('赛季任务',.39,.18),('畅玩竞技场（0/3）',.27,.33),
                 ('前往',.78,.33),('点击关闭',.51,.96)])
        d=inspect(f,Step('event','史诗之路'),profile(),{'tasks_open':True,'event_until':time.time()+120})
        self.assertEqual(d.kind,'scroll')
    def test_epic_full_row_and_only_its_own_claim(self):
        import time
        f=frame([('每日任务',.24,.18),('赛季任务',.39,.18),('任务一（0/3）',.27,.33),('领取',.78,.33),
                 ('任务二（5/5）',.27,.50),('领取',.78,.50),('点击关闭',.51,.96)])
        d=inspect(f,Step('event','史诗之路'),profile(),{'tasks_open':True,'event_until':time.time()+120})
        self.assertEqual(d.key,'claim');self.assertAlmostEqual(d.target.center[1]/540,.50)

    def test_free_banner_is_navigation_only_without_free_button(self):
        f=frame([('召唤',.07,.04),('免费1次！',.039,.55),('特别召唤',.086,.616),
                 ('召唤1次',.73,.92),('5',.64,.92)])
        d=inspect(f,Step('summon',''),profile(),{})
        self.assertEqual(d.key,'free_tab');self.assertLess(d.target.center[0]/960,.2)
    def test_ten_pulls_need_both_free_price_and_ten_available(self):
        base=[('召唤',.07,.04),('召唤10次',.924,.921),('免费',.835,.92)]
        for n,expected in [(1,False),(9,False),(10,True)]:
            f=frame([*base,(f'可免费召唤{n}/{n}！',.69,.85)])
            self.assertEqual(inspect(f,Step('summon',''),profile(),{}).key=='draw',expected)
