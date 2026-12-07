"""Narrow shop allowlist. A price must belong to the same card as the item."""
from daily_vision import *
from daily_model import ARENA_ENERGY,FRIENDSHIP_ENERGY
GENERAL=(.234,.095,.386,.205)
LIST=(.237,.208,.988,.895)
MENU=(.012,.135,.152,.85)
ENERGY_OFFERS={FRIENDSHIP_ENERGY:('friendship','友情点',100),ARENA_ENERGY:('conquest','征服点',30)}
ENERGY_TITLE='40点行动力'

def energy_offer(step):
    return ENERGY_OFFERS.get(ARENA_ENERGY if step.name=='竞技场行动力' else step.name) if step.op=='shop' else None

def balance(s,currency):
    # The header may show several plain numbers. Bind this one to its own currency icon.
    region=(.32,.016,.37,.079) if currency=='friendship' else (.20,.016,.78,.079)
    icon=s.template(currency,region,.78 if currency=='friendship' else .85)
    if not icon:return None
    x,y=icon.center;x/=s.w;y/=s.h
    field=(x+.010,max(.014,y-.020),min(.78,x+.066),min(.085,y+.020))
    if field[2]<=field[0]:return None
    amount=s.regional_one(r'(?:\d{1,3}(?:,\d{3}){1,3}|\d{1,10})',field,.97)
    if not amount:return None
    # A balance token that overlaps the icon or extends into the next field is ambiguous.
    if amount.x/s.w<=x+.003 or (amount.x+amount.w)/s.w>x+.077:return None
    return int(norm(amount.text).replace(',',''))

def shortfall(label,have,price):
    return f'{label}不足（当前 {have}，需要 {price}），跳过本项'

def pending_shortfall(s,step,intent,st):
    offer=energy_offer(step)
    if not offer or intent.get('item')!=step.name:return None
    currency,label,price=offer
    stock=st.get('stock_before')
    if (st.get('currency'),st.get('max_price'),st.get('item_title'))!=(currency,price,ENERGY_TITLE) or type(stock) is not int or stock<1:
        return None
    if not (s.has('商店',HEADER) and s.has('礼包',MENU) and s.has('交易所',MENU)):
        return None
    section,neighbor=('竞技场','上级装备强化石|下级装备强化石') if currency=='conquest' else ('一般','光谱核心|80点行动力')
    if not s.one(section,GENERAL) or not s.has(neighbor,LIST):return None
    if s.has(r'取消|购买|确认|确定|(?:×)?点击关闭|获得奖励|购买成功|.*充值.*|是否购买',(.20,.14,.81,.93)):
        return None
    item=row_info(s,ENERGY_TITLE,rf'(?:\D{{0,2}})?{price}',currency)
    if not item or item[1]!=stock:return None
    have=balance(s,currency)
    if have is not None and have<price:
        return Decision('defer_shop',shortfall(label,have,price)+'。原购买回执未核实，保留意图')
    return None

def row_info(s,title,price,currency):
    for t in s.matches(title,LIST,.93):
        x,y=t.center;x/=s.w;y/=s.h
        # 2-row store tiles: stock badge is above/right, cost is the footer of that tile.
        reg=(max(.235,x-.067),y+.210,min(1,x+.068),min(1,y+.293))
        price_token=s.one(price,reg,.95)
        if not price_token and currency=='conquest' and price==r'(?:\D{0,2})?30':
            price_token=s.template('price_30',reg,.94)
        quota=s.one(r'\d{1,3}/\d{1,3}',(x+.005,y+.008,min(.996,x+.074),y+.082),.94)
        if not(price_token and quota):continue
        if currency and not s.template(currency,reg,.80):continue
        left,cap=map(int,norm(quota.text).split('/'))
        if 0<=left<=cap and 1<=cap<=10:return price_token,left,cap
    return None

def depleted(s,title):
    for t in s.matches(title,LIST,.93):
        x,y=t.center;x/=s.w;y/=s.h
        within=(x+.008,y+.009,min(1,x+.068),y+.081)
        footer=(max(.234,x-.068),y+.211,min(1,x+.074),min(1,y+.292))
        if s.has(r'0/[1-9]\d?',within) or s.one(r'\d{1,2}小时后可购买',footer,.95):
            return True
    return False

def purchase(s,step,st):
    offer=energy_offer(step);gift=step.name=='免费礼包'
    if not gift and not offer:return block('未配置的商店商品，未操作')
    currency,label,price=offer or ('free','',0)
    arena=currency=='conquest'
    if s.lobby:
        t=s.one('商店',(.84,.61,1,.82))
        return tap(t,'前往商店') if t else wait('等待读到商店入口')
    if not s.has('商店',HEADER):return wait('等待一般商店或交易所')
    if not (s.has('礼包',MENU) and s.has('交易所',MENU)):return wait('等待商店侧栏')
    section='竞技场' if arena else '一般'
    tab=s.one(section,GENERAL)
    if not tab:
        t=s.one('交易所' if arena else '[·•]?商店',MENU,.90)
        return tap(t,'打开交易所' if arena else '打开一般商店') if t else block('商店目录未识别')
    # An identifiable neighbour prevents acting on another page showing just the tab name.
    if not (s.has('上级装备强化石|下级装备强化石',LIST) if arena else s.has('光谱核心|80点行动力',LIST)):
        return tap(tab,'选择 '+section)
    title='.*每日免费(?:礼包|商品)' if gift else ENERGY_TITLE
    if depleted(s,title):return done('已核实同名商品当日额度为 0')
    item=row_info(s,title,'免费' if gift else rf'(?:\D{{0,2}})?{price}',None if gift else currency)
    if item:
        btn,left,cap=item
        if st.get('shop_receipt_stock') is not None and left>=st['shop_receipt_stock']:
            return wait('商品结果已出现，等待原卡额度更新；不再次付款')
        if not left:return done('当日额度已用完')
        if offer:
            have=balance(s,currency)
            if have is None:return skip(f'未核实{label}余额，跳过本项')
            if have<price:return skip(shortfall(label,have,price))
        if not s.accent(btn):return done('该商品不可购买，不改用其他货币')
        st.update(stock_before=left,item_title=title,currency=currency,max_price=price)
        return tap(btn,'领取每日免费商品' if gift else f'购买 40 行动力（{label} {price}）','shop_buy')
    if s.has('售罄|已售完|已购买|购买完毕',LIST) and s.has(title,LIST):
        # Do not treat sold-out text on an unrelated tile as proof for this item.
        return skip('目标卡片未读到独立可用额度，未购买')
    return skip('没有能同时核实名称、同一张卡的价格和额度的商品')

def shop_confirm(s,st):
    title=st['item_title'];currency=st['currency']
    if not s.has(title,(.27,.20,.77,.65)):return None
    if not s.has('取消',(.18,.53,.60,.94)):return None
    b=s.one('购买|确定|确认|免费',(.43,.53,.85,.94),.97)
    if not b:return None
    price=(.26,.32,.80,.91)
    if currency=='free':
        if not s.has('免费',price):return None
    else:
        if not s.template(currency,price,.87) or not s.has(str(st['max_price']),price):return None
    if s.has(r'天空石|.*钻石.*|.*充值.*|\$.*|.*付费.*',(.22,.18,.82,.92)):return None
    if s.has('数量',price) and not s.has('1',(.33,.37,.76,.75)):return None
    return b
