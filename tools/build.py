# -*- coding: utf-8 -*-
r"""Xbox 빌드(12-21, GC tools/build.py 를 옮김) — 원본 xiso 사본(work/build/BGE_XBOX_KR.iso)
  · BF 는 bf0(0x20000000)·bf1(0x20000000)·bf2 이어 붙인 것: 커진 파일은 BF 끝(bf2 뒤)에 덧붙이고, bf2 가 커지면 통째로 디스크 끝으로 옮김
  · default.xbe(훅)도 디스크 끝 · 폴더 항목(시작 섹터·크기)만 고침
  python tools/build.py dry | full"""
import os, pickle, re, shutil, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bigfile, fontpack, hook, kbig, kfont, tsvesc, txpack, wrap, xiso
ISO = r'D:\hospi\My Documents\한글패치\xbox\xbox\Beyond Good & Evil (USA) (En,Fr,Es).xiso.iso'
OUT = os.path.join(ROOT, 'work', 'build', 'BGE_XBOX_KR.iso')
KEEP_EN = set(filter(None, os.environ.get('BGE_KEEP_EN', '').split(',')))


def ko_bytes():
    lay = kfont.layout(); kmap = {c: hook.enc(j) for j, (c, *_) in enumerate(lay)}; kmap_rg = {c: hook.enc(j, True) for j, (c, *_) in enumerate(lay)}
    en = wrap.load('en_strings.tsv'); g = wrap.limits(en); out = {}; bad = []; nw = 0; tr = wrap.load('ko.tsv')
    for l in list(open(os.path.join(ROOT, 'data', 'en_strings.tsv'), encoding='utf-8'))[1:]:      # 같은 영어 칸 = 첫 칸 번역
        r = l.rstrip('\n').split('\t')
        if r[3] and r[0] not in tr and tr.get(r[3]): tr[r[0]] = tr[r[3]]
    for k, s in tr.items():
        if not s or k.startswith('T3D0051F4') or k in KEEP_EN: continue
        s = wrap.squeeze(s)
        if max(wrap.line_widths(s)) > g[k[:9]]: s = wrap.wrap(s, g[k[:9]]); nw += 1
        b = bytearray(); toks = tsvesc.tokens(s); ic = tsvesc.icon_chars(toks) | tsvesc.mark_chars(toks)
        for ti, (kind, t) in enumerate(toks):
            if ti in ic: b += t.encode('latin-1')
            elif kind == 'ch' and t in kmap: b += (kmap_rg if k.startswith('T2600063E') else kmap)[t]
            elif kind == 'ch' and t in kfont.KPMAP: b.append(kfont.KPMAP[t])
            else:
                try: b += t.encode('latin-1')
                except UnicodeEncodeError: bad.append((k, t))
        out[k] = bytes(b)
    assert not bad, ('인코딩 안 되는 글자', bad[:20])
    print('번역 칸', len(out), '· 줄 나눔', nw); return out, lay


def _ff8(a):
    i, raw, layers = a; u = txpack.unlzo(raw)[0]; nu = kbig.apply(kfont.apply(u, layers))
    if nu == u: return i, None
    p = fontpack.lzo_pack(nu); assert txpack.unlzo(p)[0] == nu; return i, p


def _txt(a):
    """한 글 묶음에 번역 넣기 — want {(키, 번호): 바이트}"""
    i, raw, want = a; gs = txpack.parse(txpack.unlzo(raw)[0]); mod = False; hit = set()
    byk = {}
    for (k, j), b in want.items(): byk.setdefault(k, []).append((j, b))
    for keys, tg, prs in gs:
        for t, pr in zip(tg, prs):
            if t is None or t[0] not in byk: continue
            ss = txpack.strings(*pr); new = list(ss)
            for j, b in byk[t[0]]:
                if j < len(new): new[j] = b; hit.add((t[0], j))
            if new != ss:
                mod = True; pool = bytearray(); offs = []
                for x in new: offs.append(len(pool)); pool += x + b'\0'
                pr[0][:] = offs; pr[1] = bytes(pool)
    if not mod: return i, None, hit
    u = txpack.build(gs); p = fontpack.lzo_pack(u); assert txpack.unlzo(p)[0] == u; return i, p, hit


def changes():
    from concurrent.futures import ProcessPoolExecutor
    ko, lay = ko_bytes(); B = bigfile.Big(); ch = {}; layers = kfont.page_layers(lay); kbig.layout()
    want = {(int(k[1:].split('_')[0], 16), int(k.split('_')[1])): b for k, b in ko.items()}
    ff8 = [(i, B.read(i), layers) for i in range(B.nfiles) if re.fullmatch(r'ff8[0-9a-f]{5}\.bin', B.path(i).split('/')[-1])]
    LN = {(0x4902763C, j): want[(0x4902763C, j)] for j in range(10) if (0x4902763C, j) in want}
    tx = [(i, B.read(i), want) for i, nm in txpack.files('fd2')] + [(i, B.read(i), LN) for l in ('fd1', 'fd3', 'fd4', 'fd5', 'fd6') for i, nm in txpack.files(l)]
    hit = set(); nf = 0
    with ProcessPoolExecutor(8) as ex:
        for i, p in ex.map(_ff8, ff8, chunksize=2):
            if p: ch[i] = p; nf += 1
        for i, p, h in ex.map(_txt, tx, chunksize=4):
            hit |= h
            if p: assert i not in ch; ch[i] = p
    miss = [k for k in want if k not in hit]; print('글꼴 묶음', nf, '· 글 묶음', len(ch) - nf, '· 못 넣은 칸', len(miss), miss[:5]); assert not miss
    return ch, lay


def build(ch, xbe):
    x = xiso.Xiso(ISO); F = x.files(); E = xiso.entry_offsets(x); B = bigfile.Big()
    parts = [F['sally_clean.bf%d' % i] for i in range(3)]; assert parts[0][1] == parts[1][1] == 0x20000000
    size = os.path.getsize(ISO); end = sum(n for _, n in parts); bf2 = None
    starts = sorted(set(o for o, k in B.fat)) + [end]; nxt = {a: b for a, b in zip(starts, starts[1:])}
    W = []; tail = bytearray(); ap = 0                                  # (BF 위치, 바이트)
    for i, data in sorted(ch.items()):
        off, key = B.fat[i]; blob = struct.pack('<I', len(data)) + data
        if len(blob) <= nxt[off] - off: W.append((off, blob))
        else:
            tail += b'\0' * (-len(tail) % 32); W.append((0x44 + 8 * i, struct.pack('<I', end + len(tail)))); tail += blob; ap += 1
        W.append((B.names + 84 * i, struct.pack('<I', len(data))))
    tail += b'\0' * (-len(tail) % 2048)
    print('원본 복사…', flush=True); shutil.copyfile(ISO, OUT); dend = size + (-size % 2048)
    with open(OUT, 'r+b') as f:
        if tail:                                                        # bf2 를 디스크 끝으로 옮기고 뒤에 덧붙임
            with open(ISO, 'rb') as s:
                s.seek(parts[2][0]); d = s.read(parts[2][1])
            f.seek(dend); f.write(d + tail); parts[2] = (dend, len(d) + len(tail))
            f.seek(E['sally_clean.bf2'] + 4); f.write(struct.pack('<II', dend // 2048, parts[2][1])); dend += parts[2][1]
        for off, b in W:
            while b:
                k = min(off >> 29, 2); o = off - k * 0x20000000; n = min(len(b), parts[k][1] - o); assert n > 0
                f.seek(parts[k][0] + o); f.write(b[:n]); b = b[n:]; off += n
        f.seek(dend); f.write(xbe + b'\0' * (-len(xbe) % 2048)); f.seek(E['default.xbe'] + 4); f.write(struct.pack('<II', dend // 2048, len(xbe)))
        dend += len(xbe) + (-len(xbe) % 2048); f.truncate(dend + (-dend % 0x10000))
    print('제자리 %d · 덧붙임 %d(%d B) · 디스크 %d → %d' % (len(ch) - ap, ap, len(tail), size, os.path.getsize(OUT)))


def verify(ch, xbe):
    a, b = xiso.Xiso(ISO).files(), xiso.Xiso(OUT).files(); assert a.keys() == b.keys()
    mv = [k for k in a if a[k] != b[k]]; assert set(mv) <= {'default.xbe', 'sally_clean.bf2'}, mv
    f = open(OUT, 'rb'); o, n = b['default.xbe']; f.seek(o); assert f.read(n) == xbe
    N = bigfile.Big(bigfile.Src(OUT, [b['sally_clean.bf%d' % i] for i in range(3)])); O = bigfile.Big(); bad = 0
    for i in range(O.nfiles):
        w = ch.get(i); r = N.read(i); assert N.info[i][0] == N.size_of(i) if w else True, i
        if (w if w is not None else O.read(i)) != r: bad += 1
    print('되읽기: 파일', O.nfiles, '중 어긋남', bad, '· 옮긴 디스크 파일', mv); assert not bad


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); t0 = time.time(); os.makedirs(os.path.join(ROOT, 'work', 'build'), exist_ok=True)
    ch, lay = changes(); xbe, at = hook.patch(lay, open(os.path.join(ROOT, 'work', 'default.xbe'), 'rb').read())
    print('바꾼 파일', len(ch), sum(map(len, ch.values())), 'B · %.0f초' % (time.time() - t0))
    if sys.argv[1] == 'full': build(ch, xbe); verify(ch, xbe); print('%.0f초' % (time.time() - t0))
