# -*- coding: utf-8 -*-
r"""Xbox default.xbe 한글 훅(12-21, GC tools/hook.py 를 x86 으로) — 덩어리 = 새 구역 .krsub @NEWVA(구역 표를 머리 끝으로 옮겨 15번째로 더함)
  글 인코딩·기록 번호는 GC·PS2 와 같음: 한글 j → 바이트 (0x80+j//96, 0xA0+j%96), 지역명 앞바이트 0x90~ · 기록 = ((j//192)+1)<<8 | (0x40+j%192) · 부호 0x680+k
  ① 변환 0x525D23 · ⑥ 글자 수 0x525A21 · ② 칸 6곳(같은 17바이트 모양) · ⑤ 글꼴 바꾸기 고리 셋 0x50ED30/64/9E · ⑨ 대문자 0x50F2F5 마스크
  ⑩ 기록 → 문자열 0x50B055 · ⑪ 3D 글자판 문자열 0x50B391 · ⑫ XGetLanguage 0x55CA5D = 항상 영어(한국어 자리 fd2)
  칸 표: 글꼴 구조체 +0xC 의 아래 4비트가 무엇이든 «eax<<4 + 글꼴 + 0xC» 가 맞게 표를 4벌(0·4·8·12 어긋남) 둠"""
import hashlib, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kfont

BASE = 0x10000; NEWVA = 0x82F000
O_TAB, O_KT = 0x1000, 0x4000
KT_N, KT_STEP = 0x600, 0x6014                       # 한 벌 = 0x6000 + 0x14(다음 벌이 4 씩 어긋나게)
O_KTB = O_KT + 4 * KT_STEP + 0x10 & ~0xF
SIZE = O_KTB + 4 * KT_STEP + 0xFFF & ~0xFFF
NTAB = 32 * 96; PCODE = 0x680; SIZE_CELL = 0x5FF
TAB0 = 0x61E140; BIGKEY = 0x8F00659C
BLK = bytes.fromhex('25ff00000083f820720583c0e0eb0233c0')      # and eax,0xff … xor eax,eax (17 B)
# (자리, 글꼴을 edx 로 읽는 명령 — esp 는 call 4 + push 8 만큼 밀림, 크기 재는 자리인가)
SITES6 = [(0x50125A, 'mov edx, ecx', 0), (0x501385, 'mov edx, esi', 0), (0x50B21F, 'mov edx, dword ptr [esp + 0x1544]', 0),
          (0x50F05C, 'mov edx, ecx', 1), (0x50F0DF, 'mov edx, ecx', 1), (0x52D207, 'mov edx, dword ptr [ebx + 0x524]', 0)]


def code(j): return (((j // 192) + 1) << 8) | (0x40 + j % 192)
def enc(j, region=False): return bytes([(0x90 if region else 0x80) + j // 96, 0xA0 + j % 96])


def source():
    """[(이름, 어셈블리, [(자리, 원래 바이트, 'jmp'|'call')])] — 이름 = 덩어리 안 라벨"""
    S = []
    S.append(('conv', f"""
 movzx eax, byte ptr [edx]
 lea ecx, [eax - 0x80]
 cmp ecx, 0x20
 jae c_np
 movzx ecx, byte ptr [edx + 1]
 sub ecx, 0xA0
 cmp ecx, 0x60
 jae c_no
 inc dword ptr [esp + 0x44]
 mov edx, eax
 and eax, 0x0F
 imul eax, eax, 96
 add eax, ecx
 mov ecx, dword ptr [eax*4 + {NEWVA + O_TAB}]
 or ecx, dword ptr [esp + 0x14]
 mov dword ptr [ebp], ecx
 cmp edx, 0x90
 jae c_rg
 jmp {0x525D57}
c_rg:
 jmp {0x525D48}
c_np:
 lea ecx, [eax - 0xB1]
 cmp ecx, 12
 jae c_no
 add ecx, {PCODE}
 or ecx, dword ptr [esp + 0x14]
 mov dword ptr [ebp], ecx
 jmp {0x525D57}
c_no:
 mov ecx, dword ptr [eax*4 + {TAB0}]
 or ecx, dword ptr [esp + 0x14]
 mov dword ptr [ebp], ecx
 jmp {0x525D48}
""", [(0x525D23, '0fb6028b0c8540e161000b4c2414894d00eb12', 'jmp')]))
    S.append(('count', f"""
 cmp al, 0x0A
 je n_s
 cmp al, 0x0D
 je n_s
 inc edi
 movzx eax, al
 sub eax, 0x80
 cmp eax, 0x20
 jae n_s
 movzx eax, byte ptr [esi + 1]
 sub eax, 0xA0
 cmp eax, 0x60
 jae n_s
 inc esi
n_s:
 inc esi
 jmp {0x525A2E}
""", [(0x525A21, '3c0a74083c0d74044647eb0146', 'jmp')]))
    for a, f, size in SITES6:
        t = 'u%X' % a
        S.append((t, f"""
 and eax, 0xFFF
 cmp eax, 0x100
 jae {t}_h
 cmp eax, 0x20
 jb {t}_z
 sub eax, 0x20
 ret
{t}_z:
 xor eax, eax
 ret
{t}_h:
 push ecx
 push edx
 {f}
 sub eax, 0x100
 mov ecx, {NEWVA + O_KT}
 cmp dword ptr [edx], {BIGKEY}
 jne {t}_k
 mov ecx, {NEWVA + O_KTB}
""" + (f""" cmp eax, {PCODE - 0x100}
 jae {t}_k
 mov eax, {SIZE_CELL}
""" if size else '') + f"""{t}_k:
 add edx, 0x0C
 push ebx
 mov ebx, edx
 and ebx, 0x0F
 shr ebx, 2
 imul ebx, ebx, {KT_STEP}
 add ecx, ebx
 pop ebx
 sub ecx, edx
 sar ecx, 4
 add eax, ecx
 pop edx
 pop ecx
 ret
""", [(a, BLK.hex(), 'call')]))
    # ⑤ 한글 기록은 새 글꼴이 1(큰 글꼴)일 때만 바꿈 · edi = 새 글꼴<<12 · 기록 (esi)
    S.append(('fonta', """
 mov edx, dword ptr [esi]
 test edx, 0xF00
 je fa_w
 cmp edi, 0x1000
 jne fa_x
fa_w:
 and edx, 0xFFFC0FFF
 or edx, edi
 mov dword ptr [esi], edx
fa_x:
 ret
""", [(0x50ED30, '8b1681e2ff0ffcff0bd78916', 'call')]))
    S.append(('fontbc', """
 test ecx, 0xF00
 je fb_w
 cmp edi, 0x1000
 jne fb_x
fb_w:
 and ecx, 0xFFFC0FFF
 or ecx, edi
 mov dword ptr [esi], ecx
fb_x:
 ret
""", [(0x50ED64, '81e1ff0ffcff0bcf890e', 'call'), (0x50ED9E, '81e1ff0ffcff0bcf890e', 'call')]))
    # 기록 eax(한글) → al 앞바이트, dl 뒷바이트 (ecx 보존)
    S.append(('back', """
 push ecx
 push eax
 movzx ecx, al
 movzx eax, ah
 and eax, 0x0F
 dec eax
 imul eax, eax, 192
 lea eax, [eax + ecx - 0x40]
 xor edx, edx
 mov ecx, 96
 div ecx
 add al, 0x80
 add dl, 0xA0
 pop ecx
 test ecx, 0x3F000
 je bk_f
 add al, 0x10
bk_f:
 pop ecx
 ret
""", []))
    S.append(('label', f"""
 mov eax, dword ptr [ebp]
 add ebp, 0x10
 mov edx, eax
 and edx, 0xFFF
 cmp edx, 0x100
 jb lb_1
 cmp edx, {PCODE}
 jae lb_p
 call @back@
 mov byte ptr [esi], al
 mov byte ptr [esi + 1], dl
 add esi, 2
 ret
lb_p:
 lea eax, [edx - {PCODE - 0xB1}]
lb_1:
 mov byte ptr [esi], al
 inc esi
 ret
""", [(0x50B055, '8a4500880683c51046', 'call')]))
    S.append(('plate', f"""
 push edi
 push ebx
 lea edi, [esp + 0x0C]
 mov ebx, eax
pl_l:
 cmp ebx, esi
 jae pl_x
 cmp edx, 0xFC
 jae pl_x
 mov eax, dword ptr [ebx]
 add ebx, 0x10
 mov ecx, eax
 and ecx, 0xFFF
 cmp ecx, 0x100
 jb pl_1
 cmp ecx, {PCODE}
 jae pl_p
 push edx
 call @back@
 mov ecx, edx
 pop edx
 mov byte ptr [edi + edx], al
 mov byte ptr [edi + edx + 1], cl
 add edx, 2
 jmp pl_l
pl_p:
 lea eax, [ecx - {PCODE - 0xB1}]
pl_1:
 mov byte ptr [edi + edx], al
 inc edx
 jmp pl_l
pl_x:
 pop ebx
 pop edi
 jmp {0x50B39F}
""", [(0x50B391, '8a08884c140483c010423bc672f2', 'jmp')]))
    return S


BYTES = [(0x50F2F5, '81e1ff000000', '81e1ff0f0000'),            # ⑨ 대문자 바꾸기: 12비트로
         (0x55CA5D, '558bec5151', 'b802000000'), (0x55CA62, '6a00', 'c390')]      # ⑫ 항상 언어 2(영어 자리)


def tables(lay):
    import kbig
    tab = bytearray(4 * NTAB)
    for j in range(len(lay)): struct.pack_into('<I', tab, 4 * j, code(j))
    kt = bytearray(16 * KT_N); ktb = bytearray(16 * KT_N)
    for j, (c, pi, x, y, w, h) in enumerate(lay):
        struct.pack_into('<4f', kt, 16 * (code(j) - 0x100), x / kfont.PW, (x + w) / kfont.PW, y / kfont.PH, (y + h) / kfont.PH)
    for k, (ch, cd, x, y, w) in enumerate(kfont.punct_cells()):
        struct.pack_into('<4f', kt, 16 * (PCODE - 0x100 + k), x / kfont.PW, (x + w) / kfont.PW, y / kfont.PH, (y + kfont.KCELL_H) / kfont.PH)
    bt, blank = kbig.uv_table()
    for s in range(KT_N): struct.pack_into('<4f', ktb, 16 * s, *blank)
    for j, (c, *_) in enumerate(lay):
        if c in bt: struct.pack_into('<4f', ktb, 16 * (code(j) - 0x100), *bt[c])
    for k, uv in enumerate(kbig.punct_uv()): struct.pack_into('<4f', ktb, 16 * (PCODE - 0x100 + k), *uv)
    struct.pack_into('<4f', ktb, 16 * SIZE_CELL, 0, kbig.BC / kbig.PW, 0, kbig.BC / kbig.PW)
    return bytes(tab), bytes(kt), bytes(ktb)


def blob(lay):
    from keystone import Ks, KS_ARCH_X86, KS_MODE_32
    ks = Ks(KS_ARCH_X86, KS_MODE_32); code_b = bytearray(); at = {}; pat = []
    for name, src, sites in source():
        code_b += b'\xcc' * (-len(code_b) % 16); va = NEWVA + len(code_b); at[name] = va
        src = src.replace('@back@', str(at.get('back', 0)))
        m = bytes(ks.asm(src, va)[0]); assert m == bytes(ks.asm(src, va)[0]); code_b += m
        for a, old, kind in sites:
            old = bytes.fromhex(old); op = b'\xe8' if kind == 'call' else b'\xe9'
            pat.append((a, old, op + struct.pack('<i', va - (a + 5)) + b'\x90' * (len(old) - 5)))
    assert len(code_b) <= O_TAB, hex(len(code_b))
    b = bytearray(SIZE); b[:len(code_b)] = code_b; tab, kt, ktb = tables(lay); b[O_TAB:O_TAB + len(tab)] = tab
    assert O_TAB + len(tab) <= O_KT
    for c in range(4):
        for o, t in ((O_KT, kt), (O_KTB, ktb)): p = o + c * KT_STEP; assert p % 16 == 4 * c; b[p:p + len(t)] = t
    assert O_KT + 3 * KT_STEP + len(kt) <= O_KTB and O_KTB + 3 * KT_STEP + len(ktb) <= SIZE
    return bytes(b), pat + [(a, bytes.fromhex(o), bytes.fromhex(n)) for a, o, n in BYTES], at


P = lambda b, o: struct.unpack_from('<I', b, o)[0]


def patch(lay, src):
    b = bytearray(src); hp = P(b, 0x120) - BASE; n = P(b, 0x11C); E = {}
    for k in range(n):
        o = hp + 0x38 * k; nm = P(b, o + 0x14) - BASE; E[bytes(b[nm:b.index(0, nm)]).decode()] = o
    t = E['.text']; f = lambda va: va - P(b, t + 4) + P(b, t + 12)
    B, pat, at = blob(lay)
    for a, old, new in pat:
        assert len(old) == len(new) and b[f(a):f(a) + len(old)] == old, ('원래 바이트 다름', hex(a), b[f(a):f(a) + len(old)].hex())
        b[f(a):f(a) + len(new)] = new
    # 새 구역: 구역 표(14칸)를 머리 끝 빈자리로 옮겨 15번째 칸을 더함 — 원래 구역은 그대로
    #   (12-21 첫 판 부팅 크래시: D3DX+XGRPH 를 합쳤더니 xbased 가 그래픽 함수를 찾을 때 쓰는 구역 이름이 사라짐)
    hs = P(b, 0x108); h = hs + (-hs % 4); m = n + 1; ref = h + 0x38 * m; end = ref + 4 + 8
    assert end <= 0x1000 and not any(b[hs:0x1000]), '머리 뒤 빈칸 아님'
    b[h:h + 0x38 * n] = b[hp:hp + 0x38 * n]; b[ref + 4:ref + 12] = b'.krsub\0\0'
    ra = len(b) + (-len(b) % 0x1000); b.extend(b'\0' * (ra - len(b))); b.extend(B)
    assert NEWVA >= BASE + P(b, 0x10C)
    struct.pack_into('<9I', b, h + 0x38 * n, 7, NEWVA, len(B), ra, len(B), BASE + ref + 4, 0, BASE + ref, BASE + ref + 2)
    struct.pack_into('<I', b, 0x108, end); struct.pack_into('<I', b, 0x10C, NEWVA + len(B) - BASE)
    struct.pack_into('<2I', b, 0x11C, m, BASE + h); hp, n = h, m
    for k in range(n):
        o = hp + 0x38 * k; raw = bytes(b[P(b, o + 12):P(b, o + 12) + P(b, o + 16)])
        b[o + 0x24:o + 0x38] = hashlib.sha1(struct.pack('<I', len(raw)) + raw).digest()
    return bytes(b), at


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); lay = kfont.layout()
    D, at = patch(lay, open(os.path.join(ROOT, 'work', 'default.xbe'), 'rb').read())
    open(os.path.join(ROOT, 'work', 'build', 'default.xbe'), 'wb').write(D); print(len(D), {k: hex(v) for k, v in at.items()}, '덩어리', hex(SIZE), '한글', len(lay))
