from unittest import TestCase

from daily_model import Step
from daily_worker import arena_during_managed, side_arena_result

class ArenaDuringManagedTests(TestCase):
    def setUp(self):
        self.request={'run_id':'r','settings':{'task':'daily'}}
        self.cfg={'npc':True,'npc_target':0,'npc_friend':False,'npc_weekly':''}
        self.steps=[Step('farm','hunt',0), Step('npc','arena')]
        self.pending={'key':'managed_start','run_id':'r','confirmed':True,'intent_time':88,'quote':{'count':20}}
        self.work={'pending':self.pending,'managed_progress':2}

    def route(self, side=None, observed=True):
        return arena_during_managed(self.request,self.cfg,self.steps,0,self.steps[0],self.work,side or {},observed=observed)

    def test_existing_order_only_and_clear_tickets(self):
        self.assertEqual(self.route(), {'npc_target':0,'npc_friend':False,'npc_weekly':''})
        self.assertIsNone(self.route(observed=False))
        self.pending['confirmed']=False
        self.assertIsNone(self.route())
        self.pending.update(confirmed=True,run_id='other')
        self.assertIsNone(self.route())

    def test_resume_same_order_and_never_start_again(self):
        self.assertIsNone(self.route({'managed_intent_time':77},False))
        self.assertIsNotNone(self.route({'managed_intent_time':88},False))
        self.assertIsNone(self.route({'managed_intent_time':88,'complete':True},False))
        self.work['managed_progress']=20
        self.assertIsNone(self.route())
        self.pending['settlement_sent']=True
        self.assertIsNone(self.route({'managed_intent_time':88},False))

    def test_preserve_partial_receipt_without_retry(self):
        record={'item':'竞技场 NPC','action':'skip','wins':3,'reason':'no tickets'}
        state={'records':[record]}
        self.assertIsNone(side_arena_result(state))
        self.assertEqual(side_arena_result({**state,'complete':True}),record)
