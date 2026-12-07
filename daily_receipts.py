"""Verify the result of a single reserved action before a new one may be issued."""
from daily_vision import *
from daily_shop import depleted,pending_shortfall,row_info,shop_confirm
from daily_events import claim_button,green_check,SUPPORT_REWARD_CHECK,SUPPORT_PET_CHECK,ras_progress
from daily_managed import receipt as managed_receipt
from daily_guild import receipt as guild_receipt
RISK={'managed_start','entry','npc_entry','claim','claim_calendar','claim_support','pet','draw','shop_buy','ticket_buy','leaf_buy','guild_attend','guild_request','guild_donate','claim_maid','arena_weekly_mystic','sanct_claim','urgent_entry'}
def summon_result_back(s):
    """Read the result's Back button only; the replay button is never a receipt."""
    if not s.one('召唤结果|召喚結果',(.014,.025,.23,.13),.95):
        return None
    if s.has('取消|确认|確定|购买|充值|复活|连接中断|网络错误',MIDDLE):
        return None
    return s.one('返回',(.043,.86,.213,.97),.95) if (
        s.has('再召唤一次|继续进行圣约召唤',(.70,.73,.99,.98))
        or s.has('点击已召唤的英雄.{0,3}神器',(.015,.10,.30,.20))) else None

def summon_storage_note(s,capacity_blocker):
    """Match only the exact informational note, not a separate capacity dialog."""
    if s.has('取消|确认|确定|確定|购买|充值|复活',MIDDLE):
        return False
    note,other=[],[]
    for t in s.tokens:
        x,y=t.center[0]/s.w,t.center[1]/s.h
        (note if .05<=x<=.32 and .755<=y<=.95 else other).append(t.text)
    hint=norm(''.join(note))
    return bool(re.search(r'背包空[间間]不足.{0,10}移至[临臨][时時].{0,8}[库庫]',hint)
                and not capacity_blocker(other))

def pending(s,p,st,step,cfg):
    k=p['key']
    if step.op=='urgent' and k in ('managed_start','urgent_entry'):
        from daily_urgent import receipt
        return receipt(s,p,st,cfg['rows'][step.row])
    if k=='managed_start':return managed_receipt(s,p,st,cfg['rows'][step.row])
    if k in ('guild_attend','guild_request','guild_donate'):return guild_receipt(s,p,st)
    if k=='sanct_claim':
        from daily_sanctuary import receipt
        return receipt(s,p,st)
    if k=='arena_weekly_mystic':
        if s.has('每周排名选择奖励',(.32,.16,.67,.34)):
            return wait('周奖确认已经提交，不再提交')
        if s.has('获得奖励|获得道具',(.33,.16,.66,.40)) and s.has('神秘奖牌|神秘勋章|神秘獎牌',(.29,.24,.71,.69)):
            close=s.one(r'(?:×)?点击关闭|确认',(.32,.64,.67,.98),.92)
            if close:return Decision('settle_close','只关闭神秘奖牌的周奖结果',close)
        if s.has('新手竞技场|普通竞技场',HEADER) and s.has('交战对手|NPC对战',(.64,.20,.98,.51)):
            return Decision('settled','原二选一已消失并返回竞技场；不会重复领取')
        return wait('等待神秘周奖确认，不选另一边')
    if k=='claim_maid':
        from daily_events import maid_receipt
        return maid_receipt(s,st)
    if s.has('战斗失败|战败|defeat|挑战失败'):return block('战败；不重复投入资源')
    if k in ('entry','npc_entry'):
        if s.has('.*(?:复活|重新挑战|重新战斗|再次购买).*',MIDDLE):return block('出现复活、重试或购买提示，不确认')
        if k=='npc_entry' and s.has('未配置英雄',(.36,.15,.65,.37)) and s.has('确定要用这个队伍开始战斗吗[?？]',MIDDLE) and s.has('不再显示',(.53,.61,.79,.90)):
            t=s.one('确认',(.42,.60,.58,.92),.97)
            if t and not p.get('confirmed'):return Decision('confirm','仅确认原 NPC 队伍，不勾选不再显示',t)
        victory=s.has('victory|战斗胜利|胜利|战斗成功|讨伐成功|通关成功',(.09,.07,.90,.80))
        result=s.one('确认|确定|返回|完成',(.55,.69,.99,.99),.96)
        npc_ok=(k!='npc_entry' or s.has('npc对战的胜负|战斗结果|快速对战结果'))
        expected=cfg['rows'][step.row] if k=='entry' else None
        named=bool(expected and (s.has('.*'+re.escape(expected['kind'])+'.*') if expected['category']!='精灵祭坛' else s.has('.+精灵祭坛.*')) and s.has('.*'+re.escape(expected['level'])+'.*'))
        if victory and result and npc_ok and (k=='npc_entry' or p.get('saw_battle') or named):
            return Decision('settle_battle','已核实胜利',result)
        if k=='npc_entry' and s.has('NPC对战的胜负',MIDDLE) and s.has('战斗结果',FOOT) and result and not victory:return block('NPC 结算缺少胜利证据，不再入场')
        if s.has('.*(?:天空石|购买次数|复活).*',MIDDLE) and s.has('取消',MIDDLE):return block('出现付费或复活窗口；不确认')
        # Observe the known normal HUD. Only use a proven off-to-on game AUTO transition.
        from abyss_core import Observation
        from arena_vision import apply
        o=apply(s.image,Observation(s.w,s.h,s.tokens))
        if 'arena_pause' in o.visuals and {'arena_hp_left','arena_hp_right'}<=o.visuals and 'arena_auto_white' in o.visuals and 'arena_auto_on' not in o.visuals and not p.get('auto'):
            return Decision('auto','启用当前 NPC 普通战斗的自动操作',s.point(.881,.046,'AUTO')) if k=='npc_entry' else wait('副本战斗进行中')
        return wait('等待本场的明确胜利/结算，不重新开战')
    if k=='shop_buy':
        short=pending_shortfall(s,step,p,st)
        if short:return short
        if not p.get('confirmed'):
            b=shop_confirm(s,st)
            if b:return Decision('confirm','核对相同商品与原币种后确认',b)
        gift=st['currency']=='free';arena=st['currency']=='conquest'
        if s.has('商店',HEADER):
            if depleted(s,st['item_title']):return Decision('settled','同名商品额度为 0，已核实原操作结算')
            v=row_info(s,st['item_title'],'免费' if gift else r'\D{0,2}30' if arena else r'\D{0,2}100',None if gift else st['currency'])
            if v and v[1]<st['stock_before']:return Decision('settled','同一卡片剩余额度已降低')
    if k=='ticket_buy':
        from daily_extra import arena_flags
        if s.has('购买旗帜',(.37,.15,.64,.32)) and not p.get('confirmed'):
            from daily_refill import tickets
            d=tickets(s,st)
            if d and d.key=='ticket_buy' and s.has('确认购买|确定购买|确认兑换',(.31,.19,.68,.44)):
                return Decision('confirm','再次核对原友情点 100→旗帜 5，不选天空石',d.target)
        n,_=arena_flags(s);before=st.get('ticket_stock_before')
        if type(n) is int and type(before) is int and n==before+5:
            return Decision('settled',f'旗帜库存 {before}→{n}，核实友情点补 5 张')
        gift=s.has(r'成功购买商品[,，]?[已巳]获得以下道具[。.]?',(.30,.25,.72,.45))
        if gift and s.has('5',(.37,.37,.63,.69)):
            close=s.one(r'(?:×)?点击关闭',(.38,.66,.62,.83),.90)
            if close:return Decision('settle_close','已收到预留的友情点 100 换 5 张旗帜结果',close)
        return wait('等待原友情点 100 换 5 张的独立回执，不重复买票')
    if k=='leaf_buy' and s.has('准备战斗',HEADER):
        v=s.one(r'\d{1,3}/\d{1,6}',(.76,.85,.83,.99),.96)
        if v:
            price,qty=map(int,norm(v.text).split('/'))
            if qty>=price and qty>p.get('energy_before',0):return Decision('settled','行动力库存已核实')
    if k=='draw':
        back_draw=summon_result_back(s)
        if back_draw:
            return Decision('tap','只从本次召唤结果返回；不点击再召唤',back_draw,'draw_result_back')
        details=s.one('详细信息',(.025,.21,.22,.36),.94)
        next_page=s.one('下一页',(.82,.85,.98,.978),.95)
        skip_reveal=s.one('跳过',(.90,.018,.99,.074),.95)
        if details and st.get('draw_count',1)==1 and s.one('.{2,18}',(.018,.085,.25,.152),.92):
            back_single=s.one('返回',(.043,.86,.213,.97),.95)
            if back_single and not next_page:
                return Decision('tap','只从本次单抽结果返回，等待余额回执',back_single,'draw_result_back')
        if details and next_page and s.one('.{2,18}',(.018,.085,.25,.152),.92):
            if skip_reveal:return Decision('tap','只跳过本次抽卡演出，等待免费余额回执',skip_reveal,'draw_reveal')
            return Decision('tap','只翻到本次已抽到的下一张卡',next_page,'draw_reveal')
    if k=='draw' and s.has('召唤',HEADER):
        q=s.one(r'可免费召唤\d{1,3}/\d{1,3}[!！]?',(.55,.75,.985,.885),.95)
        n=st.get('draw_count',1)
        if q and n in (1,10) and st.get('draw_before',0)-int(re.search(r'\d+',norm(q.text))[0])==n:
            return Decision('settled',f'游戏免费余额准确扣减 {n} 次')
        if st.get('draw_before')==1 and s.has('召唤1次',(.68,.86,.795,.97)) and not s.has('免费',(.61,.86,.68,.97)) and s.has('5',(.605,.86,.675,.97)):
            return Decision('settled','最后一次免费抽取已用完，按钮已转为付费')
    if k in ('claim_support','pet'):
        from daily_support import support_receipt
        return support_receipt(s,p,st)
    if k=='claim' and 'ras_receipt' in st and s.has('照彻深渊之光',(.35,.07,.67,.19)):
        before=st['ras_receipt'];current=ras_progress(s)
        old_rows=[label for label in before['row_labels'] if s.has(re.escape(label),(.16,.28,.57,.76))]
        if current and current[1]==before['cap'] and current[0]>=min(before['cap'],before['before']+before['reward']) and not old_rows:
            st.pop('ras_receipt')
            return Decision('settled','原起源拉斯红点行已消失，进度奖励已到账')
    if k=='claim' and 'chest_x' in st and s.has('(?:欧|歐).{1,3}(?:毕|畢)斯指南',(.025,.035,.26,.18)):
        x=st['chest_x']
        if not s.red_dot((x-.032,.088,x-.004,.138)):
            st.pop('chest_x');return Decision('settled','已核实对应里程碑红点消失')
    if k=='claim_calendar' and s.has('完成记录',(.76,.47,.99,.77)) and 'calendar_day' in st:
        import numpy as np
        n=st['calendar_day'];x=round(256+62.45*(n%7));y=round(85+78.4*(n//7))
        rgb=np.asarray(s.image.resize((960,540))).astype('int16')[y-16:y+16,x-16:x+16];r,g,b=rgb.transpose(2,0,1)
        if ((r>115)&(r>g*1.9)&(r>b*1.85)&(g<76)).mean()>.33:return Decision('settled','对应签到日已盖章')
    if s.has('获得奖励',(.43,.183,.58,.285)) and s.has('已获得奖励[。.]?|成功购买商品[,，]已获得以下道具[。.]?',(.32,.278,.68,.396)):
        front=s.one('(?:×)?点击关闭',(.43,.685,.58,.817),.92)
        if front:return Decision('settle_close','已核实到账弹窗；只关闭前层，不点击活动底层',front)
    receipt=s.has('获得奖励|获得成就点数奖励|获得登录奖励|获得道具|奖励领取|领取成功|购买成功|获得物品|召唤结果',(.15,.05,.88,.64))
    close=s.one('确认|确定|(?:×)?(?:点击)?关闭',(.23,.53,.92,.99),.92)
    if receipt and close and not s.has('取消|购买|充值|再次召唤|重新召唤',MIDDLE):
        return Decision('settle_close','游戏已显示独立结果',close)
    if k in ('ticket_buy','leaf_buy','draw','pet','claim','claim_support') and s.has('取消',MIDDLE) and s.has('.*(?:钻石|天空石|购买|充值).*',MIDDLE):
        return block('出现额外消费确认，不点击')
    return wait('等待本次操作的独立结果；不会重复提交')
