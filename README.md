# 비욘드 굿 앤 이블 (엑스박스 북미판) 한글 패치

Beyond Good & Evil (USA) (En,Fr,Es) 엑스박스판의 한글 패치(v0.9)입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.
PS2판([bge-kr-patch](https://github.com/hospi0/bge-kr-patch))의 번역과 게임큐브판([bge-gc-kr-patch](https://github.com/hospi0/bge-gc-kr-patch))의 글꼴 구성을 옮기고, 한글 훅을 x86 으로 새로 짰습니다.

## 바뀌는 것

- 대사·자막·메뉴·옵션·인벤토리·조작 안내·지도·장소 이름·로딩 화면 등 게임 안 글 전체(Jade BIG `sally_clean.bf0~2` 안 fd2 글 묶음)
- 한글 글자: `default.xbe` 훅 — 2바이트 한글 변환, 글자 칸 6곳, 글자 수 세기, 글꼴 바꾸기·대문자 바꾸기 예외, 기록 → 문자열 되돌림
- 본체 언어·지역과 상관없이 항상 한국어
- 본문 글꼴 장 512×512 한글 935자, 큰 글꼴 장 512×512 제목용 큰 한글 309자

## 폴더

- `tools/` — BIG 파일(`bigfile.py`)·디스크(`xiso.py`)·실행 파일(`xbe.py`)·스테이트(`hxs.py`)·글 묶음(`txpack.py`·`extract.py`)·글꼴(`fontpack.py`·`kfont.py`·`kbig.py`)·훅(`hook.py`)·흉내 검산(`hooksim.py`)·빌드(`build.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(ISO·그림·음성·대사 원문)는 들어 있지 않습니다.
