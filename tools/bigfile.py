# -*- coding: utf-8 -*-
r"""Jade 엔진 BIG 묶음(판 0x22) 읽기 — PS2판(bge-kr-patch/tools/bigfile.py)을 GC·Xbox 공용으로 (2026-12-21)
  머리 0x00: 'BIG\0' · 판 u32(0x22) · 파일 수 · 폴더 수 · … · 표 최대 길이(maxlen) · …  (세 판 모두 리틀 엔디언)
  0x44: (오프셋 u32, 키 u32) × maxlen — 앞 «파일 수» 개가 유효 · 파일 자료 = 오프셋에 크기 u32 + 바이트
  이름표 = 0x44 + 8×maxlen: 84 B × 파일 수(크기·다음·이전·폴더·시각·이름[64]) 뒤 폴더표 84 B(첫 파일·첫 하위·다음·이전·부모·이름[64])
  GC  = ISO 안 /sally.bf 한 덩어리 · Xbox = sally_clean.bf0+bf1+bf2 이어 붙인 것(디스크 위 자리는 따로)
  python tools/bigfile.py list → work/bf_files.tsv"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)


class Src:
    """여러 (디스크 위치, 크기) 조각을 이어 붙인 읽기 전용 파일"""
    def __init__(self, path, parts):
        self.f = open(path, 'rb'); self.parts = parts; self.pos = 0
        self.size = sum(n for _, n in parts)

    def seek(self, p): self.pos = p

    def read(self, n):
        out = b''; p = self.pos
        for base, sz in self.parts:
            if n <= 0: break
            if p < sz:
                k = min(n, sz - p); self.f.seek(base + p); out += self.f.read(k); n -= k; p = 0
            else:
                p -= sz
        self.pos += len(out); return out


def disc_src():
    """프로젝트 디스크의 BF 조각"""
    if os.path.exists(os.path.join(HERE, 'gcfst.py')):
        import gcfst
        iso = r'D:\hospi\My Documents\한글패치\GC\gc\Beyond Good & Evil (USA) (En,Es).iso'
        with open(iso, 'rb') as f:
            for e in gcfst.read_fst(f)[1]:
                if e[0].lower().endswith('sally.bf'): return Src(iso, [(e[1], e[2])])
    import xiso
    iso = r'D:\hospi\My Documents\한글패치\xbox\xbox\Beyond Good & Evil (USA) (En,Fr,Es).xiso.iso'
    fs = xiso.Xiso(iso).files()
    return Src(iso, [fs['sally_clean.bf%d' % i] for i in range(3)])


class Big:
    def __init__(self, src=None):
        self.f = src or disc_src()
        self.f.seek(0); h = self.f.read(0x44)
        (self.magic, self.ver, self.nfiles, self.ndirs, _a, _b, _c, _d, self.maxlen, _e, self.key0) = struct.unpack_from('<4s10I', h, 0)
        assert self.magic == b'BIG\0' and self.ver == 0x22, h[:8]
        self.f.seek(0x44); t = self.f.read(8 * self.maxlen)
        self.fat = [struct.unpack_from('<II', t, 8 * i) for i in range(self.nfiles)]
        self.names = 0x44 + 8 * self.maxlen
        self.f.seek(self.names); d = self.f.read(84 * (self.nfiles + self.ndirs))
        self.info = []
        for i in range(self.nfiles):
            sz, nx, pv, dr, tm = struct.unpack_from('<5I', d, 84 * i)
            self.info.append((sz, dr, d[84 * i + 20:84 * i + 84].split(b'\0')[0].decode('latin1')))
        self.dirs = []
        o = 84 * self.nfiles
        for i in range(self.ndirs):
            ff, fsd, nx, pv, par = struct.unpack_from('<5I', d, o + 84 * i)
            self.dirs.append((par, d[o + 84 * i + 20:o + 84 * i + 84].split(b'\0')[0].decode('latin1')))

    def dirpath(self, i):
        parts = []
        while i != 0xFFFFFFFF and i < len(self.dirs) and len(parts) < 40:
            par, nm = self.dirs[i]; parts.append(nm); i = par
        return '/'.join(reversed(parts))

    def path(self, i):
        sz, dr, nm = self.info[i]; return self.dirpath(dr) + '/' + nm

    def read(self, i):
        off, key = self.fat[i]; self.f.seek(off); n = struct.unpack('<I', self.f.read(4))[0]
        return self.f.read(n)

    def size_of(self, i):
        off, key = self.fat[i]; self.f.seek(off); return struct.unpack('<I', self.f.read(4))[0]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    B = Big()
    if sys.argv[1] == 'list':
        os.makedirs(os.path.join(ROOT, 'work'), exist_ok=True)
        with open(os.path.join(ROOT, 'work', 'bf_files.tsv'), 'w', encoding='utf-8') as o:
            o.write('번호\t오프셋\t크기\t키\t경로\n')
            for i, (off, key) in enumerate(B.fat):
                o.write('%d\t%08x\t%d\t%08x\t%s\n' % (i, off, B.size_of(i), key, B.path(i)))
        print('파일', B.nfiles, '· 폴더', B.ndirs)
