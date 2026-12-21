# -*- coding: utf-8 -*-
r"""큰 글꼴(8f00659e) 한글 — GC 정적 방식(12-21)
  로딩 지역명·메뉴 제목은 «0번 글꼴이 큰 글꼴인 글 객체»라 한글 칸 UV 가 큰 글꼴 장을 읽음(PS2 c5·c7 와 같은 원인)
  → 큰 글꼴 장을 512×512 로 키우고(원래 글자 왼쪽 위·UV 비율) 빈 자리(오른쪽 256×512 + 아래 왼쪽 256×256)에 32×32 큰 한글 191자 + 빈 칸 1
  → 훅 ② 스텁이 글꼴 구조체 +0 키 = 0x8F00659C 이면 KT_BIG(이 장 좌표) 사용 · 장에 없는 글자는 빈 칸
  글자 = PS2 kcache.big_glyph(굵기 700·잉크 26·바탕 14, 4단계 BQ) 그대로 · 고르는 순서 = 지역명(T2600063E) → 짧은 메뉴 문장 자주 쓰는 글자
  python tools/kbig.py preview → work/font/big_page_x2.png"""
import os, sys, csv, re, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fontpack, kfont

BKEY, BKEY_RAM = 0x8f00659e, 0x8F00659C
BBG, BC, PW = 14, 32, 512
BQ = [0, 5, 9, 14]
BS = 23                                         # 12-21 장에 저장하는 칸(화면 크기는 훅 SIZE_CELL 이 32 로 고정)


def chars():
    """큰 글꼴에 넣는 글자(12-21 main.dol 의 «글꼴 1 지정» 호출에서 뽑은 제목들 + 예전 191자)"""
    rows = list(csv.reader(open(os.path.join(ROOT, 'data', 'ko.tsv'), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))[1:]
    T = {r[0]: r[2] for r in rows if len(r) > 2}
    H = lambda s: [c for c in s if 0xAC00 <= ord(c) <= 0xD7A3]
    g = lambda p, a=0, b=999: [k for k in T if k.startswith(p) and a <= int(k[-3:]) <= b]
    ids = (g('T2600063E')                                                                             # 지역명
           + ['T4900FDC5_%03d' % n for n in (53, 126, 127, 128, 163, 200, 201, 216, 217, 222, 223, 224, 225)]   # 옵션·임무·사진 앨범·동물·저장·불러오기
           + ['T4901874E_%03d' % n for n in list(range(5)) + list(range(20, 40))]                     # 사진 화면(필름 롤·임무 이름)
           + g('T49018776', 0, 46) + g('T49018776', 100, 120) + g('T49018776', 150, 159)              # 아이템·M디스크 이름
           + g('T4901951D'))                                                                          # 아이템 부제
    out = []
    for k in ids:
        for c in H(T.get(k, '')):
            if c not in out: out.append(c)
    # 예전 규칙(짧은 메뉴 문장 자주 쓰는 글자) — 이미 나오던 글자가 빠지지 않게
    old = []; cnt = collections.Counter()
    for r in rows:
        if r[0].startswith('T2600063E'): old += [c for c in H(r[2]) if c not in old]
        if r[0].startswith('T4900FDC5') and len(re.sub(r'\\[^\\]*\\', '', r[2])) <= 14: cnt.update(H(r[2]))
    old += [c for c, _ in sorted(cnt.items(), key=lambda x: (-x[1], x[0])) if c not in old]
    return out + [c for c in old[:191] if c not in out]


def big_font():
    import bigfile, txpack
    B = bigfile.Big(); i = [k for k in range(B.nfiles) if B.path(k).endswith('ff807685.bin')][0]
    u, _, _ = txpack.unlzo(B.read(i)); f = [f for f in fontpack.find_fonts(u) if f['key'] == BKEY][0]
    return f, fontpack.pixels(u, f)


_LAY = None


# 칸 밖에 비워 둘 여백(저장 방향): 왼 1·오른 3·위아래(저장 아래쪽 y−)3·y+ 1
#   12-21 실기 노이즈: 게임이 그림자를 칸에서 오른쪽·화면 아래로 약 2텍셀 밀어 읽음 + 보간 1 → 옆 글자 끝이 검은 점으로 찍힘
GX0, GX1, GY0, GY1 = 1, 3, 3, 1


def layout():
    """[(글자, x, y)] + 빈 칸 — 칸(BS×BS)끼리 여백은 겹쳐도 되고, 칸 안(보간 1px 포함)에 남의 잉크는 없게 왼쪽 위부터 채움"""
    global _LAY
    if _LAY: return _LAY
    f, pix = big_font()
    ink = np.zeros((PW, PW), np.int32); uv = ink.copy(); ink[:256, :256] = pix != BBG
    def mark(x0, y0, x1, y1): uv[max(0, y0 - GY0):y1 + GY1, max(0, x0 - GX0):x1 + GX1] = 1
    for c, u0, v0, u1, v1 in f['ents']:
        a, b = sorted((u0 * 256, u1 * 256)); d, e = sorted((v0 * 256, v1 * 256)); mark(int(a), int(d), int(np.ceil(b)), int(np.ceil(e)))
    mark(PW - 6, PW - 6, PW, PW)                     # 빈 칸(바탕만)
    out = []; N = PW - BS + 1
    for c in chars():
        m = big_glyph(c) != BBG; ys, xs = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0)); y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
        I, U = (np.pad(A.cumsum(0).cumsum(1), ((1, 0), (1, 0))) for A in (ink, uv))
        w = lambda A, a, b, d, e: A[b:b + N, e:e + N] - A[a:a + N, e:e + N] - A[b:b + N, d:d + N] + A[a:a + N, d:d + N]
        ok = (w(I, 0, BS, 0, BS) == 0) & (w(U, y0, y1, x0, x1) == 0)
        P = np.pad(ink, ((GY0, GY1), (GX0, GX1))); J = np.pad(P.cumsum(0).cumsum(1), ((1, 0), (1, 0)))      # 칸 + 여백 안에 남의 잉크 없음
        h_, w_ = BS + GY0 + GY1, BS + GX0 + GX1
        ok &= (J[h_:h_ + N, w_:w_ + N] - J[:N, w_:w_ + N] - J[h_:h_ + N, :N] + J[:N, :N]) == 0
        p = np.argwhere(ok); assert len(p), ('큰 글꼴 장 모자람', c, len(out))
        y, x = (int(v) for v in p[0]); ink[y:y + BS, x:x + BS] |= m; mark(x, y, x + BS, y + BS); out.append((c, x, y))
    _LAY = out, (PW - 4, PW - 4)
    return _LAY


_BF = {}


def _bfont(size):
    from PIL import ImageFont
    if size not in _BF:
        f = ImageFont.truetype(kfont.TTF, size)
        try: f.set_variation_by_axes([700])
        except Exception: pass
        _BF[size] = f
    return _BF[size]


def big_glyph(ch, ss=8):
    """BS×BS 저장 방향 값 — PS2 kcache.big_glyph(32×32)와 같은 배치를 BS 로 줄여 그림(16단계)"""
    from PIL import Image, ImageDraw
    BINK = 26
    f = _bfont(64 * ss); y0, y1 = f.getbbox('한')[1], f.getbbox('한')[3]
    f = _bfont(max(1, round(64 * ss * BINK * ss / (y1 - y0))))
    by0 = f.getbbox('한')[1]; cx0, _, cx1, _ = f.getbbox(ch)
    im = Image.new('L', (BC * ss, BC * ss), 0)
    ImageDraw.Draw(im).text(((BC * ss - (cx1 - cx0)) // 2 - cx0, 3 * ss - by0), ch, font=f, fill=255)
    a = np.asarray(im.resize((BS, BS), Image.LANCZOS)).astype(float) / 255
    a = np.clip(a * 1.15, 0, 1); a[:1] = 0; a[-1:] = 0; a[:, :1] = 0; a[:, -1:] = 0
    g = (BBG - np.round(a * BBG)).astype(int)
    g[g == 13] = BBG                                # 획 둘레 옅은 번짐 제거
    return g.astype(np.uint8)[::-1]


def uv_table():
    """{한글: (u0,u1,v0,v1)} + 빈 칸 UV"""
    lay, (bx, by) = layout()
    t = {c: (x / PW, (x + BS) / PW, y / PW, (y + BS) / PW) for c, x, y in lay}
    return t, (bx / PW, (bx + 2) / PW, by / PW, (by + 2) / PW)


def punct_uv():
    """한글 부호 12자(kfont.KPUNCT 순서) → 큰 글꼴 자기 부호 칸 UV(512 장 기준, ×0.5) · 없으면 빈 칸"""
    import bigfile, txpack
    B = bigfile.Big(); i = [k for k in range(B.nfiles) if B.path(k).endswith('ff807685.bin')][0]
    u, _, _ = txpack.unlzo(B.read(i)); f = [f for f in fontpack.find_fonts(u) if f['key'] == BKEY][0]
    E = {c: (u0 * 0.5, u1 * 0.5, v0 * 0.5, v1 * 0.5) for c, u0, v0, u1, v1 in f['ents']}
    _, blank = uv_table(); out = []
    for ch, code, wide in kfont.KPUNCT:
        b = {'…': 0x85}.get(ch, ord(ch))
        out.append(E.get(b, blank))
    return out


def apply(u):
    lay, _ = layout()
    for f in sorted(fontpack.find_fonts(u), key=lambda x: -x['tex']):
        if f['key'] != BKEY or f['fmt'] != 0x50: continue
        assert (f['w'], f['h']) == (256, 256)
        pix = fontpack.pixels(u, f)
        new = np.full((PW, PW), BBG, np.uint8); new[:256, :256] = pix
        for c, x, y in lay:
            g = big_glyph(c); m = g != BBG; assert (new[y:y + BS, x:x + BS][m] == BBG).all(), c; new[y:y + BS, x:x + BS][m] = g[m]
        ents = [(c, u0 * 0.5, v0 * 0.5, u1 * 0.5, v1 * 0.5) for c, u0, v0, u1, v1 in f['ents']]
        u = fontpack.rebuild(u, f, new, ents)
    return u


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    lay, blank = layout(); cs = chars()
    print('큰 한글 후보', len(cs), '· 넣은 것', len(lay), '· 지역명 다 들어감', all(c in [x for x, *_ in lay] for c in cs[:131]))
    if sys.argv[1:] == ['preview']:
        from PIL import Image
        img = np.full((PW, PW), BBG, np.uint8)
        img[:256, :256] = big_font()[1]
        for c, x, y in lay: s_ = img[y:y + BS, x:x + BS]; s_[:] = np.minimum(s_, big_glyph(c))
        img = ((BBG - np.minimum(img[::-1], BBG).astype(int)) * 255 // BBG).astype(np.uint8)
        os.makedirs(os.path.join(ROOT, 'work', 'font'), exist_ok=True)
        out = os.path.join(ROOT, 'work', 'font', 'big_page_x2.png'); Image.fromarray(img).resize((1024, 1024), Image.NEAREST).save(out); print(out)
