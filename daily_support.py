"""Summon Support page/reward proof, separate from event navigation.

No input or persistence lives here. Reward intent/ledger ownership remains in
standard daily_worker. Missing red dots are not proof of successful collection.
"""
from daily_vision import Decision, MIDDLE, tap, wait, block, done
from daily_event_navigation import directory_ready

SUPPORT_TITLE = (.205, .06, .998, .67)
SUPPORT_REWARD = (.63, .49, .996, .893)
SUPPORT_REWARD_CHECK = (.827, .674, .876, .718)
SUPPORT_PET_CHECK = (.681, .880, .720, .928)
REWARD_DOT = (.72, .50, .86, .75)
PET_DOT = (.648, .80, .75, .87)
PET_AREA = (.64, .80, .78, .986)
REWARD_TEXT = r'免费圣约召唤\+20次'


def _check(s, rect):
    # Late import avoids an import cycle when daily_events delegates here.
    from daily_events import green_check
    return green_check(s, rect)


def support_page(s):
    return bool(directory_ready(s)
                and s.one('召唤支援', SUPPORT_TITLE, .90)
                and s.regional_one(REWARD_TEXT, SUPPORT_REWARD, .95))


def reward_collected(s):
    """Positive current-page +20 completed proof; never absence-only."""
    return support_page(s) and _check(s, SUPPORT_REWARD_CHECK)


def pet_collected(s):
    return support_page(s) and _check(s, SUPPORT_PET_CHECK)


def support_action(s, st):
    """Caller has already verified selected event and live remaining time."""
    if st.get('pending'):
        return wait('原召唤支援操作尚待核实；不再次领取')
    if not support_page(s):
        return wait('召唤支援正文或 +20 奖励栏尚未完整核实，不当作已领取')
    reward = s.regional_one(REWARD_TEXT, SUPPORT_REWARD, .95)
    checked = _check(s, SUPPORT_REWARD_CHECK)
    if checked:
        st['support_reward_verified'] = True
    elif st.get('support_reward_settled') or st.get('support_reward_verified'):
        # Result overlays can disappear before the page refreshes. Keep the
        # previous positive proof; never regrant just because an old dot shows.
        if s.red_dot(REWARD_DOT):
            return wait('已核实原 +20 回执，等待旧红点刷新；不重复领取')
    elif s.red_dot(REWARD_DOT):
        x, y = reward.center
        return tap(s.point(x / s.w, y / s.h - .087, '20 次免费召唤'),
                   '召唤支援：领取20次', 'claim_support')
    else:
        return wait('未核实 +20 已领绿勾或可领红点；不是已领取证明')

    if _check(s, SUPPORT_PET_CHECK) or st.get('pet_checked') or st.get('support_pet_settled'):
        return done('已核实 +20 免费召唤和宠物奖励的已领状态；没有重复领取')
    pet = s.template('support_pet', PET_AREA, .88)
    if pet and s.red_dot(PET_DOT):
        return tap(pet, '检查详情左侧宠物奖励', 'pet')
    return wait('免费召唤已核实，宠物栏尚无明确可领或已领证明；不点公告链接')


def support_receipt(s, p, st):
    """Result for one existing claim_support/pet intent; never grants again."""
    key = p.get('key')
    if key not in ('claim_support', 'pet') or p.get('item') not in (None, '召唤支援'):
        return block('召唤支援回执与原操作不一致；不处理外来领奖')
    if (s.has(r'取消', (.16, .38, .75, .91))
            or s.has(r'购买|充值|支付|再次召唤|重新召唤|是否购买|购买次数', MIDDLE)):
        return block('召唤支援出现额外确认或消费，未发送操作')

    title = s.one('获得奖励', (.33, .14, .67, .32), .92)
    granted = s.one(r'已获得奖励[。.]?|已领取奖励[。.]?', (.28, .26, .72, .44), .92)
    close = s.regional_one(r'(?:×)?点击关闭|确认|确定', (.32, .64, .68, .94), .92)
    if title and granted and close:
        return Decision('settle_close', '已核实召唤支援的独立已获奖励回执；只关闭前层', close)
    # Textless rewards have an identifiable reward name in the receipt area.
    item = s.one(r'免费圣约召唤(?:\+)?20次|圣约免费召唤(?:\+)?20次', (.28, .30, .78, .65), .95)
    if key == 'claim_support' and title and item and close:
        return Decision('settle_close', '独立回执已列出 +20 免费圣约召唤；只关闭前层', close)

    if key == 'claim_support' and reward_collected(s):
        return Decision('settled', '召唤支援正文的 +20 已领绿勾已核实')
    if key == 'pet' and pet_collected(s):
        return Decision('settled', '召唤支援正文的宠物已领绿勾已核实')
    return wait('等待原召唤支援操作的明确已领标记或独立回执；不会重复提交')


def record_settled(st, key):
    """Caller invokes only after a receipt decision has actually been handled."""
    if key == 'claim_support':
        st['support_reward_settled'] = True
    elif key == 'pet':
        st['support_pet_settled'] = True
        st['pet_checked'] = True
