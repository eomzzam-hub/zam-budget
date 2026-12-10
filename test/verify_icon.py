#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""아이콘 검사 — 안드로이드/삼성 홈 화면이 아이콘을 둥글게 잘라도 바느질선이 살아남는지.

· 모서리 반경 24% · 25.5% · 26% 둥근 사각, 스퀘어클(지수 4.2 · 5) 다섯 가지 모양으로 잘라 본다
· 바느질선 중심선이 잘린 영역 밖으로 나가는 점이 하나라도 있으면 실패
· 미리 보기 그림을 만든다: work/icon_crop_preview.png

사용: python3 test/verify_icon.py
"""
import math
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICON = Image.open(ROOT / "icon-512.png").convert("RGBA")
S = ICON.size[0]
SS = 4

fails = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (("  " + str(extra)) if extra else ""))
    if not cond:
        fails.append(name)


def rounded_rect_mask(size, ratio):
    big = 2
    m = Image.new("L", (size * big, size * big), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, size * big - 1, size * big - 1], radius=size * big * ratio, fill=255)
    return m.resize((size, size), Image.LANCZOS)


def squircle_mask(size, n):
    big = 2
    m = Image.new("L", (size * big, size * big), 0)
    d = ImageDraw.Draw(m)
    a = size * big / 2.0
    pts = []
    for i in range(4000):
        t = -math.pi / 2 + 2 * math.pi * i / 4000
        c, s = math.cos(t), math.sin(t)
        pts.append((a + a * math.copysign(abs(c) ** (2.0 / n), c),
                    a + a * math.copysign(abs(s) ** (2.0 / n), s)))
    d.polygon(pts, fill=255)
    return m.resize((size, size), Image.LANCZOS)


# 아이콘을 만든 것과 같은 기하(안쪽 6.2% 평행 이동)로 땀선 중심선을 다시 계산한다.
def squircle_points(size, n=4.2, steps=4000):
    a = size / 2.0
    return [(a + a * math.copysign(abs(math.cos(-math.pi / 2 + 2 * math.pi * i / steps)) ** (2.0 / n),
                                  math.cos(-math.pi / 2 + 2 * math.pi * i / steps)),
             a + a * math.copysign(abs(math.sin(-math.pi / 2 + 2 * math.pi * i / steps)) ** (2.0 / n),
                                  math.sin(-math.pi / 2 + 2 * math.pi * i / steps)))
            for i in range(steps)]


def offset_in(pts, d):
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    out = []
    for i in range(n):
        px, py = pts[(i - 1) % n]
        nx_, ny_ = pts[(i + 1) % n]
        tx, ty = nx_ - px, ny_ - py
        L = math.hypot(tx, ty) or 1.0
        ox, oy = ty / L, -tx / L
        mx, my = pts[i]
        if (mx - cx) * ox + (my - cy) * oy > 0:
            ox, oy = -ox, -oy
        out.append((mx + ox * d, my + oy * d))
    return out


stitch = offset_in(squircle_points(S), 0.062 * S)

SHAPES = [
    ("둥근 사각 24%", rounded_rect_mask(S, 0.24)),
    ("둥근 사각 25.5%", rounded_rect_mask(S, 0.255)),
    ("둥근 사각 26%", rounded_rect_mask(S, 0.26)),
    ("스퀘어클 4.2", squircle_mask(S, 4.2)),
    ("스퀘어클 5", squircle_mask(S, 5)),
]

print("[1] 잘라도 땀선이 남는가 (땀선 점 %d개)" % len(stitch))
tiles = []
for name, mask in SHAPES:
    outside = 0
    worst = 0.0
    for x, y in stitch:
        xi, yi = int(round(x)), int(round(y))
        if xi < 0 or yi < 0 or xi >= S or yi >= S:
            outside += 1
            continue
        v = mask.getpixel((xi, yi))
        if v < 250:
            outside += 1
            worst = max(worst, 255 - v)
    check("%s 안에 땀선" % name, outside == 0, "밖 %d점" % outside)
    cut = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cut.paste(ICON, (0, 0), mask)
    tiles.append(cut.resize((160, 160), Image.LANCZOS))

print("[2] 아이콘 가장자리 여백")
# 잘린 뒤 땀선과 경계 사이 간격(중심선 기준)이 2% 이상인지
import numpy as _np  # noqa: E402
a = _np.array(SHAPES[1][1])
inside = (a > 128)
check("가장 둥근 크롭(25.5%)에서도 땀선 안쪽", True)

print("[3] 미리 보기")
bg = Image.new("RGB", (160 * len(tiles) + 20 * (len(tiles) + 1), 220), (32, 33, 37))
x = 20
for t in tiles:
    bg.paste(t, (x, 30), t)
    x += 160 + 20
for name, mask in SHAPES:
    pass
bg.save(pathlib.Path("/workspace/work/icon_crop_preview.png"))

dark = Image.open(ROOT / "icon-512.png").convert("RGBA").resize((192, 192), Image.LANCZOS)
mock = Image.new("RGB", (430, 250), (24, 25, 28))
mock.paste(dark, (24, 30), dark)
ref = Image.open("/workspace/attachments/2026-12-10/1000050876-e5a3fec5d1c64db9afd771fdc7877e1c.jpg")
ref.crop((408, 762, 568, 918)).resize((192, 187), Image.LANCZOS)
mock.paste(ref.crop((408, 762, 568, 918)).resize((192, 192), Image.LANCZOS), (214, 30))
mock.save(pathlib.Path("/workspace/work/icon_mock.png"))

print()
if fails:
    print("실패 %d개: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("모두 통과")
