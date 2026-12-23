#!/usr/bin/env python3
"""Tongue Out, Rosetta Landing - a focused Shiba barista pouring latte art.

Procedural flat-vector illustration, stdlib only. Renders at 2x and
box-downsamples for clean anti-aliased edges, writes a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
buf = bytearray(W * H * 3)


def C(hexs):
    return bytes((int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16)))


# palette
WALL1, WALL2 = C("#f7e2bd"), C("#eebd8a")
TEAL_D, TEAL, TEAL_L = C("#175e57"), C("#22796e"), C("#3a9a8c")
TERRA, TERRA_D, TERRA_L = C("#c4502f"), C("#a03e22"), C("#e07a4e")
FUR, FUR_D, FUR_L = C("#e08a3c"), C("#c06a26"), C("#eda557")
OUTLINE = C("#8a4d1c")
MUZZLE, BLUSH = C("#fff1d8"), C("#f4a48f")
TONGUE, TONGUE_D = C("#f28ba0"), C("#d96a84")
INK = C("#3a2417")
WOOD, WOOD_D, WOOD_L = C("#9a6535"), C("#7c4f27"), C("#b57f47")
STEEL, STEEL_M, STEEL_D = C("#d7dee2"), C("#aebcc4"), C("#7e939e")
COFFEE, FOAM = C("#5d341e"), C("#fff6e6")
CUP, CUP_SH = C("#fdf3e3"), C("#ecd9ba")
CREAM = C("#fff4e0")


def poly(pts, color):
    """Scanline even-odd polygon fill; pts in 1024-space."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        row = y * W * 3
        for i in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[i] - 0.5)))
            xb = min(W - 1, int(math.floor(xs[i + 1] - 0.5)))
            if xb >= xa:
                s = row + xa * 3
                buf[s:s + (xb - xa + 1) * 3] = color * (xb - xa + 1)


def smooth(pts, closed=True, seg=10):
    """Catmull-Rom spline through pts."""
    if closed:
        ext = [pts[-1]] + list(pts) + [pts[0], pts[1]]
        rng = range(len(pts))
    else:
        ext = [pts[0]] + list(pts) + [pts[-1]]
        rng = range(len(pts) - 1)
    out = []
    for i in rng:
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for j in range(seg):
            t = j / seg
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def blob(pts, color, seg=10):
    poly(smooth(pts, True, seg), color)


def ell(cx, cy, rx, ry, color, rot=0.0, n=56):
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    poly(pts, color)


def circ(cx, cy, r, color):
    ell(cx, cy, r, r, color, n=40)


def line(pts, width, color, widths=None):
    """Thick polyline with round joints; optional per-point widths."""
    if widths is None:
        widths = [width] * len(pts)
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        w1, w2 = widths[i] / 2, widths[i + 1] / 2
        poly([(x1 + nx * w1, y1 + ny * w1), (x2 + nx * w2, y2 + ny * w2),
              (x2 - nx * w2, y2 - ny * w2), (x1 - nx * w1, y1 - ny * w1)], color)
    for (x, y), w in zip(pts, widths):
        circ(x, y, w / 2, color)


def arc(cx, cy, rx, ry, a0, a1, n=28):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def rrect(x, y, w, h, r, color):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        pts += arc(cx, cy, r, r, a0, a0 + 90, 8)
    poly(pts, color)


def heart(cx, cy, s, color, squash=1.0):
    pts = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 16, cy - y * s / 16 * squash))
    poly(pts, color)


def lerp(c1, c2, t):
    return bytes(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def rot_pts(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def draw():
    # ---- background wall ----
    for y in range(1024):
        c = lerp(WALL1, WALL2, y / 1024)
        poly([(0, y), (1024, y), (1024, y + 1), (0, y + 1)], c)

    # teal arch alcove behind the Shiba
    def arch(cx, top, rx, bottom):
        pts = arc(cx, top + rx * 0.92, rx, rx * 0.92, 180, 360, 40)
        return pts + [(cx + rx, bottom), (cx - rx, bottom)]
    poly(arch(388, 58, 338, 830), TEAL_L)
    poly(arch(388, 74, 320, 830), TEAL_D)
    # faint stars/dots inside arch
    for x, y, r in ((150, 210, 5), (640, 180, 6), (610, 330, 4), (140, 420, 4),
                    (665, 500, 5), (205, 130, 4)):
        circ(x, y, r, C("#f9e7bd"))

    # pendant lamps (right)
    for lx, ly, shade, s in ((812, 128, TERRA, 1.0), (948, 88, TEAL, 0.78)):
        for r, c in ((86, C("#f9e3b4")), (62, C("#fbe9c2")), (40, C("#fdf0d2"))):
            ell(lx, ly + 34 * s, r * s, r * 0.82 * s, c)
        line([(lx, 0), (lx, ly - 34 * s)], 5, WOOD_D)
        poly([(lx - 52 * s, ly + 26 * s), (lx + 52 * s, ly + 26 * s),
              (lx + 20 * s, ly - 36 * s), (lx - 20 * s, ly - 36 * s)], shade)
        ell(lx, ly + 28 * s, 20 * s, 15 * s, C("#ffd98a"))

    # shelf with cups (right wall)
    rrect(700, 322, 292, 15, 6, WOOD_D)
    poly([(724, 337), (740, 337), (724, 362)], WOOD_D)
    poly([(946, 337), (962, 337), (962, 362)], WOOD_D)
    for cx, col in ((752, CUP), (838, TERRA_L), (922, TEAL_L)):
        rrect(cx - 27, 272, 54, 50, 9, col)
        line(arc(cx + 30, 297, 15, 17, -80, 80, 14), 8, col)
        ell(cx, 272, 27, 7, CUP_SH if col == CUP else col)
    # hanging plant, top-left
    for dx, dy, rot in ((-38, 26, -35), (0, 40, 0), (38, 26, 35),
                        (-58, 58, -55), (58, 58, 55), (-20, 74, -20), (24, 78, 22)):
        ell(78 + dx, 34 + dy, 15, 34, TEAL_L, rot=rot)
    poly([(38, 0), (118, 0), (104, 52), (52, 52)], TERRA)
    rrect(32, 0, 92, 16, 6, TERRA_D)

    # ---- body: shirt + apron ----
    blob([(238, 648), (532, 648), (592, 886), (178, 886)], CUP)
    # apron straps to neck
    line([(318, 690), (348, 612)], 17, TEAL_D)
    line([(452, 690), (422, 612)], 17, TEAL_D)
    # apron
    blob([(300, 676), (470, 676), (512, 776), (548, 892), (222, 892),
          (258, 776)], TEAL)
    blob([(470, 676), (512, 776), (548, 892), (478, 892), (452, 760)], TEAL_D)
    line(smooth([(300, 676), (470, 676), (512, 776), (548, 892), (222, 892),
                 (258, 776)], True, 8), 6, TEAL_D)
    # pocket + spoon + heart
    rrect(324, 752, 124, 78, 15, TEAL_D)
    rrect(334, 762, 104, 58, 11, TEAL)
    heart(386, 790, 20, TERRA_L)
    line([(258, 838), (540, 838)], 9, TEAL_D)

    # ---- head ----
    # ears
    blob([(148, 336), (158, 160), (200, 92), (282, 188), (302, 326)], FUR)
    blob([(196, 302), (202, 180), (228, 148), (262, 232), (260, 306)], C("#f7c9a8"))
    blob([(468, 322), (512, 138), (578, 92), (624, 180), (602, 330)], FUR)
    blob([(512, 292), (538, 178), (570, 150), (592, 232), (578, 300)], C("#f7c9a8"))
    # flopped right ear tip
    blob([(578, 92), (652, 138), (640, 214), (578, 196), (556, 140)], FUR_D)
    blob([(592, 122), (630, 152), (622, 196), (584, 178)], C("#e8b08c"))
    # head shape
    head = [(385, 172), (558, 212), (652, 398), (612, 588), (472, 684),
            (348, 700), (196, 640), (106, 462), (148, 262)]
    blob(head, FUR, seg=12)
    # cheek fluff tufts
    for sx in (1, -1):
        cx = 385 + sx * 262
        blob([(cx, 470), (cx + sx * 46, 512), (cx - sx * 6, 528),
              (cx + sx * 34, 566), (cx - sx * 18, 566)], FUR)
    # forehead highlight
    blob([(250, 250), (385, 205), (500, 248), (470, 320), (300, 322)], FUR_L)
    # cream muzzle / cheeks
    blob([(242, 502), (332, 442), (454, 442), (544, 506), (538, 624),
          (452, 690), (332, 690), (246, 620)], MUZZLE, seg=12)
    ell(208, 548, 44, 25, BLUSH, rot=-12)
    ell(564, 548, 44, 25, BLUSH, rot=12)
    # maro brow spots (classic Shiba)
    ell(276, 398, 36, 17, MUZZLE, rot=-12)
    ell(494, 398, 36, 17, MUZZLE, rot=12)
    # raised brows
    line(arc(276, 372, 46, 30, 195, 335, 16), 10, OUTLINE)
    line(arc(494, 372, 46, 30, 205, 345, 16), 10, OUTLINE)
    # eyes locked down-right on the cup
    for ex in (278, 488):
        ell(ex, 466, 37, 47, INK)
        circ(ex + 16, 488, 12, C("#ffffff"))
        circ(ex - 12, 442, 6, C("#ffffff"))
        line(arc(ex, 458, 42, 50, 185, 355, 18), 10, OUTLINE)
    # nose
    blob([(344, 546), (426, 546), (416, 592), (385, 606), (354, 592)], INK)
    ell(367, 562, 15, 7, C("#6b4a35"), rot=-18)
    # tongue out in concentration (drawn before mouth line)
    ell(458, 650, 45, 23, TONGUE, rot=30)
    ell(478, 664, 24, 13, TONGUE_D, rot=30)
    line([(440, 640), (476, 662)], 6, TONGUE_D)
    # mouth: little w
    line(smooth([(385, 606), (384, 624), (362, 636), (338, 630)], False, 8), 8, INK)
    line(smooth([(385, 624), (408, 638), (434, 632)], False, 8), 8, INK)
    # head outline
    line(smooth(head, True, 12) + [smooth(head, True, 12)[0]], 7, OUTLINE)
    # sweat drop of concentration
    blob([(676, 296), (700, 340), (688, 372), (662, 372), (652, 340)], C("#8fd0e8"))
    ell(668, 348, 6, 12, C("#dff3fb"), rot=14)

    # cap between the ears
    ell(385, 244, 188, 34, TEAL_D)
    dome = arc(385, 238, 168, 108, 180, 360, 36) + [(553, 238), (217, 238)]
    poly(dome, TEAL)
    line(arc(385, 238, 168, 108, 180, 360, 36), 7, TEAL_D)
    line(arc(385, 244, 110, 96, 185, 355, 24), 5, TEAL_D)
    line(arc(385, 244, 52, 84, 190, 350, 20), 5, TEAL_D)
    ell(385, 252, 188, 30, TEAL_D)
    ell(385, 246, 188, 30, TEAL)
    circ(385, 134, 16, TERRA)
    heart(385, 196, 20, CREAM)

    # neckerchief
    blob([(388, 700), (302, 676), (312, 748), (372, 730)], TERRA)
    blob([(388, 700), (474, 676), (464, 748), (404, 730)], TERRA)
    circ(388, 706, 27, TERRA_D)
    for x, y in ((338, 706), (438, 706), (360, 728), (416, 728)):
        circ(x, y, 6, CREAM)
    # spoon peeking from the apron pocket
    line([(428, 772), (446, 716)], 11, STEEL_M)
    ell(449, 706, 12, 18, STEEL, rot=16)

    # ---- counter ----
    poly([(0, 852), (1024, 852), (1024, 1024), (0, 1024)], WOOD)
    poly([(0, 852), (1024, 852), (1024, 898), (0, 898)], WOOD_L)
    line([(0, 852), (1024, 852)], 7, WOOD_D)
    line([(0, 904), (1024, 904)], 6, WOOD_D)
    for x in range(96, 1024, 128):
        line([(x, 910), (x, 1024)], 5, WOOD_D)
    # croissant plate, bottom-left
    ell(128, 952, 112, 30, CUP)
    ell(128, 946, 92, 23, CUP_SH)
    for dx, s, col in ((-56, 30, TERRA_L), (-20, 42, C("#e8a24e")),
                       (18, 42, TERRA_L), (54, 30, C("#e8a24e"))):
        ell(128 + dx, 932 - abs(dx) * 0.12, s * 0.86, s * 0.58, col,
            rot=dx * 0.45)
    for dx in (-38, 0, 38):
        line(arc(128 + dx, 924, 16, 20, 200, 340, 10), 5, TERRA_D)
    # coffee beans scattered
    for x, y, r in ((330, 962, 22), (386, 986, 18), (958, 972, 20), (300, 922, 15)):
        ell(x, y, r, r * 0.72, COFFEE, rot=r)
        line([(x - r * 0.7, y), (x + r * 0.7, y)], 4, C("#3c2110"))

    # ---- right arm reaching to the pitcher ----
    arm = smooth([(548, 726), (656, 664), (762, 602), (842, 552)], False, 10)
    line(arm, 96, FUR_D)
    line(arm, 84, FUR)
    line(smooth([(600, 692), (700, 632), (800, 576)], False, 8), 20, FUR_L)

    # ---- pitcher (tilted, spout low over the cup) ----
    PC = (762, 598)
    TILT = -32
    # paw behind handle
    ell(860, 556, 54, 48, MUZZLE, rot=-28)
    # handle
    handle = rot_pts(arc(60, 2, 90, 64, -80, 86, 24), PC[0], PC[1], TILT)
    line(handle, 34, C("#5d6d75"))
    line(handle, 22, STEEL_M)
    # body with spout
    body_local = [(-124, -50), (-92, -80), (72, -86), (84, 30), (60, 88),
                  (-50, 88), (-80, 24), (-96, -28)]
    poly(smooth(rot_pts(body_local, PC[0], PC[1], TILT), True, 6), STEEL)
    shade_local = [(30, -84), (72, -86), (84, 30), (60, 88), (18, 88), (26, 0)]
    poly(smooth(rot_pts(shade_local, PC[0], PC[1], TILT), True, 6), STEEL_M)
    line(smooth(rot_pts(body_local, PC[0], PC[1], TILT), True, 6)
         + [rot_pts(body_local, PC[0], PC[1], TILT)[0]], 6, STEEL_D)
    # rim + milk inside
    rim_c = rot_pts([(0, -84)], PC[0], PC[1], TILT)[0]
    ell(rim_c[0], rim_c[1], 80, 21, STEEL_D, rot=TILT)
    ell(rim_c[0], rim_c[1], 68, 15, C("#5d6d75"), rot=TILT)
    milk_c = rot_pts([(-16, -82)], PC[0], PC[1], TILT)[0]
    ell(milk_c[0], milk_c[1], 46, 11, FOAM, rot=TILT)
    # steel highlight streak
    hl = rot_pts([(-52, -52), (-58, 10), (-44, 62)], PC[0], PC[1], TILT)
    line(smooth(hl, False, 8), 15, C("#ffffff"))
    # toes wrapping over the handle grip
    for t in (-30, -2, 26, 52):
        gx, gy = rot_pts([(60 + 90 * math.cos(math.radians(t)),
                           2 + 64 * math.sin(math.radians(t)))],
                         PC[0], PC[1], TILT)[0]
        ell(gx, gy, 20, 16, MUZZLE, rot=t - 60)
        line(arc(gx, gy, 21, 17, 200, 330, 10), 5, OUTLINE)

    # ---- cup and saucer (foreground right) ----
    ell(748, 946, 234, 34, WOOD_D)
    ell(745, 922, 224, 41, CUP)
    line(arc(745, 922, 202, 33, 0, 360, 48), 8, TEAL)
    # handle
    line(arc(888, 824, 92, 58, -72, 76, 24), 40, C("#b98a5a"))
    line(arc(888, 824, 92, 58, -72, 76, 24), 30, CUP)
    # cup body
    cup = [(572, 750), (918, 750), (896, 858), (832, 916), (658, 916), (594, 858)]
    blob(cup, CUP, seg=10)
    blob([(820, 752), (918, 750), (896, 858), (832, 916), (770, 916),
          (800, 830)], CUP_SH)
    # terracotta band + cream heart
    poly([(592, 830), (898, 830), (888, 872), (602, 872)], TERRA)
    heart(745, 850, 24, CREAM)
    line(smooth(cup, True, 10) + [smooth(cup, True, 10)[0]], 6, C("#b98a5a"))
    # rim + coffee surface
    ell(745, 750, 174, 51, CUP_SH)
    ell(745, 749, 158, 43, COFFEE)
    line(arc(745, 749, 140, 36, 150, 300, 24), 7, C("#7a4a2a"))
    # rosetta leaves either side
    for sx in (1, -1):
        for dx, dy, ln, rot in ((72, 18, 30, 24), (92, 4, 27, 8),
                                 (104, -10, 22, -10)):
            ell(745 + sx * dx, 749 + dy, ln, 8, FOAM, rot=sx * rot)
    # foam heart with tiny Shiba face
    heart(745, 754, 56, FOAM, squash=0.62)
    poly([(712, 730), (724, 712), (734, 732)], FOAM)
    poly([(756, 732), (766, 712), (778, 730)], FOAM)
    circ(730, 744, 5, COFFEE)
    circ(760, 744, 5, COFFEE)
    ell(745, 754, 7, 5, COFFEE)

    # ---- milk stream: spout -> foam heart, one continuous ribbon ----
    spout = rot_pts([(-124, -50)], PC[0], PC[1], TILT)[0]
    stream = smooth([spout, (672, 664), (706, 706), (740, 736)], False, 12)
    n = len(stream)
    line(stream, 0, C("#e8d9bd"),
         widths=[19 - 8 * i / (n - 1) for i in range(n)])
    line(stream, 0, FOAM, widths=[13 - 6 * i / (n - 1) for i in range(n)])
    line(arc(744, 740, 30, 9, 0, 360, 28), 6, FOAM)
    # sparkles around the landing
    for x, y, s in ((648, 716, 15), (838, 700, 12), (700, 772, 10)):
        poly([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
              (x + s * 0.28, y + s * 0.28), (x, y + s),
              (x - s * 0.28, y + s * 0.28), (x - s, y),
              (x - s * 0.28, y - s * 0.28)], C("#ffd98a"))

    # ---- left paw steadying the saucer ----
    larm = smooth([(252, 796), (362, 850), (470, 868)], False, 10)
    line(larm, 88, FUR_D)
    line(larm, 76, FUR)
    ell(522, 872, 64, 37, MUZZLE, rot=-6)
    for dx in (-30, 0, 30):
        line(arc(522 + dx, 862, 15, 20, 200, 340, 10), 6, OUTLINE)

    # steam curls
    for sx, phase in ((938, 2), (588, 0)):
        pts = [(sx + 18 * math.sin(phase + i * 1.15), 724 - i * 32)
               for i in range(4)]
        sp = smooth(pts, False, 8)
        m = len(sp)
        line(sp, 0, C("#fff8ea"), widths=[15 - 7 * i / (m - 1) for i in range(m)])

    # storybook frame
    line([(16, 16), (1008, 16), (1008, 1008), (16, 1008), (16, 16)], 7,
         C("#f9e8c8"))


def write_png(path):
    # box downsample 2x2
    out = bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += out[y * 1024 * 3:(y + 1) * 1024 * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    candidates = []
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        candidates.append(os.path.join(env, "entry.png"))
    candidates += ["/output/entry.png", "output/entry.png", "./entry.png"]
    for path in candidates:
        try:
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            write_png(path)
            return
        except OSError:
            continue
    raise SystemExit("no writable output path")


if __name__ == "__main__":
    main()
