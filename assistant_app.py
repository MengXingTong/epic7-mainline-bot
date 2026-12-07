"""Unified lightweight desktop UI. Transport and task choices are independent."""
from __future__ import annotations
from ui_text import ChineseArgumentParser,error_text
import ctypes,json,os,queue,subprocess,sys,threading,time,uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image,ImageTk
from assistant_config import APP_VERSION,CODE_ROOT,HOME,load_settings,atomic_json,read_json,validate_run,validate_task_target,window_layout
from assistant_status import activity,scene_caption
from assistant_selection import TargetSelection
from assistant_workspace import BG,CARD,INK,MUTED,ACCENT as GREEN,LINE,NAV,NAV_ON,NAV_TEXT,build as build_workspace
CLIENTS={'自动识别':'auto','MuMu 模拟器':'mumu','电脑客户端':'pc'}
TASKS={'刷取副本':'farm','每日任务':'daily','刷商店':'secret_shop','推进剧情关卡':'mainline','普通深渊':'abyss','圣女3-7':'saint_3_7','次元探查（实验性）':'dimension','月光剧场（实验性）':'theater','买企鹅（实验性）':'penguin','竞技场 NPC（实验性）':'arena'}

class Assistant:
    def __init__(self,root,ui_check=False,read_only=False,*,home=HOME,slot_number=1,base_home=HOME):
        self.home=Path(home).resolve();self.base_home=Path(base_home).resolve();self.slot_number=slot_number
        self.root=root;self.ui_check=ui_check;self.read_only=bool(read_only);self.settings=load_settings(self.home,inherit_legacy=slot_number==1,require_profile=False);self.targets=[];self.filtered=[];self.selection=TargetSelection()
        if slot_number!=1 and not self.settings.get('worker_python'):
            primary=read_json(self.base_home/'settings.json',{})
            self.settings['worker_python']=primary.get('worker_python','')
        self.scanning=False;self.last_badge=None;self.worker_warning='';self.status=tk.StringVar(value='尚未启动。选择客户端与任务后点开始推进。')
        self.process=None;self.run_dir=None;self.run_id=None;self.mode='idle';self.events=queue.Queue();self.photo=None;self.preview_stamp=None;self.started=None;self.last_heartbeat=time.monotonic();self.closing=False;self.pending_restart=None;self.gui_command_id=None
        root.title(f'第七史诗 · 统一推进助手 #{slot_number}');root.configure(bg=BG)
        icon=CODE_ROOT/'assets'/'console.ico'
        if icon.is_file():root.iconbitmap(default=str(icon))
        from ctypes import wintypes
        area=wintypes.RECT();user=ctypes.WinDLL('user32',use_last_error=True)
        if user.SystemParametersInfoW(48,0,ctypes.byref(area),0):
            self.workarea=(area.left,area.top,area.right,area.bottom)
        else:self.workarea=(0,0,root.winfo_screenwidth(),root.winfo_screenheight())
        l,t,r,b=self.workarea;w=min(1240,max(560,r-l-34));h=min(805,max(430,b-t-46))
        root.geometry(f"{w}x{h}+{l+max(6,(r-l-w)//2)}+{t+max(4,(b-t-h)//2)}")
        root.minsize(min(930,w),min(625,h))
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.finish_existing_managed=False
        self.attention_code=''
        build_workspace(self,CLIENTS,TASKS)
        self.update_note();self.update_buttons();self.update_activity()
        if not ui_check:root.after(300,self.initial_scan);root.after(200,self.pump)

    def switch_workspace(self,key):
        from assistant_workspace import NAV,NAV_ON,NAV_TEXT
        if self.process and self.process.poll() is None and key in ('farm','daily','secret_shop') and TASKS[self.task.get()]!=key:
            return
        if key in ('farm','daily','secret_shop'):
            self.task.set(next(a for a,v in TASKS.items() if v==key))
        self.workspace_nav=key
        self.workspace_page='monitor' if key=='monitor' else 'setup'
        if self.workspace_page=='monitor':
            self.setup.pack_forget();self.monitor.pack(fill='both',expand=True)
            self.heading.set('执行记录');self.subtitle.set('实时状态、已核实结果和本机历史。')
        else:
            self.monitor.pack_forget()
            if not self.setup.winfo_manager():self.setup.pack(fill='both',expand=True)
            self.update_note()
        self.body_canvas.yview_moveto(0);self.update_buttons()

    def update_workspace_selection(self):
        current=TASKS[self.task.get()]
        selected='monitor' if self.workspace_page=='monitor' else 'advanced' if self.workspace_nav=='advanced' else current if current in ('farm','daily','secret_shop') else 'advanced'
        for key,widget in self.nav_buttons.items():
            widget.configure(bg=NAV_ON if key==selected else NAV,fg='white' if key==selected else NAV_TEXT)
        self.breadcrumb.set('工作台  /  '+('执行记录' if selected=='monitor' else self.task.get()))
        target=self.selection.ready and not self.scanning
        if self.scanning:self.target_badge.set('○  检测客户端')
        elif target:
            chosen=self.selection.target()
            if chosen['client']=='mumu':self.target_badge.set('●  MuMu '+str(chosen.get('mumu_index','')).zfill(2)+'  ·  已连接')
            else:self.target_badge.set('●  电脑客户端  ·  已连接')
        else:self.target_badge.set('○  尚未绑定实例')

    def update_quote(self,data):
        import math
        quote=data.get('managed_quote')
        if isinstance(quote,dict) and getattr(self,'budget_time',None):
            if quote.get('existing'):
                self.budget_time.set('接续已完成的托管')
                self.budget_energy.set('不新增行动力');self.budget_leaf.set('不新增生命之叶')
            elif all(isinstance(quote.get(k),int) for k in ('expected_seconds','energy','leaf')):
                self.budget_time.set(f"约 {math.ceil(quote['expected_seconds']/60)} 分钟")
                self.budget_energy.set(f"{quote['energy']} 行动力");self.budget_leaf.set(f"{quote['leaf']} 生命之叶")
        if data.get('energy_check') and getattr(self,'preflight_status',None):
            self.preflight_status.set(data['energy_check'])
        phase=data.get('daily_phase')
        for i,w in enumerate(getattr(self,'phase_cells',())):
            w.configure(bg='#eee6f6' if i==phase else CARD,fg=GREEN if i==phase else MUTED)

    def open_timing_history(self):
        from task_history import Store,OUTCOMES,duration
        history=Store(self.home);rows=history.recent()
        top=tk.Toplevel(self.root);top.title('任务用时记录 · 本机');top.configure(bg=BG)
        top.geometry('690x420');top.minsize(500,280);top.transient(self.root)
        tk.Label(top,text='最近任务用时',bg=BG,fg=INK,font=('Microsoft YaHei UI',15,'bold')).pack(anchor='w',padx=14,pady=(12,2))
        note='不含人工暂停的执行用时用于估算；失败、中止与跳过仅保留记录。' if rows else ('读取记录失败，未影响游戏任务。' if history.error else '还没有执行记录；这里不会填入模拟用时。')
        tk.Label(top,text=note,bg=BG,fg=MUTED,font=('Microsoft YaHei UI',9)).pack(anchor='w',padx=14,pady=(0,8))
        frame=tk.Frame(top,bg=BG);frame.pack(fill='both',expand=True,padx=12,pady=(0,12))
        table=ttk.Treeview(frame,columns=('date','item','outcome','active','wall'),show='headings')
        for key,title,width in [('date','开始时间',117),('item','任务 / 环节',190),('outcome','结果',78),('active','执行用时',82),('wall','含暂停总用时',105)]:
            table.heading(key,text=title);table.column(key,width=width,anchor='w')
        bar=ttk.Scrollbar(frame,orient='vertical',command=table.yview);table.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');table.pack(side='left',fill='both',expand=True)
        for started,label,status,active,wall,_units in rows:
            table.insert('','end',values=(time.strftime('%m-%d %H:%M:%S',time.localtime(started)),label,OUTCOMES.get(status,status),duration(active),duration(wall)))
    def save_daily_plan(self,config):
        if self.process and self.process.poll() is None:raise ValueError('任务运行中不能覆盖计划。')
        from assistant_portable import save_settings
        value=dict(self.settings,daily_plan=config);save_settings(value,self.home);self.settings=value
    def card(self,parent):
        border=tk.Frame(parent,bg=CARD,highlightbackground=LINE,highlightthickness=1);border.pack(fill='x',pady=(0,10))
        inner=tk.Frame(border,bg=CARD);inner.pack(fill='both',expand=True,padx=13,pady=11);return inner
    def combo(self,parent,label,var,values,row,columnspan=1):
        tk.Label(parent,text=label,bg=CARD,fg=MUTED,font=('Microsoft YaHei UI',9)).grid(row=row,column=0,sticky='w',padx=(0,12),pady=4)
        box=ttk.Combobox(parent,textvariable=var,values=values,state='readonly',font=('Microsoft YaHei UI',10))
        box.grid(row=row,column=1,columnspan=columnspan,sticky='ew',pady=4);return box
    def button(self,parent,text,command,bg,fg):
        return tk.Button(parent,text=text,command=command,bg=bg,fg=fg,activebackground=bg,activeforeground=fg,disabledforeground=fg,relief='flat',bd=0,padx=17,pady=9,font=('Microsoft YaHei UI',10,'bold'),cursor='hand2')
    def log(self,text):
        self.logs.configure(state='normal');self.logs.insert('end',time.strftime('%H:%M:%S')+'  '+text+'\n');self.logs.see('end')
        if int(self.logs.index('end-1c').split('.')[0])>160:self.logs.delete('1.0','30.0')
        self.logs.configure(state='disabled')
    def selected_target(self):
        if self.scanning:raise ValueError('正在检测客户端；请等待检测完成后再开始。')
        target=self.selection.target()
        if self.instance.get()!=self.selection.display:
            raise ValueError('绑定实例选择尚未核实；请在“绑定实例”下拉框中重新选择。')
        return target
    def choose_target(self):
        try:
            if self.scanning:raise ValueError('正在检测客户端；请等待检测完成后再选择实例。')
            self.selection.choose(self.instance.get())
            if not (self.process and self.process.poll() is None):
                self.mode='idle';self.status.set(self.selection.message)
        except ValueError as exc:
            self.instance.set(self.selection.display);self.status.set(error_text(exc))
        self.update_note();self.update_buttons()
    def import_profile(self):
        if self.process and self.process.poll() is None:return
        folder=filedialog.askdirectory(parent=self.root,title='选择自己的原进度目录（含 state.json）；不会清空或复制')
        if not folder:return
        try:
            from assistant_portable import register_existing,save_settings
            root,state=register_existing(folder,self.home)
            self.settings.update(data_dir=str(root),portable_first_use=False)
            from assistant_instances import history_key
            try:chosen_key=history_key(self.selected_target())
            except ValueError:chosen_key=None
            self.settings['profile_choice']=dict(kind='explicit_import',target_key=chosen_key,data_dir=str(root))
            cfg=read_json(root/'config.json',{})
            self.settings['mumu'].update({k:cfg[k] for k in ('adb','serial','package') if k in cfg})
            save_settings(self.settings,self.home);self.mode='idle'
            self.status.set('已关联原进度 '+str(len(state['completed']))+' 关；任务未启动，原记录未修改。');self.update_note();self.update_buttons();self.scan()
        except Exception as exc:self.mode='blocked';self.status.set(error_text(exc));self.update_buttons()
    def current_settings(self):
        value=dict(self.settings);value.pop('limit',None)
        value.update(client=CLIENTS[self.client.get()],task=TASKS[self.task.get()],pc_input='messages',start_policy='current_screen',fast_mode=True,observe=self.read_only)
        if value['task']=='penguin':
            from penguin_core import quantity
            value['penguin_quantity']=quantity(self.penguin_quantity.get())
        if value['task']=='arena':
            from arena_core import count
            value['arena_count']=count(self.arena_count.get())
        if value['task'] in ('daily','farm'):value['daily_plan']=self.plan.export()
        if value['task']=='secret_shop':
            from secret_shop import count
            value['secret_refreshes']=count(self.secret_refreshes.get())
        return value
    def filter_targets(self):
        self.selection.refresh(self.targets,CLIENTS[self.client.get()])
        self.filtered=self.selection.rows
        self.target_box.configure(values=self.selection.labels)
        self.instance.set(self.selection.display)
        if not (self.process and self.process.poll() is None):self.status.set(self.selection.message)
        self.update_note();self.update_buttons()
    def update_note(self):
        arena=TASKS[self.task.get()]=='arena'
        if arena:self.arena_label.grid();self.arena_box.grid()
        else:self.arena_label.grid_remove();self.arena_box.grid_remove()
        penguin=TASKS[self.task.get()]=='penguin'
        if penguin:self.penguin_label.grid();self.penguin_box.grid()
        else:self.penguin_label.grid_remove();self.penguin_box.grid_remove()
        secret=TASKS[self.task.get()]=='secret_shop'
        if secret:self.secret_label.grid();self.secret_box.grid()
        else:self.secret_label.grid_remove();self.secret_box.grid_remove()
        if hasattr(self,'run_policy'):self.run_policy.configure(text='按总只数精确分批购买 · 不超买、不补料' if penguin else '按指定场次打 NPC · 独立结算计次' if arena else '完整滚动扫描 · 只统计目标书签' if secret else '持续推进 · 不设次数上限')
        if hasattr(self,'task_guard'):self.task_guard.configure(text='只买企鹅 · 不补买材料 · 扣费未确认时不重复点击' if penguin else '仅打 NPC · 不买票 / 不复活 / 战败不重试' if arena else '填 0 只看当前页；填大于 0 会先弹窗确认天空石总预算，绝不买书签或充值。' if secret else '仅普通深渊 · 不买票 / 不复活 / 战败不重试')
        if hasattr(self,'wins_caption'):self.wins_caption.configure(text='已购企鹅' if penguin else '已完成 / 目标' if arena else '本次观览' if TASKS[self.task.get()]=='theater' else '本次通关')
        try:target=self.selected_target();client=target['client']
        except ValueError:client=CLIENTS.get(self.client.get())
        if client=='mumu':
            text='MuMu 走 ADB 后台通道，不占电脑鼠标和焦点；模拟器里保持游戏开着即可。'
            if TASKS[self.task.get()]=='abyss':text+=' MuMu 深渊还在测试中，遇到认不清的画面会自动暂停。'
        else:text='PC 后台模式无需置顶，但请勿最小化游戏；鼠标移过去不暂停，按住键鼠时自动让行，松开后继续。整场后台与拖动/CG 仍在测试中。'
        if TASKS[self.task.get()]=='dimension':
            text+=' 实验性：仅跑通部分入口导航，路线、招募和通关仍在测试；遇到新画面自动留证暂停，不乱点。'
        if TASKS[self.task.get()]=='theater':
            text+=' 实验性（仅 PC 后台）：请先手动打开月光剧场列表。每集最多确认 1 张现有门票，绝不购买；遇战斗自动等待，异常会暂停。'
        if arena:
            text+=' 实验性（MuMu 未测试）：自动进新手竞技场打首位 NPC，只用现有 1 张挑战书，不买票、战败不重试。'
        if penguin:
            text+=' 实验性（仅 PC 后台）：填总只数（不是点几次），自动去企鹅巢穴分批买并精准调尾批；不补买材料，扣费闭环仍在测试。'
        if secret:text+=' 只统计圣约书签和神秘书签，绝不自动购买。'
        current=TASKS[self.task.get()]
        if self.import_button:
            if current=='mainline':self.import_button.grid_remove()
            else:self.import_button.grid()
        if current=='mainline':
            text+=' 直接从当前画面判断通关与解锁，无需关联旧进度。'
        elif not self.settings.get('data_dir'):
            text+=' 首次使用自动本机建档；换号请先关联原进度，不读取账号信息。'
        elif current=='saint_3_7':
            try:
                state=read_json(Path(self.settings.get('data_dir',''))/'state.json',{})
                text+=' 原主线记录 '+str(len(state.get('completed',{})))+' 关；'
                text+='从当前画面继续，不回查旧关，保留全部原记录。'
            except Exception:text+='原进度文件需要检查，请勿清空替代。'
        if TASKS[self.task.get()]=='saint_3_7':text+=' 当前打开圣女支线时自动推到 3-7，通关后循环刷 3-7；不买体力、战败即停。'
        elif TASKS[self.task.get()]=='mainline':text+=' 同布局旧支线也支持通用推进；从大厅启动默认走主线。'
        if current in ('daily','farm'):
            if self.options_shell.winfo_manager():self.options_shell.pack_forget()
            if not self.plan_frame.winfo_manager():self.plan_frame.pack(fill='x',pady=(0,12))
            self.plan.show_mode(current);self.wins_caption.configure(text='已完成场次')
        else:
            self.plan_frame.pack_forget()
            if not self.options_shell.winfo_manager():self.options_shell.pack(fill='x',pady=(0,12))
        if current not in ('daily','farm') or self.workspace_nav=='advanced':
            if not self.advanced_box.winfo_manager():self.advanced_box.pack(fill='x',pady=(0,10),before=self.plan_frame if self.plan_frame.winfo_manager() else self.options_shell)
        else:self.advanced_box.pack_forget()
        if self.workspace_page!='monitor':
            self.heading.set(self.task.get())
            self.subtitle.set('自动滚动统计圣约与神秘书签，刷新前先确认天空石预算。' if secret else '按顺序挂机并清日常，确认队列后直接开始。' if current in ('daily','farm') else '选好游戏窗口与任务后直接开始。')
        if current in ('daily','farm'):
            if not self.preflight_label.winfo_manager():self.preflight_label.pack(fill='x',pady=(3,3),before=self.activity_title)
        else:self.preflight_label.pack_forget()
        self.summary_title.set('本次商店扫描' if secret else '本次托管预算' if current in ('daily','farm') else '运行控制')
        self.summary_note.set('起始页及每次确认刷新后的货架' if secret else '游戏内预计耗时（不含日常收菜）')
        if secret:
            self.budget_time.set('只统计两种书签')
            self.budget_metrics.pack_forget();self.history_note.pack_forget()
            self.phase_card.master.pack_forget()
        else:
            if self.budget_time.get()=='只统计两种书签':self.budget_time.set('等待客户端报价')
            if not self.budget_metrics.winfo_manager():self.budget_metrics.pack(fill='x',before=self.activity_title)
            if not self.history_note.winfo_manager():self.history_note.pack(fill='x',pady=(10,5),before=self.activity_title)
            if not self.phase_card.master.winfo_manager():self.phase_card.master.pack(fill='x',pady=(0,10))
        self.note.set(text)
        self.update_workspace_selection()
    def update_buttons(self):
        alive=bool(self.process and self.process.poll() is None)
        label='继续观察' if self.mode=='paused' and self.read_only else ('继续推进' if self.mode=='paused' else ('开始观察' if self.read_only else '开始推进'))
        if TASKS[self.task.get()] in ('daily','farm') and not alive and not self.read_only:
            label='开始每日任务' if TASKS[self.task.get()]=='daily' else '开始刷取副本'
        if TASKS[self.task.get()]=='penguin' and not self.read_only:label='继续购买' if self.mode=='paused' else '开始购买'
        if alive and self.mode not in ('paused','attention'):label={'starting':'检查中…','checking':'检查中…','recovering':'恢复画面中…','waiting_input':'等待输入空闲…','waiting_scene':'核对画面中…','waiting_evidence':'核实结果中…','pausing':'暂停中…','stopping':'停止中…','observe':'观察中…','run':'观察中…' if self.read_only else '推进中…'}.get(self.mode,'等待进程退出…')
        if TASKS[self.task.get()]=='secret_shop' and not alive:label='开始检查书签'
        if self.mode=='attention' and alive:label='确认刷新预算' if self.attention_code=='secret_refresh_budget' else '处理后继续'
        if self.scanning:label='检测客户端中…'
        selected=self.selection.ready and self.instance.get()==self.selection.display
        self.start_button.configure(text=label,state='disabled' if self.scanning or (alive and self.mode not in ('paused','attention')) or (not alive and not selected) else 'normal')
        self.pause_button.configure(state='normal' if alive and self.mode in ('run','observe','starting','checking','recovering','waiting_input','waiting_scene','waiting_evidence') else 'disabled')
        self.stop_button.configure(state='normal' if alive and self.mode not in ('stopping','stopped','done','blocked') else 'disabled')
        self.update_workspace_selection()
        if hasattr(self,'monitor_pause'):
            self.monitor_pause.configure(state=self.pause_button.cget('state'));self.monitor_stop.configure(state=self.stop_button.cget('state'))
        self.update_activity()
    def update_activity(self):
        alive=bool(self.process and self.process.poll() is None)
        view=activity('scanning' if self.scanning else self.mode,TASKS.get(self.task.get(),'mainline'),self.read_only,alive)
        self.activity_title.configure(text=view.title,fg=view.color)
        self.warning_label.configure(text=self.worker_warning)
        if self.worker_warning:
            if not self.warning_label.winfo_manager():self.warning_label.pack(fill='x',padx=12,pady=(0,5),before=self.activity_progress)
        elif self.warning_label.winfo_manager():self.warning_label.pack_forget()
        self.activity_detail.configure(text=self.status.get().replace('\n',' ')[:150],fg=view.color if self.mode in ('blocked','attention') else INK)
        self.root.title(view.title.split(' · ')[0]+f' | 第七史诗 · 行动控制台 {APP_VERSION} #{self.slot_number}')
        if view!=self.last_badge:
            self.activity_progress.stop()
            self.activity_progress.configure(mode='indeterminate' if view.moving else 'determinate')
            if view.moving:self.activity_progress.start(16)
            else:self.activity_progress.configure(value=0)
            self.last_badge=view
        if alive:
            age=int(time.monotonic()-self.last_heartbeat)
            text=('工作进程已暂停，等待手动处理' if self.mode in ('paused','attention') else f'最近状态更新：{age} 秒前')+'  |  本次用时 '+self.elapsed.get()
            if self.mode=='waiting_input':text='输入空闲后自动继续，不需要重新开始  |  本次用时 '+self.elapsed.get()
            if self.mode=='waiting_evidence':text='持续读取新画面，证据齐全后自动推进，无需反复点继续  |  本次用时 '+self.elapsed.get()
            if self.mode=='waiting_scene':text='画面稳定后自动判断，不需要重新开始  |  本次用时 '+self.elapsed.get()
            elif age>15 and self.mode not in ('paused','attention'):text+='  · 仍在等待响应，不代表已卡死'
        else:text='实时画面和日志在「执行记录」。'
        self.activity_meta.configure(text=text)

    def lock_choices(self,locked):
        if hasattr(self,'plan'):self.plan.set_locked(locked)
        for widget in (self.client_box,self.target_box,self.task_box):widget.configure(state='disabled' if locked else 'readonly')
        self.refresh_button.configure(state='disabled' if locked else 'normal')
        self.penguin_box.configure(state='disabled' if locked else 'normal')
        self.arena_box.configure(state='disabled' if locked else 'normal')
        self.secret_box.configure(state='disabled' if locked else 'normal')
        if self.import_button:self.import_button.configure(state='disabled' if locked else 'normal')
    def initial_scan(self):
        # A failed explicit resume must remain visible, never become idle.
        if self.mode=='idle' and self.process is None and self.run_id is None:self.scan()
    def scan(self):
        if self.scanning or (self.process and self.process.poll() is None):return
        self.scanning=True;self.update_buttons();self.refresh_button.configure(state='disabled')
        self.status.set('正在检测本机客户端，任务尚未启动…')
        try:
            self.home.mkdir(parents=True,exist_ok=True)
            settings_path=self.home/'discovery-settings.json';atomic_json(settings_path,self.settings)
        except Exception as exc:
            self.events.put(('scan_error',error_text(exc)));return
        def work():
            try:
                py=self.settings.get('worker_python','')
                if not Path(py).is_file():raise ValueError('未找到已有工作运行库；没有自动下载或新建进度。')
                r=subprocess.run([py,'-B','-X','utf8',str(CODE_ROOT/'assistant_worker.py'),'--discover',str(settings_path)],capture_output=True,text=True,encoding='utf-8',timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
                if r.returncode:raise ValueError(r.stderr.strip()[-500:])
                result=json.loads(r.stdout)
                if (not isinstance(result,dict) or not isinstance(result.get('targets'),list)
                        or not isinstance(result.get('mumu',{}),dict)
                        or not isinstance(result.get('warnings',[]),list)
                        or any(not isinstance(w,str) for w in result.get('warnings',[]))):
                    raise ValueError('检测程序返回的客户端列表无效；请刷新重新核实。')
                self.events.put(('targets',result))
            except Exception as exc:self.events.put(('scan_error',error_text(exc)))
        try:threading.Thread(target=work,daemon=True).start()
        except Exception as exc:self.events.put(('scan_error',error_text(exc)))
    def start(self):
        if self.scanning:
            self.status.set('正在检测客户端；请等待检测完成后再开始。');return
        if self.process and self.process.poll() is None:
            if self.mode in ('paused','attention'):
                action='run'
                if self.mode=='attention' and self.attention_code=='secret_refresh_budget':
                    if not messagebox.askyesno('确认刷商店预算',self.status.get(),parent=self.root,default='no'):return
                    action='confirm_secret_budget'
                self.command(action);self.mode='starting';self.last_heartbeat=time.monotonic();self.update_buttons()
            else:self.status.set('当前任务仍在运行；先暂停或停止后再切换。')
            return
        try:
            settings=self.current_settings();target=self.selected_target()
            screen_mainline=settings['task']=='mainline'
            if screen_mainline:
                validate_task_target(settings,target)
                profile_resolution=None
            else:
                from assistant_portable import enabled,registered_root
                if enabled():registered_root(self.home)
                from assistant_instances import resolve_target_profile
                settings,profile_resolution=resolve_target_profile(settings,target,self.base_home)
                validate_run(settings,target,allow_reconcile=True,home=self.home)
            py=settings.get('worker_python','')
            if not Path(py).is_file():raise ValueError('工作运行库不存在，停止启动。')
            from assistant_portable import save_settings
            self.settings=settings;save_settings(settings,self.home)
            self.preflight_status.set('开始刷本前核对剩余场次体力。');self.attention_code=''
            self.run_id=uuid.uuid4().hex;self.run_dir=self.home/'runs'/self.run_id;self.run_dir.mkdir(parents=True)
            request={'run_id':self.run_id,'run_dir':str(self.run_dir),'home':str(self.home),'instance_base':str(self.base_home),'instance_number':self.slot_number,'settings':settings,'target':target,'user_selected_profile':not self.read_only,'requested_at':time.time()}
            if screen_mainline:
                request['current_screen_mainline']=True
                request['settings']={k:v for k,v in settings.items() if k not in ('data_dir','profile_choice','portable_first_use')}
            if profile_resolution:request['profile_resolution']=profile_resolution
            if self.finish_existing_managed:request['finish_existing_managed']=True;self.finish_existing_managed=False
            atomic_json(self.run_dir/'request.json',request);self.command('run')
            self.launch_worker(request)
        except Exception as exc:self.mode='blocked';self.status.set(error_text(exc));self.log(str(exc));self.update_buttons()
    def launch_worker(self,request):
        py=request['settings']['worker_python']
        request_path=self.run_dir/('daily-maintenance-request.json' if request.get('daily_recheck_only') else 'request.json')
        env=os.environ.copy();env['EPIC7_ASSISTANT_HOME']=str(self.home);env['EPIC7_ASSISTANT_BASE']=str(self.base_home)
        self.process=subprocess.Popen([py,'-B','-X','utf8',str(CODE_ROOT/'assistant_worker.py'),'--request',str(request_path)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',bufsize=1,cwd=str(CODE_ROOT),env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        atomic_json(self.home/'active-run.json',{'run_id':self.run_id,'run_dir':str(self.run_dir),'worker_pid':self.process.pid})
        self.worker_warning='';self.mode='starting';self.started=time.monotonic();self.last_heartbeat=time.monotonic();self.lock_choices(True);self.status.set('正在连接并核对所选客户端，尚未进入关卡。');self.preview_stamp=None;self.update_buttons()
        child=self.process
        def reader():
            with (self.run_dir/'worker.log').open('a',encoding='utf-8') as log:
                for line in child.stdout:
                    log.write(line);log.flush()
                    try:self.events.put(('worker',json.loads(line)))
                    except ValueError:self.events.put(('log',line.strip()))
            # EOF can precede OS process exit. Reap first so the exit event
            # cannot leave a terminal UI latched as 'waiting for process'.
            child.wait()
            self.events.put(('exit',child.pid))
        threading.Thread(target=reader,daemon=True).start()
    def resume_existing(self,run_id):
        """Explicit maintenance command; never fall back to a fresh Start."""
        try:
            if self.ui_check or self.read_only or (self.process and self.process.poll() is None):
                raise ValueError('当前界面不能执行原run维护重载。')
            from assistant_config import load_theater_resume_request
            request=load_theater_resume_request(run_id,self.home)
            if not Path(request['settings'].get('worker_python','')).is_file():
                raise ValueError('原工作运行库不存在；不重载、不改控制命令。')
            self.settings=dict(request['settings'])
            self.client.set(next(k for k,v in CLIENTS.items() if v==self.settings['client']))
            self.task.set(next(k for k,v in TASKS.items() if v==self.settings['task']))
            self.targets=[request['target']];self.filter_targets()
            self.run_id=request['run_id'];self.run_dir=Path(request['run_dir'])
            if request.get('mainline_maintenance'):
                atomic_json(self.run_dir/'control.json',dict(run_id=self.run_id,action='run',command_id=request['mainline_maintenance']['nonce']))
            else:self.command('run')
            self.launch_worker(request)
            self.log('已按明确维护指令重载原run；未更换原请求、进度或入场链。')
        except Exception as exc:
            self.mode='blocked';self.status.set(error_text(exc));self.log(str(exc));self.update_buttons()
    def command(self,action):
        if self.run_dir:atomic_json(self.run_dir/'control.json',{'run_id':self.run_id,'action':action,'command_id':uuid.uuid4().hex})
    def pause(self):
        if self.process and self.process.poll() is None:self.command('pause');self.mode='pausing';self.status.set('正在安全暂停；不清除本次上下文。');self.update_buttons()
    def stop(self):
        if self.process and self.process.poll() is None:self.command('stop');self.mode='stopping';self.status.set('正在停止输入…');self.update_buttons()
    def worker_exited(self,pid):
        """Finalize only an observed OS exit, not stdout EOF or a terminal label."""
        child=self.process
        if child is None or child.pid!=pid or child.poll() is None:return False
        self.process=None
        self.lock_choices(False)
        if self.mode not in ('done','blocked','stopped'):
            self.mode='blocked';self.status.set('工作进程已退出，未自动重启。')
        self.update_buttons()
        return True
    def pump(self):
        try:
            for _ in range(50):
                kind,data=self.events.get_nowait()
                if kind=='targets':
                    self.scanning=False;self.refresh_button.configure(state='normal');self.targets=data['targets'];self.settings['mumu']=data.get('mumu',self.settings.get('mumu',{}));self.filter_targets()
                    self.mode='idle';self.status.set(self.selection.message+('\n'+'；'.join(data['warnings']) if data.get('warnings') else ''));self.update_buttons()
                elif kind=='scan_error':
                    self.scanning=False;self.refresh_button.configure(state='normal');self.targets=[];self.selection.fail(data);self.filtered=[];self.target_box.configure(values=[]);self.instance.set(self.selection.display)
                    self.mode='blocked';self.status.set(self.selection.message);self.log(data);self.update_note();self.update_buttons()
                elif kind in ('error','log'):self.log(data);self.status.set(data) if kind=='error' else None
                elif kind=='worker':
                    if data.get('kind')=='profile':
                        if data.get('run_id')!=self.run_id:continue
                        self.settings.update(data_dir=data['data_dir'],portable_first_use=False)
                        from assistant_portable import save_settings
                        save_settings(self.settings,self.home);self.update_note()
                    elif data.get('kind')=='status':
                        if data.get('run_id')!=self.run_id:continue
                        incoming=data['mode']
                        if self.mode=='stopping' and incoming not in ('stopped','done','blocked'):continue
                        if self.mode=='pausing' and incoming not in ('paused','stopped','done','blocked'):continue
                        self.mode=incoming;self.attention_code=data.get('attention_code','');self.worker_warning=data.get('warning','');self.status.set(data['status']);self.scene.set(scene_caption(data))
                        prior=data.get('settled_previous',0);new=data.get('wins',0)
                        self.wins.set(f'接续 {prior} 场 / 新开 {new}' if prior else str(new))
                        self.last_heartbeat=time.monotonic();self.update_quote(data);self.update_buttons()
                    elif data.get('kind')=='log':self.log(data['text'])
                elif kind=='exit':self.worker_exited(data)
        except queue.Empty:pass
        # Polling is a fallback for a delayed/lost reader event; do not rely on
        # a one-shot update_buttons call racing interpreter teardown.
        if self.process is not None:self.worker_exited(self.process.pid)
        try:
            command=read_json(self.home/'gui-command.json',{})
            if command.get('command_id') and command['command_id']!=self.gui_command_id:
                self.gui_command_id=command['command_id']
                if command.get('expected_run_id')==self.run_id and command.get('task') in TASKS.values() and command.get('action')=='restart':
                    if command['task'] in ('penguin','arena','daily','farm','secret_shop'):raise ValueError('指定数量/次数的任务不能通过维护重启重复旧目标；请停止后在界面确认本次目标，再明确开始。')
                    self.pending_restart=command['task']
                    if self.process and self.process.poll() is None:self.stop()
            if self.pending_restart and not self.closing and (self.process is None or self.process.poll() is not None):
                task=self.pending_restart;self.pending_restart=None
                self.task.set(next(k for k,v in TASKS.items() if v==task));self.mode='idle';self.start()
        except Exception as exc:self.log('维护指令未执行：'+error_text(exc))
        if self.started and self.process and self.process.poll() is None:
            seconds=int(time.monotonic()-self.started);self.elapsed.set(f'{seconds//60:02d}:{seconds%60:02d}')
            if self.mode not in ('paused','attention') and time.monotonic()-self.last_heartbeat>65:
                self.command('stop');self.process.terminate();self.status.set('工作进程超过65秒无响应，已停止自己的进程；不重启游戏。');self.mode='blocked';self.update_buttons()
        self.update_activity()
        if self.run_dir:
            path=self.run_dir/'preview.png'
            try:
                stamp=path.stat().st_mtime_ns
                if stamp!=self.preview_stamp:
                    with Image.open(path) as source:image=source.copy()
                    image.thumbnail((560,165),Image.Resampling.LANCZOS);self.photo=ImageTk.PhotoImage(image);self.preview.configure(image=self.photo,text='',height=165);self.preview_stamp=stamp
            except OSError:pass
        if not self.closing:self.root.after(200,self.pump)
    def close(self):
        self.closing=True;self.command('stop');deadline=time.monotonic()+10
        def finish():
            if self.process and self.process.poll() is None and time.monotonic()<deadline:self.root.after(100,finish);return
            if self.process and self.process.poll() is None:self.process.terminate()
            self.root.destroy()
        finish()


def main():
    ap=ChineseArgumentParser();ap.add_argument('--instance',type=int);ap.add_argument('--resume-run');ap.add_argument('--autostart',action='store_true');ap.add_argument('--ui-check',action='store_true');ap.add_argument('--ui-exercise',action='store_true');ap.add_argument('--legacy-tk',action='store_true');ap.add_argument('--client',choices=('auto','mumu','pc'));ap.add_argument('--task',choices=('mainline','abyss','saint_3_7','dimension','theater','penguin','arena','daily','farm','secret_shop'));ap.add_argument('--penguin-quantity');ap.add_argument('--arena-count');ap.add_argument('--secret-refreshes');ap.add_argument('--adopt-managed',action='store_true');args=ap.parse_args()
    if args.adopt_managed and (not args.autostart or args.task!='daily' or args.resume_run or args.ui_check or args.ui_exercise):ap.error('接续托管仅使用明确自动开始的每日任务。')
    if args.resume_run and (args.autostart or args.ui_check or args.ui_exercise or args.task or args.client or args.penguin_quantity is not None or args.arena_count is not None):
        ap.error('--resume-run不能与新开始、界面测试或改选目标组合。')
    from assistant_instances import reserve_window,resume_slot,slot_home
    number=args.instance
    if number is not None:slot_home(HOME,number)
    if args.resume_run:
        original=resume_slot(HOME,args.resume_run)
        if number is not None and number!=original:ap.error('原run不属于所指定的助手编号。')
        number=original
    lease=None
    if not args.ui_check:
        lease=reserve_window(HOME,number)
        number=lease.number
    else:number=number or 1
    home=slot_home(HOME,number)
    if not args.ui_check and not args.ui_exercise and not args.legacy_tk:
        try:
            from assistant_web_shell import launch_web_app
            if launch_web_app(args,home=home,base_home=HOME,slot_number=number):
                if lease:lease.close()
                return
        except Exception as exc:
            try:
                home.mkdir(parents=True,exist_ok=True)
                (home/'web-ui-fallback.log').write_text(str(exc),encoding='utf-8')
            except OSError:
                pass
    root=tk.Tk();app=Assistant(root,args.ui_check,read_only=args.ui_exercise,home=home,slot_number=number,base_home=HOME)
    app.finish_existing_managed=args.adopt_managed
    if args.client:app.client.set(next(k for k,v in CLIENTS.items() if v==args.client))
    if args.task:app.task.set(next(k for k,v in TASKS.items() if v==args.task))
    if args.penguin_quantity is not None:app.penguin_quantity.set(args.penguin_quantity)
    if args.arena_count is not None:app.arena_count.set(args.arena_count)
    if args.secret_refreshes is not None:app.secret_refreshes.set(args.secret_refreshes)
    if args.task in ('daily','farm','secret_shop'):app.switch_workspace(args.task)
    app.update_note();app.update_buttons()
    if args.resume_run:root.after(0,lambda:app.resume_existing(args.resume_run))
    if args.autostart and not args.ui_check and not args.ui_exercise:
        deadline=time.monotonic()+90
        def start_selected_once():
            if app.process is not None:return
            if TASKS[app.task.get()]=='arena' and args.arena_count is None:
                app.mode='blocked';app.status.set('自动开始竞技场必须显式提供本次 --arena-count，不能复用旧次数。');app.update_buttons();return
            if TASKS[app.task.get()]=='penguin' and args.penguin_quantity is None:
                app.mode='blocked';app.status.set('自动开始买企鹅必须显式提供本次 --penguin-quantity，不能复用旧数量。');app.update_buttons();return
            if TASKS[app.task.get()]=='secret_shop' and args.secret_refreshes is None:
                app.mode='blocked';app.status.set('自动开始刷商店必须显式给出 --secret-refreshes。');app.update_buttons();return
            if app.scanning or not app.filtered:
                if time.monotonic()<deadline:root.after(500,start_selected_once);return
                app.mode='blocked';app.status.set('90秒内未找到唯一可用客户端，未启动任务。');app.update_buttons();return
            if len(app.filtered)!=1:
                app.mode='blocked';app.status.set('检测到多个实例，未自动选择。');app.update_buttons();return
            app.start()
        root.after(800,start_selected_once)
    if args.ui_exercise:
        app.read_only=True;app.task.set('普通深渊');app.client.set(next(k for k,v in CLIENTS.items() if v=='pc'));app.update_buttons()
        phase=[0];deadline=time.monotonic()+50
        def exercise():
            if phase[0]==0 and app.filtered:
                app.start();phase[0]=1
            elif phase[0]==1 and app.mode=='observe':
                app.pause();phase[0]=2
            elif phase[0]==2 and app.mode=='paused':
                app.start();phase[0]=3
            elif phase[0]==3 and app.mode=='observe':
                app.stop();phase[0]=4
            elif phase[0]==4 and app.mode=='stopped' and app.process.poll() is not None:
                atomic_json(home/'ui-exercise.json',{'passed':True,'run_id':app.run_id,'sequence':['observe','pause','resume_observe','stop'],'no_input_mode':True});return
            if time.monotonic()>deadline:
                app.stop();atomic_json(home/'ui-exercise.json',{'passed':False,'phase':phase[0],'status':app.status.get()});return
            root.after(300,exercise)
        root.after(500,exercise)
    if args.ui_check:
        root.update_idletasks();root.update()
        image=Image.new('RGB',(294,165),'#e8f4ec');app.photo=ImageTk.PhotoImage(image);app.preview.configure(image=app.photo,text='',height=165)
        root.update_idletasks();root.update()
        result={'width':root.winfo_width(),'height':root.winfo_height(),'workarea':app.workarea,'client_bounds':[root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height()],'scroll_region':app.body_canvas.cget('scrollregion'),'footer_bottom':app.stop_button.winfo_rooty()+app.stop_button.winfo_height(),'controls_visible':app.stop_button.winfo_ismapped(),'account_check_required':False,'observation_switch_present':False,'foreground_selector_present':hasattr(app,'input_box'),'count_limit_present':hasattr(app,'limit_box'),'continuous_run':True,'direct_start':not app.read_only,'client_modes':list(CLIENTS.values()),'tasks':list(TASKS.values())}
        # Exercise the same Tk queue widgets in both workspace modes without scanning or saving.
        from daily_model import URGENT
        initial=app.plan.export()
        assert initial['rows'][0]['category']!=URGENT and not initial['urgent_ordinary']
        for mode in ('farm','daily'):
            app.switch_workspace(mode)
            app.plan.add()
            root.update_idletasks();root.update()
            v,b=app.plan.rows[-1]
            assert URGENT in b[0]['values']
            v[0].set(URGENT);b[0].event_generate('<<ComboboxSelected>>')
            root.update_idletasks();root.update()
            assert str(b[3]['state'])=='readonly' and tuple(map(str,b[3]['values']))==('1','2','3','4','5'), (mode,b[3]['state'],b[3]['values'])
            assert tuple(b[2]['values'])==('一般难度','上级难度')
            v[2].set('上级难度');v[3].set('5')
            row=app.plan.export()['rows'][-1]
            assert row=={'category':URGENT,'kind':URGENT,'level':'上级难度','count':5}
            app.plan.delete(app.plan.rows[-1])
        result['urgent_queue_check']=True
        atomic_json(home/'ui-check.json',result);root.after(500,root.destroy)
    try:root.mainloop()
    finally:
        if lease:lease.close()

if __name__=='__main__':main()
