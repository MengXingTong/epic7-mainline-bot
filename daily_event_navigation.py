"""Bounded event-directory navigation using current-frame evidence only.

This module never sends input, resets a ledger, or settles a reward. Callers
must run resource/modal guards first and persist reserve_navigation() before
sending its returned navigation Decision through the normal bound transport.
"""
from daily_model import EVENTS_PRE, EVENTS_POST
from daily_vision import Decision, HEADER, MIDDLE, tap, wait

LEFT = (.004, .084, .205, .988)
BACK = (.006, .012, .055, .089)
MAX_RETURN_ATTEMPTS = 3
MAX_CATALOG_ATTEMPTS = 2
EVENT_LABELS = EVENTS_PRE + EVENTS_POST + ('启程助力', '露娜同行', '新手继承者助力')


def overlay_visible(s):
    """Do not navigate a page through an observed dialog/transaction layer."""
    return bool(
        s.has(r'取消|购买次数|购买快速对战次数|复活|充值|是否购买|确认购买|购买旗帜|补充行动力|恢复行动力', MIDDLE)
        or s.has(r'获得奖励|获得登录奖励|获得道具|领取成功|购买成功|召唤结果|网络错误|连接中断', (.19, .06, .82, .65))
        or s.has(r'(?:×)?(?:点击|轻触后)?关闭|确认|确定', (.23, .50, .92, .99))
    )


def directory_ready(s):
    """A missing header OCR is not fatal when independent layout proof exists.

    The alternate path requires the native back glyph, at least two distinct
    known left-column event rows, and either a known category header or the
    selected event title in the right pane. A lone left label is not enough.
    """
    if overlay_visible(s):
        return False
    if s.one('活动', HEADER, .90):
        return True
    if not s.template('back', BACK, .85):
        return False
    labels = {label for label in EVENT_LABELS if s.one(label, LEFT, .83)}
    if len(labels) < 2:
        return False
    category = s.has(r'特别活动|萌新继承者专属福利|欢迎来到原石铸界[!！]?', (.004, .09, .205, .85))
    selected = any(s.one(label, (.205, .019, 1, .90), .90) for label in EVENT_LABELS)
    return bool(category or selected)


def _known_return_page(s):
    """No generic Back for an unknown screen, active fight, or modal."""
    if not s.template('back', BACK, .85):
        return None
    candidates = (
        ('商店', r'商店', r'一般|交易所|友情|友情点数|征服点数', (.004, .09, .97, .95)),
        ('召唤', r'召唤|圣约召唤', r'召唤1次|召唤10次|可免费召唤\d{1,3}/\d{1,3}[!！]?', (.48, .70, 1, .99)),
        ('战斗目录', r'战斗', r'讨伐|精灵祭坛|异界之隙|可进入的地下城|可进入的祭坛', (.004, .10, 1, .98)),
        ('副本目录', r'讨伐|精灵祭坛', r'可进入的地下城|可进入的祭坛', (.70, .06, 1, .24)),
    )
    for name, title, landmark, region in candidates:
        if s.one(title, HEADER, .90) and s.has(landmark, region):
            return name
    return None


def recover_entry(s, step, st):
    """Before events(): safely leave a positively identified initial subpage.

    Return None when the regular event classifier owns the screen. A returned
    back is free navigation, not an instruction to replay a reward or battle.
    The budget is reserved before dispatch, not on each observation.
    """
    if step.op != 'event' or st.get('pending') or st.get('returning'):
        return None
    if overlay_visible(s) or s.lobby or directory_ready(s):
        return None
    page = _known_return_page(s)
    if not page:
        return None
    if st.get('event_nav_return_attempts', 0) >= MAX_RETURN_ATTEMPTS:
        return wait('活动目录返回导航已到三次上限；等待已发导航响应，不再返回')
    return Decision('back', '从已核实的' + page + '返回大厅，再打开活动目录', key='event_nav_return')


def catalog_entry(s, st, *, retry=False):
    """Open only a freshly recognized lobby's native 活动 label.

    retry=True is only for the caller's elapsed no-response timeout, not for
    every observation. One additional free navigation attempt is allowed;
    ordinary navigation deduplication and fresh-frame guards still apply.
    """
    if st.get('pending') or overlay_visible(s) or not s.lobby:
        return None
    count = st.get('event_catalog_attempts', 0)
    if retry and count != 1:
        return None
    if not retry and count >= MAX_CATALOG_ATTEMPTS:
        return wait('大厅活动入口已尝试两次；等待已发导航响应，不再重开')
    target = s.regional_one('活动', (0, .25, .18, .92), .90)
    if not target:
        return wait('等待读到当前大厅的活动入口，不猜坐标')
    return tap(target, '重新核实大厅后再打开活动一次' if retry else '查看本期活动',
               'event_catalog_retry' if retry else 'event_catalog_open')


def reserve_navigation(st, decision):
    """Call immediately before save()+dispatch; counts are not success claims."""
    if decision.key == 'event_nav_return':
        field, limit = 'event_nav_return_attempts', MAX_RETURN_ATTEMPTS
    elif decision.key in ('event_catalog_open', 'event_catalog_retry'):
        field, limit = 'event_catalog_attempts', MAX_CATALOG_ATTEMPTS
    else:
        return False
    count = st.get(field, 0)
    if type(count) is not int or count < 0 or count >= limit:
        raise ValueError('活动导航次数无效或已到有界上限')
    if decision.key == 'event_catalog_retry' and count != 1:
        raise ValueError('仅允许在首次大厅导航超时后补一次已核实的免费导航')
    st[field] = count + 1
    return True


def failure_summary(s, name, reason):
    """Small facts for the caller's final local screenshot/OCR evidence record."""
    return {
        'event': name,
        'reason': reason,
        'size': [s.w, s.h],
        'lobby': bool(s.lobby),
        'activity_header': bool(s.one('活动', HEADER, .90)),
        'directory_verified': directory_ready(s),
        'known_return_page': None if overlay_visible(s) else _known_return_page(s),
        'overlay_visible': overlay_visible(s),
        'words': [{'text': t.text, 'score': t.score,
                   'box': [round(t.x / s.w, 4), round(t.y / s.h, 4),
                           round(t.w / s.w, 4), round(t.h / s.h, 4)]}
                  for t in s.tokens],
        'left_rows': [{'text': t.text, 'score': t.score,
                       'center': [round(t.center[0] / s.w, 4), round(t.center[1] / s.h, 4)]}
                      for t in s.matches(r'.{2,24}', LEFT, .81)],
    }

