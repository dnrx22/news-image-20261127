#!/usr/bin/env python3
"""news-image-20261127: one PNG front page summing up 27 Nov 2026 world news.

Stdlib only, fully deterministic: two runs write byte-identical PNG files.
Technique: a hand-rolled PNG encoder (struct + zlib, filter 0 per row),
a pixel canvas with rect/line/circle/triangle helpers, and a hand-drawn
5x7 bitmap font (uppercase only). No network, no clock, no randomness.

Output: entry.png in MAKEFUN_OUTPUT_DIR (or /output), 1024x1024, < 1 MiB.
"""

import hashlib
import os
import struct
import sys
import zlib

W = 1024
H = 1024

PAPER = (250, 244, 230)
INK = (18, 18, 18)
RED = (172, 32, 32)
SKY = (158, 198, 226)
SEA = (46, 110, 158)
DARK = (52, 52, 52)
GREY = (120, 120, 118)
YELLOW = (232, 178, 44)
ORANGE = (224, 106, 32)
WHITE = (255, 255, 255)
CREAM = (238, 228, 205)

# ---------------------------------------------------------------- font 5x7
# Each glyph is 7 rows of 5 characters; '#' is ink, '.' is empty.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "00000", "00100", "01000"),
    ':': ("00000", "00100", "00000", "00000", "00000", "00100", "00000"),
    ';': ("00000", "00100", "00000", "00000", "00000", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '%': ("10001", "10010", "00010", "00100", "01000", "01001", "10001"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '_': ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    '>': ("10000", "01000", "00100", "00010", "00100", "01000", "10000"),
    '<': ("00001", "00010", "00100", "01000", "00100", "00010", "00001"),
    '*': ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        for i in range(0, len(self.px), 3):
            self.px[i] = bg[0]
            self.px[i + 1] = bg[1]
            self.px[i + 2] = bg[2]

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i] = color[0]
                self.px[i + 1] = color[1]
                self.px[i + 2] = color[2]

    def hline(self, x, y, w, color, thick=1):
        self.fill_rect(x, y, w, thick, color)

    def vline(self, x, y, h, color, thick=1):
        self.fill_rect(x, y, thick, h, color)

    def line(self, x0, y0, x1, y1, color, thick=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.fill_rect(x - thick // 2, y - thick // 2, thick, thick, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def fill_circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, color)

    def circle(self, cx, cy, r, color, thick=2):
        for a in range(0, 360):
            import math
            x = int(cx + r * math.cos(math.radians(a)))
            y = int(cy + r * math.sin(math.radians(a)))
            self.fill_rect(x, y, thick, thick, color)

    def fill_triangle(self, p1, p2, p3, color):
        xs = [p1[0], p2[0], p3[0]]
        ys = [p1[1], p2[1], p3[1]]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        d = (p2[1] - p3[1]) * (p1[0] - p3[0]) + (p3[0] - p2[0]) * (p1[1] - p3[1])
        if d == 0:
            return
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                a = ((p2[1] - p3[1]) * (xx - p3[0]) + (p3[0] - p2[0]) * (yy - p3[1])) / d
                b = ((p3[1] - p1[1]) * (xx - p3[0]) + (p1[0] - p3[0]) * (yy - p3[1])) / d
                c = 1 - a - b
                if a >= 0 and b >= 0 and c >= 0:
                    self.set(xx, yy, color)


# ---------------------------------------------------------------- text
def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, color, align="left"):
    text = text.upper()
    if align == "center":
        x = x - text_width(text, scale) // 2
    elif align == "right":
        x = x - text_width(text, scale)
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT['?'])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == '1':
                    cv.fill_rect(cx + col * scale, y + row * scale,
                                 scale, scale, color)
        cx += 6 * scale
    return cx


def wrap_lines(text, scale, max_width):
    """Greedy word wrap; returns a list of lines fitting max_width px."""
    words = text.split(" ")
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_block(cv, x, y, text, scale, color, max_width, align="left",
               line_gap=6):
    lines = wrap_lines(text, scale, max_width)
    for line in lines:
        if align == "center":
            draw_text(cv, x + max_width // 2, y, line, scale, color,
                      align="center")
        elif align == "right":
            draw_text(cv, x + max_width, y, line, scale, color,
                      align="right")
        else:
            draw_text(cv, x, y, line, scale, color)
        y += 7 * scale + line_gap
    return y


# ---------------------------------------------------------------- PNG out
def write_png(path, cv):
    raw = bytearray()
    stride = cv.w * 3
    for yy in range(cv.h):
        raw.append(0)
        start = yy * stride
        raw += cv.px[start:start + stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- pictures
def draw_drone_scene(cv, x, y, w, h):
    """Main illustration: drone over the Gulf, blast, harbour skyline."""
    cv.fill_rect(x, y, w, h, SKY)
    cv.fill_circle(x + w - 110, y + 42, 30, YELLOW)
    cv.fill_circle(x + w - 110, y + 42, 22, (240, 200, 90))
    # distant clouds
    for cx, cy, r in ((x + 90, y + 34, 22), (x + 120, y + 30, 26),
                      (x + 150, y + 36, 20), (x + 620, y + 26, 18),
                      (x + 650, y + 22, 22)):
        cv.fill_circle(cx, cy, r, WHITE)
    # sea at the bottom
    cv.fill_rect(x, y + h - 46, w, 46, SEA)
    for sx in range(x + 8, x + w - 8, 46):
        cv.hline(sx, y + h - 30, 28, (120, 180, 210), 3)
        cv.hline(sx + 12, y + h - 16, 28, (120, 180, 210), 3)
    # harbour skyline
    base = y + h - 46
    for bx, bw, bh in ((x + 18, 52, 58), (x + 82, 40, 84), (x + 134, 62, 48),
                       (x + 208, 44, 70), (x + 700, 56, 62), (x + 768, 44, 88),
                       (x + 824, 58, 54), (x + 894, 46, 74)):
        cv.fill_rect(bx, base - bh, bw, bh, DARK)
        for wy in range(base - bh + 8, base - 6, 14):
            for wx in range(bx + 7, bx + bw - 7, 14):
                cv.fill_rect(wx, wy, 5, 6, YELLOW)
    # explosion burst over the skyline, centre-right
    ex, ey = x + 560, y + 78
    for r, col in ((46, ORANGE), (34, YELLOW), (20, (255, 236, 160))):
        cv.fill_circle(ex, ey, r, col)
    for k in range(12):
        import math
        ang = math.radians(k * 30)
        x1 = int(ex + 44 * math.cos(ang))
        y1 = int(ey + 44 * math.sin(ang))
        x2 = int(ex + 66 * math.cos(ang))
        y2 = int(ey + 66 * math.sin(ang))
        cv.line(x1, y1, x2, y2, ORANGE, 5)
    # smoke
    for cx, cy, r in ((ex - 66, ey - 34, 16), (ex - 84, ey - 14, 20),
                      (ex - 58, ey + 6, 14)):
        cv.fill_circle(cx, cy, r, GREY)
    # drone, upper left
    dx, dy = x + 300, y + 52
    cv.fill_rect(dx - 34, dy - 8, 68, 16, INK)
    cv.fill_rect(dx - 8, dy - 4, 16, 22, INK)
    for ox in (-40, 40):
        cv.fill_rect(dx + ox - 16, dy - 12, 32, 5, INK)
        cv.fill_circle(dx + ox, dy - 12, 4, DARK)
    cv.fill_circle(dx - 8, dy + 2, 3, RED)
    cv.fill_circle(dx + 8, dy + 2, 3, RED)
    # dotted flight path from drone to blast
    for t in range(0, 11):
        px = dx + 40 + int((ex - 60 - (dx + 40)) * t / 10)
        py = dy + 6 + int((ey - 10 - (dy + 6)) * t / 10)
        cv.fill_circle(px, py, 2, RED)


def draw_storm_scene(cv, x, y, w, h):
    """Storm cloud, rain, lightning and a small plane."""
    cv.fill_rect(x, y, w, h, (196, 208, 220))
    for cx, cy, r in ((x + 60, y + 34, 26), (x + 96, y + 26, 32),
                      (x + 132, y + 36, 24), (x + 108, y + 46, 28)):
        cv.fill_circle(cx, cy, r, (88, 92, 100))
    for cx, cy, r in ((x + 330, y + 30, 20), (x + 360, y + 26, 24),
                      (x + 388, y + 34, 18)):
        cv.fill_circle(cx, cy, r, (120, 124, 132))
    # rain
    for rx in range(x + 30, x + w - 10, 26):
        cv.line(rx, y + 62, rx - 8, y + 92, (60, 110, 180), 3)
    # lightning bolt
    bx = x + 215
    cv.fill_triangle((bx, y + 56), (bx + 18, y + 56), (bx + 6, y + 84), YELLOW)
    cv.fill_triangle((bx + 10, y + 78), (bx + 22, y + 78), (bx + 2, y + 108), YELLOW)
    # little plane
    px, py = x + 330, y + 84
    cv.fill_triangle((px, py), (px + 62, py + 8), (px, py + 16), INK)
    cv.fill_triangle((px + 18, py), (px + 30, py - 14), (px + 38, py), INK)
    cv.fill_triangle((px + 18, py + 16), (px + 30, py + 30), (px + 38, py + 16), INK)


def draw_chess_scene(cv, x, y, w, h):
    """8x8 board with two kings facing off."""
    sq = 15
    bx = x + (w - 8 * sq) // 2
    by = y + 4
    for r in range(8):
        for c in range(8):
            col = WHITE if (r + c) % 2 == 0 else INK
            cv.fill_rect(bx + c * sq, by + r * sq, sq, sq, col)
    cv.fill_rect(bx - 3, by - 3, 8 * sq + 6, 8 * sq + 6, INK)  # frame edge
    for r in range(8):
        for c in range(8):
            col = WHITE if (r + c) % 2 == 0 else INK
            cv.fill_rect(bx + c * sq, by + r * sq, sq, sq, col)
    # white king on a light square: dark base so it reads clearly
    kx, ky = bx + 2 * sq, by + 1 * sq
    cv.fill_rect(kx - 1, ky - 1, 17, 17, INK)
    cv.fill_rect(kx, ky, 15, 15, WHITE)
    cv.fill_circle(kx + 7, ky + 4, 6, WHITE)
    cv.fill_rect(kx + 2, ky + 8, 10, 6, WHITE)
    cv.fill_rect(kx + 1, ky + 7, 12, 2, WHITE)
    cv.fill_rect(kx + 6, ky - 3, 3, 5, WHITE)
    # black king on a dark square: light base so it reads clearly
    kx2, ky2 = bx + 5 * sq, by + 6 * sq
    cv.fill_rect(kx2 - 1, ky2 - 1, 17, 17, WHITE)
    cv.fill_rect(kx2, ky2, 15, 15, INK)
    cv.fill_circle(kx2 + 7, ky2 + 4, 6, INK)
    cv.fill_rect(kx2 + 2, ky2 + 8, 10, 6, INK)
    cv.fill_rect(kx2 + 1, ky2 + 7, 12, 2, INK)
    cv.fill_rect(kx2 + 6, ky2 - 3, 3, 5, INK)
    # small pawns
    for px, py, col in ((bx + 4 * sq + 4, by + 2 * sq + 4, WHITE),
                        (bx + 3 * sq + 4, by + 5 * sq + 4, INK)):
        cv.fill_circle(px + 3, py, 4, col)
        cv.fill_rect(px, py + 4, 6, 5, col)


def draw_tanker_scene(cv, x, y, w, h):
    """Capsized diesel tanker in the sea off Ibiza."""
    cv.fill_rect(x, y, w, h, SKY)
    cv.fill_circle(x + w - 34, y + 22, 16, YELLOW)
    cv.fill_rect(x, y + h - 52, w, 52, SEA)
    for sx in range(x + 6, x + w - 6, 34):
        cv.hline(sx, y + h - 34, 20, (120, 180, 210), 3)
        cv.hline(sx + 10, y + h - 18, 20, (120, 180, 210), 3)
    # capsized hull: dark trapezoid leaning into the sea
    hx, hy = x + 30, y + h - 52
    cv.fill_triangle((hx, hy), (hx + 150, hy), (hx + 128, hy - 34), (40, 40, 40))
    cv.fill_rect(hx + 8, hy - 40, 112, 8, (40, 40, 40))
    cv.fill_rect(hx + 96, hy - 52, 10, 14, RED)
    # smoke plume, kept low inside the picture so it never climbs
    # into the stories above the tanker row
    for cx, cy, r in ((hx + 128, hy - 22, 8), (hx + 142, hy - 28, 9)):
        cv.fill_circle(cx, cy, r, GREY)
    # lifebuoy floating
    cv.circle(x + w - 52, y + h - 26, 14, (255, 255, 255), 4)
    cv.circle(x + w - 52, y + h - 26, 14, RED, 2)


# ---------------------------------------------------------------- page
def build():
    cv = Canvas(W, H, PAPER)
    # outer frame
    cv.fill_rect(0, 0, W, 6, INK)
    cv.fill_rect(0, H - 6, W, 6, INK)
    cv.fill_rect(0, 0, 6, H, INK)
    cv.fill_rect(W - 6, 0, 6, H, INK)
    mx = 28  # margin
    cw = W - 2 * mx  # 968

    # masthead
    draw_text(cv, W // 2, 26, "THE WORLD", 13, INK, align="center")
    cv.hline(mx, 128, cw, INK, 4)
    cv.hline(mx, 136, cw, INK, 2)
    # dateline bar
    draw_text(cv, mx, 148, "VOL. CXXXI - NO. 331", 2, INK)
    draw_text(cv, W // 2, 148, "FRIDAY 27 NOVEMBER 2026", 3, INK,
              align="center")
    draw_text(cv, W - mx, 148, "WORLD EDITION", 2, INK, align="right")
    cv.hline(mx, 176, cw, INK, 4)

    # main headline, three centred lines
    hy = 192
    draw_text(cv, W // 2, hy, "TWO ITALIANS KILLED", 5, RED, align="center")
    draw_text(cv, W // 2, hy + 46, "IN IRAN DRONE STRIKE", 5, INK,
              align="center")
    draw_text(cv, W // 2, hy + 92, "ON KUWAIT", 5, INK, align="center")
    # subhead
    draw_text(cv, W // 2, hy + 138,
              "TEHRAN DENIES RESPONSIBILITY AS TENSIONS RISE IN THE GULF",
              2, INK, align="center")
    cv.hline(mx, 352, cw, INK, 2)

    # main illustration + caption
    draw_drone_scene(cv, mx, 362, cw, 196)
    draw_text(cv, W // 2, 566,
              "A DRONE OVER THE GULF: THE ATTACK THAT KILLED TWO ITALIANS",
              2, DARK, align="center")
    cv.hline(mx, 592, cw, INK, 3)

    # two secondary stories, side by side
    col_w = (cw - 24) // 2
    y0 = 608
    # left: Thanksgiving storm
    draw_block(cv, mx, y0, "THANKSGIVING STORM HALTS MACY'S PARADE", 3,
               INK, col_w)
    draw_storm_scene(cv, mx, y0 + 62, col_w, 118)
    draw_block(cv, mx, y0 + 188,
               "500,000 HOMES WITHOUT POWER AS 80 MILLION TRAVEL", 2,
               INK, col_w)
    # right: world chess
    rx = mx + col_w + 24
    draw_block(cv, rx, y0, "GUKESH AND SINDAROV DRAW MARATHON GAME 3", 3,
               INK, col_w)
    draw_chess_scene(cv, rx, y0 + 62, col_w, 118)
    draw_block(cv, rx, y0 + 188,
               "WORLD CHESS TITLE GAME ENDS IN A LONG DRAW", 2, INK, col_w)
    cv.vline(mx + col_w + 12, y0, 232, INK, 2)
    cv.hline(mx, 852, cw, INK, 3)

    # tanker row
    ty = 856
    draw_tanker_scene(cv, mx, ty, 220, 84)
    draw_block(cv, mx + 236, ty, "TANKER CAPSIZES OFF IBIZA, ONE DEAD", 3,
               INK, cw - 236)
    draw_block(cv, mx + 236, ty + 34,
               "A DIESEL TANKER OVERTURNED IN THE SEA NEAR IBIZA",
               2, INK, cw - 236)
    cv.hline(mx, 944, cw, INK, 4)

    # bottom strip: the rest of the day's news
    draw_text(cv, mx, 952, "ALSO TODAY:", 2, RED)
    draw_block(cv, mx, 970,
               "HAMAS WEIGHS REPLY AFTER ISRAEL KILLS 10 IN GAZA - UK NET"
               " MIGRATION LOWEST SINCE 1997 - DEPARDIEU TO FACE 2018 RAPE"
               " TRIAL - TRUMP CALLS GDP FIGURES FAKE AS GROWTH HITS 4.3% -"
               " 300 RUSSIAN TROOPS KILLED IN MALI",
               2, INK, cw, line_gap=2)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    cv = build()
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, cv)
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print("entry.png: %d bytes, sha256: %s, 1024x1024" % (size, digest))
    if size >= 1024 * 1024:
        print("ERROR: entry.png over 1 MiB", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
