"""Optional limited events. Derive availability from the selected in-game page."""
import time
from daily_vision import *
from daily_model import EVENTS_PRE,EVENTS_POST

ROYAL_MAID = r"王[宫宮]女[仆僕][的の]日常"
MAID_PROGRESS = (.64,.37,.82,.455)
MAID_STEPS = tuple(range(50,401,50))

def claim_button(s,region=(.22,.20,.99,.98)):
    for t in sorted(s.matches('领取|领取奖励|全部领取|一键领取',region,.96),key=lambda t:(round(t.center[1]/s.h,2),t.center[0])):
        if s.accent(t) or s.accent(t,warm=True):return t
    return None

def green_check(s,rect):
    import numpy as np,cv2
    rgb=np.asarray(s.crop(rect)).astype('int16')
    if not rgb.size:return False
    r,g,b=rgb.transpose(2,0,1)
    mask=((g>105)&(g>1.25*r)&(g>1.6*b)).astype('uint8')
    _,_,stats,_=cv2.connectedComponentsWithStats(mask)
    return any(.008<w/s.w<.035 and .008<h/s.h<.038 and area>w*h*.22 for x,y,w,h,area in stats[1:])

SUPPORT_REWARD_CHECK=(.827,.674,.876,.718)
SUPPORT_PET_CHECK=(.681,.880,.720,.928)

def ras_progress(s):
    if not s.has('照彻深渊之光进度',(.19,.80,.38,.89)):return None
    p=s.one(r'\d{1,6}/\d{1,6}',(.31,.846,.48,.898),.86)
    return tuple(map(int,norm(p.text).split('/'))) if p else None

def ras_claim(s,st):
    for btn in s.matches('领取|领取奖励',(.67,.31,.82,.76),.95):
        y=btn.center[1]/s.h
        hit=s.red_dot((.668,y-.061,.698,y-.015))
        found=s.matches(r'.*\d+/\d+.*',(.17,max(.29,y-.07),.57,min(.77,y+.04)),.88)
        if hit and any(int(m[1])>=int(m[2])>0 for t in found if (m:=re.search(r'(\d+)/(\d+)',norm(t.text)))):
            before=ras_progress(s)
            quantity=s.one(r'\d{1,3}',(.582,max(.30,y-.02),.642,min(.79,y+.058)),.88)
            if before:
                minimum=int(norm(quantity.text)) if quantity else 1
                st['ras_receipt']={'before':before[0],'cap':before[1],'reward':minimum,'row_labels':[norm(t.text) for t in found]}
                return tap(btn,'领取照彻深渊之光红点行已达成奖励','claim')
    close=s.one('(?:×)?点击关闭',(.41,.93,.59,1),.87)
    return Decision('finish_close','照彻深渊之光没有其他明确可领取条目',close) if close else done('未核实其他起源拉斯奖励')

def calendar(s):
    """Recognize the next free day only: contiguous rose stamps + a unique golden day border.
    A missing-day counter and the separate blue 补签 button are never click targets.
    """
    import numpy as np
    if not (s.has('完成记录',(.76,.47,.99,.77)) and s.has('漏签天数',(.73,.73,.91,.90))
            and len(s.matches(r'clear|finish',(.666,.04,.76,.94)))>=3):return None
    rgb=np.asarray(s.image.resize((960,540))).astype('int16')
    stamped=[];gold=[]
    for row in range(6):
        for col in range(7):
            x=round(256+62.45*col);y=round(85+78.4*row)
            reg=rgb[y-16:y+16,x-16:x+16];r,g,b=reg.transpose(2,0,1)
            stamped.append(((r>115)&(r>g*1.9)&(r>b*1.85)&(g<76)).mean()>.33)
            top=rgb[y-27:y-19,x-14:x+14];r,g,b=top.transpose(2,0,1)
            gold.append(((r>212)&(g>167)&(r>b+43)&(g>b+18)).mean()>.21)
    try:n=stamped.index(False)
    except ValueError:return None
    if any(stamped[n:]) or not gold[n] or sum(gold[j] for j in range(n,len(gold)))!=1:return None
    return n,s.point((256+62.45*(n%7))/960,(85+78.4*(n//7))/540,'当前可签到的日历格')
def _maid_grid(s):
    """Locate the eight parchment columns in this frame, not eight guessed taps.

    Milestone OCR is cross-checked separately. This visual layout is shared by the
    captured second/third cycles; another layout remains unknown rather than
    inheriting coordinates. All CV dimensions below refer to the OCR's 1600x900
    reference size, so the same evidence works on native and reduced previews.
    """
    import cv2,numpy as np
    from PIL import Image
    if not 1.74 < s.w/s.h < 1.82:return None
    rgb=np.asarray(s.image.resize((1600,900),Image.Resampling.BICUBIC)).astype('int16')
    r,g,b=rgb.transpose(2,0,1)
    parchment=((r>155)&(g>145)&(b>115)&(r>=g)&(g>=b)&(r-b<90)).astype('uint8')
    parchment[:420]=0;parchment[780:]=0;parchment[:,:350]=0
    _,_,stats,_=cv2.connectedComponentsWithStats(parchment)
    columns=sorted((tuple(int(v) for v in z[:4]) for z in stats[1:]
                    if 96<=z[2]<=156 and 280<=z[3]<=355 and z[4]>.40*z[2]*z[3]),key=lambda z:z[0])
    if len(columns)!=8:return None
    xs=[x+w/2 for x,y,w,h in columns];ws=[w for x,y,w,h in columns]
    ys=[y for x,y,w,h in columns];hs=[h for x,y,w,h in columns]
    gaps=[b-a for a,b in zip(xs,xs[1:])]
    if (not 380<columns[0][0]<490 or max(gaps)-min(gaps)>9 or min(gaps)<125
        or max(gaps)>150 or max(ws)-min(ws)>12 or max(ys)-min(ys)>8
        or max(hs)-min(hs)>12 or any(x+w>=1580 for x,y,w,h in columns)):
        return None
    return rgb,columns


def _maid_page(s):
    """Require the real event, current cycle, numeric progress and coherent grid.

    The crossed-swords icon can be OCR'd as X. Missing/garbled milestone text is
    tolerated only when six other high-confidence labels (including both ends)
    independently establish the ordered eight-column grid. Conflicting numbers
    are never corrected into the expected ones.
    """
    if not (s.has('活动',HEADER) and s.has(ROYAL_MAID,(.65,.16,.995,.35))):return None
    if s.has(r'取消|确认|确定|兑换|购买|充值|获得奖励|获得道具|(?:×)?(?:点击)?关闭',MIDDLE):return None
    cycle=s.one(r'([1-7])周目[进進]行中',(.25,.30,.45,.39),.92)
    progress=s.one(r'(?:[x×✕]|[进進]度[:：]?)?([0-9]{1,3})/400',MAID_PROGRESS,.94)
    if not progress:
        progress=s.regional_one(r'([0-9]{1,3})/400',(.70,.385,.785,.443),.94)
    if not cycle or not progress:return None
    current=int(re.search(r'([0-9]{1,3})/400',norm(progress.text))[1])
    if not 0<=current<=400:return None
    grid=_maid_grid(s)
    if grid is None:return None
    rgb,columns=grid;seen={};ys=[]
    for token in s.matches(r'[x×✕]?(?:50|100|150|200|250|300|350|400)',(.25,.86,.97,.925),.92):
        x,y=token.center[0]*1600/s.w,token.center[1]*900/s.h
        owners=[i for i,(a,b,w,h) in enumerate(columns) if a-8<=x<=a+w+8 and b+h+5<=y<=b+h+65]
        if len(owners)!=1:return None
        i=owners[0];value=int(re.search(r'[0-9]+',norm(token.text))[0])
        if value!=MAID_STEPS[i] or i in seen:return None
        seen[i]=value;ys.append(y/900)
    # A sword icon can spoil a label's OCR score. Re-read only missing numeral
    # fields in this same frame; never lower confidence or substitute a number.
    for i,(x,y,w,h) in enumerate(columns):
        if len(seen)>=6 and 0 in seen and 7 in seen:break
        if i in seen:continue
        roi=((x+w*.40)/1600,(y+h+5)/900,(x+w+4)/1600,(y+h+50)/900)
        local=s.local_matches(r'50|100|150|200|250|300|350|400',roi,.94)
        if len(local)>1:return None
        if local:
            value=int(norm(local[0].text))
            if value!=MAID_STEPS[i]:return None
            seen[i]=value;ys.append(local[0].center[1]/s.h)
    if len(seen)<6 or 0 not in seen or 7 not in seen or max(ys)-min(ys)>.025:return None
    label_y=sum(ys)/len(ys)
    labels={n:((x+w/2)/1600,label_y) for n,(x,y,w,h) in zip(MAID_STEPS,columns)}
    return dict(current=current,cycle=int(re.search(r'[1-7]',norm(cycle.text))[0]),
                columns=columns,rgb=rgb,labels=labels)


def maid_scores(s):
    page=_maid_page(s)
    return (page['current'],page['labels']) if page else None


def _maid_item_mark(rgb,cx,cy,side):
    """Observe one item, including its own orange dot or check-shaped receipt.

    A green leaf icon is NOT a receipt. The check has two joined strokes, a
    top-left notch and an empty lower-right corner, unlike leaf artwork/blobs.
    """
    import cv2,numpy as np
    x,y=round(cx-side/2),round(cy-side/2);edge=round(side)
    tile=rgb[y:y+edge,x:x+edge]
    if tile.shape[:2]!=(edge,edge):return 'unknown'
    rims=(tile[:6],tile[-6:],tile[:,:6],tile[:,-6:])
    if tile.std()<14 or any(np.median(rim)>200 for rim in rims):return 'unknown'
    corner=rgb[y-13:y+16,x-13:x+16];r,g,b=corner.transpose(2,0,1)
    orange=((r>150)&(r>g*1.55)&(g>b*1.4)&(b<90)).astype('uint8')
    _,_,dots,_=cv2.connectedComponentsWithStats(orange)
    dots=[z for z in dots[1:] if 6<=z[2]<=24 and 6<=z[3]<=24
          and .72<=z[2]/z[3]<=1.4 and z[4]>.60*z[2]*z[3]]
    r,g,b=tile.transpose(2,0,1)
    green=((g>105)&(g>1.25*r)&(g>1.6*b)).astype('uint8')
    _,components,marks,_=cv2.connectedComponentsWithStats(green);checked=False
    for k,(a,b,w,h,area) in enumerate(marks[1:],1):
        if not (.26<=w/side<=.47 and .16<=h/side<=.37 and 1.25<=w/h<=1.85
                and .25<area/(w*h)<.63):continue
        # An overlaid check is central; green art near an icon's edge is not.
        if abs(a+w/2-edge/2)>side*.18 or abs(b+h/2-edge/2)>side*.18:continue
        m=(components[b:b+h,a:a+w]==k)
        def fill(x1,y1,x2,y2):
            return m[round(y1*h):round(y2*h),round(x1*w):round(x2*w)].mean()
        if (fill(0,0,.45,.25)<.12 and fill(.65,0,1,.30)>.30
            and fill(0,.25,.35,.65)>.25 and fill(.25,.65,.65,1)>.35
            and fill(.75,.75,1,1)<.10):checked=True
    if len(dots)==1 and not checked:return 'claimable'
    if checked and not dots:return 'claimed'
    return 'unknown'


def _maid_items(s,page):
    for n,(x,y,w,h) in zip(MAID_STEPS,page['columns']):
        # These offsets describe item positions inside observed parchment bounds.
        # Every item still needs its own visual square and claim/receipt marker.
        rows=(.478,) if n<300 else (.293,.665)
        for slot,offset in enumerate(rows):
            cx=x+w/2;cy=y+h*offset;side=w*.72
            label=f"{n} 分第 {slot+1} 项"
            yield dict(milestone=n,slot=slot,identity=f"{page['cycle']}:{n}:{slot}",
                       status=_maid_item_mark(page['rgb'],cx,cy,side),
                       target=s.point(cx/1600,cy/900,label))


def maid_event(s,st):
    if st.get('pending',{}).get('key')=='claim_maid':return maid_receipt(s,st)
    page=_maid_page(s)
    if page is None:return wait('等待王宫女仆当前周目、分数和奖励栏；不把未识别当作已领')
    current=page['current'];verified=st.get('maid_verified_items',{})
    reached=[item for item in _maid_items(s,page) if item['milestone']<=current]
    unresolved=[]
    for item in reached:
        if item['status']=='claimed' or item['identity'] in verified:continue
        if item['status']=='claimable':
            st['maid_pending_milestone']=item['milestone']
            st['maid_pending_item']={key:item[key] for key in ('identity','milestone','slot')}
            st['maid_pending_item'].update(cycle=page['cycle'],score=current)
            return tap(item['target'],f"领取王宫女仆第 {page['cycle']} 周目 {item['target'].text}（该项有橙点）",'claim_maid')
        unresolved.append(item)
    if unresolved:
        return wait(f'王宫女仆仍有 {len(unresolved)} 项已达奖励状态不明；不重复已核实项、不点未解锁格')
    return done(f"王宫女仆：第 {page['cycle']} 周目 {current}/400，{len(reached)} 项已达奖励均有逐项已领证据")


def maid_receipt(s,st):
    item=st.get('maid_pending_item') or {};pending=st.get('pending') or {}
    n=item.get('milestone');slot=item.get('slot');cycle=item.get('cycle')
    identity=f'{cycle}:{n}:{slot}'
    if (pending.get('key')!='claim_maid' or n not in MAID_STEPS or type(cycle) is not int
        or not 1<=cycle<=7 or type(slot) is not int or slot not in ((0,) if n<300 else (0,1))
        or item.get('identity')!=identity or type(item.get('score')) is not int
        or not n<=item['score']<=400):
        return wait('缺少原领取项的周目与位置证据；不会猜测回执或重复点击')
    page=_maid_page(s)
    if page and page['cycle']==cycle and page['current']>=n:
        for observed in _maid_items(s,page):
            if observed['identity']==identity and observed['status']=='claimed':
                proof=f'同一第 {cycle} 周目 {n} 分第 {slot+1} 项已显示独立绿勾'
                st.setdefault('maid_verified_items',{})[identity]=proof
                return Decision('settled',proof)
    # Bind a complete independent result popup to the one persisted pending item.
    # Neither a tap nor disappearance of the orange dot is completion evidence.
    if (st.get('event_open')=='王宫女仆的日常'
        and s.has(r'获得奖励|获得道具|领取成功',(.30,.12,.70,.43))
        and s.has(r'已获得奖励[。.]?|已獲得獎勵[。.]?|已获得以下道具[。.]?',(.25,.24,.77,.55))
        and not s.has(r'.*(?:取消|购买|購買|充值|兑换|兌換|天空石|钻石).*',MIDDLE)):
        close=s.regional_one(r'(?:×)?(?:点击)?关闭|确认|确定',(.30,.54,.71,.98),.92)
        if close:
            proof=f'第 {cycle} 周目 {n} 分第 {slot+1} 项收到独立奖励弹窗'
            st.setdefault('maid_verified_items',{})[identity]=proof
            return Decision('settle_close',proof,close)
    return wait('等待本周目这一项的绿勾或完整奖励回执；不会重复点击')

def epic_task_panel(s):
    return bool(s.one('每日任务',(.15,.11,.37,.24),.94) and s.one('赛季任务',(.31,.11,.51,.24),.94)
                and len(s.matches(r'.*\d+/\d+.*',(.14,.24,.66,.91),.91))>=2
                and not s.has('取消|确定|确认|充值|复活|获得奖励|获得道具',MIDDLE))

def epic_task_close(s):
    return s.regional_one(r'(?:[×xX?？])?(?:点击|轻触后)关闭',(.39,.92,.62,.995),.89)

def events(s,step,st):
    name=step.name
    if name=='史诗之路' and st.get('tasks_open') and s.has('每日任务',(.15,.11,.37,.24)) and s.has('赛季任务',(.31,.11,.51,.24)):
        close=epic_task_close(s)
        if st.get('event_until',0)<=time.time():
            return Decision('finish_close','活动有效期无法继续核实',close) if close else skip('活动已结束')
        for claim in s.matches('领取|领取奖励',(.68,.24,.86,.91),.96):
            yy=claim.center[1]/s.h
            counters=s.matches(r'.*?\d+/\d+.*',(.14,yy-.061,.63,yy+.061),.92)
            if any(int(m[1])>=int(m[2])>0 for t in counters if (m:=re.search(r'(\d+)/(\d+)',norm(t.text)))) and (s.accent(claim) or s.accent(claim,warm=True)):
                return tap(claim,'领取本行已达成的史诗之路任务','claim')
        summary=repr([(norm(t.text),round(t.center[1]/s.h,2)) for t in s.matches(r'.*\d+/\d+.*',(.14,.24,.66,.91),.86)])
        if st.get('epic_rows')!=summary and st.get('epic_swipes',0)<8:
            st['epic_rows']=summary;st['epic_swipes']=st.get('epic_swipes',0)+1
            return Decision('scroll','检查当前任务栏下方奖励',key='epic')
        if not st.get('season_tasks'):
            tab=s.one('赛季任务',(.31,.11,.51,.24),.95)
            if tab:
                st.pop('epic_rows',None);st['epic_swipes']=0
                return tap(tab,'检查赛季任务，不点前往或兑换','season_tasks')
        return Decision('finish_close','已检查每日及赛季任务，没有更多可领取项',close) if close else skip('没有更多可领取项')
    if name=='起源拉斯' and st.get('ras_open') and s.has('照彻深渊之光',(.36,.075,.65,.19)):return ras_claim(s,st)
    if s.lobby:
        if name=='起源拉斯':
            label=s.one(name,(.55,.84,.71,.99))
            if not label:label=s.template('ras_lobby',(.48,.82,.70,1),.87)
            return tap(label,'打开起源拉斯') if label else skip('大厅没有可核实的起源拉斯入口')
        if name=='召唤支援':
            from daily_event_navigation import catalog_entry
            return catalog_entry(s,st) or wait('等待安全的活动入口')
        t=s.one('活动',(0,.25,.18,.92))
        return tap(t,'查看本期活动') if t else skip('大厅没有活动入口')
    if name=='起源拉斯' and s.has(name,HEADER):
        label=s.one('照彻深渊之光|照徹深淵之光',(.025,.55,.34,.84),.86) or s.template('ras_card',(.10,.68,.29,.80),.86)
        if label:
            if s.red_dot((.046,.60,.098,.686)):return tap(label,'只查看有红点的左上任务','ras_open')
            return done('照彻深渊之光卡片没有红点')
        if st.get('ras_open') and s.has('照彻深渊之光',(.01,0,.70,.29)):
            btn=claim_button(s)
            return tap(btn,'领取已达成奖励','claim') if btn else done('没有可核实的可领取奖励')
        return wait('等待起源拉斯左侧任务卡载入，不推断无奖励、不点其他区域')
    if name=='召唤支援':
        from daily_event_navigation import directory_ready
        if not directory_ready(s):return wait('等待活动目录')
    elif not s.has('活动',HEADER):return wait('等待活动目录')
    title=ROYAL_MAID if name=='王宫女仆的日常' else re.escape(name)
    left=s.one(title,(.004,.084,.205,.988),.83)
    # Require an independent content or selection mark before any reward input.
    selected=s.has(title,(.205,.019,1,.90))
    if name=='一起收集胡萝卜' and left and s.has('今日获得胡萝卜',(.34,.23,.71,.46)):
        selected=True
    if left and not selected:
        y=left.center[1]/s.h
        import numpy as np
        chip=np.asarray(s.crop((.001,max(.08,y-.025),.014,min(.99,y+.026))))
        selected=chip.mean()<95 and st.get('event_open')==name
    if not selected:
        if left:return tap(left,'查看 '+name,'event_tab')
        visible=tuple(sorted((norm(t.text),round(t.center[1]/s.h,2)) for t in s.matches(r'.{2,24}',(.002,.09,.204,.98),.81)))
        if not visible:return skip('活动列表没有可识别的项目')
        stamp=repr(visible);direction=st.get('event_direction','up')
        if stamp==st.get('event_list_stamp'):
            if direction=='down':return skip('已检查到活动列表末尾，未找到 '+name)
            direction='down'
        if st.get('scroll',0)>=16:return skip('本期活动目录中未找到 '+name)
        st.update(event_direction=direction,event_list_stamp=stamp)
        return Decision('scroll','浏览活动列表',key='events_up' if direction=='up' else 'events')
    when=s.live_time()
    if when:
        units={'天':86400,'小时':3600,'小時':3600,'分':60,'秒':1}
        duration=sum(int(n)*units[u] for n,u in re.findall(r'(\d+)\s*(天|小时|小時|分|秒)',when))
        if duration<=0:return skip('剩余时间已到；不执行该活动')
        st.update(event_time=when,event_until=time.time()+duration)
    elif not (st.get('tasks_open') and st.get('event_until',0)>time.time()):
        return skip('活动页面未显示有效剩余时间；不按固定重置时间执行')
    if name=='王宫女仆的日常':return maid_event(s,st)
    if name=='召唤支援':
        from daily_support import support_action
        return support_action(s,st)
    if name=='完成记录':
        b=s.one('签到|签到领取|领取今日奖励',(.72,.78,.997,.99),.96)
        if b and s.accent(b):return tap(b,'领取当日签到','claim')
        day=calendar(s)
        if day and left:
            yy=left.center[1]/s.h
            if s.red_dot((.001,max(.08,yy-.047),.028,yy-.009)):
                st['calendar_day']=day[0]
                return tap(day[1],f'领取连续已签记录后的第 {day[0]+1} 天免费签到','claim_calendar')
        return done('当前没有独立可核实的今日奖励；不点补签')
    if name=='史诗之路':
        b=s.one('任务|查看任务|任务列表',(.21,.31,.99,.984))
        if b and not st.get('tasks_open'):return tap(b,'打开史诗之路的任务列表','tasks_open')
    b=claim_button(s)
    return tap(b,'领取 '+name+' 已达成的奖励','claim') if b else done('没有亮起的可领取奖励')
