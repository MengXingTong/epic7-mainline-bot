"""Desktop workspace: one place to see the queue, the verified budget and the start action."""
import tkinter as tk
from tkinter import ttk
from assistant_config import APP_VERSION

BG='#f6f2ed';CARD='#fffdf9';INK='#282130';MUTED='#675e6d';LINE='#e4dce3'
ACCENT='#6440a1';LILAC='#efe8f7';NAV='#261f31';NAV_ON='#463456';NAV_TEXT='#d5c8da'
MINT='#e5efe7';GREEN='#285d46';SOFT='#f1ebf2';FONT='Microsoft YaHei UI'
PHASES=('签到与活动前置','一般商店','托管副本','指南奖励','活动收尾')

def label(parent,text='',*,size=10,color=INK,bg=CARD,bold=False,var=None,**kwargs):
    args={'textvariable':var} if var is not None else {'text':text}
    return tk.Label(parent,**args,font=(FONT,size,'bold' if bold else 'normal'),bg=bg,fg=color,**kwargs)

def rounded(canvas,x,y,u,v,r,**kw):
    p=[x+r,y,u-r,y,u,y,u,y+r,u,v-r,u,v,u-r,v,x+r,v,x,v,x,v-r,x,y+r,x,y]
    return canvas.create_polygon(p,smooth=True,splinesteps=22,**kw)

def card(parent,*,pad=(16,12),pack=True,background=BG,face=CARD):
    shell=tk.Frame(parent,bg=background)
    art=tk.Canvas(shell,bg=background,highlightthickness=0,borderwidth=0)
    art.place(relx=0,rely=0,relwidth=1,relheight=1)
    def repaint(e):
        art.delete('panel');rounded(art,1,1,e.width-1,e.height-1,14,fill=face,outline=LINE,width=1,tags='panel')
    art.bind('<Configure>',repaint)
    inn=tk.Frame(shell,bg=face);inn.pack(fill='both',expand=True,padx=pad[0],pady=pad[1])
    if pack:shell.pack(fill='x',pady=(0,12))
    return inn

def checkbox_skin(w,style):
    # Draw the UI state only. The ttk widget still controls the original BooleanVar
    # and leaves mouse, space, focus, and disabled-state behavior unchanged.
    from PIL import Image,ImageDraw,ImageTk
    cache=[]
    for checked,disabled in ((False,False),(True,False),(False,True),(True,True)):
        rgba=Image.new('RGBA',(76,72));d=ImageDraw.Draw(rgba)
        if disabled:fill='#dcd4e3' if checked else '#f3eff3';line='#c4b7c7'
        else:fill=ACCENT if checked else CARD;line=ACCENT if checked else '#8f8192'
        d.rounded_rectangle((4,6,62,64),radius=12,fill=fill,outline=line,width=5)
        if checked:
            d.line(((16,36),(28,48),(51,22)),fill='#694f77' if disabled else '#ffffff',width=8,joint='curve')
        cache.append(ImageTk.PhotoImage(rgba.resize((19,18),Image.Resampling.LANCZOS),master=w.root))
    w.tick_icons=cache
    style.element_create('Workspace.tick','image',cache[0],('disabled','selected',cache[3]),
                         ('disabled',cache[2]),('selected',cache[1]),sticky='')
    style.layout('TCheckbutton',[('Checkbutton.padding',{'sticky':'nswe','children':[
      ('Workspace.tick',{'side':'left','sticky':''}),
      ('Checkbutton.focus',{'side':'left','sticky':'w','children':[('Checkbutton.label',{'sticky':'nswe'})]})]})])

def build(w,clients,tasks):
    root=w.root
    style=ttk.Style(root);style.theme_use('clam')
    for name in ('TCombobox','TSpinbox'):
        style.configure(name,fieldbackground='#fbf8fc',background='#ece3f2',foreground=INK,bordercolor=LINE,
                        lightcolor=LINE,darkcolor=LINE,arrowcolor=ACCENT,padding=5,font=(FONT,10))
        style.map(name,fieldbackground=[('readonly','#fbf8fc'),('disabled','#f2edf2')],foreground=[('disabled','#8b7e90')])
    style.configure('TCheckbutton',background=CARD,foreground=INK,font=(FONT,9),padding=3)
    style.map('TCheckbutton',background=[('active',LILAC)])
    checkbox_skin(w,style)
    style.configure('TButton',background='#f0e9f6',foreground='#553780',bordercolor=LINE,lightcolor=LINE,darkcolor=LINE,
                    focusthickness=1,focuscolor=ACCENT,padding=(7,5),font=(FONT,9,'bold'))
    style.map('TButton',background=[('active','#e5d9f1'),('disabled','#f0edf1')],
               foreground=[('disabled','#948798')])
    style.configure('Activity.Horizontal.TProgressbar',background=ACCENT,troughcolor='#eee6f2',bordercolor='#eee6f2',
                    lightcolor=ACCENT,darkcolor=ACCENT,thickness=4)
    root.grid_columnconfigure(1,weight=1);root.grid_rowconfigure(0,weight=1)
    rail=tk.Frame(root,bg=NAV,width=174);rail.grid(row=0,column=0,sticky='nsew');rail.pack_propagate(False)
    brand=tk.Frame(rail,bg=NAV);brand.pack(fill='x',padx=15,pady=(20,30))
    crest=tk.Canvas(brand,width=41,height=41,bg=NAV,highlightthickness=0)
    crest.pack(side='left',padx=(0,7));crest.create_oval(4,4,37,37,outline='#ac8cc7')
    crest.create_polygon(20,2,34,20,20,38,6,20,outline='#ece0f7',fill='',width=2)
    crest.create_polygon(20,12,27,20,20,28,13,20,fill='#d4b6f3')
    word=tk.Frame(brand,bg=NAV);word.pack(side='left')
    label(word,'行动台',size=17,color='#fffbf5',bg=NAV,bold=True).pack(anchor='w')
    label(word,'E P I C   S E V E N',size=7,color='#bdacc7',bg=NAV).pack(anchor='w')
    label(rail,'工作台',size=8,color='#b5a3c1',bg=NAV,bold=True).pack(anchor='w',padx=19,pady=(0,7))
    w.nav_buttons={}
    def nav(text,key,cmd,symbol):
        b=tk.Button(rail,text=symbol+'   '+text,command=cmd,anchor='w',bg=NAV,fg=NAV_TEXT,relief='flat',bd=0,
            activebackground=NAV_ON,activeforeground='white',font=(FONT,11,'bold'),cursor='hand2',padx=11,pady=9)
        b.pack(fill='x',padx=9,pady=2);w.nav_buttons[key]=b
    nav('每日任务','daily',lambda:w.switch_workspace('daily'),'▣')
    nav('刷取副本','farm',lambda:w.switch_workspace('farm'),'⚔')
    nav('刷商店','secret_shop',lambda:w.switch_workspace('secret_shop'),'◈')
    nav('执行记录','monitor',lambda:w.switch_workspace('monitor'),'◷')
    nav('更多任务','advanced',lambda:w.switch_workspace('advanced'),'⋯')
    label(rail,f'本地工作台  ·  {APP_VERSION}',size=8,color='#ac9db5',bg=NAV).pack(side='bottom',anchor='w',padx=16,pady=15)
    main=tk.Frame(root,bg=BG);main.grid(row=0,column=1,sticky='nsew')
    top=tk.Frame(main,bg=CARD);top.pack(fill='x')
    w.breadcrumb=tk.StringVar(value='工作台  /  每日任务')
    label(top,var=w.breadcrumb,bold=True,color=MUTED).pack(side='left',padx=24,pady=13)
    w.target_badge=tk.StringVar(value='○  等待检测')
    label(top,var=w.target_badge,size=9,bg=MINT,color=GREEN,padx=10,pady=4,bold=True).pack(side='right',padx=22,pady=7)
    tk.Frame(main,bg=LINE,height=1).pack(fill='x')
    viewport=tk.Frame(main,bg=BG);viewport.pack(fill='both',expand=True)
    w.body_canvas=tk.Canvas(viewport,bg=BG,highlightthickness=0,borderwidth=0)
    bar=ttk.Scrollbar(viewport,orient='vertical',command=w.body_canvas.yview)
    bar.pack(side='right',fill='y');w.body_canvas.pack(side='left',fill='both',expand=True)
    w.body_canvas.configure(yscrollcommand=bar.set)
    outer=tk.Frame(w.body_canvas,bg=BG);w.body_content=outer
    content=w.body_canvas.create_window((0,0),window=outer,anchor='nw')
    outer.bind('<Configure>',lambda _e:w.body_canvas.configure(scrollregion=w.body_canvas.bbox('all')))
    w.body_canvas.bind('<Configure>',lambda e:w.body_canvas.itemconfigure(content,width=e.width))
    root.bind('<MouseWheel>',lambda e:w.body_canvas.yview_scroll(-int(e.delta/120),'units') if not isinstance(e.widget,(tk.Text,ttk.Combobox,ttk.Spinbox)) else None)
    pad=tk.Frame(outer,bg=BG);pad.pack(fill='both',expand=True,padx=22,pady=(16,12))
    w.heading=tk.StringVar(value='每日任务')
    w.subtitle=tk.StringVar(value='确认副本、场次和资源预算，再开始。')
    label(pad,var=w.heading,bg=BG,size=25,bold=True).pack(anchor='w')
    label(pad,var=w.subtitle,bg=BG,color=MUTED,size=10).pack(anchor='w',pady=(1,13))
    w.setup=tk.Frame(pad,bg=BG)
    w.monitor=tk.Frame(pad,bg=BG)
    split=tk.Frame(w.setup,bg=BG);split.pack(fill='x')
    split.columnconfigure(0,weight=1);split.columnconfigure(1,weight=0,minsize=305)
    left=tk.Frame(split,bg=BG);left.grid(row=0,column=0,sticky='new',padx=(0,14))
    right=tk.Frame(split,bg=BG,width=305);right.grid(row=0,column=1,sticky='new')
    w.client=tk.StringVar(value='自动识别')
    w.task=tk.StringVar(value=next(k for k,v in tasks.items() if v==w.settings.get('task','mainline')))
    w.instance=tk.StringVar(value='正在检测客户端…')
    connection=card(left,pad=(13,8));connection.columnconfigure(1,weight=1)
    w.client_box=w.combo(connection,'客户端',w.client,list(clients),0)
    w.refresh_button=w.button(connection,'刷新',w.scan,LILAC,ACCENT);w.refresh_button.grid(row=0,column=2,padx=(8,0))
    w.target_box=w.combo(connection,'绑定实例',w.instance,[],1,columnspan=2)
    adv=card(left,pad=(14,10),pack=False);w.advanced_box=adv.master;adv.columnconfigure(1,weight=1)
    w.task_box=w.combo(adv,'更多任务',w.task,list(tasks),0,columnspan=2)
    w.import_button=None
    if not w.read_only:
        w.import_button=w.button(adv,'使用原进度…',w.import_profile,LILAC,ACCENT)
        w.import_button.grid(row=4,column=0,columnspan=3,sticky='w',pady=(7,0))
    w.penguin_quantity=tk.StringVar(value=str(w.settings.get('penguin_quantity','')))
    w.penguin_label=label(adv,'企鹅总只数',size=9,color=MUTED);w.penguin_label.grid(row=3,column=0,sticky='w',pady=4)
    w.penguin_box=ttk.Spinbox(adv,from_=1,to=999999,textvariable=w.penguin_quantity,width=12);w.penguin_box.grid(row=3,column=1,columnspan=2,sticky='ew',pady=4)
    w.arena_count=tk.StringVar(value=str(w.settings.get('arena_count','')))
    w.arena_label=label(adv,'NPC 对战次数',size=9,color=MUTED);w.arena_label.grid(row=3,column=0,sticky='w',pady=4)
    w.arena_box=ttk.Spinbox(adv,from_=1,to=9999,textvariable=w.arena_count,width=12);w.arena_box.grid(row=3,column=1,columnspan=2,sticky='ew',pady=4)
    w.secret_refreshes=tk.StringVar(value=str(w.settings.get('secret_refreshes',0)))
    w.secret_label=label(adv,'刷新次数',size=9,color=MUTED);w.secret_label.grid(row=3,column=0,sticky='w',pady=4)
    w.secret_box=ttk.Spinbox(adv,from_=0,to=999999,textvariable=w.secret_refreshes,width=12);w.secret_box.grid(row=3,column=1,columnspan=2,sticky='ew',pady=4)
    w.client_box.bind('<<ComboboxSelected>>',lambda _e:w.filter_targets())
    w.target_box.bind('<<ComboboxSelected>>',lambda _e:w.choose_target())
    w.task_box.bind('<<ComboboxSelected>>',lambda _e:(w.update_note(),w.update_buttons()))
    plan_box=card(left,pack=False);w.plan_frame=plan_box.master
    from daily_ui import PlanEditor
    w.plan=PlanEditor(plan_box,w.settings.get('daily_plan'),w.save_daily_plan,w.home,inline_estimate=False);w.plan.pack(fill='x')
    options=card(left,pack=False);w.options_shell=options.master
    w.run_policy=label(options,'任务运行策略',bold=True,color=ACCENT);w.run_policy.pack(anchor='w')
    w.task_guard=label(options,'不购买未经确认的资源',bg=LILAC,color=ACCENT,padx=8,pady=6,wraplength=470,justify='left')
    w.task_guard.pack(fill='x',pady=(8,0))
    summary=card(right,pad=(15,13))
    w.summary_title=tk.StringVar(value='本次托管预算')
    label(summary,var=w.summary_title,size=16,bold=True).pack(anchor='w')
    tk.Frame(summary,bg=LINE,height=1).pack(fill='x',pady=(9,10))
    w.budget_time=tk.StringVar(value='等待客户端报价')
    w.budget_energy=tk.StringVar(value='— 行动力');w.budget_leaf=tk.StringVar(value='— 生命之叶')
    label(summary,var=w.budget_time,color=ACCENT,size=18,bold=True,anchor='w').pack(fill='x')
    w.summary_note=tk.StringVar(value='游戏报价 · 不等同于全日常估时')
    label(summary,var=w.summary_note,color=MUTED,size=9).pack(anchor='w',pady=(1,10))
    metrics=tk.Frame(summary,bg=CARD);metrics.pack(fill='x');w.budget_metrics=metrics
    for var,bg,fg in ((w.budget_energy,LILAC,ACCENT),(w.budget_leaf,MINT,GREEN)):
        label(metrics,var=var,bg=bg,color=fg,bold=True,pady=7).pack(side='left',fill='x',expand=True,padx=(0,5))
    w.history_note=label(summary,var=w.plan.estimate_title,color=MUTED,size=9,wraplength=262,justify='left',anchor='w')
    w.history_note.pack(fill='x',pady=(10,5))
    w.preflight_status=tk.StringVar(value='开始刷本前核对剩余场次体力。')
    w.preflight_label=label(summary,var=w.preflight_status,color=MUTED,size=9,wraplength=264,justify='left',anchor='w')
    w.activity_panel=summary
    w.activity_title=label(summary,'未启动',bold=True,color=MUTED,anchor='w');w.activity_title.pack(fill='x',pady=(7,2))
    w.activity_meta=label(summary,'',color=MUTED,size=8,anchor='w');w.activity_meta.pack(fill='x')
    w.activity_detail=label(summary,'',color=INK,size=9,anchor='nw',justify='left',wraplength=265,height=2)
    w.activity_detail.pack(fill='x',pady=(2,4))
    w.warning_label=label(summary,'',color='#97532a',size=8,anchor='w',justify='left',wraplength=264)
    w.activity_progress=ttk.Progressbar(summary,mode='indeterminate',style='Activity.Horizontal.TProgressbar')
    w.activity_progress.pack(fill='x',pady=(0,8))
    w.footer=tk.Frame(summary,bg=CARD);w.footer.pack(fill='x')
    w.start_button=w.button(w.footer,'开始每日任务',w.start,ACCENT,'white');w.start_button.pack(fill='x')
    commands=tk.Frame(w.footer,bg=CARD);commands.pack(fill='x',pady=(6,0))
    w.pause_button=w.button(commands,'暂停',w.pause,LILAC,ACCENT);w.pause_button.pack(side='left',fill='x',expand=True,padx=(0,4))
    w.stop_button=w.button(commands,'停止',w.stop,LILAC,ACCENT);w.stop_button.pack(side='left',fill='x',expand=True,padx=(4,0))
    w.phase_card=card(w.setup,pad=(15,10))
    label(w.phase_card,'执行顺序',size=11,bold=True).pack(side='left',padx=(0,11))
    w.phase_cells=[]
    for i,text in enumerate(PHASES):
        cell=label(w.phase_card,f'{i+1:02d}  {text}',color=MUTED,bg=CARD,size=9,bold=True,padx=5,pady=5)
        cell.pack(side='left',fill='x',expand=True);w.phase_cells.append(cell)
    status=card(w.monitor)
    label(status,'任务实况',size=17,bold=True).pack(anchor='w')
    label(status,var=w.status,color=ACCENT,bold=True,wraplength=720,justify='left').pack(anchor='w',pady=(6,5))
    bar2=tk.Frame(status,bg=CARD);bar2.pack(fill='x')
    ttk.Button(bar2,text='查看任务用时记录',command=w.open_timing_history).pack(side='left')
    w.monitor_stop=ttk.Button(bar2,text='停止',command=w.stop);w.monitor_stop.pack(side='right')
    w.monitor_pause=ttk.Button(bar2,text='暂停',command=w.pause);w.monitor_pause.pack(side='right',padx=7)
    stats=tk.Frame(status,bg=CARD);stats.pack(fill='x',pady=(8,0))
    w.scene=tk.StringVar(value='—');w.wins=tk.StringVar(value='0');w.elapsed=tk.StringVar(value='00:00')
    for title,var in [('当前项目',w.scene),('已核实通关',w.wins),('运行时长',w.elapsed)]:
        box=tk.Frame(stats,bg=LILAC,padx=10,pady=6);box.pack(side='left',fill='x',expand=True,padx=(0,6))
        caption=label(box,title,color=MUTED,bg=LILAC,size=8);caption.pack(anchor='w')
        if title=='已核实通关':w.wins_caption=caption
        label(box,var=var,color=INK,bg=LILAC,bold=True,wraplength=230).pack(anchor='w')
    pc=card(w.monitor);label(pc,'模拟器现场画面',size=12,bold=True).pack(anchor='w')
    w.preview=tk.Label(pc,bg='#ece5ef',fg=MUTED,text='开始后在本机显示游戏画面，不上传',font=(FONT,10),height=6)
    w.preview.pack(fill='x',pady=(7,1))
    w.note=tk.StringVar()
    label(w.monitor,var=w.note,bg=BG,color=MUTED,wraplength=750,justify='left',size=9).pack(anchor='w',pady=(0,8))
    w.logs=tk.Text(w.monitor,height=4,bg=SOFT,fg=MUTED,font=(FONT,10),relief='flat',padx=9,pady=7,wrap='word',state='disabled')
    w.logs.pack(fill='both',expand=True)
    w.workspace_page='setup';w.workspace_nav=None
    w.setup.pack(fill='both',expand=True)
