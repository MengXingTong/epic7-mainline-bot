"""Read-only cost discovery and an individually verified, opt-in mailbox refill."""
from dataclasses import dataclass
from time import monotonic
import re
from daily_vision import norm
from daily_aux import blocked
import daily_managed as managed

HEADER_ENERGY=(.37,.006,.74,.105)
COST=(.425,.34,.703,.401)
MAIL_TITLE=r'(?:游戏)?(?:邮件|邮箱|信箱|郵箱|收件箱|信件箱)'
MAIL_LIST=(.14,.21,.95,.89)
ENERGY=r'(?:行动力|行動力|体力|體力)'
COUNT=r'[1-9]\d{0,4}'
ATTACH=r'(?:附件|奖励|獎勵)(?:数量|數量)?[:：]?(?:仅|僅)?(?:1(?:件|项|項|种|種)?|1/1)'
RECEIVE=r'(?:领取|領取|收取)'

def is_energy_row(row):
    # Urgent Tasks check the current verified entry quote and never trigger mail refill.
    return row['category'] not in ('异界之隙','紧急任务') and row['level']!='异界'

def remaining(rows,ix,partial=0,*,adopt=False):
    # A drain row has no fixed deficit; neither it nor rows after it may
    # prefetch mail that the earlier drain would consume.
    first_drain=next((n for n,row in enumerate(rows) if n>=ix and row.get('clear_energy')),len(rows))
    return [(n,row,row['count']-(partial if n==ix else 0)) for n,row in enumerate(rows)
            if ix<=n<first_drain and not(adopt and n==0) and is_energy_row(row)
            and row['count']>(partial if n==ix else 0)]

def total_cost(plan,quotes):
    # None never means zero. Zero denotes positively locked/no-record only.
    if any(type(quotes.get(n)) is not int or quotes[n]<0 for n,_,_ in plan):return None
    return sum(quotes[n]*left for n,_,left in plan)

def balance(s):
    label=s.one(ENERGY+r'[:：]?[0-9]{1,5}/[0-9]{1,5}',HEADER_ENERGY,.96)
    if label:
        n,cap=map(int,re.findall(r'\d+',norm(label.text)))
        return n if cap>0 else None
    if not hasattr(s,'image'):return None
    ico=s.template('energy_header',HEADER_ENERGY,.88)
    if not ico:return None
    x,y=ico.center;x/=s.w;y/=s.h
    t=s.one(r'\d{1,5}/[1-9]\d{0,4}',(x,y-.030,min(.76,x+.115),y+.031),.95)
    return int(norm(t.text).split('/')[0]) if t else None

def unit_cost(s,row):
    if not is_energy_row(row) or not managed.settings(s) or not managed.stage_id(s,row):return None
    named=s.one(ENERGY+r'[:：]?[1-9]\d{0,3}',COST,.95)
    if named:return int(re.search(r'\d+',norm(named.text))[0])
    field=s.one(r'1次消耗货币|每次消耗货币|1次消耗貨幣',(.425,.33,.60,.412),.93)
    value=managed.amount(s,(.640,.343,.685,.396))
    ico=s.template('energy',(.605,.340,.663,.402),.90) if field else None
    if not ico and field:ico=s.template('managed_energy',(.605,.340,.663,.402),.90)
    return value if field and ico and type(value) is int and value>0 else None

def quote(v,step,cfg):
    """Navigate only. Do not pass any paying, adjusting or starting action."""
    from daily_farm import farm
    from daily_vision import HEADER
    row=cfg['rows'][step.row]
    if not v.lobby():return None
    st={};last=None;end=monotonic()+24
    while monotonic()<end:
        s=v.read()
        if blocked(s):return None
        if managed.settings(s):
            value=unit_cost(s,row)
            if value is not None:return value
            v.control.sleep(.33);continue
        if s.has('准备战斗',HEADER) and managed.no_record(s):
            d=farm(s,step,cfg,st)
            return 0 if d.kind=='skip' and '尚无通关记录' in d.reason else None
        d=farm(s,step,cfg,st)
        if d.kind=='skip' and '尚未解锁' in d.reason:return 0
        if d.kind in ('skip','block','done'):return None
        sig=(d.kind,d.key,d.reason,d.target.center if d.target else None)
        if d.kind=='back':
            if sig==last or not v.back(s):return None
            st.pop('chosen',None)
        elif d.kind=='scroll':
            path={'right':(.86,.60,.28,.60),'left':(.28,.60,.84,.60),'kinds':(.90,.86,.90,.27)}.get(d.key)
            if not path:return None
            v.scroll(path);st['scroll']=st.get('scroll',0)+1
        elif d.kind=='tap' and d.key in ('','select_kind','managed_open'):
            if sig==last:
                v.control.sleep(.35);continue
            v.tap(d.target)
            if d.key=='select_kind':st['chosen']=True
            elif d.key=='managed_open':st['managed_open']=True
        else:
            v.control.sleep(.33);continue
        last=sig
    return None

@dataclass(frozen=True)
class Mail:
    fingerprint:str
    amount:int
    button:object=None

def inbox(s):
    return s.has(MAIL_TITLE,(.015,.018,.70,.21)) and s.has(r'(?:收件箱|普通|一般|所有邮件|邮件列表|全部领取|領取全部|一键领取|全部領取)',(.04,.063,.96,.32))

def eligible(s):
    """Free-text titles never prove an attachment. Need one typed or icon-backed amount,
    an independently identified single-attachment row and its own enabled button."""
    if not inbox(s) or blocked(s):return []
    controls=sorted(s.matches(RECEIVE,(.66,.23,.965,.88),.95),key=lambda t:t.center[1])
    out=[]
    for i,btn in enumerate(controls):
        x,y=btn.center;x/=s.w;y/=s.h
        # A large top bulk button or a per-page confirmation is never a row button.
        if x<=.72:continue
        above=controls[i-1].center[1]/s.h if i else .20
        below=controls[i+1].center[1]/s.h if i+1<len(controls) else .91
        lo=max(y-.055,(above+y)/2);hi=min(y+.056,(below+y)/2)
        reg=(.16,lo,.77,hi)
        typed=s.one(ENERGY+r'(?:[x×:+：]|奖励[:：])?'+COUNT,(.34,lo,.77,hi),.96)
        pure=s.one(ATTACH,(.15,lo,.78,hi),.94)
        if not pure:
            # Some layouts provide a single attachment tile rather than a count label.
            # An explicit typed one-item receipt still has to be visible; titles only are never enough.
            pure=s.one(r'(?:唯一附件|附件[:：])'+ENERGY+r'[x×:+：]'+COUNT,(.34,lo,.77,hi),.96)
            typed=typed or pure
        if not(pure and typed):
            # Native one-item Inbox layouts sometimes render the attachment as a
            # small stamina icon and a number, not a name. Both the text subject
            # (explicit stamina reward) and that rendered currency slot must agree.
            one_slot=(.48,lo,.785,hi)
            native=s.one(r'.*(?:行动力|行動力|体力|體力)(?:奖励|獎勵|补给|補給|补偿|補償).*',(.16,lo,.52,hi),.95)
            icon=(s.template('energy',one_slot,.92) or s.template('managed_energy',one_slot,.92)) if native else None
            if icon:
                x0,y0=icon.center;x0/=s.w;y0/=s.h
                number=s.one(r'(?:[x×])?'+COUNT,(x0+.009,max(lo,y0-.015),min(.785,x0+.116),min(hi,y0+.035)),.96)
                totals=s.matches(r'(?:[x×])?'+COUNT,one_slot,.90)
                if number and len(totals)==1:pure=native;typed=number
        if not pure or not typed or not s.accent(btn) or s.has(r'.*(?:生命之叶|生命之葉|金币|金幣|天空石|书签|書籤|及其他|其他奖励|獎勵箱|礼包箱|英雄|企鹅|企鵝).*',reg):continue
        size=int(re.search(r'([0-9]+)$',norm(typed.text))[1])
        # Need a stable, independently visible source+subject descriptor for reopening and replay checks.
        titles=sorted({norm(t.text) for t in s.tokens if t.score>=.91 and .16<=t.center[0]/s.w<=.72 and lo<=t.center[1]/s.h<=hi and t not in (typed,pure,btn) and re.search(r'[\u3400-\u9fff]{2}',norm(t.text))})
        if not titles and pure!=typed and re.search(r'[\u3400-\u9fff]{3}',norm(pure.text)) and not re.fullmatch(ATTACH,norm(pure.text)):
            titles=[norm(pure.text)]
        if titles:out.append(Mail('|'.join([*titles,str(size)]),size,btn))
    found=[r.fingerprint for r in out]
    return [r for r in out if found.count(r.fingerprint)==1]

def choose_subset(items,deficit):
    """Minimize excess, then number of claims; do not partially drain mail."""
    if type(deficit) is not int or deficit<=0:return []
    items=list(items)
    if not items or sum(m.amount for m in items)<deficit:return []
    if any(m.amount<=0 for m in items) or len({m.fingerprint for m in items})!=len(items):return []
    best={0:()}
    ceiling=deficit+max(r.amount for r in items)-1
    for ix,m in enumerate(items):
        for subtotal,indices in list(best.items()):
            total=subtotal+m.amount
            if subtotal>=deficit or total>ceiling:continue
            proposal=indices+(ix,)
            if total not in best or (len(proposal),proposal)<(len(best[total]),best[total]):best[total]=proposal
    sums=[n for n in best if n>=deficit]
    return [items[i] for i in best[min(sums)]] if sums else []

def mail_entry(s):
    if not s.lobby or blocked(s):return None
    return s.one(MAIL_TITLE,(.71,0,1,.15),.94) or s.template('mail_lobby',(.83,.006,.94,.091),.93)

def scan(v):
    """Only scroll a verified inbox; then revisit the singular selected row."""
    found={}
    for direction in ((.61,.32,.61,.793),(.61,.793,.61,.32)):
        previous=None
        for _ in range(27): # Inbox holds up to 100, not one screen of saved mail.
            s=v.read()
            if not inbox(s) or blocked(s):return None
            if direction[1]>.40:
                for row in eligible(s):found[row.fingerprint]=row
            sig=tuple((norm(t.text),round(t.center[1]/s.h,2)) for t in s.tokens if .21<t.center[1]/s.h<.88 and .16<t.center[0]/s.w<.91)
            if previous==sig:break
            previous=sig;v.scroll(direction)
        else:return None
    return found

def find(v,fingerprint):
    previous=None
    for _ in range(27):
        s=v.read()
        if not inbox(s) or blocked(s):return None
        hits=[m for m in eligible(s) if m.fingerprint==fingerprint]
        if len(hits)==1:return hits[0]
        sig=tuple((norm(t.text),round(t.center[1]/s.h,2)) for t in s.tokens if .22<t.center[1]/s.h<.88)
        if sig==previous:return None
        previous=sig;v.scroll((.61,.33,.61,.80))
    return None

def replenish(v,need,initial,record,persist):
    """Reconcile a single post-click receipt and exact independent stamina; never retry ambiguity."""
    if record.get('pending'):return '上一次单封邮件未核实到账；保留原记录，不重复领取'
    current=initial
    while current<need:
        s=v.read();fresh=balance(s) if s.lobby else None
        if fresh is None:return '未能核实当前行动力余额，不领取邮件'
        current=fresh
        if current>=need:break
        entry=mail_entry(s)
        if not entry:return '未识别到邮箱入口，未领取'
        v.tap(entry)
        ready,_=v.until(lambda ss:True if inbox(ss) and not blocked(ss) else None)
        if not ready:return '未识别到可核实的邮箱页面，未领取'
        found=scan(v)
        if found is None:
            v.lobby();return '信箱没有读完整，无法安全挑选最少超领的组合；未继续领取'
        already={x['fingerprint'] for x in record.get('claimed',[])}
        choice=choose_subset([m for k,m in found.items() if k not in already],need-current)
        if not choice:
            v.lobby()
            return '可核实的纯行动力邮件不够覆盖缺口，未再领取；未使用全部领取'
        m=find(v,choice[0].fingerprint)
        if not m or m.amount!=choice[0].amount:
            v.lobby()
            return '同一封邮件或其行动力数量已变化，未点击领取'
        s=v.screen
        if not inbox(s) or blocked(s):return '原单封邮件画面已变化，不领取'
        live=balance(s)
        if live is not None:
            if live>=need:v.lobby();return f'核对时余额已有 {live}；不再领邮件'
            if live!=current:v.lobby();return '核对期间体力余额发生变化，未按旧缺口领取'
        intent=dict(fingerprint=m.fingerprint,amount=m.amount,before=current)
        v.tr._fresh(v.snap);record['pending']=intent;persist()
        v.tap(m.button)
        def receipt(ss):
            rr=ss.one(ENERGY+r'(?:[x×+:：])?'+str(m.amount),(.28,.28,.72,.71),.97)
            close=ss.one(r'(?:×)?(?:点击|轻触后)关闭',(.35,.70,.65,.99),.93)
            if rr and close and ss.has('获得奖励|已获得道具|领取成功',(.28,.10,.72,.45)) and not ss.has('取消|购买|全部领取',(.28,.38,.74,.80)):
                return ('receipt',close)
            if inbox(ss) and not blocked(ss) and any(x.fingerprint==m.fingerprint for x in eligible(ss)):
                return None
            return ('delta',None) if (inbox(ss) or ss.lobby) and not blocked(ss) else None
        proof,_=v.until(receipt)
        if not proof:return '该邮件发送结果不明；保留原意图，不补发、不领下一封'
        if proof[1]:v.tap(proof[1])
        if not v.lobby():return '未能返回大厅独立核对体力，未继续领取'
        after,_=v.until(lambda ss:balance(ss) if ss.lobby and not blocked(ss) else None)
        if after!=current+m.amount:return '行动力余额未精确增加该邮件数量；不补发、不领下一封'
        record.setdefault('claimed',[]).append(dict(intent,after=after));record.pop('pending');persist()
        current=after
    used=sum(x['amount'] for x in record.get('claimed',[]))
    return f'体力预算 {need}，当前 {current}，邮件实际到账 {used}；已停止领取'
