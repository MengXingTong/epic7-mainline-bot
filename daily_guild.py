"""Screen-bound guild attendance, flower request, and single-row donations."""
import re
from daily_vision import HEADER, MIDDLE, Decision, block, done, norm, skip, tap, wait

GUILD=r'(?:骑士团|騎士團)(?:大厅|大廳)?'
ACT=r'(?:骑士团|騎士團)?(?:活动|活動)'
DONATE=r'捐赠|捐贈|资源支援|資源支援'
SUPPORT_ONE=r'支援1(?:个|個)'
SUPPORT_CAP=r'今日支援上限'
REQUEST=r'请求支援|請求支援|支援请求|支援請求'
ATTEND=r'(?:骑士团|騎士團)?(?:签到|簽到|出席)(?:领奖|領獎)?'
ATTENDED=r'已(?:签到|簽到|出席)|(?:签到|簽到|出席)(?:完成|完毕|完畢)'
WHITE=r'(?:白花|白色之花|下级精灵之花|下級精靈之花)(?:[x×]?[0-9]{1,3})?'
HUNDRED=r'(?:百花)(?:[x×]?[0-9]{1,3})?'
REQUEST_ACTIVE=r'(?:已请求支援|已請求支援|支援请求中|支援請求中|请求支援中|請求支援中|等待支援|撤销请求|撤銷請求)'
GUILD_TITLE=(.003,.015,.31,.135)
DONATE_HEADING=(.012,.015,.69,.235)
ACT_TITLE=(.022,.075,.208,.158)
SUPPORT_TITLE=(.22,.085,.41,.162)
GUILD_CLOSE=(.34,.912,.64,.997)
CURRENT=(.630,.089,.753,.181)
OWN_STOCK=r'持有[:：]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]{1,7})'
OWNERS=(.59,.18,.815,.90)
ATTEND_BOX=(.01,.095,.995,.985)
ROW_BUTTON=(.56,.22,.999,.925)
REQUEST_ITEMS=(.18,.21,.91,.82)
YES=(.51,.48,.79,.855)
NO=(.21,.48,.49,.855)
MENU_OPEN='guild_menu_open'

def landing(s):
    # Guild menu labels alone do not identify another account or game scene.
    return s.has(GUILD,GUILD_TITLE) and (s.has(ACT,ATTEND_BOX) or s.has(ATTEND,ATTEND_BOX) or s.has(ATTENDED,ATTEND_BOX))

def donation_page(s):
    if s.has(ACT,ACT_TITLE) and s.has(DONATE,SUPPORT_TITLE) and s.has(SUPPORT_CAP,CURRENT):return True
    return (s.has(r'(?:骑士团|騎士團)?(?:捐赠|捐贈)(?:活动|活動)?|(?:支援|捐赠|捐贈)列表',DONATE_HEADING)
            and s.has(REQUEST+r'|捐赠记录|捐贈紀錄|支援记录|支援紀錄|每日捐赠上限|每日捐贈上限',(.04,.06,.995,.97)))

def request_popup(s):
    return s.has(REQUEST,(.23,.08,.76,.36)) and (s.has(r'(?:选择|選擇).{0,12}(?:道具|素材|支援)|可请求支援|可請求支援',(.18,.12,.84,.48))
          or (s.has(HUNDRED,REQUEST_ITEMS) and s.has(r'选择|選擇|确定|確定|确认|確認',(.30,.69,.76,.945))))

def roi(s,t,x1,x2,dy=.047):
    y=t.center[1]/s.h
    return (x1,max(.16,y-dy),x2,min(.985,y+dy))

def count_for(s,rect):
    t=s.one(r'(?:支援[:：]?)?[0-9]{1,3}/[1-9][0-9]{0,2}',rect,.94)
    if not t:return None
    return tuple(map(int,re.findall(r'[0-9]+',norm(t.text))))

def support_records(s):
    currency=count_for(s,CURRENT)
    if currency is None:return None,None
    stocks=s.matches(OWN_STOCK,(.82,.168,.962,.929),.91)
    values=[]
    for token in stocks:
        val=re.search(r'[0-9][0-9,]*$',norm(token.text))
        if val:values.append(int(val[0].replace(',','')))
    return currency,values

def menu_view(s):
    return (s.has(r'图鉴|圖鑑',(.79,.21,.90,.28)) and s.has(r'宠物小屋|寵物小屋',(.79,.373,.90,.44))
            and s.has(r'钢铁工坊|鋼鐵工坊',(.892,.528,.987,.61)))

def guild(s,st):
    if s.has('骑士团签到达成度奖励',(.30,.17,.72,.31)) and s.has('已获得昨天的签到达成度奖励[。.]?',(.26,.30,.74,.44)):
        b=s.one(r'(?:×)?点击关闭',(.35,.68,.66,.80),.94)
        return tap(b,'已经自动获得的昨日骑士团奖励，只关闭说明') if b else wait('等待昨日奖励提示的关闭文字')
    if s.has('骑士团成长rank提升',(.32,.08,.68,.21)) and s.has('已激活的效果',(.25,.30,.75,.42)):
        b=s.one(r'(?:×)?点击关闭',(.35,.85,.66,.98),.94)
        return tap(b,'只关闭已经出现的骑士团成长通知') if b else wait('等待骑士团成长提示的关闭文字')
    if menu_view(s):
        item=s.one(GUILD,(.80,.54,.89,.61),.97)
        return tap(s.point(item.center[0]/s.w,item.center[1]/s.h-.043,'快捷菜单骑士团图标'),'进入当前账号骑士团') if item else wait('等菜单里的骑士团标签')
    if s.lobby:
        item=s.one(GUILD,(.0,.33,.53,.995),.95)
        if item:return tap(item,'打开当前账号的骑士团')
        menu=s.template('guild_menu',(.946,.013,.993,.084),.88)
        return tap(menu,'打开大厅快捷菜单',MENU_OPEN) if menu else wait('等待读到骑士团入口')
    if request_popup(s):
        item=s.one(HUNDRED,REQUEST_ITEMS,.96)
        if item is None:return wait('请求面板内未找到唯一的百花，不选择其他材料')
        y=item.center[1]/s.h
        row=(.17,max(.18,y-.06),.93,min(.88,y+.06))
        picked=s.has(r'已选|已選|已选择|已選擇|已选中|已選中|当前选择[:：]?百花|目前選擇[:：]?百花',row)
        if not picked and hasattr(s,'native'):
            from daily_events import green_check
            x=item.center[0]/s.w
            picked=green_check(s,(max(.17,x-.10),max(.18,y-.12),min(.93,x+.10),min(.89,y+.03)))
        btn=s.one(r'(?:确认|確認|确定|確定)?(?:请求|請求)(?:支援)?',(.29,.70,.77,.95),.96)
        if btn and s.accent(btn) and picked:
            return tap(btn,'请求支援：只请求已核实选中的百花','guild_request')
        if not st.get('guild_select_hundred'):
            return tap(item,'选择材料百花；这一步不发送请求','guild_select_hundred')
        return wait('等待证明百花被选中；不点未核对的确认')

    if not donation_page(s):
        if landing(s):
            if not st.get('guild_attended'):
                if s.has(ATTENDED,ATTEND_BOX):st['guild_attended']=True
                else:
                    choose=s.one(ATTEND,ATTEND_BOX,.96)
                    if choose and (s.accent(choose) or s.accent(choose,warm=True)):
                        return tap(choose,'骑士团当天签到','guild_attend')
                    # This native guild hall signs in on visit, without a
                    # separate button. A guild-wide fraction is not a
                    # personal success receipt; the result says so.
                    if not s.has(r'签到[:：]?[0-9]+/[0-9]+',(.017,.30,.128,.38)):
                        return wait('骑士团签到状态未核实；不按固定坐标')
                    st['guild_visit_checkin']=True
                    st['guild_attended']=True
            d=s.one(DONATE,ATTEND_BOX,.94)
            if d:return tap(d,'打开骑士团捐赠列表')
            a=s.one(ACT,ATTEND_BOX,.94)
            if a:
                if a.center[0]/s.w<.14 and .43<a.center[1]/s.h<.55:
                    a=s.point(a.center[0]/s.w,a.center[1]/s.h-.048,'骑士团活动图标')
                return tap(a,'打开骑士团活动','guild_activity')
            return wait('等待骑士团捐赠入口')
        if st.get('guild_activity') and s.has(ACT,GUILD_TITLE):
            d=s.one(DONATE,ATTEND_BOX,.95)
            if d:return tap(d,'打开已识别的捐赠页')
        return wait('等待明确的骑士团或捐赠页面')

    my=s.one(r'本人',(.81,.169,.946,.94),.97)
    if my:
        ry=my.center[1]/s.h
        mine=s.one(WHITE,(.27,max(.145,ry-.059),.53,min(.94,ry+.012)),.96)
        hundred=s.one(HUNDRED,(.27,max(.145,ry-.059),.53,min(.94,ry+.012)),.96)
        # Show the existing lower-grade flower request without cancelling it.
        # "百花" is not mapped to another game resource by guesswork.
        if hundred:st['guild_requested']=True
        elif mine:
            st['guild_requested_white_existing']=True
            st['guild_request_unavailable']=True
        else:st['guild_request_unavailable']=True
    active=s.has(REQUEST_ACTIVE,(.02,.1,.995,.96))
    if active:
        # Another item's ongoing request is not proof of the requested action.
        owned=s.has(HUNDRED,(.025,.10,.53,.78)) or s.has(r'(?:已请求支援|已請求支援|请求支援中|請求支援中)[:：]?百花',(.025,.10,.76,.92))
        if owned:st['guild_requested']=True
        else:st['guild_request_unavailable']=True
    if not(st.get('guild_requested') or st.get('guild_request_unavailable')):
        req=s.one(REQUEST,(.03,.088,.995,.91),.96)
        if req and (s.accent(req) or s.accent(req,warm=True)):
            return tap(req,'打开请求支援材料选择，不确认','guild_open_request')
        if s.has(r'今日已请求|今日已請求|请求次数不足|請求次數不足|等待下次请求|等待下次請求',(.03,.10,.98,.96)):
            st['guild_request_unavailable']=True
        else:return wait('未核实请求按钮或已有请求，拒绝误点')
    if s.has(r'(?:白花)?(?:捐赠|捐贈)(?:次数|次數|额度|額度|上限)(?::)?(?:已达|已達|用尽|用盡|0次|0/[1-9][0-9]*)',(.017,.10,.994,.98)):
        return skip('已到骑士团捐赠额度；没有尝试额度之外的捐赠')
    buttons=sorted(s.matches(SUPPORT_ONE+r'|捐赠|捐贈',ROW_BUTTON,.95),key=lambda t:t.center[1])
    whites=s.matches(WHITE,(.077,.205,.79,.939),.95)
    for btn in buttons:
        y=btn.center[1]/s.h
        bounds=(.252,max(.171,y-.046),.96,min(.935,y+.042))
        label=s.one(WHITE,(.27,bounds[1],.55,min(.94,y+.01)),.95)
        if not label or not (s.accent(btn) or s.accent(btn,warm=True)):continue
        # The useful stock is for the material on this exact row, not the guild's cap.
        stock=s.one(OWN_STOCK,(.813,max(.16,y-.079),.965,min(.935,y-.022)),.907)
        status,_=support_records(s)
        if not stock or not status:continue
        amount=int(re.search(r'[0-9][0-9,]*$',norm(stock.text))[0].replace(',',''))
        if amount<1 or status[0]>=status[1]:continue
        progress=count_for(s,(.43,max(.17,y+.012),.64,min(.944,y+.055)))
        if progress and progress[0]>=progress[1]:continue
        names=s.matches(r'.{2,27}',(.63,max(.14,y-.075),.805,min(.90,y-.021)),.86)
        unique=[x for x in names if not norm(x.text).startswith(('rank','s.rank'))]
        if len(unique)!=1:continue
        import hashlib
        who=hashlib.sha256(norm(unique[0].text).encode()).hexdigest()
        if who in st.get('guild_given_to',[]):continue
        st['guild_donate_proof']={'row':bounds,'prior':list(progress) if progress else [],
                                 'cap':list(status),'stock':amount,'recipient':who}
        return tap(btn,'只捐赠同一行已核实的下级精灵之花 1 个','guild_donate')
    def result():
        count=st.get('guild_donations',0)
        visit='已进入骑士团；界面未单列个人签到状态' if st.get('guild_visit_checkin') else '已检查骑士团签到'
        if st.get('guild_requested_white_existing'):
            return done(f'{visit}；已有本人白花请求，不重发；已逐条核实捐赠 {count} 份')
        if st.get('guild_requested'):
            return done(f'{visit}；已核实百花请求；已逐条核实捐赠 {count} 份')
        return skip(f'{visit}；未核实本人百花请求，不替换现有请求；已逐条核实捐赠 {count} 份')
    if s.has(r'暂无(?:捐赠|捐贈|支援)?请求|暫無(?:捐赠|捐贈|支援)?請求|没有(?:其他)?(?:支援)?请求|沒有(?:其他)?(?:支援)?請求',(.15,.20,.95,.86)):
        return result()
    # If the layout renders a request as an icon without a readable label, never
    # guess the item from its colour or candidates from sorted order.
    if buttons and not whites:
        return wait('捐赠列表的材料身份读不清，不能确认哪些是白花')
    visible=tuple(sorted((norm(t.text),round(t.center[1]/s.h,2)) for t in s.matches(r'.{1,26}',(.09,.215,.977,.925),.90)))
    if not visible:return wait('等待捐赠列表载入')
    finger=repr(visible)
    if st.get('guild_scroll_finger')==finger:
        if any(s.one(WHITE,roi(s,b,.25,.55),.95) and (s.accent(b) or s.accent(b,warm=True)) for b in buttons):
            # Buttons that remain enabled in a row without proofs are not
            # indistinguishable from a new actionable request.
            return wait('仍有亮起、尚未由本次核实的白花行，不标为全部完成')
        return result()
    if st.get('scroll',0)>=18:return skip('列表底未确认；已保留各笔捐赠回执，不标为全部处理')
    # JSON stores arrays; normalize the visual signature across a worker restart.
    st['guild_scroll_finger']=finger
    return Decision('scroll','检查捐赠列表下方的白花请求',key='guild_list')

def receipt(s,p,st):
    k=p['key']
    if k=='guild_attend' and landing(s) and s.has(ATTENDED,ATTEND_BOX):
        return Decision('settled','骑士团明确显示当天已签到')
    if k=='guild_request':
        if donation_page(s) and (s.has(r'(?:已请求支援|已請求支援|请求支援中|請求支援中)[:：]?百花',(.025,.1,.92,.96))
                or s.has(REQUEST_ACTIVE,(.025,.10,.92,.96)) and s.has(HUNDRED,(.025,.10,.53,.78))):
            return Decision('settled','百花进入当前支援请求')
    if k=='guild_donate':
        d=st.get('guild_donate_proof') or {}
        reward=(s.has('获得奖励|獲得獎勵',(.38,.16,.62,.30))
                and s.regional_one(r'成功支[援报報搜][,，]?[已巳]获得下列的奖励[。.]?',(.27,.274,.74,.352),.79))
        if reward and d.get('cap'):
            line=s.regional_one(r'[(（]?今日支[援报報搜]上限[:：]?[0-9]{1,3}/[1-9][0-9]{0,2}[)）]?',(.27,.315,.74,.389),.79)
            close=s.regional_one(r'(?:×)?点击关闭',(.38,.68,.63,.79),.88)
            if line and close:
                after,limit=map(int,re.findall(r'[0-9]+',norm(line.text)))
                if limit==d['cap'][1] and after>d['cap'][0] and count_for(s,CURRENT)==(after,limit):
                    return Decision('settle_close',f'白花支援成功的独立奖励回执，额度 {d["cap"][0]}→{after}/{limit}',close)
        if donation_page(s) and d.get('cap'):
            cap,stocks=support_records(s)
            if cap and cap[1]==d['cap'][1] and cap[0]>d['cap'][0] and any(x==d['stock']-1 for x in stocks):
                return Decision('settled','当日支援额度消耗增加，白花库存减少 1；已核实本次捐赠')
    # Native confirmation must name both the authorized action and exact item.
    item=HUNDRED if k=='guild_request' else WHITE
    if k in ('guild_request','guild_donate'):
        prompt=(r'(?:确定|確定|确认|確認)?(?:要)?(?:请求|請求).{0,10}支援.{0,10}' if k=='guild_request'
                else r'(?:确定|確定|确认|確認)?(?:要)?(?:捐赠|捐贈).{0,16}')
        yn=s.has(r'取消',NO) and s.one(r'确认|確認|确定|確定|请求|請求|捐赠|捐贈',YES,.97)
        identity=s.has(prompt+r'(?:'+item+r')[?？]?',(.20,.19,.79,.68)) or (
            s.has(prompt+r'[?？]?',(.20,.19,.79,.68)) and s.has(item,(.33,.29,.67,.59)))
        if yn and identity and not p.get('confirmed') and not s.has(r'.*(?:购买|購買|天空石|充值).*',MIDDLE):
            return Decision('confirm','只确认已经预留的指定花朵操作',yn)
    # Never treat an unrelated generic success/award layer as a donation receipt.
    label={ 'guild_attend':r'(?:签到|簽到|出席)(?:成功|完成)|(?:签到|簽到|出席)奖励',
            'guild_request':r'(?:已请求|已請求|请求成功|請求成功).{0,12}百花|百花.{0,12}(?:请求成功|請求成功)',
            'guild_donate':r'(?:捐赠|捐贈|支援)(?:成功|完成)' }[k]
    if s.has(label,(.22,.15,.79,.67)):
        b=s.one(r'确认|確認|确定|確定|(?:×)?(?:点击|點擊)?关闭|關閉',(.27,.55,.78,.99),.96)
        if b and not s.has(r'取消|购买|購買|充值',MIDDLE):
            return Decision('settle_close','游戏明确回执：'+k,b)
    return wait('等待该骑士团操作的独立结果；不会重复提交')
