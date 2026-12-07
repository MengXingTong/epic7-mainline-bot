"""Synthetic, account-free tests of the captured Palace Maid reward layout.

Real account images are deliberately neither embedded nor checked into this test.
The current source inspect/receipt route is exercised without input backends.
"""
import os,unittest
from PIL import Image,ImageDraw
from daily_vision import Screen,Token
from daily_events import maid_event,maid_receipt,maid_scores,_maid_page,_maid_items
from daily_model import Step,profile
from daily_worker import inspect


def token(text,x,y,score=.998):
    return Token(text,x*1600-6,y*900-4,12,8,score=score)


def maid_frame(current=400,cycle=3,states=None,size=(1600,900),missing=(),labels=None):
    """Draw the UI geometry, not game art; annotate with controlled OCR tokens."""
    states=states or {};im=Image.new('RGB',(1600,900),(33,39,46));draw=ImageDraw.Draw(im)
    words=[token('活动',.073,.046),token('王宫女仆的日常',.827,.264),
           token(f'{cycle}周目进行中',.323,.351),token(f'X{current}/400',.727,.413),
           token('剩余19天9小时19分',.895,.059)]
    for i,n in enumerate(range(50,401,50)):
        x=round(430+i*137.6);y=439;w=131;h=337
        draw.rectangle((x,y,x+w-1,y+h-1),fill=(220,213,193))
        if n not in missing:
            words.append(token((labels or {}).get(n,str(n)),(x+w*.72)/1600,.891))
        for slot,offset in enumerate((.478,) if n<300 else (.293,.665)):
            cx=x+w/2;cy=y+h*offset;side=w*.72
            left,top=round(cx-side/2),round(cy-side/2);edge=round(side)
            state=states.get((n,slot),'claimable')
            if state=='absent':continue
            draw.rectangle((left,top,left+edge-1,top+edge-1),fill=(60,66,76))
            draw.ellipse((cx-25,cy-25,cx+25,cy+25),fill=(179,150,87),outline=(226,201,138),width=2)
            if n>=300 and slot==0:
                # Claimed artwork is desaturated; only its check stays green.
                leaf=(145,171,130) if state in ('claimed','contradictory') else (70,158,55)
                # Two green components in leaf artwork must not be a check.
                draw.polygon([(cx-22,cy-5),(cx-10,cy-20),(cx-8,cy-6),(cx-18,cy+1)],fill=leaf)
                draw.polygon([(cx-15,cy+1),(cx+7,cy-4),(cx+7,cy+8),(cx-9,cy+15)],fill=leaf)
            if state in ('claimable','contradictory'):
                draw.ellipse((left-6,top-6,left+7,top+7),fill=(231,99,20))
            if state in ('claimed','contradictory'):
                check=[(0,7),(6,5),(13,12),(27,0),(32,0),(32,7),(16,21),(11,22),(0,11)]
                draw.polygon([(round(cx-16+a),round(cy-11+b)) for a,b in check],fill=(90,185,45))
            if state=='green_blob':
                draw.rectangle((cx-17,cy-11,cx+17,cy+11),fill=(90,185,45))
    if size!=(1600,900):
        im=im.resize(size,Image.Resampling.BICUBIC)
        sx,sy=size[0]/1600,size[1]/900
        words=[Token(t.text,t.x*sx,t.y*sy,t.w*sx,t.h*sy,score=t.score) for t in words]
    return Screen(im,words)


def pending_state(milestone=50,slot=0,cycle=3):
    return {'event_open':'王宫女仆的日常','pending':{'key':'claim_maid'},
            'maid_pending_item':{'cycle':cycle,'milestone':milestone,'slot':slot,'score':400,
                                 'identity':f'{cycle}:{milestone}:{slot}'}}


def popup(words=()):
    im=Image.new('RGB',(1600,900),(28,30,42))
    base=[token('获得奖励',.5,.235),token('已获得奖励。',.5,.34),token('点击关闭',.5,.73)]
    return Screen(im,base+list(words))


class MaidRewardTests(unittest.TestCase):
    def test_400_with_sword_is_not_missing_and_has_eleven_items(self):
        s=maid_frame();p=_maid_page(s)
        self.assertEqual(maid_scores(s)[0],400)
        self.assertEqual([i['status'] for i in _maid_items(s,p)],['claimable']*11)
        state={};d=maid_event(s,state)
        self.assertEqual(d.key,'claim_maid')
        self.assertEqual(state['maid_pending_item']['identity'],'3:50:0')

    def test_preview_size_and_claimed_page(self):
        states={(n,j):'claimed' for n in range(50,401,50) for j in ((0,) if n<300 else (0,1))}
        for size in ((1600,900),(560,315),(960,540)):
            s=maid_frame(cycle=2,states=states,size=size)
            with self.subTest(size=size):
                self.assertEqual(maid_event(s,{}).kind,'done')
                self.assertEqual([i['status'] for i in _maid_items(s,_maid_page(s))],['claimed']*11)

    def test_missing_two_labels_allowed_only_with_coherent_endpoints(self):
        self.assertIsNotNone(maid_scores(maid_frame(missing=(200,300))))
        self.assertIsNone(maid_scores(maid_frame(missing=(200,300,350))))
        self.assertIsNone(maid_scores(maid_frame(missing=(50,))))
        self.assertIsNone(maid_scores(maid_frame(labels={300:'350'})))

    def test_low_confidence_score_and_label_get_only_bounded_same_frame_read(self):
        s=maid_frame(missing=(200,300,350))
        s.tokens=[Token(t.text,t.x,t.y,t.w,t.h,score=.91 if '/400' in t.text else t.score) for t in s.tokens]
        calls=[]
        def local(pat,region,score):
            calls.append(region)
            if region[1]<.5:return [token('400/400',.74,.413,.999)]
            return [token('200',.58,.891,.999)]
        s.local_matches=local
        self.assertEqual(maid_scores(s)[0],400)
        self.assertEqual(len(calls),2)
        self.assertLess(calls[0][2]-calls[0][0],.10)

    def test_not_a_claim_page_or_exchange_is_no_input(self):
        s=maid_frame();s.tokens=[t for t in s.tokens if t.text!='王宫女仆的日常']
        s.tokens.append(token('王宫女仆的日常',.08,.92))
        self.assertEqual(maid_event(s,{}).kind,'wait')
        for text in ('兑换','确认','购买','充值'):
            s=maid_frame();s.tokens.append(token(text,.5,.6))
            self.assertEqual(maid_event(s,{}).kind,'wait')

    def test_bad_score_cycle_grid_and_blank_icons_are_not_guessed(self):
        for score in (401,999,1400):self.assertIsNone(maid_scores(maid_frame(current=score)))
        self.assertIsNone(maid_scores(maid_frame(cycle=8)))
        s=maid_frame();ImageDraw.Draw(s.image).rectangle((430,439,561,776),fill=(33,39,46))
        self.assertEqual(maid_event(s,{}).kind,'wait')
        blank={(n,j):'absent' for n in range(50,401,50) for j in ((0,) if n<300 else (0,1))}
        self.assertEqual(maid_event(maid_frame(states=blank),{}).kind,'wait')

    def test_only_reached_individually_claimable_items(self):
        s=maid_frame(current=100,states={(50,0):'claimed'});st={}
        self.assertEqual(maid_event(s,st).key,'claim_maid')
        self.assertEqual(st['maid_pending_item']['milestone'],100)
        s=maid_frame(current=100,states={(50,0):'claimed',(100,0):'claimed'})
        self.assertEqual(maid_event(s,{}).kind,'done')
        self.assertEqual(maid_event(maid_frame(current=49),{}).kind,'done')

    def test_stacked_rewards_have_separate_identities(self):
        states={(n,0):'claimed' for n in range(50,301,50)};st={}
        self.assertEqual(maid_event(maid_frame(states=states),st).key,'claim_maid')
        self.assertEqual(st['maid_pending_item']['identity'],'3:300:1')

    def test_green_leaf_and_blob_are_not_receipts(self):
        s=maid_frame(states={(300,0):'unknown',(350,0):'green_blob'})
        rows={i['identity']:i for i in _maid_items(s,_maid_page(s))}
        self.assertEqual(rows['3:300:0']['status'],'unknown')
        self.assertEqual(rows['3:350:0']['status'],'unknown')
        self.assertEqual(maid_receipt(s,pending_state(300,0)).kind,'wait')

    def test_orange_disappearing_and_other_item_checks_do_not_settle(self):
        for states in ({(50,0):'unknown'},{(100,0):'claimed'},{(50,0):'contradictory'}):
            self.assertEqual(maid_receipt(maid_frame(states=states),pending_state()).kind,'wait')
        self.assertEqual(maid_receipt(maid_frame(states={(300,0):'claimed'}),pending_state(300,1)).kind,'wait')

    def test_matching_own_check_records_proof_but_other_cycle_does_not(self):
        st=pending_state();s=maid_frame(states={(50,0):'claimed'})
        self.assertEqual(maid_receipt(s,st).kind,'settled')
        self.assertIn('3:50:0',st['maid_verified_items'])
        st=pending_state()
        self.assertEqual(maid_receipt(maid_frame(cycle=2,states={(50,0):'claimed'}),st).kind,'wait')
        self.assertNotIn('maid_verified_items',st)

    def test_full_popup_is_independent_receipt_and_prevents_retry(self):
        st=pending_state()
        self.assertEqual(maid_receipt(popup(),st).kind,'settle_close')
        st.pop('pending')
        d=maid_event(maid_frame(),st)
        self.assertEqual(d.key,'claim_maid')
        self.assertEqual(st['maid_pending_item']['identity'],'3:100:0')
        # A previous cycle's same numbered item cannot suppress the new cycle.
        st.pop('maid_pending_item');st['maid_verified_items']={'2:50:0':'old proof'}
        maid_event(maid_frame(),st)
        self.assertEqual(st['maid_pending_item']['identity'],'3:50:0')

    def test_popup_needs_pending_identity_complete_body_and_no_purchase(self):
        for st in ({},{'maid_pending_milestone':50},{**pending_state(),'pending':{'key':'claim'}}):
            self.assertEqual(maid_receipt(popup(),st).kind,'wait')
        for text in ('取消','兑换','购买','使用天空石'):
            st=pending_state();self.assertEqual(maid_receipt(popup([token(text,.5,.5)]),st).kind,'wait')
            self.assertNotIn('maid_verified_items',st)
        st=pending_state();st['maid_pending_item']['score']='400'
        self.assertEqual(maid_receipt(popup(),st).kind,'wait')
        s=popup();s.tokens=[t for t in s.tokens if t.text!='已获得奖励。']
        self.assertEqual(maid_receipt(s,pending_state()).kind,'wait')

    def test_pending_current_frame_never_resends(self):
        st=pending_state()
        self.assertEqual(maid_event(maid_frame(),st).kind,'wait')
        self.assertNotIn('maid_verified_items',st)

    def test_current_source_inspect_and_receipt_dispatch(self):
        st={'event_open':'王宫女仆的日常'};step=Step('event','王宫女仆的日常');cfg=profile()
        d=inspect(maid_frame(),step,cfg,st)
        self.assertEqual(d.key,'claim_maid')
        st['pending']={'key':'claim_maid','item':step.name}
        self.assertEqual(inspect(maid_frame(),step,cfg,st).kind,'wait')
        self.assertEqual(inspect(maid_frame(states={(50,0):'claimed'}),step,cfg,st).kind,'settled')


class MaidPrivateReplayTests(unittest.TestCase):
    def replay(self,environment,kind,status):
        path=os.environ.get(environment)
        if not path:self.skipTest(environment+' not set; account images are not distributed')
        from rapidocr_onnxruntime import RapidOCR
        with Image.open(path) as im:
            screen=Screen.read(im,RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2))
        state={'event_open':'王宫女仆的日常'}
        decision=inspect(screen,Step('event','王宫女仆的日常'),profile(),state)
        self.assertEqual(decision.kind,kind)
        page=_maid_page(screen)
        self.assertEqual(page['current'],400)
        self.assertEqual([item['status'] for item in _maid_items(screen,page)],[status]*11)
        if kind=='tap':
            self.assertEqual(decision.key,'claim_maid')
            state['pending']={'key':'claim_maid'}
            self.assertEqual(inspect(screen,Step('event','王宫女仆的日常'),profile(),state).kind,'wait')

    def test_private_unclaimed_400_current_source(self):
        self.replay('EPIC7_MAID_UNCLAIMED','tap','claimable')

    def test_private_claimed_400_current_source(self):
        self.replay('EPIC7_MAID_CLAIMED','done','claimed')


if __name__=='__main__':unittest.main()
