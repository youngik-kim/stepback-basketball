# -*- coding: utf-8 -*-
"""2026-12-12 스텝백 개편 검수 이미지 2종 합성 (캡처는 shots_1212.py 가 먼저).

    python3 src/shots_1212.py   # 캡처
    python3 src/compose_1212.py # 합성 → downloads/
"""
import os
from PIL import Image, ImageDraw, ImageFont

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)
SHOT = os.path.join(SITE, "_verify_1212")
DL = os.path.join(ROOT, "downloads")
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
F = lambda sz: ImageFont.truetype(FONT, sz)
BG, FG, SUB, ACC = (10, 14, 20), (238, 244, 255), (150, 166, 188), (255, 179, 71)


def lab(d, xy, text, size=20, color=FG):
    d.text(xy, text, font=F(size), fill=color)


def scaled(path, w):
    im = Image.open(path)
    return im.resize((w, int(im.height * w / im.width)))


# ------------------------------------------------------------------ 검수 1
tab = scaled(os.path.join(SHOT, "shot_tab_dark.png"), 1060)
mob = Image.open(os.path.join(SHOT, "shot_mob_pg.png"))
mob = mob.resize((int(mob.width * 740 / mob.height), 740))
gz = scaled(os.path.join(SHOT, "shot_guest_zoom.png"), 470)
hz = scaled(os.path.join(SHOT, "shot_head_zoom.png"), 470)
sz = scaled(os.path.join(SHOT, "shot_sum_zoom.png"), 470)

THEMES = [("dark", "어두운", "#080b10"), ("mid", "중간", "#28303d"), ("navy", "네이비", "#1b2740"),
          ("charcoal", "차콜", "#26282c"), ("forest", "포레스트", "#1c2a24")]
tw = int((1640 - 26 * 6) / 5)
thumbs = [(nm, hexc, scaled(os.path.join(SHOT, "shot_theme_%s.png" % tv), tw)) for tv, nm, hexc in THEMES]
th = thumbs[0][2].height

PAD = 26
right_x = PAD + tab.width + PAD
notes = [
    "· 상단 칩 · 명단 머리글 · 하단 전적 박스 모두",
    "  border-radius 7px · 패딩 .52em · 최소 높이 1.7em",
    "· 블랙=차콜 그라데이션 / 레드=붉은 틴트 / 형광=라임 틴트",
    "  — 테마 5종 모두 글자 대비 4.5:1 이상",
    "· 게스트 배지: 이름 아래 1.6px, 출전/휴식 알약과 2px 간격,",
    "  배지 유무와 상관없이 같은 줄 이름 중심 일치(0.0px)",
    "· 폰 세로 3열 머리글은 색 점·인원·`순서` 글자를 접어 잘림 방지",
    "· Playwright 로컬 390px·1280px 178/178 통과 · 콘솔 오류 0건",
]
right_h = 30 + gz.height + 18 + 30 + hz.height + 18 + 30 + sz.height + 30 + 30 + len(notes) * 30
head_h = 150
sec1 = max(tab.height, right_h)
sec2 = 44 + th + 34 + 30
sec3 = 46 + mob.height + 20
H = head_h + sec1 + sec2 + sec3 + PAD
img = Image.new("RGB", (1640, H), BG)
d = ImageDraw.Draw(img)
lab(d, (PAD, 28), "스텝백 홈페이지 — 2026-12-12 즉시 개편 검수", 40)
lab(d, (PAD, 86), "① 경기 진행 사각 박스 배지(7px) · ④ 게스트 배지 이름 아래 · ⑤ 테마 5종(어두운·중간·네이비·차콜·포레스트)", 21, SUB)

y = head_h
img.paste(tab, (PAD, y))
x = right_x
yy = y
lab(d, (x, yy), "④ 게스트 배지 → 이름 바로 아래", 20, ACC)
img.paste(gz, (x, yy + 30)); yy += 30 + gz.height + 18
lab(d, (x, yy), "① 명단 머리글 = 이름 사각 박스 + 인원 + 순서", 20, ACC)
img.paste(hz, (x, yy + 30)); yy += 30 + hz.height + 18
lab(d, (x, yy), "① 하단 전적 박스 = 같은 규격 사각 박스", 20, ACC)
img.paste(sz, (x, yy + 30)); yy += 30 + sz.height + 30
lab(d, (x, yy), "검증 요약", 22, ACC)
for i, t in enumerate(notes):
    lab(d, (x, yy + 34 + i * 30), t, 16, SUB)

y += sec1
lab(d, (PAD, y), "⑤ 테마 5종 — 설정 → 테마 (밝은·코트·페이퍼 삭제, 예전 저장값은 자동으로 `중간`)", 22)
y += 44
tx = PAD
for nm, hexc, im in thumbs:
    img.paste(im, (tx, y))
    d.rectangle([tx, y + th + 6, tx + 18, y + th + 24], fill=tuple(int(hexc[i:i + 2], 16) for i in (1, 3, 5)))
    lab(d, (tx + 26, y + th + 5), "%s  %s" % (nm, hexc), 19, SUB)
    tx += im.width + PAD

y += th + 34 + 30
lab(d, (PAD, y), "모바일 390px — 폰 세로 3열에서도 팀명·머리글 잘림 없음", 22)
img.paste(mob, (PAD, y + 46))
xh = PAD + mob.width + PAD * 2
lab(d, (xh, y + 60), "폰 세로(390px) 확인 항목", 22, ACC)
mnotes = [
    "· 상단 매치업 칩 3경기 × 2팀 — 7px 사각 박스 유지",
    "· 명단 머리글 3열 — 색 점·인원·`순서` 글자를 접어",
    "  팀명이 잘리지 않음(가로 스크롤 없음)",
    "· 하단 전적 박스 3칸 — 같은 규격 유지",
    "· 게스트 배지 2명(최영빈·나윤) 이름 아래 표시",
    "· 테마 5종 전환 시 배경·글자 대비 유지",
]
for i, t in enumerate(mnotes):
    lab(d, (xh, y + 106 + i * 30), t, 17, SUB)
img.save(os.path.join(DL, "stepback-1212-update-verify.png"))
print("saved update-verify", img.size)

# ------------------------------------------------------------------ 검수 2
import json
meta = json.load(open(os.path.join(SHOT, "ratio.json")))
ratio = meta["ratio"]

before = Image.open(os.path.join(SHOT, "shot_mob_team_before.png")).crop((0, 420, 1170, 2400))
after = Image.open(os.path.join(SHOT, "shot_mob_team_after.png")).crop((0, 420, 1170, 2400))
btn = Image.open(os.path.join(SHOT, "shot_mob_team_btn.png"))
tab1 = Image.open(os.path.join(SHOT, "shot_team_tab.png")).crop((660, 250, 1900, 1120))
tab2 = Image.open(os.path.join(SHOT, "shot_team_tab_after.png")).crop((660, 250, 1900, 1120))

cw = 430
b1 = before.resize((cw, int(before.height * cw / before.width)))
b2 = after.resize((cw, int(after.height * cw / after.width)))
bx = PAD * 3 + cw * 2
bw = 1640 - bx - PAD
btnr = btn.resize((bw, int(btn.height * bw / btn.width)))
tabw = 700
t1 = tab1.resize((tabw, int(tab1.height * tabw / tab1.width)))
t2 = tab2.resize((tabw, int(tab2.height * tabw / tabw * tabw / tab1.width * tab1.width / tab1.width)))
t2 = tab2.resize((tabw, int(tab2.height * tabw / tab2.width)))

top = 150
lab_h = 40
row_h = max(b1.height, btnr.height)
H2 = top + lab_h + row_h + 70 + 40 + 90 + t1.height + 150
img2 = Image.new("RGB", (1640, H2), BG)
d2 = ImageDraw.Draw(img2)
lab(d2, (PAD, 28), "팀 구성 추천 — 다른 조합 보기(2fr) : 팀색상 변경(1fr)", 40)
lab(d2, (PAD, 86), "팀 인원 구성은 그대로 두고 팀 이름표 색만 순환 — 카드 배지·테두리 포인트·`왜 이렇게 나눴나` 요약까지 즉시 동기화", 20, SUB)

y = top
cols = [(PAD, "변경 전 (레드·블랙·형광)"), (PAD * 2 + cw, "1회 변경 (블랙·형광·레드)")]
for i, (cx, cap) in enumerate(cols):
    lab(d2, (cx, y), cap, 19, ACC)
img2.paste(b1, (PAD, y + lab_h))
img2.paste(b2, (PAD * 2 + cw, y + lab_h))

lab(d2, (bx, y), "2:1 버튼 줄 — 모바일 390px 실측", 20, ACC)
img2.paste(btnr, (bx, y + lab_h))
lab(d2, (bx, y + lab_h + btnr.height + 16), "다른 조합 %dpx : 팀색상 %dpx = %.2f : 1" % (meta["ow"], meta["cw"], ratio), 19, FG)
lab(d2, (bx, y + lab_h + btnr.height + 50), "한 줄 유지 · 줄바꿈/겹침 없음 · 글자 잘림 없음", 17, SUB)
lab(d2, (bx, y + lab_h + btnr.height + 84), "후보가 1개뿐이면 팀색상 버튼이 한 줄 전체", 17, SUB)

y = top + lab_h + row_h + 60
lab(d2, (PAD, y), "태블릿 1280px — 같은 2:1 배치", 22)
lab(d2, (PAD + 8, y + 40), "변경 전 (1팀 레드)", 18, ACC)
lab(d2, (PAD + tabw + PAD + 8, y + 40), "1회 변경 (1팀 블랙)", 18, ACC)
img2.paste(t1, (PAD, y + 90))
img2.paste(t2, (PAD + tabw + PAD, y + 90))
y2 = y + 90 + t1.height + 14
for i, t in enumerate([
    "· 색 순환은 팀 수만큼(3파전 3회 · 2파전 2회) 돌면 원래 색으로 복귀 — 3파전↔2파전을 바꾸면 순서는 원래대로 초기화",
    "· 2파전에서도 인원 구성은 그대로 두고 두 팀 색만 서로 바뀜(레드·블랙 → 블랙·레드)",
]):
    lab(d2, (PAD, y2 + i * 30), t, 17, SUB)
img2.save(os.path.join(DL, "stepback-1212-teamcolor-verify.png"))
print("saved teamcolor-verify", img2.size)
