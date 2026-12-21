# -*- coding: utf-8 -*-
r"""Xbox 훅 흉내 검산(12-21) — 훅 단 default.xbe 를 그대로 싣고 게임 함수를 돌림(unicorn x86)"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.stdout.reconfigure(encoding='utf-8')
from unicorn import *
from unicorn.x86_const import *
import hook, kfont, kbig
lay = kfont.layout(); D, at = hook.patch(lay, open(os.path.join(hook.ROOT, 'work', 'default.xbe'), 'rb').read())
R = {k: globals()['UC_X86_REG_' + k.upper()] for k in 'eax ebx ecx edx esi edi ebp esp eip'.split()}
u = Uc(UC_ARCH_X86, UC_MODE_32); u.mem_map(0, 0x4000000)
hp = hook.P(D, 0x120) - hook.BASE
for k in range(hook.P(D, 0x11C)):
    fl, va, vs, ra, rs = struct.unpack_from('<5I', D, hp + 0x38 * k); u.mem_write(va, D[ra:ra + rs])
u.mem_write(hook.TAB0, b''.join(struct.pack('<I', i) for i in range(256)))
STK = 0x3F00000; ok = 0
def check(c, m):
    global ok; assert c, m; ok += 1
def go(start, stop, regs, mem=(), n=2000000):
    for a, d in mem: u.mem_write(a, d)
    base = {k: 0x11110000 + i for i, k in enumerate(R)}; base['esp'] = STK; base.update(regs)
    for k, v in base.items():
        if k != 'eip': u.reg_write(R[k], v & 0xFFFFFFFF)
    u.emu_start(start, stop, count=n); assert u.reg_read(R['eip']) == stop, hex(u.reg_read(R['eip'])); return {k: u.reg_read(R[k]) for k in R}, base
rd = lambda a, n: bytes(u.mem_read(a, n)); u32 = lambda a: struct.unpack('<I', rd(a, 4))[0]
C = [hook.code(j) for j in range(len(lay))]; ALL = C + [hook.PCODE + k for k in range(12)] + [0x41, 0x20, 0x7A, 0xE9, 0x92]
text = b''.join(hook.enc(j) for j in range(len(lay))) + bytes(range(0xB1, 0xBD)) + b'A z\xe9\x92'
# ⑥ 글자 수: 게임 함수 전체
u.mem_write(0x2000000, text + b'\0'); u.mem_write(STK, struct.pack('<I', 0x3000000))
r, b = go(0x5259C0, 0x3000000, {'eax': 0x2000000}); check(r['eax'] == len(ALL), ('글자 수', r['eax'], len(ALL))); check(r['esi'] == b['esi'] and r['edi'] == b['edi'], '⑥ 보존')
u.mem_write(0x2000000, hook.enc(3) + b'\r\n' + hook.enc(4) + b'\\\\' + b'B\0'); u.mem_write(STK, struct.pack('<I', 0x3000000))
r, _ = go(0x5259C0, 0x3000000, {'eax': 0x2000000}); check(r['eax'] == 4, ('줄바꿈·역슬래시', r['eax']))
# ① 변환: 함수 0x525A40(ecx = 글 객체, [esp+4] = 기록, +8 글, +C 개수, +10·+14 배율, +18 색)
def conv(t, n):
    u.mem_write(0x2000000, t + b'\0'); u.mem_write(0x2100000, b'\0' * 0x600); u.mem_write(0x2100018, struct.pack('<2H', 640, 480)); u.mem_write(0x2200000, b'\0' * 16 * (n + 4))
    u.mem_write(STK, struct.pack('<5I2f2I', 0x3000000, 0, 0x2200000, 0x2000000, n, 0.05, 0.05, 0xFFFFFFFF, 0))
    return go(0x525A40, 0x3000000, {'ecx': 0x2100000})
r, b = conv(text, len(ALL)); got = [u32(0x2200000 + 16 * i) for i in range(len(ALL))]
check([g & 0xFFF for g in got] == ALL and all(g & 0x3F000 == 0 for g in got), '① 전부')
conv(b'\\P1\\' + hook.enc(7) + b'A' + hook.enc(9, True) + b'\xb3\n' + hook.enc(8), 5); got = [u32(0x2200000 + 16 * i) for i in range(5)]
check(got[0] == C[7] and got[1] == 0x1041 and got[2] == C[9] | 0x1000 and got[3] & 0xDFFFFFFF == 0x682 and got[3] >> 29 & 1 and got[4] == C[8], ('① 글꼴1·지역명·줄바꿈', [hex(g) for g in got]))
# ② 칸 6곳: 원래 명령이 이어서 하는 «<<4 + 글꼴 + 0xC» 가 우리 표를 가리키는지(글꼴 구조체 어긋남 4가지)
for a, f, size in hook.SITES6:
    for al in (0, 4, 8, 12):
        for key in (0xD9009CA7, 0x8F00659C):
            for c in (C[5], C[-1], hook.PCODE + 3, 0x41, 0x10):
                F = 0x2300000 + al; u.mem_write(F, struct.pack('<I', key)); u.mem_write(0x2400524, struct.pack('<I', F)); u.mem_write(STK + 0x1538, struct.pack('<I', F))
                g = {'eax': c | 0x21000000, 'ebx': 0x2400000}; g['esi' if a == 0x501385 else 'ecx'] = F
                r, b = go(a, a + 17, g); p = ((r['eax'] << 4) + F + 0xC) & 0xFFFFFFFF
                check(all(r[k] == b[k] for k in ('ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp')), ('② 보존', hex(a)))
                if c < 0x100: check(p == F + 0xC + 16 * max(0, c - 0x20), ('② 영어', hex(a)))
                else:
                    big = key == 0x8F00659C; i = c - 0x100; want = B_KT = None
                    tab, kt, ktb = TB if 'TB' in globals() else globals().setdefault('TB', hook.tables(lay))
                    if big and size and c < hook.PCODE: i = hook.SIZE_CELL
                    check(rd(p, 16) == (ktb if big else kt)[16 * i:16 * i + 16], ('② 칸', hex(a), al, hex(key), hex(c)))
# ⑤ 고리 셋
for start, end, extra in ((0x50ED30, 0x50ED43, {}), (0x50ED56, 0x50ED75, {'edx': 0}), (0x50ED90, 0x50EDAF, {'edx': 0x3000})):
    for nf in (1, 2):
        u.mem_write(0x2200000, b''.join(struct.pack('<4I', c, 0, 0, 0) for c in (0x41, C[9], 0x20000682)))
        go(start, end, dict(extra, esi=0x2200000, eax=0x2200030, edi=nf << 12)); g = [u32(0x2200000 + 16 * i) for i in range(3)]
        check(g == ([0x1041, C[9] | 0x1000, 0x20001682] if nf == 1 else [0x2041, C[9], 0x20000682]), ('⑤', hex(start), nf, [hex(x) for x in g]))
# ⑨ 대문자
u.mem_write(0x2200000, b''.join(struct.pack('<4I', c, 0, 0, 0) for c in (0x61, 0x166, 0x5A)))
go(0x50F2F3, 0x50F318, {'esi': 0x2200000, 'eax': 0x2200030}); check([u32(0x2200000 + 16 * i) for i in range(3)] == [0x41, 0x166, 0x5A], '⑨')
# ⑩·⑪ 되돌림 → ① 로 다시 읽어 같은 번호
rec = lambda cs: b''.join(struct.pack('<4I', c, 0, 0, 0) for c in cs)
def lab(cs):
    u.mem_write(0x2500000, rec(cs)); r, _ = go(0x50B020, 0x50B062, {'ebp': 0x2500000, 'ecx': 0x2500000 + 16 * len(cs), 'esi': 0x2600000}); return rd(0x2600000, r['esi'] - 0x2600000)
s = lab(ALL); conv(s, len(ALL)); check([u32(0x2200000 + 16 * i) & 0xFFF for i in range(len(ALL))] == ALL, '⑩ 왕복')
ch = [c for c, *_ in lay]; alb = [C[ch.index(c)] if c != ' ' else 0x20 for c in '사진 앨범']; s = lab([0xA021] + alb); check(s[:6] == b'\\p10\\!' and len(s) <= 30, s)
check(lab([C[700] | 0x1000]) == b'\\p1\\' + hook.enc(700, True), '⑩ 글꼴 1')
for cs in (ALL[:120], ALL[-60:], [0x41] * 200, ALL[:400]):
    u.mem_write(0x2500000, rec(cs)); r, b = go(0x50B391, 0x50B39F, {'eax': 0x2500000, 'esi': 0x2500000 + 16 * len(cs), 'edx': 0}); s = rd(STK + 4, r['edx'])
    check(len(s) <= 0xFD and all(r[k] == b[k] for k in ('ebx', 'esi', 'edi', 'ebp', 'esp')), '⑪ 보존'); n = min(len(cs), 120)
    conv(s, n); check([u32(0x2200000 + 16 * i) & 0xFFF for i in range(n)] == cs[:n], '⑪ 왕복')
u.mem_write(STK, struct.pack('<I', 0x3000000)); r, _ = go(0x55CA5D, 0x3000000, {}); check(r['eax'] == 2, '⑫ 언어')
print('흉내 검산 통과', ok, '· 한글', len(lay))
