"""Bounded, observation-driven dungeon navigation; no path uses a paid refill."""
import re
from daily_vision import *
import daily_managed as managed

BATTLE_CATALOG_OPEN='battle_catalog_open'

def battle_catalog(s):
    return s.has('战斗',HEADER) and s.has('赛季',(.17,.09,.31,.23)) and s.has('活动',(.31,.09,.45,.23))

def kind_pattern(r):
    k=re.escape(r['kind']);c=r['category']
    if c=='讨伐':return '(?:讨伐)?'+k
    if c=='精灵祭坛':
        aliases={'火':'(?:火|火焰|火之|烈火)','水':'(?:水|寒气|寒冰|冰|水之|冰霜)','木':'(?:木|自然|木之|大地|生命)','暗':'(?:暗|暗黑|黑暗|暗之)','光':'(?:光|光明|光之|光辉)'}
        a=aliases[r['kind']]
        return '(?:'+a+'(?:精灵)?祭坛|(?:精灵祭坛|祭坛)'+a+'|'+a+'(?:属性)?精灵祭坛)'
    return '异界之隙'

def farm(s,step,cfg,st):
    r=cfg['rows'][step.row];cat=r['category'];kp=kind_pattern(r);level=r['level']
    if managed.settings(s):return managed.plan(s,r,st,cfg)
    if s.has('准备战斗',HEADER):
        if not s.has('可获得的奖励',RIGHT):return wait('等待队伍与奖励载入')
        if cat=='异界之隙':
            correct=s.has('异界之隙队',(.001,.08,.2,.27)) and s.has('.+'+level,(.72,.18,1,.40))
        else:
            correct=s.has(kp,(.70,.08,.98,.225)) and s.has('(?:'+kp+'|讨伐|精灵祭坛|祭坛)?'+level,(.70,.105,.98,.28))
        if not correct:return back('返回目录选择本行的目标和难度')
        if managed.no_record(s):
            return skip('此难度尚无通关记录；官方托管须先留下一次通关，不转普通/快速战斗')
        if managed.clock_target(s):return skip('已有正在运行或待结算的托管，未启动下一批')
        button=s.one('托管战斗',managed.BUTTON,.96)
        if button and not st.get('managed_open'):
            return tap(button,'打开此关官方托管设置，不触发普通/快速战斗','managed_open')
        return wait('等待可核实的托管设置或首通提示；不切换普通/快速战斗')
    if s.lobby:
        nav=s.one('战斗',(.85,.33,1,.51)) or s.template('battle_label',(.902,.418,.987,.495),.84)
        return tap(nav,'打开战斗目录',BATTLE_CATALOG_OPEN) if nav else wait('等待战斗入口')
    if battle_catalog(s):
        zone=(.01,.21,.99,.34)
        card=s.regional_one(re.escape(cat),zone,.94) if cat=='精灵祭坛' and hasattr(s,'regional_one') else s.one(re.escape(cat),zone)
        if card:return tap(card,'选择 '+cat)
        if not s.has('讨伐|精灵祭坛|迷宫|深渊|异界之隙',(.01,.21,.99,.34)):
            from daily_event_navigation import overlay_visible
            if overlay_visible(s):return wait('等待战斗目录覆盖层消失')
            t=s.one('一般',(.02,.09,.17,.23),.94) or s.fixed_label('一般',(.078,.144,.112,.188),.97)
            return tap(t,'打开一般副本目录') if t else wait('等待读清一般副本分页')
        if st.get('scroll',0)>3:return block('未在可见战斗目录中找到 '+cat)
        return Decision('scroll','浏览横向副本卡片',key='right' if cat=='异界之隙' else 'left')
    if cat=='异界之隙' and s.has('难度',(.65,.17,.85,.37)) and s.has('主要奖励',(.01,.65,.23,.88)) and s.has('闸门内部效果|闸门內部效果|闸门内部效果',(.25,.62,.63,.87)):
        t=s.one(level,(.68,.26,1,.89))
        return tap(t,'选择异界之隙 '+level) if t else block('此难度未开放或控件不可见')
    if s.has('可进入的地下城|可进入的祭坛',(.76,.06,1,.22)) and s.has(cat,(0,.13,.32,.34)):
        if not st.get('chosen'):
            zone=(.785,.18,1,.99)
            # Element order is server/event dependent. Use only this frame's exact
            # right-hand label; local OCR excludes banners over the other panels.
            k=s.regional_one(kp,zone,.94) if cat=='精灵祭坛' and hasattr(s,'regional_one') else s.one(kp,zone)
            if k:return tap(k,'选择目标 '+r['kind'],'select_kind')
            if st.get('scroll',0)>=6:return block('未找到目标：'+r['kind'])
            return Decision('scroll','浏览对应的副本目标',key='kinds')
        lp='(?:'+kp+'|讨伐|精灵祭坛|祭坛)?'+level
        zone=(.58,.16,.785,.95)
        t=s.regional_one(lp,zone,.94) if cat=='精灵祭坛' and hasattr(s,'regional_one') else s.one(lp,zone)
        if t:
            y=t.center[1]/s.h
            if s.has('无法入场|未解锁|不可进入',(.58,y+.008,.784,min(.99,y+.072))):
                return skip('目标难度 '+level+' 在本账号尚未解锁，跳过此行而不重复点击')
            return tap(t,'选择难度 '+level)
        return block('没有找到对应可选难度 '+level)
    return wait('等待已知副本目录、队伍或结算画面')
