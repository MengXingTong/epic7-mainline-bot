"""NPC-only mode and free draws; never buy quick-combat charges or premium tickets."""
from daily_vision import *
from daily_events import claim_button
from abyss_core import Observation

GUIDE_TITLE='(?:欧|歐).{1,3}(?:毕|畢)斯指南'
GUIDE_DAILY_TAB='三姐妹日记|三姊妹日记|每日任务'
SUMMON_OPEN='summon_open'

def summon_page(s):return s.has('召唤|圣约召唤',HEADER)

def guide_complete(s):
    return (s.one(GUIDE_TITLE,(.025,.035,.26,.18),.92)
            and s.one(GUIDE_DAILY_TAB,(.036,.12,.225,.33),.92)
            and s.one(r'已获得所有每日成就奖励[。.]?',(.43,.42,.76,.65),.92))

def guide_chest(s,previous_x=None):
    """Pin the exact reached milestone and its own unclaimed marker."""
    if not s.one(GUIDE_TITLE,(.025,.035,.26,.18),.92) or not s.one(GUIDE_DAILY_TAB,(.036,.12,.225,.33),.92):
        return None
    if s.has('取消|确认|确定|获得奖励|获得道具|领取成功|购买|充值|复活',(.19,.15,.81,.91)):
        return None
    score=s.one(r'\d{1,3}',(.255,.143,.318,.225),.95)
    if not score:return None
    found=[]
    for t in s.matches('10|20|30|50|80|100',(.34,.18,.955,.244),.94):
        x=t.center[0]/s.w; milestone=int(norm(t.text))
        if (previous_x is None or abs(x-previous_x)<.008) and milestone<=int(norm(score.text)) and s.red_dot((x-.032,.088,x-.004,.138)):
            found.append((milestone,x))
    if previous_x is not None and len(found)!=1:return None
    if found:
        milestone,x=min(found)
        return milestone,x,s.point(x,.137,'每日里程碑宝箱')

def guide(s,st):
    if s.lobby:
        t=s.one(GUIDE_TITLE,(.50,.82,.82,.995))
        t=t or s.template('guide_lobby',(.51,.82,.82,1),.84)
        return tap(t,'查看指南') if t else skip('当前大厅未找到指南入口')
    if not s.has(GUIDE_TITLE,(.025,.035,.26,.18)):
        return wait('等待指南打开')
    if guide_complete(s):return done('当前指南明确显示已获得所有每日成就奖励')
    tab=s.one(GUIDE_DAILY_TAB,(.036,.12,.225,.33),.90)
    rows=s.matches(r'.*(?:每日|每天).+',(.23,.225,.69,.94),.87)
    if tab and not rows and not st.get('tasks_open'):return tap(tab,'查看每日任务日记','tasks_open')
    if not rows:return skip('未辨认出每日栏目，不领取其他栏目')
    b=claim_button(s,(.77,.22,.97,.93))
    if b:return tap(b,'领取已完成的每日任务','claim')
    # Common treasure meter: confirm BOTH a numeric reached milestone and its own dot.
    chest=guide_chest(s)
    if chest:
        milestone,x,button=chest
        st.update(chest_x=x,chest_milestone=milestone)
        return tap(button,f'领取已达成的 {milestone} 点宝箱','claim')
    if st.get('scroll',0)<3 and not st.get('scroll_end'):return Decision('scroll','核对下方的每日任务',key='guide')
    return done('没有未领取的每日奖励')

def summon(s,st):
    if s.lobby:
        t=s.one('召唤',(.84,.48,1,.72))
        if not t:return skip('大厅没有召唤入口')
        x,y=t.center[0]/s.w,t.center[1]/s.h
        badge=s.one(r'免费[1-9][0-9]{0,2}次[!！]?',(x-.036,y-.048,x+.024,y-.014),.94)
        return tap(badge or t,'进入召唤页',SUMMON_OPEN)
    if not summon_page(s):return wait('等待读取召唤页')
    # User's live banner has a paid single and ten-pull; only the covenant panel
    # showed an independent free badge and the word 免费 inside its single button.
    q=s.one(r'可免费召唤\d{1,3}/\d{1,3}[!！]?',(.55,.75,.985,.885),.95)
    one=s.one('召唤1次',(.68,.86,.795,.97),.95);free=s.one('免费',(.612,.86,.68,.97),.96)
    ten=s.one('召唤10次',(.865,.86,.995,.975),.97)
    free_ten=s.one('免费',(.805,.86,.865,.975),.97)
    if q:
        left,maximum=map(int,re.findall(r'\d+',norm(q.text)))
        if 10<=left<=maximum and ten and free_ten:
            st.update(draw_before=left,draw_count=10)
            return tap(ten,'十连按钮和余额均明确标记免费','draw')
        if 0<left<=maximum and one and free:
            st.update(draw_before=left,draw_count=1)
            return tap(one,f'免费余额 {left}：仅单次免费召唤','draw')
        if left==0:return done('免费余额已用完')
    labels=s.matches(r'免费\d{1,3}次[!！]?',(0,.12,.18,.94),.95)
    for badge in labels:
        if not int(re.search(r'\d+',norm(badge.text))[0]):continue
        yy=badge.center[1]/s.h
        nearby=s.matches(r'.{1,15}召唤[!！]?',(0,yy+.015,.185,min(.975,yy+.119)),.82)
        item=nearby[0] if len(nearby)==1 else None
        key=norm(item.text).strip('!') if item else '栏位'+str(round(yy,1))
        if key in st.get('seen_free_banners',[]):continue
        # A left-side badge/title opens a banner, never the summon controls.
        st['next_free_banner']=key
        return tap(item or s.point(.081,min(.94,yy+.057),'免费召唤栏目'),'查看标记为免费的召唤栏目','free_tab')
    # A selected limited banner may open by default without advertising
    # Covenant's free count. Check its own verified left-side tab once.
    visited=st.get('seen_free_banners',[])
    covenant=s.one('圣约召唤|聖約召喚',(.02,.26,.18,.955),.88)
    cov_panel=s.has('愿望单|願望單',(.36,.72,.68,.84)) or s.has('圣约召唤|聖約召喚',HEADER)
    if covenant and not cov_panel and '圣约召唤' not in visited:
        st['next_free_banner']='圣约召唤'
        return tap(covenant,'查看圣约召唤的免费余额，不触发抽取','free_tab')
    one_price=s.one('5',(.615,.86,.683,.97),.95)
    ten_price=s.one('50',(.812,.86,.872,.975),.95)
    if cov_panel and one and ten and one_price and ten_price and not free and not free_ten:
        return done('圣约召唤单抽与十连均需书签；当前没有可核实免费抽取，未消费')
    if not(one or ten or q):return wait('等待召唤面板和当前费用；不使用付费按钮')
    if visited or st.get('summon_recheck'):
        return wait('等待读清已打开的召唤栏与免费次数')
    return done('没有同时显示免费余额与免费的单抽；不点付费或十连')

def arena_flags(s):
    if not s.has('新手竞技场|普通竞技场',HEADER):return (None,None)
    icon=s.template('ticket_header',(.28,.001,.63,.082),.83)
    if not icon:return (None,None)
    x,y=icon.center[0]/s.w,icon.center[1]/s.h
    read=s.regional_one(r'[^0-9/]{0,3}[0-9]{1,3}/[1-9][0-9]{0,2}',(x+.003,max(0,y-.029),min(.64,x+.067),min(.09,y+.031)),.80)
    n=int(re.search(r'[0-9]+',norm(read.text))[0]) if read else None
    if n is None:
        combined=s.one(r'[^0-9/]{0,3}[0-9]{1,3}/[1-9][0-9]{0,2}[^0-9/].*',(.36,.014,.50,.072),.81)
        if combined:n=int(re.search(r'[0-9]+',norm(combined.text))[0])
    return n,icon

def weekly_arena(s,st,pref):
    if not s.has('每周排名选择奖励',(.32,.16,.67,.34)):return None
    if pref!='mystic':return block('竞技场出现每周排名二选一，未得到本轮指定则不代选')
    icon=s.template('arena_mystic_reward',(.526,.478,.613,.612),.91)
    amount=s.one(r'[1-9][0-9]{0,3}',(.533,.571,.604,.625),.94)
    balance=s.one(r'持有[:：][0-9][0-9,]*',(.528,.606,.615,.665),.93)
    give=s.one('领取选择的奖励',(.394,.69,.615,.785),.95)
    if not(icon and amount and balance and give):
        return wait('未独立确认右侧神秘奖牌及库存，绝不选择另一边')
    if not st.get('weekly_mystic_selected'):
        st['weekly_mystic_proof']={'amount':int(norm(amount.text)),'before':int(re.search(r'[0-9]+',norm(balance.text))[0])}
        return tap(icon,'只选择右侧神秘周奖励，不点击天空石一侧','weekly_mystic_selected')
    if not s.accent(give):return wait('选择后的领取按钮未确认可用，不重复点')
    return tap(give,'确认取得已选中的神秘周奖励','arena_weekly_mystic')

def npc(s,st,cfg=None):
    from daily_model import profile
    cfg=cfg or profile()
    target=cfg['npc_target'];wins=st.get('battle_wins',0)
    if target and wins>=target:return done(f'NPC 竞技场已核实 {wins}/{target} 场；不再追加')
    weekly=weekly_arena(s,st,cfg.get('npc_weekly',''))
    if weekly:return weekly
    if s.lobby:
        t=s.one('竞技场',(.82,.43,.99,.64))
        return tap(t,'进入 NPC 竞技场') if t else wait('等待读到竞技场入口')
    if s.has('竞技场',HEADER) and s.has('世界竞技场',(.48,.09,.98,.99)):
        t=s.one('新手竞技场|普通竞技场',(.09,.50,.52,.99))
        return tap(t,'打开普通竞技场') if t else wait('等待普通竞技场')
    if not s.has('新手竞技场|普通竞技场',HEADER):return wait('等待竞技场页面')
    # Ticket stock is on the top bar. OCR can join the icon to the numerator.
    stock,icon=arena_flags(s)
    if stock==0:
        if not cfg['npc_friend'] or st.get('ticket_used') or st.get('ticket_declined'):
            return skip(f'只有 {wins}/{target} 场有回执；友情补票不可用，不消费天空石') if target else done(f'已核实 {wins} 场；现有票清空')
        st['ticket_stock_before']=stock
        return tap(icon,'查看当日友情点补票选项，不点天空石','ticket_menu') if icon else block('零票，但没有核实顶部旗帜图标')
    if s.has('NPC对战',(.59,.65,.79,.87)) and s.has(r'[x×]?队伍战斗力',(.28,.62,.59,.87)):
        start=s.one('战斗开始|快速对战',(.60,.835,.75,.99),.97)
        count=s.regional_one(r'1/\d{1,3}',(.535,.835,.616,.99),.95)
        available=int(norm(count.text).split('/')[-1]) if count else 0
        if not(start and available>0 and (stock is None or available==stock)):return wait('核对 NPC 单票入场费')
        quick=norm(start.text)=='快速对战'
        if quick:
            qty=s.one(r'\d{1,3}/\d{1,3}',(.35,.90,.51,.99),.97)
            label=s.one('本日快速对战剩余次数|本日快速战斗剩余次数',(.31,.80,.54,.94),.93)
            if qty and label and int(qty.text.split('/')[0])>0:return tap(start,'用现有快速次数打 NPC','npc_entry')
            from arena_vision import normal_mode_toggle
            if normal_mode_toggle(s.image):return tap(s.point(.746,.92,'普通模式'),'快速次数为零或不清楚，切回普通模式','normal_mode')
            return block('无法确认快速次数或普通模式切换；不购买次数')
        toggle=s.template('quick_toggle',(.723,.865,.774,.969),.83)
        if toggle and not (st.get('quick_checked') or st.get('normal_mode')):return tap(toggle,'查看现有快速对战次数','quick_checked')
        return tap(start,'使用现有入场券进行普通 NPC 战斗','npc_entry')
    if s.has('NPC交战对手',(.18,.085,.52,.25)):
        t=s.one('挑战',(.36,.83,.64,.99))
        if t and s.accent(t):return tap(t,'选择当前 NPC 对手')
        from arena_core import opponent_field
        o=Observation(s.w,s.h,s.tokens);t=opponent_field(o,(.30,.285,.49,.345))
        return tap(t,'选择 NPC 对手') if t else wait('未核实可挑战的 NPC 对手；不把未完成的场次记成结束')
    t=s.one('NPC对战',(.77,.18,.99,.44))
    return tap(t,'打开 NPC 列表') if t else wait('等待读到 NPC 对战标签')
