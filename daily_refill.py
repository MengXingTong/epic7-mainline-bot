"""Currency checks for the actual two-choice refill dialogs."""
from daily_vision import *
import re

def selected_outline(s):
    import numpy as np
    c=np.asarray(s.crop((.293,.418,.484,.618))).astype('int16')
    r,g,b=c.transpose(2,0,1)
    gold=(r>145)&(g>132)&(b+18<g)&(r>=g*.91)
    h,w=gold.shape
    return min(gold[:max(3,h//10),:].sum()/w,gold[-max(3,h//10):,:].sum()/w)>.39

def tickets(s,st):
    if not (s.has('购买旗帜',(.37,.15,.64,.32)) and s.has('.*购买旗帜.*',(.26,.29,.76,.40)) and s.has('取消',(.30,.68,.50,.84))):
        return None
    cancel=s.one('取消',(.30,.68,.50,.84),.95)
    if not cancel:return block('无法核实补票窗口，未发送操作')
    left=(.293,.425,.484,.615)
    heart=s.template('friend_big',(.30,.439,.375,.556),.86)
    flag=s.template('flag_big',(.401,.436,.481,.556),.85)
    owned=s.one(r'持有[:：]\d[\d,]*',(.318,.552,.465,.616),.94)
    five=s.regional_one('5',(.407,.517,.471,.586),.93) or s.template('friend_offer_five',(.407,.516,.470,.579),.95)
    exact=s.has('100',(.305,.518,.361,.587)) and five
    depleted=s.has(r'(?:今日|每日|购买|購買).*(?:次数不足|次數不足|已达上限|已達上限|已购买|已購買|售罄|0/1)',(.265,.25,.775,.68))
    if depleted or not (heart and flag and exact and owned and int(re.search(r'\d[\d,]*',norm(owned.text))[0].replace(',',''))>=100) or st.get('ticket_used'):
        return Decision('finish_close','不能再以友情点换票；不使用右边的天空石',cancel)
    if not selected_outline(s):return tap(heart,'选中左侧友情点，不点右侧天空石','select_friend')
    buy=s.one('购买',(.505,.69,.661,.83),.97)
    st['ticket_friend_before']=int(re.search(r'[0-9][0-9,]*',norm(owned.text))[0].replace(',',''))
    return tap(buy,'核实左侧额度和余额：用 100 友情点换 5 票','ticket_buy') if buy and s.accent(buy) else Decision('finish_close','友情点选项不可购买；不使用天空石',cancel)

def leaves(s,st,cfg):
    if not s.has('补充行动力|购买行动力|行动力补充|恢复行动力',(.30,.12,.70,.35)):return None
    if not cfg['leaf']:return block('未勾选生命之叶，绝不补充')
    # Same dialog family as the ticket sheet: verify the item/currency pair, not a generic buy.
    leaf=s.template('leaf_big',(.28,.405,.382,.575),.87)
    owned=s.one(r'持有[:：]\d[\d,]*',(.30,.544,.482,.635),.94)
    price=s.has('1',(.30,.50,.37,.59)) or s.template('leaf_cost_one',(.319,.53,.355,.573),.975)
    quantity=s.has('80',(.39,.51,.476,.60)) or s.template('leaf_value_80',(.415,.53,.462,.573),.975)
    if not (leaf and owned and price and quantity and int(re.search(r'\d[\d,]*',owned.text)[0].replace(',',''))>=1):
        return block('生命之叶和库存未核实，不使用天空石')
    if not selected_outline(s):return tap(leaf,'选中生命之叶','select_leaf')
    b=s.one('购买|补充|恢复',(.49,.68,.68,.84),.96)
    return tap(b,'用 1 片生命之叶补充 80 行动力','leaf_buy') if b and s.accent(b) else block('没有核实到可用的生命之叶补充按钮')
