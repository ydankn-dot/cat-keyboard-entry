#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Draws one 1024x1024 cartoon frame with a tiny stdlib rasterizer:
an orange tabby sits on a keyboard, one paw still planted on the
keys, the other raised in denial, halo askew, while the monitor
behind it glows with gibberish already SENT to the boss.
Deterministic: no clock, no network, no randomness; stdlib only.
"""
import os
import struct
import zlib

SS = 2                      # supersample factor for smooth edges
W = 1024 * SS
H = 1024 * SS

# palette
INK    = (0x33, 0x1F, 0x12)
WALL   = (0x17, 0x3E, 0x4E)
WALL2  = (0x1D, 0x4C, 0x5E)
GLOW   = (0xF7, 0xD7, 0x74)
BEZEL  = (0x22, 0x26, 0x2E)
SCREEN = (0xC4, 0xF0, 0xFF)
SCREEN2= (0x9F, 0xE2, 0xFF)
NAVY   = (0x16, 0x2B, 0x4A)
RED    = (0xE5, 0x39, 0x35)
ORANGE = (0xF5, 0x9A, 0x3C)
ORANGE_D = (0xD9, 0x6F, 0x1E)
CREAM  = (0xFF, 0xF1, 0xDC)
PINK   = (0xF4, 0x9A, 0xC1)
PINK_D = (0xE5, 0x6B, 0x9E)
WHITE  = (0xFF, 0xFF, 0xFF)
KB     = (0x2B, 0x2F, 0x3A)
KEY    = (0xF4, 0xEF, 0xE6)
KEY_SH = (0xC9, 0xC2, 0xB2)
TEAL   = (0x2E, 0xC4, 0xB6)
CORAL  = (0xFF, 0x6B, 0x6B)
YELLOW = (0xFF, 0xD1, 0x66)
DESK   = (0x8A, 0x5A, 0x33)
DESK_D = (0x6E, 0x45, 0x24)
GREEN  = (0x35, 0xC7, 0x59)

buf = bytearray(W * H * 3)


def _span(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
    for yy in range(y, y + h):
        _span(yy, x, x + w - 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * (1 - t * t) ** 0.5
        _span(yy, int(cx - dx), int(cx + dx), c)


def oellipse(cx, cy, rx, ry, c, ow=9):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, c)


def polygon(pts, c):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(p)):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), c)


def opolygon(pts, c, ow=9):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = (dx * dx + dy * dy) ** 0.5 or 1
        big.append((x + dx / d * ow, y + dy / d * ow))
    polygon(big, INK)
    polygon(pts, c)


def rrect(x, y, w, h, r, c):
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, c)


def orrect(x, y, w, h, r, c, ow=8):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
    rrect(x, y, w, h, r, c)


def capsule(x1, y1, x2, y2, w, c):
    """Thick round-capped line."""
    r = w / 2
    x_lo, x_hi = min(x1, x2) - r, max(x1, x2) + r
    y_lo, y_hi = min(y1, y2) - r, max(y1, y2) + r
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1
    for yy in range(int(y_lo * SS), int(y_hi * SS) + 1):
        py = yy / SS
        # solve span by sampling the row coarsely then refining edges
        row = []
        steps = max(2, int((x_hi - x_lo) * SS))
        run = None
        for s in range(steps + 1):
            px = x_lo + (x_hi - x_lo) * s / steps
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
            ddx, ddy = px - (x1 + t * dx), py - (y1 + t * dy)
            inside = ddx * ddx + ddy * ddy <= r * r
            if inside and run is None:
                run = px
            if not inside and run is not None:
                row.append((run, px)); run = None
        if run is not None:
            row.append((run, x_hi))
        for a, b in row:
            _span(yy, int(a * SS), int(b * SS), c)


def ocapsule(x1, y1, x2, y2, w, c, ow=16):
    capsule(x1, y1, x2, y2, w + ow, INK)
    capsule(x1, y1, x2, y2, w, c)


def polyline(pts, w, c):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c)


# 5x7 bitmap font for the letters this frame needs
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': "#####/..#../..#../..#../..#../..#../#####",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    ';': "..#../..#../...../...../..#../..#../.#...",
    ':': "...../..#../..#../...../..#../..#../.....",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    '?': ".###./#...#/....#/...#./..#../...../..#..",
    "'": "..#../..#../.#.../...../...../...../.....",
    ' ': "...../...../...../...../...../...../.....",
}


def text(x, y, s, size, c, bold=True, align='left'):
    """size = pixel height of one glyph cell row unit (glyph is 7 units)."""
    u = size / 7.0
    w = len(s) * 6 * u - u
    if align == 'center':
        x -= w / 2
    elif align == 'right':
        x -= w
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '#':
                    rect(x + gx * u, y + gy * u, u + (u * 0.45 if bold else 0),
                         u + (u * 0.45 if bold else 0), c)
        x += 6 * u
    return w


def draw():
    # ---- room: wall + desk ----
    rect(0, 0, 1024, 1024, WALL)
    rect(0, 0, 1024, 300, WALL2)
    ellipse(512, 470, 560, 470, (0x24, 0x5A, 0x6E))      # spotlight wash
    rect(0, 838, 1024, 186, DESK)
    rect(0, 838, 1024, 14, DESK_D)

    # ---- monitor with the gibberish it typed ----
    orrect(64, 40, 896, 512, 34, BEZEL, ow=7)
    rrect(98, 74, 828, 444, 20, SCREEN)
    rect(98, 74, 828, 64, SCREEN2)                        # title bar
    for i, c in enumerate((CORAL, YELLOW, GREEN)):
        ellipse(140 + i * 52, 106, 17, 17, c)
    text(918, 84, "TO: BOSS", 46, NAVY, align='right')
    text(118, 166, "ASDFGHJKL;;;", 54, NAVY)
    text(632, 246, "QQWW!!", 50, NAVY)
    text(112, 336, ";;ZXCV;;", 46, (0x3D, 0x5A, 0x80))
    text(700, 438, "!!!!", 52, (0x3D, 0x5A, 0x80))
    # SENT stamp: the twist -- it already went out
    orrect(702, 322, 216, 84, 10, WHITE, ow=0)
    for i in range(3):
        rrect(702, 322, 216, 84, 10, WHITE)
    rect(702, 322, 216, 10, RED); rect(702, 396, 216, 10, RED)
    rect(702, 322, 10, 84, RED); rect(908, 322, 10, 84, RED)
    text(810, 340, "SENT!", 46, RED, align='center')

    # ---- halo, knocked askew: innocence, allegedly ----
    ellipse(505, 146, 104, 30, YELLOW)
    ellipse(505, 146, 76, 17, SCREEN)

    # ---- cat body sitting on the keyboard ----
    # tail curls out right and lands on the ENTER key (drawn first, behind)
    polyline([(575, 760), (720, 800), (845, 790), (905, 745)], 54, INK)
    polyline([(575, 760), (720, 800), (845, 790), (905, 745)], 38, ORANGE)
    for tx, ty in ((760, 798), (830, 788)):
        capsule(tx, ty - 18, tx + 6, ty + 18, 13, ORANGE_D)
    oellipse(405, 725, 225, 185, ORANGE)                  # body
    ellipse(405, 760, 128, 128, CREAM)                    # belly
    oellipse(215, 815, 105, 78, ORANGE)                   # haunches
    oellipse(600, 815, 105, 78, ORANGE)
    for sx in (300, 405, 510):                            # body stripes
        capsule(sx, 600, sx, 648, 15, ORANGE_D)

    # raised paw: the universal "stop, wasn't me"
    ocapsule(255, 665, 150, 548, 84, ORANGE)
    oellipse(128, 502, 66, 76, ORANGE)
    ellipse(128, 528, 34, 28, PINK)                       # main pad
    for tx, ty in ((84, 460), (116, 444), (150, 444), (178, 464)):
        ellipse(tx, ty, 15, 19, PINK)                     # toe beans

    # ---- head: huge, caught, denying everything ----
    opolygon([(228, 330), (258, 158), (392, 252)], ORANGE)   # ears
    opolygon([(582, 330), (552, 158), (418, 252)], ORANGE)
    polygon([(262, 300), (278, 205), (352, 258)], PINK)
    polygon([(548, 300), (532, 205), (458, 258)], PINK)
    oellipse(405, 448, 242, 222, ORANGE)                  # head
    for sx in (340, 405, 470):                            # forehead stripes
        capsule(sx, 248, sx, 302, 17, ORANGE_D)
    capsule(190, 470, 238, 486, 14, ORANGE_D)             # cheek stripes
    capsule(620, 470, 572, 486, 14, ORANGE_D)
    ellipse(405, 565, 150, 102, CREAM)                    # muzzle
    # eyes: enormous, pupils slid sideways -- never seen a keyboard
    oellipse(312, 440, 62, 76, WHITE, ow=7)
    oellipse(498, 440, 62, 76, WHITE, ow=7)
    ellipse(282, 418, 27, 36, INK)
    ellipse(468, 418, 27, 36, INK)
    ellipse(272, 404, 10, 13, WHITE)
    ellipse(458, 404, 10, 13, WHITE)
    # raised innocent brows
    polyline([(258, 338), (312, 318), (364, 336)], 15, INK)
    polyline([(446, 336), (498, 318), (552, 338)], 15, INK)
    # nose + tiny shocked "o" mouth
    opolygon([(378, 522), (432, 522), (405, 552)], PINK_D, ow=6)
    oellipse(405, 598, 26, 32, (0x7A, 0x2E, 0x2E), ow=6)
    ellipse(405, 612, 15, 13, PINK)
    ellipse(238, 545, 42, 24, (0xF7, 0xB2, 0x8A))         # blush
    ellipse(572, 545, 42, 24, (0xF7, 0xB2, 0x8A))
    for sx, sy, ex, ey in ((255, 535, 118, 508), (252, 568, 122, 572),
                           (555, 535, 692, 508), (558, 568, 688, 572)):
        capsule(sx, sy, ex, ey, 7, INK)                   # whiskers
    # sweat drop of the guilty
    opolygon([(664, 268), (636, 326), (692, 326)], SCREEN2, ow=6)
    ellipse(664, 322, 28, 24, SCREEN2)

    # ---- keyboard in the foreground ----
    opolygon([(28, 1024), (118, 768), (906, 768), (996, 1024)], KB, ow=7)
    rows = [(788, 54, 96), (856, 62, 104), (932, 72, 114)]
    accents = {(0, 8): CORAL, (1, 0): TEAL, (2, 7): YELLOW}
    for ri, (ry, rh, kw) in enumerate(rows):
        x = 512 - (8 * kw + 7 * 14) / 2 + (ri - 1) * 18
        for ki in range(8):
            c = accents.get((ri, ki), KEY)
            rrect(x, ry + 6, kw, rh, 12, KEY_SH)
            rrect(x, ry, kw, rh, 12, c)
            x += kw + 14
    for _i, _ch in enumerate("ZXCVBNM"):
        text(82 + _i * 128, 952, _ch, 36, NAVY, align="center")
    # ENTER key under the tail tip
    rrect(824, 786, 132, 56, 12, KEY_SH)
    rrect(824, 780, 132, 56, 12, CORAL)
    text(890, 796, "ENTER", 26, WHITE, align='center')

    oellipse(212, 818, 88, 44, ORANGE)                    # foot on the keys
    for tx in (168, 212, 256):
        capsule(tx, 788, tx, 822, 8, INK)
    ellipse(212, 832, 46, 22, CREAM)

    # arm + paw still planted on the keys, mid-crime
    ocapsule(545, 700, 700, 845, 92, ORANGE)
    for tx, ty in ((610, 758), (650, 800)):
        capsule(tx, ty - 20, tx + 14, ty + 16, 14, ORANGE_D)
    oellipse(712, 880, 104, 76, ORANGE)
    for tx in (650, 698, 746, 788):                       # toe separations
        capsule(tx, 828, tx - 4, 876, 9, INK)
    ellipse(712, 902, 58, 34, CREAM)
    # keys popping off from the impact
    for kx, ky, ch, c in ((612, 742, "!", YELLOW), (838, 700, "?", TEAL),
                           (560, 668, "X", KEY)):
        opolygon([(kx - 34, ky - 30), (kx + 34, ky - 38),
                  (kx + 40, ky + 32), (kx - 28, ky + 38)], c, ow=6)
        text(kx, ky - 24, ch, 48, NAVY, align='center')
    for mx, my in ((585, 800), (875, 800), (730, 770)):   # impact marks
        capsule(mx - 26, my, mx - 48, my - 16, 9, YELLOW)
        capsule(mx + 26, my, mx + 48, my - 16, 9, YELLOW)

    # ---- speech bubble: the denial itself ----
    opolygon([(320, 158), (372, 238), (400, 150)], WHITE, ow=7)
    orrect(18, 20, 472, 148, 46, WHITE, ow=8)
    text(254, 36, "IT WASN'T", 54, NAVY, align='center')
    text(254, 106, "ME!", 52, RED, align='center')


def encode_png(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    # downsample SSxSS -> 1024x1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            i = (y * 1024 + x) * 3
            for ch in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + ch
                    for dx in range(SS):
                        s += buf[base + dx * 3]
                out[i + ch] = s // (SS * SS)
    png = encode_png(out, 1024, 1024)
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
