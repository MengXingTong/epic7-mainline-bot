"""Shared guarded viewport travel for independent daily prechecks."""
from time import monotonic
from daily_vision import Screen, HEADER, norm

BLOCKERS=r'取消|复活|充值|连接中断|网络错误|购买次数'
BACK=(.006,.012,.055,.089)

def blocked(s):
    return s.has(BLOCKERS,(.15,.21,.85,.94)) or s.has('获得奖励|已获得道具',(.26,.10,.74,.37))

def read_num(token):
    if not token:return None
    import re
    field=norm(token.text)
    m=re.search(r'(?<![\d,])(\d{1,3}(?:,\d{3})+|\d{1,10})$',field)
    return int(m[1].replace(',','')) if m else None

class View:
    """All input uses the fresh bound viewport and existing audited transport."""
    def __init__(self,tr,capture,ocr,control):
        self.tr=tr;self.capture=capture;self.ocr=ocr;self.control=control;self.snap=None
    def read(self):
        from assistant_worker import capture_fresh
        self.snap=capture_fresh(self.capture,self.control)
        s=Screen.read(self.snap.image,self.ocr)
        self.control.preview(self.snap.image);self.screen=s
        return s
    def tap(self,t):
        if not t:raise ValueError('缺少本帧的核实入口')
        self.tr.tap(self.snap,t)
        self.control.sleep(.48)
    def scroll(self,path):
        self.tr.scroll_daily(self.snap,path)
        self.control.sleep(.52)
    def until(self,read,timeout=4):
        end=monotonic()+timeout
        while True:
            s=self.read()
            v=read(s)
            if v is not None:return v,s
            if monotonic()>=end:return None,s
            self.control.sleep(.28)
    def back(self,s):
        t=s.template('back',BACK,.86)
        if s.has('邮件|信箱|邮箱|收件箱|信件箱',(.015,.018,.70,.21)):
            t=s.one(r'(?:×)?(?:点击|轻触后)关闭',(.33,.86,.67,.997),.94) or s.one(r'关闭|[×x]',(.85,.08,.985,.26),.95)
        elif s.has('(?:秘密|神秘|神祕)商店.*',(.004,.014,.36,.183)) and not t:
            t=s.one(r'(?:×)?(?:点击|轻触后)关闭',(.33,.88,.67,.997),.94)
        if t:self.tap(t)
        return bool(t)
    def lobby(self):
        from daily_managed import settings, CLOSE
        for _ in range(6):
            s=self.read()
            if blocked(s):return False
            from daily_energy import inbox
            if inbox(s):
                if not self.back(s):return False
                continue
            if s.lobby:return True
            if settings(s):
                t=s.one('(?:×)?点击关闭',CLOSE,.90)
                if not t:return False
                self.tap(t)
            elif s.has('战斗|准备战斗|邮件|邮箱|信箱|收件箱|信件箱|秘密商店|神秘商店|商店|活动|召唤|活动列表',(0,0,.76,.21)) or s.has('可进入的地下城|可进入的祭坛',(.76,.06,1,.22)) or (s.has('难度',(.65,.17,.85,.37)) and s.has('主要奖励',(.01,.65,.23,.88))):
                if not self.back(s):return False
            else:return False
        return False
