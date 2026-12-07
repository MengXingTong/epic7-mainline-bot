"""Persistent side checks. Existing numbered daily plan and timed step IDs do not move."""
from pathlib import Path
import hashlib
from assistant_config import atomic_json,read_json
from daily_aux import blocked
import daily_energy
import secret_shop

def ledger(root,name):
    return Path(root)/'daily-ledger'/(name+'.json')

def durable(file,rid,record,save):
    """Both immutable run journal and profile's pending fence precede any click."""
    def write():
        if record.get('pending'):
            atomic_json(file,{'run_id':rid,'pending':record['pending'],'resolved':False})
        save()
        if not record.get('pending') and record.get('receipts',record.get('claimed',[])):
            atomic_json(file,{'run_id':rid,'resolved':True})
    return write

def shop_check(v,state,root,rid,save):
    record=state.setdefault('secret_before_daily',{})
    if record.get('message'):return
    p=ledger(root,'secret-daily-gold')
    prior=read_json(p,{})
    v.control.status('每日开始前：只检查带红点的秘密商店，不刷新。',mode='run',scene='秘密商店')
    if prior.get('pending') or record.get('pending'):
        message='秘密商店仍有原交易未核实，保留记录，不再买或刷新。'
    elif record.get('receipts'):
        message='已保留本轮秘密商店购买回执；不重复检查或买入。'
    else:
        message=secret_shop.daily(v,record,durable(p,rid,record,save)) if v.lobby() else '没有回到可识别的大厅，未检查秘密商店红点。'
    record['message']=message;save();v.control.log(message)

def energy_check(v,state,steps,cfg,root,rid,save):
    """True only when this invocation has changed the preflight/checkpoint."""
    p=ledger(root,'mail-energy')
    record=state.setdefault('energy_preflight',{})
    if record.get('message'):return False
    prior=read_json(p,{})
    idx=state['index'];step=steps[idx]
    pending_rows=[]
    for n,row,left in daily_energy.remaining(cfg['rows'],step.row,state.get('row_wins',0)):
        scope='/'.join(row[k] for k in ('category','kind','level'))
        guard=ledger(root,hashlib.sha256(scope.encode('utf-8')).hexdigest())
        flag=read_json(guard,{})
        if flag and not flag.get('resolved'):continue
        pending_rows.append((n,row,left))
    def finish(msg):
        record['message']=msg;save()
        v.control.status(msg,mode='run',scene='体力预算',energy_check=msg)
        v.control.log(msg);return True
    if not pending_rows:
        return finish('本次剩余队列没有需新扣行动力且可预检的场次；不领取邮件。')
    quotes={};local_cache={}
    for n,row,left in pending_rows:
        v.control.status(f'开打前核对第 {n+1} 项：{row["kind"]} {row["level"]}；不启动副本。',mode='run',scene='体力预算')
        key=tuple(row[k] for k in ('category','kind','level'))
        if key not in local_cache:
            subject=next(x for x in steps[idx:] if x.op=='farm' and x.row==n)
            local_cache[key]=daily_energy.quote(v,subject,cfg)
        quotes[n]=local_cache[key]
    need=daily_energy.total_cost(pending_rows,quotes)
    if not v.lobby():
        return finish('未能返回已核实的大厅；没有领取邮件，仍按原副本守卫处理。')
    current,_=v.until(lambda s:daily_energy.balance(s) if s.lobby and not blocked(s) else None)
    known=sum((quotes.get(n) or 0)*left for n,_,left in pending_rows)
    record.update(required=need,current=current,known_subtotal=known,
        quotes={str(n):{'per_run':quotes[n],'remaining':left} for n,_,left in pending_rows})
    save()
    if need is None:
        return finish(f'已确认部分成本 {known}，有剩余副本单价未读清；不猜缺口、不领邮件。')
    if current is None:
        return finish(f'本次剩余场次预计用 {need} 行动力，但没读清实际余额；不领邮件。')
    deficit=max(0,need-current);record['deficit']=deficit
    prefix=f'预计需 {need} 体力，当前 {current}，缺 {deficit}。'
    if not deficit:return finish(prefix+'不领取邮件。')
    if not cfg['mail_energy']:return finish(prefix+'未勾选按需领邮件，不动存量。')
    if prior.get('pending') or record.get('pending'):
        return finish(prefix+'此前单封邮件结果未核实，不再领；保留原记录。')
    v.control.status(prefix+'核对可单独领取的纯体力邮件；不使用全部领取。',mode='run',scene='体力预算',energy_check=prefix)
    return finish(prefix+daily_energy.replenish(v,need,current,record,durable(p,rid,record,save)))
