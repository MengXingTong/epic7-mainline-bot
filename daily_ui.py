"""Ordered plan editor shared by the farm and daily modes."""
import tkinter as tk
from tkinter import ttk
from daily_model import CATEGORIES,DEFAULT_ROW,OPTIONS,CLEAR_ENERGY,URGENT,URGENT_LIMIT,managed_counts,profile

class PlanEditor(tk.Frame):
    def __init__(self,master,value,on_save=None,history_home=None,*,inline_estimate=True):
        super().__init__(master,bg='#fffdf9')
        try:cfg=profile(value)
        except ValueError:cfg=None
        self.rows=[];self.controls=[];self.locked=False;self.flags={}
        from task_history import Store
        self.history=Store(history_home) if history_home is not None else None
        self.selected_mode=None;self.pending_estimate=None;self.inline_estimate=inline_estimate
        self.daily=tk.Frame(self,bg='#fffdf9')
        daily_head=tk.Frame(self.daily,bg='#fffdf9');daily_head.pack(fill='x',pady=(8,3))
        tk.Label(daily_head,text='每日项目',bg='#fffdf9',fg='#282130',font=('Microsoft YaHei UI',11,'bold')).pack(side='left')
        tk.Label(daily_head,text='签到 / 商店 / 骑士团 / 指南 / 活动',bg='#fffdf9',fg='#285d46',font=('Microsoft YaHei UI',8)).pack(side='right')
        flags=tk.Frame(self.daily,bg='#fffdf9');flags.pack(fill='x')
        title=tk.Frame(self,bg='#fffdf9');title.pack(fill='x')
        tk.Label(title,text='副本队列',font=('Microsoft YaHei UI',13,'bold'),bg='#fffdf9',fg='#282130').pack(side='left')
        self.estimate_panel=tk.Frame(self,bg='#efe8f7')
        self.estimate_title=tk.StringVar(value='尚无历史');self.estimate_detail=tk.StringVar(value='')
        tk.Label(self.estimate_panel,text='每日计划 · 预计用时',bg='#efe8f7',fg='#17625c',font=('Microsoft YaHei UI',9,'bold')).pack(anchor='w',padx=10,pady=(6,0))
        tk.Label(self.estimate_panel,textvariable=self.estimate_title,bg='#efe8f7',fg='#153c36',font=('Microsoft YaHei UI',10,'bold'),wraplength=470,justify='left').pack(anchor='w',padx=10)
        tk.Label(self.estimate_panel,textvariable=self.estimate_detail,bg='#efe8f7',fg='#456a63',font=('Microsoft YaHei UI',9),wraplength=470,justify='left').pack(anchor='w',padx=10,pady=(0,7))
        self.title_row=title
        self.add_button=ttk.Button(title,text='＋ 添加一行',command=self.add);self.add_button.pack(side='right')
        self.save_button=ttk.Button(title,text='保存计划',command=lambda:self.save_plan(on_save));self.save_button.pack(side='right',padx=4)
        tk.Label(self,text='副本按顺序执行。紧急任务两种难度合计最多 5 场，以当日剩余次数为准。其他副本可选「清空体力」。',bg='#fffdf9',fg='#675e6d',anchor='w',font=('Microsoft YaHei UI',9),wraplength=520,justify='left').pack(fill='x',pady=(2,8))
        self.table=tk.Frame(self,bg='#fffdf9');self.table.pack(fill='x')
        for i,(name,weight) in enumerate((('用途',2),('目标',2),('难度',2),('次数',1),('顺序',0))):
            self.table.columnconfigure(i,weight=weight)
            tk.Label(self.table,text=name,bg='#f1eaf4',fg='#675e6d',padx=4,pady=4,anchor='w').grid(row=0,column=i,sticky='ew')
        self.opt=tk.Frame(self,bg='#fffdf9');self.opt.pack(fill='x',pady=(8,1))
        self.error=tk.StringVar(value='' if cfg else '已存计划格式有误。请重新设置队列后再开始。')
        self.npc_target=tk.StringVar(value=str((cfg or {}).get('npc_target',0) or '清票'))
        self.npc_friend=tk.BooleanVar(value=(cfg or {}).get('npc_friend',True))
        self.npc_weekly=tk.BooleanVar(value=(cfg or {}).get('npc_weekly')=='mystic')
        daily_positions={'friendship_energy':(0,0),'arena_energy':(0,1),'npc':(1,0),
                         'summon':(1,1),'guild':(2,0),'sanctuary':(2,1)}
        for name,label in OPTIONS.items():
            var=tk.BooleanVar(value=(cfg or {}).get(name,False));self.flags[name]=var
            position=daily_positions.get(name)
            box=ttk.Checkbutton(flags if position else self.opt,text=label,variable=var)
            if position:box.grid(row=position[0],column=position[1],sticky='w',pady=2)
            else:box.pack(anchor='w',pady=2)
            self.controls.append(box);var.trace_add('write',self.queue_estimate)
        detail=tk.Frame(flags,bg='#fffdf9');detail.grid(row=3,column=0,columnspan=2,sticky='w',pady=(0,4))
        tk.Label(detail,text='NPC 场数',bg='#fffdf9',fg='#282130').pack(side='left',padx=(0,4))
        field=ttk.Combobox(detail,values=('清票','5','10','15','20'),textvariable=self.npc_target,width=6)
        field.pack(side='left',padx=(0,10))
        refill=ttk.Checkbutton(detail,text='可用时用友情点补 5 票（最多一次）',variable=self.npc_friend)
        refill.pack(side='left')
        weekly=ttk.Checkbutton(flags,text='周排名奖励默认领神秘奖牌',variable=self.npc_weekly)
        weekly.grid(row=4,column=0,columnspan=2,sticky='w',pady=2)
        self.controls.extend((field,refill,weekly))
        for fieldvar in (self.npc_target,self.npc_friend,self.npc_weekly):fieldvar.trace_add('write',self.queue_estimate)
        tk.Label(self,textvariable=self.error,bg='#fffdf9',fg='#9a4727',anchor='w').pack(fill='x')
        for row in (cfg or {'rows':[]})['rows']:self.add(row)
    def save_plan(self,fn):
        try:
            cfg=self.export()
            if fn:fn(cfg)
            self.error.set('已保存：'+str(len(cfg['rows']))+' 项副本；尚未启动任务。')
        except (ValueError,OSError) as exc:self.error.set(str(exc))
    def add(self,row=None):
        if self.locked:return
        r=row or DEFAULT_ROW
        v=[tk.StringVar(value=CLEAR_ENERGY if k=='count' and r.get('clear_energy') else str(r[k])) for k in ('category','kind','level','count')]
        boxes=[ttk.Combobox(self.table,textvariable=v[j],state='readonly',width=w) for j,w in enumerate((7,9,7))]
        boxes[0].configure(values=tuple(CATEGORIES))
        boxes.append(ttk.Combobox(self.table,textvariable=v[3],values=(CLEAR_ENERGY,),width=9))
        bar=tk.Frame(self.table,bg='#fffdf9');boxes.append(bar)
        item=(v,boxes)
        for text,cmd in (('↑',lambda:self.move(item,-1)),('↓',lambda:self.move(item,1)),('×',lambda:self.delete(item))):
            ttk.Button(bar,text=text,width=2,command=cmd).pack(side='left')
        def update(reset=False):
            kinds,levels=CATEGORIES[v[0].get()]
            if reset:v[1].set(kinds[0]);v[2].set(levels[0])
            boxes[1].configure(values=kinds,state='disabled' if len(kinds)==1 else 'readonly')
            boxes[2].configure(values=levels)
            urgent=v[0].get()==URGENT
            counts=managed_counts(v[0].get(),v[1].get(),v[2].get())
            values=tuple(str(n) for n in range(1,URGENT_LIMIT+1)) if urgent else (*map(str,counts),CLEAR_ENERGY)
            boxes[3].configure(values=values,state='disabled' if self.locked else 'readonly' if urgent or counts else 'normal')
            if urgent and v[3].get() not in tuple(str(n) for n in range(1,URGENT_LIMIT+1)):v[3].set('1')
        boxes[0].bind('<<ComboboxSelected>>',lambda _:update(True))
        for box in boxes[1:3]:box.bind('<<ComboboxSelected>>',lambda _:update())
        self.rows.append(item);update();self.layout();self.error.set('')
        for field in v:field.trace_add('write',self.queue_estimate)
    def move(self,item,delta):
        if self.locked:return
        i=self.rows.index(item);j=i+delta
        if 0<=j<len(self.rows):self.rows[i],self.rows[j]=self.rows[j],self.rows[i];self.layout()
    def delete(self,item):
        if self.locked:return
        self.rows.remove(item)
        for w in item[1]:w.destroy()
        self.layout()
    def layout(self):
        self.queue_estimate()
        for i,(_,boxes) in enumerate(self.rows,1):
            for j,b in enumerate(boxes):b.grid(row=i,column=j,sticky='ew',padx=(0,3),pady=(4,0))
    def queue_estimate(self,*_):
        if self.selected_mode!='daily':return
        if self.pending_estimate is not None:self.after_cancel(self.pending_estimate)
        self.pending_estimate=self.after_idle(self.refresh_estimate)
    def refresh_estimate(self):
        self.pending_estimate=None
        from task_history import prediction,caption
        try:
            samples=self.history.samples() if self.history else {}
            p=prediction(self.export(),samples)
            self.estimate_title.set(caption(p))
            missing=p['missing'];head='、'.join(missing[:3])+(' 等' if len(missing)>3 else '')
            self.estimate_detail.set(('尚缺：'+head+'。 ' if missing else '')+'按相同副本/难度每次用时的中位数估算，人工暂停不计。')
        except ValueError:
            self.estimate_title.set('请先填入有效的副本和次数');self.estimate_detail.set('队列有效后会自动重新计算。')
    def show_mode(self,mode):
        self.selected_mode=mode
        if mode=='daily':
            self.daily.pack(fill='x')
            if self.inline_estimate:self.estimate_panel.pack(fill='x',pady=(6,3),after=self.title_row)
            self.queue_estimate()
        else:self.daily.pack_forget();self.estimate_panel.pack_forget()
    def set_locked(self,locked):
        self.locked=locked
        for w in [self.add_button,self.save_button,*self.controls]:w.state(['disabled'] if locked else ['!disabled'])
        for v,b in self.rows:
            for i,w in enumerate(b[:4]):
                w.configure(state='disabled' if locked or (i==1 and len(CATEGORIES[v[0].get()][0])==1) else 'readonly' if i<3 or v[0].get()==URGENT or managed_counts(v[0].get(),v[1].get(),v[2].get()) else 'normal')
            for w in b[4].winfo_children():w.state(['disabled'] if locked else ['!disabled'])
    def export(self):
        return profile({**{n:v.get() for n,v in self.flags.items()},'npc_target':self.npc_target.get(),'npc_friend':self.npc_friend.get(),'npc_weekly':'mystic' if self.npc_weekly.get() else '','rows':[dict(zip(('category','kind','level','count'),[x.get() for x in v])) for v,_ in self.rows]}, enforce_managed_counts=True)
