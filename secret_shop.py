"""MuMu Secret Shop: gold-only daily purchase and separately approved scan-only refresh."""
from collections import Counter
from dataclasses import dataclass
import re
from daily_aux import blocked,read_num
from daily_vision import norm

TITLE=r'(?:秘密|神秘|神祕)商店(?:(?:lv\.?|等级|等級)\d{1,2})?'
BOOKS=r'(?:圣约书签|誓约书签|聖約書籤|誓約書籤|神秘书签|神祕書籤|神秘書籤|神秘奖牌|神祕獎牌|神秘獎牌|神秘书券)'
TARGET=rf'(?P<name>{BOOKS})(?:[x×:+：]?(?P<qty>[1-9]\d{{0,4}})(?:个|個)?)?'
BUY=r'购买|購買'
REFRESH=r'(?:立即)?(?:刷新|更新)'
GOLD=r'(?:金币|金幣)'
GEM=r'(?:天空石|天之石)'
VALUE=r'(?:0|[1-9]\d{0,9}|[1-9]\d{0,2}(?:,\d{3}){1,3})'
ITEMS=(.28,.175,.997,.956)
CHECK=(.24,.14,.81,.84)
UP=(.757,.319,.757,.793)
DOWN=(.757,.793,.757,.319)
LABELS=('圣约书签','神秘书签')

def count(value):
    if type(value) not in (str,int) or not re.fullmatch(r'0|[1-9]\d{0,5}',str(value)):
        raise ValueError('刷新次数需为 0 至 999999 的整数；0 只查看当前页。')
    return int(value)

def name_of(value):
    return LABELS[0] if value.startswith(('圣约','誓约','聖約','誓約')) else LABELS[1]

def entry(s):
    return s.one(TITLE,(.00,.14,.36,.86),.94) if s.lobby and not blocked(s) else None

def notified(s,label):
    x,y=label.center;x/=s.w;y/=s.h
    return s.red_dot((max(0,x-.070),max(0,y-.145),min(.36,x+.105),min(.90,y+.016)))

def shop(s):
    return not blocked(s) and (s.has(TITLE,(.004,.014,.36,.183)) or
        (s.has('商店等级|商店等級',(.02,.10,.29,.29)) and s.has(REFRESH,(.01,.58,.35,.99)))) and (
        s.has(r'(?:下次|距离)?(?:自动)?(?:刷新|更新)(?:剩余|剩餘|时间|時間|倒计时|倒計時)?[:：]?.*',(.01,.26,.41,.99))
        or s.has(BUY,(.65,.20,.997,.94)) or s.has(r'已售出|售罄',(.65,.20,.997,.94)))

def currency(s,word,rect,icon=None):
    t=s.one(word+r'(?:余额|餘額|持有|所持)?[:：]?'+VALUE,rect,.96)
    if t:return read_num(t)
    if icon:
        ico=s.template(icon,rect,.94)
        if ico:
            x,y=ico.center;x/=s.w;y/=s.h
            t=s.one(VALUE,(x+.009,max(rect[1],y-.024),min(rect[2],x+.14),min(rect[3],y+.024)),.96)
            if t:return read_num(t)
    return None

def funds(s,word):
    return currency(s,word,(.355,.003,.930,.109),'secret_gold' if word==GOLD else 'secret_gem')

@dataclass(frozen=True)
class Listing:
    name:str
    qty:int|None
    gold:int|None
    button:object=None
    y:float=0
    sold:bool=False
    @property
    def identity(self):return self.name,self.qty,self.gold

def items(s,*,include_sold=False):
    if not shop(s):return []
    names=sorted(s.matches(TARGET,ITEMS,.94),key=lambda t:t.center[1])
    result=[]
    for i,t in enumerate(names):
        y=t.center[1]/s.h;x=t.center[0]/s.w
        lo=max(.17,y-.036,(names[i-1].center[1]/s.h+y)/2 if i else .17)
        hi=min(.955,y+.061,(names[i+1].center[1]/s.h+y)/2 if i+1<len(names) else .955)
        if lo>=hi or x>.79:continue
        row=(max(.63,x+.105),lo,.994,hi)
        sold=s.has('已售出|售罄|已购买|已購買',row)
        money=currency(s,GOLD,row,'secret_gold')
        if s.has(GEM+'(?:[:：]?'+VALUE+')?',row):money=None
        btn=s.one(BUY,row,.96)
        # In some layouts the currency/price is itself the only button.
        if btn is None and money is not None and not sold:
            btn=s.one(GOLD+r'[:：]?'+VALUE,row,.96)
            if btn is None and s.template('secret_gold',row,.94):
                btn=s.one(VALUE,row,.97)
        m=re.fullmatch(TARGET,norm(t.text))
        qty=int(m['qty']) if m['qty'] else None
        if qty is None:
            n=s.one(r'[x×][1-9]\d{0,4}',(max(.285,x-.29),lo,min(.80,x+.12),hi),.95)
            qty=read_num(n)
        if not sold or include_sold:
            result.append(Listing(name_of(m['name']),qty,money,btn if money is not None and not sold and btn and s.accent(btn) else None,y,sold))
    return result

def signature(s):
    return tuple(sorted((norm(t.text),round(t.center[0]/s.w,2),round(t.center[1]/s.h,2))
                        for t in s.tokens if .29<=t.center[0]/s.w<=.997 and .18<=t.center[1]/s.h<=.955
                        and t.score>=.84))

def scan(v):
    # New refresh often positions at top; tests/real reopening also cover a page
    # left at the bottom. Establish the top before a full downward pass.
    previous=None
    for _ in range(9):
        s=v.read()
        if not shop(s):return Counter(),{},False
        sig=signature(s)
        if not sig:return Counter(),{},False
        if sig==previous:break
        previous=sig;v.scroll(UP)
    else:return Counter(),{},False
    by_name={};max_instances=Counter();previous=None;moved=False
    for _ in range(9):
        s=v.read()
        if not shop(s):return Counter(),{},False
        sig=signature(s)
        if not sig:return Counter(),{},False
        if previous is not None and previous!=sig:moved=True
        visible=items(s)
        max_instances |= Counter(r.name for r in visible)
        for r in visible:
            by_name.setdefault(r.name,{})[r.identity]=r
        if sig==previous:
            if not moved and not s.has(r'已经到底|已显示全部商品|没有更多商品|沒有更多商品',ITEMS):
                # Never count a partial shelf as complete if the drag was ignored.
                return Counter(),{},False
            maximum=Counter();catalog={}
            for name,reports in by_name.items():
                # A partially unreadable quantity/price on the same sliding row
                # must never create another hit. Distinct readable alternatives
                # without independently visible multiplicity remain uncertain.
                def richness(k):return (k[1] is not None)+(k[2] is not None)
                keys=sorted(reports,key=richness,reverse=True)
                best=keys[0]
                actual=max_instances[name]
                if actual==1:
                    matches=[k for k in keys if richness(k)==richness(best)]
                    if len(matches)!=1:
                        best=(name,None,None)
                        maximum[best]=1
                        continue
                    maximum[best]=1;catalog[best]=reports[best]
                else:
                    maximum[(name,None,None)]=actual # no multiplicity/spend guess
            return maximum,catalog,True
        previous=sig;v.scroll(DOWN)
    return Counter(),{},False

def locate(v,key):
    seen=set()
    for direction in (UP,DOWN):
        seen.clear()
        for _ in range(9):
            s=v.read()
            if not shop(s):return None,None
            found=[item for item in items(s) if item.identity==key and item.button]
            if len(found)==1:return found[0],funds(s,GOLD)
            if len(found)>1:return None,None
            sig=signature(s)
            if sig in seen:break
            seen.add(sig);v.scroll(direction)
    return None,None

def status_text(record):
    pages=record.get('pages',0)
    tally=record.get('tally',{})
    out=[]
    for name in LABELS:
        v=tally.get(name,{})
        total=v.get('qty',0);hits=v.get('hits',0);unknown=v.get('unknown',0)
        out.append(f'{name} {hits} 次商品出现，{total} 个'+(f'（另 {unknown} 件商品数量未识别）' if unknown else ''))
    return f'已完整扫描 {pages} 页（含起始页），确认刷新 {record.get("refreshed",0)} 次：'+'；'.join(out)

def add_page(record,maximum):
    for (name,qty,gold),n in maximum.items():
        p=record.setdefault('tally',{}).setdefault(name,dict(qty=0,hits=0,unknown=0))
        p['hits']+=n
        if qty is None:p['unknown']+=n
        else:p['qty']+=n*qty
    record['pages']=record.get('pages',0)+1

def refresh_offer(s):
    if not shop(s):return None
    area=(.006,.52,.375,.987)
    button=s.one(REFRESH,area,.96)
    # Text+number or a proved Skystone icon aligned with the live Refresh control.
    if not button:return None
    x,y=button.center;x/=s.w;y/=s.h
    fee=currency(s,GEM,(max(.005,x-.16),max(.50,y-.060),min(.39,x+.17),min(.995,y+.065)),'secret_gem')
    available=funds(s,GEM)
    return (fee,available,button) if type(fee) is int and fee>0 and available is not None else None

def matching_confirm(s,word,price,*,title,qty=None):
    if not s.has('取消',(.15,.45,.59,.92)) or s.has(r'充值|付费|付費|复活',CHECK):return None
    if not s.has(title,CHECK):return None
    fee=currency(s,word,CHECK,'secret_gold' if word==GOLD else 'secret_gem')
    if fee!=price:return None
    if qty is not None:
        match=s.one(TARGET,CHECK,.96)
        details=re.fullmatch(TARGET,norm(match.text)) if match else None
        explicit=s.one(r'(?:购买|購買)?数量[:：]?[1-9]\d{0,4}',CHECK,.96)
        if not ((details and details['qty'] and int(details['qty'])==qty) or read_num(explicit)==qty):return None
    return s.one('(?:确认|確認|确定|確定|购买|購買|刷新)',(.44,.49,.86,.92),.97)

def record_refresh(v,fee,before,button,st,save):
    if st.get('pending'):return '上一次刷新未核实，不重复扣天空石'
    v.tr._fresh(v.snap);st['pending']=dict(which='refresh',fee=fee,before=before);save()
    v.tap(button)
    def first(s):
        live=refresh_offer(s)
        if live and live[:2]==(fee,before-fee):return 'proof',None
        if live and live[:2]!=(fee,before):return 'mismatch',None
        okay=matching_confirm(s,GEM,fee,title=r'(?:(?:是否|确定|確定)(?:要)?(?:立即)?(?:刷新|更新)(?:商店)?[?？]?|刷新商店)')
        return ('confirm',okay) if okay else None
    result,_=v.until(first)
    if not result or result[0]=='mismatch':return '刷新后费用或结果未核实；不继续扣天空石'
    if result[0]=='confirm':
        st['pending']['confirm_sent']=True;save();v.tap(result[1])
        result,_=v.until(lambda s:True if (refresh_offer(s) or ())[:2]==(fee,before-fee) else None)
        if not result:return '未核实相同单价和天空石准确扣除；不重复确认'
    st.setdefault('receipts',[]).append(dict(st.pop('pending'),after=before-fee))
    st['refreshed']=st.get('refreshed',0)+1;save()
    return None

def run_refresh(v,n,st,save):
    from task_blockers import TaskAttention
    if st.get('pending'):return '上一次刷新结果未核实，不重新发送。'
    if st.get('pages',0)!=st.get('refreshed',0):
        return '已有起始页或上一次计划记录，不自动重跑，避免重复计数或花费。'
    s=v.read();t=entry(s)
    if not shop(s):
        if not t:return '未核实大厅左侧秘密商店入口。'
        v.tap(t)
        ready,_=v.until(lambda s:True if shop(s) else None)
        if not ready:return '未核实秘密商店；没有刷新或购买。'
    bag,_,full=scan(v)
    if not full:return '没有完整读完起始页；未刷新、未估算命中。'
    add_page(st,bag);save()
    if n==0:return None
    live,s=v.until(refresh_offer)
    if not live:return '未读到游戏显示的天空石单价和余额；未刷新。'
    fee,available,_=live
    if available<fee*n:return f'需求 {fee*n} 天空石，当前只有 {available}；没有刷新或充值。'
    ticket=f'{n} 次 × {fee} 天空石 = {n*fee} 天空石。只统计，不购买书签，不充值。'
    v.control.attention(TaskAttention('secret_refresh_budget','确认刷商店预算',ticket))
    # Generic Continue is not an authorization (e.g. control CLI). Require the
    # dedicated, one-shot action emitted by the GUI after displaying this budget.
    if getattr(v.control,'attention_approval',None)!='secret_refresh_budget':return '没有获得本次明确的刷新预算确认，未刷新。'
    st['approval']=dict(count=n,fee=fee,budget=n*fee);save()
    for i in range(n):
        live,s=v.until(refresh_offer)
        if not live or live[0]!=fee or live[1]<(n-i)*fee:return '游戏单价或余额已变化，停止剩余刷新；不充值。'
        problem=record_refresh(v,*live,st,save)
        if problem:return problem
        bag,_,full=scan(v)
        if not full:return '已确认最后一次刷新扣除，但该页扫描未完整，不把识别缺口算作 0。'
        add_page(st,bag);save()
        v.control.status(status_text(st),mode='run',scene='秘密商店')
    return None

def record_purchase(v,item,before,st,save):
    if st.get('pending'):return '上一次书签交易结果未核实，不重复扣金币'
    v.tr._fresh(v.snap);st['pending']=dict(which='gold_purchase',name=item.name,qty=item.qty,gold=item.gold,before=before);save()
    v.tap(item.button)
    allowed_name=r'(?:圣约书签|誓约书签|聖約書籤|誓約書籤)' if item.name==LABELS[0] else r'(?:神秘书签|神祕書籤|神秘書籤|神秘奖牌|神祕獎牌|神秘獎牌|神秘书券)'
    def result(s):
        # A changed balance alone is not a named purchase result. Allow only
        # the original product's sold row or an independent item receipt.
        if shop(s) and funds(s,GOLD)==before-item.gold:
            row=[x for x in items(s,include_sold=True) if x.identity==item.identity]
            if len(row)==1 and row[0].sold:return 'proof',None
        rec=s.one(allowed_name+r'[x×:+：]'+str(item.qty)+r'(?:个|個)?',CHECK,.96)
        close=s.one('(?:×)?(?:点击|轻触后)关闭|确认|确定',(.34,.72,.66,.99),.96)
        if rec and close and s.has('已获得道具|购买成功|获得奖励',(.26,.10,.74,.37)) and not s.has('取消',CHECK):
            return 'receipt',close
        if s.has(GEM+r'(?:[:：]?'+VALUE+')?',CHECK):return 'mismatch',None
        ok=matching_confirm(s,GOLD,item.gold,title=allowed_name+r'(?:[x×:+：]?[1-9]\d{0,4}(?:个|個)?)?',qty=item.qty)
        return ('confirm',ok) if ok else None
    outcome,_=v.until(result)
    if not outcome or outcome[0]=='mismatch':return '书签报价或交易结果不明确，没有再次提交'
    if outcome[0]=='confirm':
        st['pending']['confirm_sent']=True;save();v.tap(outcome[1])
        outcome,_=v.until(lambda s: (x if x and x[0]!='confirm' else None) if (x:=result(s)) else None)
        if not outcome or outcome[0]=='mismatch':return '未核实书签到货与金币扣除；不重复确认'
    if outcome[0]=='receipt':
        v.tap(outcome[1])
        proven,_=v.until(lambda s:True if shop(s) and funds(s,GOLD)==before-item.gold else None)
        if not proven:return '未核实本次金币精确扣除；不继续购买'
    st.setdefault('receipts',[]).append(dict(st.pop('pending'),after=before-item.gold));save()
    return None

def daily(v,st,save):
    if st.get('pending'):return '上一次书签交易结果待核实；保留原记录，不重复买'
    s=v.read()
    if not s.lobby:return '未在大厅核实秘密商店红点，未打开'
    t=entry(s)
    if not t:return '未识别秘密商店入口，未打开'
    if not notified(s,t):return '大厅秘密商店入口没有核实到红点，未打开'
    v.tap(t)
    ready,_=v.until(lambda s:True if shop(s) else None)
    if not ready:return '秘密商店画面未可靠识别，未购买或刷新'
    bag,catalog,full=scan(v)
    if not full:v.lobby();return '没有完整扫描当前页，未购买或刷新'
    skipped=[]
    for key,item in catalog.items():
        unique=sum(n for k,n in bag.items() if k[0]==item.name)==1
        if not unique or item.qty is None or not item.gold:
            skipped.append(item.name+'（数量、金币价格或同名条目不明确）');continue
        if any(x['name']==item.name for x in st.get('receipts',[])):continue
        target,available=locate(v,key)
        if target is None or available is None or available<item.gold:
            skipped.append(item.name+'（金币不足或本帧无法核实）');continue
        problem=record_purchase(v,target,available,st,save)
        if problem:return problem+'；未刷新'
    v.lobby()
    found='；'.join(x['name']+' '+str(x['qty'])+' 个' for x in st.get('receipts',[]))
    return ('已用金币买到 '+found if found else '没有确认买到书签')+('；跳过 '+ '、'.join(skipped) if skipped else '')+'。只检查当前页，未刷新'

def run(request,control):
    import hashlib
    from pathlib import Path
    from assistant_config import atomic_json,read_json
    from assistant_transport import UnifiedTransport
    from assistant_worker import StopRun
    from rapidocr_onnxruntime import RapidOCR
    from daily_aux import View
    settings=request['settings'];n=count(settings.get('secret_refreshes',''))
    if request['target']['client']!='mumu' or settings.get('observe'):raise ValueError('刷商店仅支持明确开始的 MuMu 模式')
    folder=Path(request['run_dir']);root=Path(settings.get('data_dir') or folder)
    file=folder/'secret-shop.json';guard=root/'daily-ledger'/'secret-refresh.json'
    def check():
        control.check()
        if (root/'STOP').exists():raise StopRun()
    tr=UnifiedTransport(settings,request['target'],check);bound=tr.ensure()
    def capture():
        ss=tr.capture()
        if ss.binding!=bound:raise ValueError('目标实例变化；未发送任何新操作')
        return ss
    old=read_json(guard,{})
    if old.get('pending'):
        control.status('存有未核实的秘密商店刷新，保留原记录并停止；不会再次扣天空石。',mode='done',scene='秘密商店',daily_partial=True);return
    state=read_json(file,{})
    if state.get('approval') or state.get('pages') or state.get('refreshed'):
        control.status(status_text(state)+'。原计划已开始过，不自动重跑。',mode='done',scene='秘密商店',daily_partial=True);return
    def save():
        if state.get('pending'):atomic_json(guard,dict(run_id=request['run_id'],pending=state['pending']))
        atomic_json(file,state)
        if not state.get('pending'):atomic_json(guard,dict(run_id=request['run_id'],resolved=True))
    v=View(tr,capture,RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2),control)
    problem=run_refresh(v,n,state,save)
    msg=status_text(state)+'。'+(problem or '完成；没有购买书签。')
    control.log(msg)
    control.status(msg,mode='done',scene='秘密商店',daily_partial=bool(problem),secret_summary=msg)
