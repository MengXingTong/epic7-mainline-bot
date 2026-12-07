"""Local elapsed-time history. Telemetry never gates game input or fabricates samples."""
from pathlib import Path
from contextlib import closing
from statistics import median
import sqlite3,time
from daily_model import itinerary,profile
LABELS={'mainline':'推进剧情关卡','abyss':'普通深渊','saint_3_7':'圣女3-7','dimension':'次元探查','theater':'月光剧场','penguin':'买企鹅','arena':'竞技场 NPC','daily':'每日任务','farm':'刷取副本','secret_shop':'刷商店'}
OUTCOMES={'running':'无结束记录','complete':'完成','checked':'仅检查','skipped':'跳过','partial':'部分完成','failed':'失败/阻断','stopped':'中止'}
EXCLUDED={'paused','attention','waiting_input','pausing','stopped','blocked','done'}
def duration(sec):
    if sec is None:return '—'
    sec=max(1,round(sec)) if sec>0 else 0
    h,rem=divmod(sec,3600);m,s=divmod(rem,60)
    return (f'{h}小时{m}分' if h else f'{m}分{s:02d}秒' if m else f'{s}秒')
def key_for(step,cfg):
    if step.op in ('farm','urgent'):
        r=cfg['rows'][step.row]
        prefix='urgent/' if step.op=='urgent' else 'farm/托管/'
        return prefix+'/'.join((r['category'],r['kind'],r['level'])),r['count']
    return ('shop/竞技场行动力' if step.name=='购买竞技场商店体力' else step.op+'/'+step.name),1

class Store:
    def __init__(self,home):self.path=Path(home).resolve()/'timing.sqlite3';self.error=''
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=.35);db.execute('PRAGMA temp_store=MEMORY')
        db.execute('''CREATE TABLE IF NOT EXISTS times (
        run TEXT NOT NULL, item TEXT NOT NULL, key TEXT NOT NULL, label TEXT NOT NULL,
        start REAL NOT NULL, status TEXT NOT NULL, wall REAL, active REAL, units INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (run,item))''')
        return db
    def start(self,run,item,key,label,epoch):
        try:
            with closing(self.connect()) as db, db:
                cur=db.execute('INSERT OR IGNORE INTO times(run,item,key,label,start,status) VALUES(?,?,?,?,?,?)',(run,item,key,label,epoch,'running'))
                return cur.rowcount==1
        except (OSError,sqlite3.Error) as exc:self.error=str(exc);return False
    def finish(self,run,item,status,wall,active,units):
        try:
            with closing(self.connect()) as db, db:
                db.execute("UPDATE times SET status=?,wall=?,active=?,units=? WHERE run=? AND item=? AND status='running'",(status,wall,active,units,run,item))
        except (OSError,sqlite3.Error) as exc:self.error=str(exc)
    def read(self,query,args=()):
        if not self.path.is_file():return []
        try:
            db=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=.25)
            try:return db.execute(query,args).fetchall()
            finally:db.close()
        except (OSError,sqlite3.Error) as exc:self.error=str(exc);return []
    def samples(self):
        # Take the last 15 *successful matching* rows per key; unrelated failures
        # never evict the small number of usable samples from that dungeon.
        data={}
        for key,active,count,status in self.read("SELECT key,active,units,status FROM times WHERE status IN ('complete','checked') AND units>0 AND active>0 AND item!='run' ORDER BY start DESC"):
            if status=='checked':key='check:'+key
            values=data.setdefault(key,[])
            if len(values)<15:values.append(active/count)
        return data
    def recent(self):
        return self.read('SELECT start,label,status,active,wall,units FROM times ORDER BY start DESC,rowid DESC LIMIT 60')

class Audit:
    """Monotonic active and wall clocks; UI pauses/attention do not inflate estimates."""
    def __init__(self,store,run,clock=time.monotonic,epoch=time.time):
        self.store=store;self.run=run;self.clock=clock;self.epoch=epoch
        self.active=0.;self.tick=clock();self.mode='starting';self.open={}
    def elapsed(self):
        return self.active+(0 if self.mode in EXCLUDED else max(0.,self.clock()-self.tick))
    def set_mode(self,mode):
        self.active=self.elapsed();self.tick=self.clock();self.mode=mode
    def begin(self,item,key,label):
        if item in self.open:return
        at=self.clock();valid=self.store.start(self.run,item,key,label,self.epoch())
        self.open[item]=(at,self.elapsed(),valid)
    def finish(self,item,status,units=0):
        if item not in self.open:return
        at,active,valid=self.open.pop(item)
        # A process restarted mid-step cannot recover the missing monotonic segment.
        # Preserve the open record as interrupted without substituting downtime.
        if not valid:
            self.store.finish(self.run,item,'stopped',None,None,0);return
        self.store.finish(self.run,item,status,max(0.,self.clock()-at),max(0.,self.elapsed()-active),units)
    def end(self,status):
        for item in list(self.open):
            if item!='run':self.finish(item,'failed' if status=='failed' else 'stopped')
        self.finish('run',status,1 if status=='complete' else 0)

def prediction(value,samples):
    cfg=profile(value);steps=itinerary('daily',cfg)
    total=0.;known=0;checks=0;missing=[];used=set()
    for step in steps:
        if step.op=='farm' and cfg['rows'][step.row].get('clear_energy'):
            missing.append(step.name+'（按开打时余额）');continue
        key,n=key_for(step,cfg);vals=samples.get(key,())
        if not vals and step.op in ('event','guide','shop','summon') and samples.get('check:'+key):
            key='check:'+key;vals=samples[key];checks+=1
        if vals:
            total+=median(vals)*n;known+=1;used.add(key)
        else:missing.append(step.name)
    return {'seconds':total,'known':known,'checks':checks,'total':len(steps),'missing':missing,'samples':sum(len(samples[k]) for k in used)}
def caption(p):
    if not p['known']:return '尚无历史用时，跑完一次后会自动统计，不会瞎猜。'
    left=len(p['missing']);value=duration(p['seconds'])
    note=f'（其中 {p["checks"]} 项仅有检查耗时）' if p['checks'] else ''
    if left:return f'已统计 {p["known"]}/{p["total"]} 项约 {value}，其余 {left} 项暂无记录'+note
    return f'预计总耗时约 {value}（按本机 {p["samples"]} 条历史记录估算）'+note
