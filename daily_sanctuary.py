"""Claimonly for the native Sanctuary. No cultivation, refinement, purification or reset."""
from daily_vision import *

SANCT=r'圣域|聖域'
FOREST=r'精灵之森|精靈之森'
HEART=r'欧勒毕斯之心|歐勒畢斯之心'
TOWER=r'炼金术师之塔|鍊金術師之塔'
FOREST_CARDS=(
    ('企鹅巢穴',r'企鹅巢穴|企鵝巢穴',r'.*(?:企鹅|企鵝).*'),
    ('精灵之泉',r'精灵之泉|精靈之泉',r'.*(?:精灵之花|精靈之花).*'),
    ('魔罗戈拉种植地',r'魔罗戈拉种植地|魔羅戈拉種植地',r'.*(?:魔罗戈拉|魔羅戈拉).*'),
)
CLAIM_RE=r'[+✦*]?(?:领取奖励|領取獎勵|获得奖励|獲得獎勵)[+✦*]?'
CARD_ZONE=(.737,.247,.97,.755)

def forest_action(s,st):
    for name,label,item in FOREST_CARDS:
        title=s.one(label,CARD_ZONE,.93)
        if not title:continue
        y=title.center[1]/s.h
        box=(.747,y+.011,.90,min(.77,y+.064))
        claim=s.regional_one(CLAIM_RE,box,.93)
        dot=s.red_dot((.711,max(.225,y-.039),.744,y-.008))
        if not (claim and dot and s.accent(claim)) or name in st.get('sanct_claimed',[]):continue
        st['sanct_proof']=dict(name=name,text=label,item=item,y=y)
        return tap(claim,'领取精灵之森已有奖励：'+name,'sanct_claim')
    if sum(bool(s.one(label,CARD_ZONE,.91)) for name,label,item in FOREST_CARDS)!=3:
        return wait('等待精灵之森原有三个奖励栏完整载入，不猜按钮')
    st['sanct_forest_claimed']=True
    return back('精灵之森奖励查完，返回圣域')

def sanctuary(s,st):
    if s.lobby:
        t=s.regional_one(SANCT,(.010,.19,.14,.32),.85)
        return tap(t,'进入圣域查看已经可领取的免费奖励') if t else wait('等待可识别的圣域大厅入口')
    if s.has(FOREST,HEADER):
        return forest_action(s,st)
    if s.has(HEART,HEADER) and s.has('保管箱',(.61,.30,.76,.47)):
        t=s.one(r'获得奖励|獲得獎勵',(.72,.86,.91,.975),.94)
        selected=s.one(r'[1-9][0-9]*/[1-9][0-9]*',(.90,.746,.992,.796),.95)
        if t and selected and s.has('选择保管物品|選擇保管物品',(.61,.73,.80,.80)) and s.accent(t) and '欧勒毕斯之心' not in st.get('sanct_claimed',[]):
            st['sanct_proof']=dict(name='欧勒毕斯之心',text=HEART,item=r'.*(?:金币|金幣|天空石|奖励|獎勵).*',y=.92)
            return tap(t,'领取已选中的保管箱奖励，不操作净化、保管或重置','sanct_claim')
        if not t:return wait('等待保管箱及领取按钮完整载入')
        st['sanct_heart_checked']=True
        return back('欧勒毕斯之心没有已选且可直接领取的库存；不净化、不重置')
    if s.has(SANCT,HEADER):
        listbox=(.81,.12,.994,.64)
        for flag,label,title in (('sanct_forest_claimed',FOREST,'精灵之森'),('sanct_heart_checked',HEART,'欧勒毕斯之心')):
            if st.get(flag):continue
            t=s.one(label,listbox,.94)
            if t:return tap(t,'只查看 '+title+' 已有可领取奖励')
            return wait('等待读取 '+title+' 入口')
        claims=st.get('sanct_claimed',[])
        return done('圣域：实证领取 '+('、'.join(claims) if claims else '0 项')+'；不做炼制、净化或重新种植')
    if s.has(TOWER,HEADER):
        return back('炼金术师之塔是消耗式炼制，不进行')
    return wait('等待圣域或其已知奖励页')

def receipt(s,p,st):
    proof=st.get('sanct_proof') or {};n=proof.get('name')
    if n not in {r[0] for r in FOREST_CARDS}|{'欧勒毕斯之心'}:return block('缺少原圣域条目；不重复操作')
    if s.has(r'取消|支付|购买|購買|立即完成|净化|淨化|重新种植|重新種植',(.24,.36,.70,.85)) and s.has(r'取消',(.25,.53,.60,.90)):
        return block('圣域出现非领取确认或消费，未发送')
    front=s.has(r'获得奖励|獲得獎勵|领取奖励|領取獎勵|领取成功',(.31,.14,.69,.39))
    close=s.regional_one(r'(?:×)?(?:点击|点按|轻触后)?关闭|确认|确定',(.35,.62,.66,.97),.86)
    if front and close and (s.has(proof['item'],(.28,.29,.71,.72)) or s.has('已获得奖励[。.]?|已领取奖励[。.]?',(.28,.26,.72,.48))):
        return Decision('settle_close','核实 '+n+' 领取成功的独立结果',close)
    expected={'企鹅巢穴':r'企鹅|企鵝','精灵之泉':r'精灵之花|精靈之花|精灵|精靈','魔罗戈拉种植地':r'魔罗戈拉|魔羅戈拉'}
    if close and n in expected:
        subject='(?:'+expected[n]+')'
        prefix=r'(?:(?:下|中|上|初|高|最上)[级級])?' if n=='精灵之泉' else ''
        completion=s.regional_one(prefix+subject+r'(?:已)?(?:成长|成長|培育|种植|種植)(?:已)?完成[!！]?',(.29,.17,.71,.293),.86)
        obtained=s.regional_one(r'.{0,36}(?:已|己)(?:获得|獲得).{0,8}'+subject+r'.{0,13}',(.27,.28,.74,.43),.84)
        obtained=obtained or s.regional_one(r'.{0,36}(?:成长|成長|培育|种植|種植)完成[,，]?(?:已|己)(?:获得|獲得).{1,15}',(.27,.28,.74,.43),.84)
        obtained=obtained or s.regional_one(r'.{0,18}(?:已|己)(?:获得|獲得).{0,20}(?:成长|成長|培育|种植|種植)完成.{1,15}',(.27,.28,.74,.43),.84)
        if completion and obtained:return Decision('settle_close','核实 '+n+' 成长完成且已获得对应奖励',close)
    if n!='欧勒毕斯之心' and s.has(FOREST,HEADER):
        t=s.one(proof['text'],CARD_ZONE,.93)
        if t:
            y=t.center[1]/s.h
            opt=s.regional_one(CLAIM_RE,(.747,y+.011,.90,min(.77,y+.064)),.92)
            if not opt and not s.red_dot((.711,max(.225,y-.039),.744,y-.008)):
                return Decision('settled','原 '+n+' 可领取标识和红点均消失')
    return wait('等待同一圣域奖励的结果；不重复领取')
