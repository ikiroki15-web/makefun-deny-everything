#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, zero remorse.

Pure standard library. Draws a flat editorial-cartoon scene with simple
raster primitives at 2x, box-downsamples to 1024x1024, and writes a PNG
to /output/entry.png (or a path given as argv[1], for local playtests).
"""
import math
import os
import struct
import sys
import zlib

S = 2                 # supersampling factor
W = H = 1024 * S
buf = bytearray(W * H * 3)

# Limited punchy palette -------------------------------------------------
INK    = (38, 44, 54)      # confident outline
WALL   = (247, 232, 196)   # warm cream
WALL2  = (240, 214, 164)
FLOOR  = (176, 116, 72)
FLOOR2 = (156, 98, 58)
RUG    = (214, 84, 74)
RUG2   = (238, 154, 110)
SOFA   = (31, 122, 114)    # teal
SOFA_D = (22, 92, 88)
SOFA_L = (62, 158, 146)
LINING = (240, 120, 92)    # torn cushion lining, coral
GOLD   = (232, 163, 61)    # retriever coat
GOLD_D = (196, 118, 38)
GOLD_L = (248, 205, 120)
CREAM  = (255, 240, 214)
FLUFF  = (255, 252, 246)
FLUFF_S = (226, 222, 214)  # fluff shadow
RAY    = (250, 224, 164)
PINK   = (244, 150, 138)


def _span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def poly(pts, col):
    """Scanline polygon fill. Points in 1024-space."""
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys))) + 1):
        xs = []
        n = len(p)
        for i in range(n):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    if not rot:
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            t = (yy / S - cy) / ry
            if -1 <= t <= 1:
                dx = rx * math.sqrt(1 - t * t) * S
                _span(yy, cx * S - dx, cx * S + dx, col)
        return
    a = math.radians(rot)
    pts = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a),
                    cy + x * math.sin(a) + y * math.cos(a)))
    poly(pts, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def rrect(x0, y0, x1, y1, r, col):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(9):
            t = math.radians(a0 + 90 * i / 8)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    poly(pts, col)


def line(p1, p2, w, col):
    d = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    steps = max(2, int(d / max(2.0, w / 2)))
    for i in range(steps + 1):
        t = i / steps
        circle(p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t, w / 2, col)


def stroke(pts, w, col, close=False):
    seq = list(pts) + ([pts[0]] if close else [])
    for a, b in zip(seq, seq[1:]):
        line(a, b, w, col)


def bez(p0, p1, p2, p3, w, col):
    pts = []
    for i in range(33):
        t = i / 32; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    stroke(pts, w, col)


def blob(cx, cy, r, outline=5):
    """One cloud of cushion fluff: inked outline, white body, soft shade."""
    bumps = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.15, 0.7),
             (-0.3, -0.42, 0.62), (0.34, -0.4, 0.66), (0, 0.42, 0.72)]
    for dx, dy, k in bumps:
        circle(cx + dx * r, cy + dy * r, r * k + outline, INK)
    for dx, dy, k in bumps:
        circle(cx + dx * r, cy + dy * r, r * k, FLUFF)
    ellipse(cx + r * 0.25, cy + r * 0.45, r * 0.55, r * 0.3, FLUFF_S)
    circle(cx - r * 0.25, cy - r * 0.3, r * 0.34, FLUFF)


def tuft(cx, cy, r, rot=0):
    """A small flying wisp of fluff."""
    blob(cx, cy, r * 0.72, outline=4)


# ---------------------------------------------------------------- scene
def draw():
    # Room
    poly([(0, 0), (1024, 0), (1024, 1024), (0, 1024)], WALL)
    poly([(0, 800), (1024, 800), (1024, 1024), (0, 1024)], FLOOR)
    for x in range(-200, 1200, 170):                      # floor boards
        line((x, 1024), (x + 90, 800), 5, FLOOR2)
    line((0, 800), (1024, 800), 8, INK)
    ellipse(512, 930, 430, 78, INK)                      # rug
    ellipse(512, 926, 430, 78, RUG)
    ellipse(512, 926, 340, 56, RUG2)
    ellipse(512, 926, 250, 38, RUG)

    # Tilted picture on the wall: something also happened up there.
    cx, cy, a = 150, 165, math.radians(-9)
    def rot(x, y):
        return (cx + x * math.cos(a) - y * math.sin(a),
                cy + x * math.sin(a) + y * math.cos(a))
    poly([rot(-95, -75), rot(95, -75), rot(95, 75), rot(-95, 75)], INK)
    poly([rot(-80, -60), rot(80, -60), rot(80, 60), rot(-80, 60)], CREAM)
    bx, by = rot(0, 0)                                    # a little bone
    line(rot(-38, 12), rot(38, -12), 20, GOLD)
    for dx, dy in ((-46, 2), (-40, 24), (46, -2), (40, -24)):
        px, py = rot(dx, dy); circle(px, py, 15, GOLD)

    # Sofa
    ellipse(512, 852, 440, 46, FLOOR2)                    # shadow
    rrect(128, 322, 896, 668, 70, INK)                    # backrest
    rrect(140, 334, 884, 656, 62, SOFA)
    for x in (388, 636):                                  # back seams
        line((x, 360), (x, 640), 7, SOFA_D)
    for x in (262, 512, 762):                             # buttons
        circle(x, 470, 11, SOFA_D)
    rrect(168, 636, 856, 824, 36, INK)                    # seat base
    rrect(180, 648, 844, 812, 30, SOFA_D)
    # surviving seat cushions, left and right of the crime scene
    for x0, x1 in ((196, 452), (572, 828)):
        rrect(x0, 606, x1, 716, 34, INK)
        rrect(x0 + 9, 615, x1 - 9, 707, 28, SOFA_L)
        line((x0 + 26, 636), (x1 - 26, 636), 6, SOFA)
    for x0, x1 in ((84, 252), (772, 940)):                # arms
        rrect(x0, 486, x1, 800, 56, INK)
        rrect(x0 + 11, 497, x1 - 11, 789, 48, SOFA)
        ellipse((x0 + x1) / 2, 512, (x1 - x0) / 2 - 14, 34, SOFA_L)
    for x in (216, 808):                                  # legs
        poly([(x - 20, 812), (x + 20, 812), (x + 12, 862), (x - 12, 862)], INK)

    # Fluff drifts banked against the arms and spilling to the floor
    for cx, cy, r in ((300, 660, 52), (724, 660, 52), (238, 706, 42),
                      (786, 706, 42), (356, 612, 38), (668, 612, 38)):
        blob(cx, cy, r)
    for cx, cy, r in ((212, 884, 46), (812, 884, 46), (330, 918, 36),
                      (694, 918, 36), (512, 946, 40)):
        blob(cx, cy, r)

    # ---- The defendant -------------------------------------------------
    # tail, thumping innocently against the wreckage
    bez((636, 716), (770, 720), (812, 620), (742, 566), 58, INK)
    bez((636, 716), (770, 720), (812, 620), (742, 566), 44, GOLD)
    bez((700, 690), (776, 664), (792, 606), (742, 566), 20, GOLD_L)
    # haunches
    ellipse(404, 700, 108, 96, INK, -18)
    ellipse(620, 700, 108, 96, INK, 18)
    ellipse(404, 696, 96, 84, GOLD, -18)
    ellipse(620, 696, 96, 84, GOLD, 18)
    ellipse(372, 756, 66, 34, INK)                        # back paws
    ellipse(652, 756, 66, 34, INK)
    ellipse(372, 752, 56, 26, GOLD_L)
    ellipse(652, 752, 56, 26, GOLD_L)
    # The burst cushion: crater walls either side of the dog, jagged
    # torn rim on top, coral lining showing inside the rip.
    for sign in (-1, 1):
        def mx(x, sign=sign):
            return 512 + sign * (x - 512)
        wall = [(446, 640), (410, 562), (376, 630), (336, 566), (304, 640),
                (264, 618), (250, 700), (266, 792), (446, 792)]
        poly([(mx(x), y + 7) for x, y in wall], INK)
        poly([(mx(x), y) for x, y in wall], SOFA_L)
        inner = [(438, 656), (408, 598), (378, 652), (342, 602), (316, 658),
                 (284, 648), (274, 706), (286, 776), (438, 776)]
        poly([(mx(x), y) for x, y in inner], LINING)
        for i in range(4):                                # ripped stitches
            x = 420 - i * 36
            line((mx(x), 700 + i * 4), (mx(x - 18), 690 + i * 4), 6, CREAM)
        blob(mx(296), 700, 24)
    # body, chest out, planted proudly in the crater
    poly([(408, 470), (616, 470), (652, 640), (640, 772), (384, 772),
          (372, 640)], INK)
    poly([(420, 478), (604, 478), (638, 640), (626, 760), (398, 760),
          (386, 640)], GOLD)
    poly([(462, 500), (562, 500), (586, 640), (574, 756), (450, 756),
          (438, 640)], CREAM)                             # chest bib
    for i in range(4):                                    # chest fur zigzag
        y = 560 + i * 46
        stroke([(486, y), (512, y + 22), (538, y)], 7, GOLD_L)
    # front legs, ramrod straight, paws together like a statue
    for x in (446, 520):
        rrect(x, 586, x + 64, 778, 28, INK)
        rrect(x + 8, 594, x + 56, 770, 22, GOLD)
    for x in (478, 552):
        ellipse(x, 782, 44, 26, INK)
        ellipse(x, 778, 36, 19, GOLD_L)
        line((x - 12, 766), (x - 12, 786), 5, GOLD_D)     # toes
        line((x + 12, 766), (x + 12, 786), 5, GOLD_D)

    # ears first, then the head held high
    ellipse(378, 372, 62, 128, INK, 14)
    ellipse(646, 372, 62, 128, INK, -14)
    ellipse(380, 374, 50, 114, GOLD_D, 14)
    ellipse(644, 374, 50, 114, GOLD_D, -14)
    ellipse(512, 356, 158, 146, INK)
    ellipse(512, 352, 146, 134, GOLD)
    ellipse(512, 268, 92, 52, GOLD_L)                     # forehead light
    ellipse(430, 428, 52, 44, GOLD_L)                     # cheeks
    ellipse(594, 428, 52, 44, GOLD_L)
    ellipse(400, 442, 30, 18, PINK)                       # blush of denial
    ellipse(624, 442, 30, 18, PINK)
    # muzzle
    ellipse(512, 436, 86, 62, INK)
    ellipse(512, 432, 76, 53, CREAM)
    ellipse(512, 402, 40, 28, INK)                        # nose
    ellipse(496, 392, 14, 8, (120, 128, 140))
    line((512, 428), (512, 452), 7, INK)
    # the smirk: one corner up, nothing to see here
    bez((512, 452), (486, 472), (452, 470), (440, 452), 8, INK)
    bez((512, 452), (544, 478), (586, 470), (596, 440), 8, INK)
    circle(596, 440, 7, INK)
    # eyes sliding sideways, lids at half-mast: who, me?
    for cx in (446, 578):
        ellipse(cx, 348, 34, 30, INK)
        ellipse(cx, 348, 27, 23, FLUFF)
        circle(cx - 13, 352, 13, INK)                     # pupils look away
        circle(cx - 17, 347, 4, FLUFF)
        poly([(cx - 30, 322), (cx + 30, 322), (cx + 30, 338), (cx - 30, 338)], GOLD)
        bez((cx - 32, 340), (cx - 10, 328), (cx + 14, 328), (cx + 32, 340), 8, INK)
    # brows raised in wounded innocence
    bez((408, 288), (436, 266), (466, 268), (486, 288), 9, GOLD_D)
    bez((538, 300), (564, 292), (592, 294), (616, 304), 9, GOLD_D)

    # Evidence, worn proudly: fluff on the head and stuck to one ear
    blob(512, 196, 40)
    blob(652, 478, 30)

    # Flying fluff + motion arcs: it is still settling
    for cx, cy, r, rot in ((238, 300, 34, -20), (786, 300, 34, 20),
                           (176, 452, 28, 12), (848, 452, 28, -12),
                           (300, 178, 26, 30), (724, 178, 26, -30),
                           (128, 618, 24, 18),
                           (896, 618, 24, -18)):
        tuft(cx, cy, r, rot)
    for cx, cy, r in ((292, 470, 26), (736, 452, 32), (262, 540, 34),
                      (762, 540, 34)):
        blob(cx, cy, r)
    # stray bits on the rug, a trail of not-him
    for cx, cy, r, rot in ((300, 852, 20, 14), (724, 852, 20, -14),
                           (420, 888, 16, 0), (604, 888, 16, 0)):
        tuft(cx, cy, r, rot)


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = r0 + W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
            for c in range(3):
                out[j + c] = (buf[i0 + c] + buf[i0 + 3 + c] +
                              buf[i1 + c] + buf[i1 + 3 + c] + 2) // 4
    return out


def write_png(path, px):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        row = px[y * stride:(y + 1) * stride]
        raw.append(1)
        raw += bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 255
                     for i in range(stride))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    write_png(out, downsample())


if __name__ == "__main__":
    main()
