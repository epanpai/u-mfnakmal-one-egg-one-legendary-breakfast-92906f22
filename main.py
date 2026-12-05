#!/usr/bin/env python3
"""Entry program for make.fun u-mfnakmal-one-egg-one-legendary-breakfast-92906f22.

"Egg-in-a-Hole - One Egg, One Legend": one sunny-side-up egg fried
inside a round hole cut from a slice of golden sourdough toast, yolk
intact and glossy, with crispy bacon, avocado fan, cherry-tomato
halves and chives on a white ceramic plate - every ingredient plain
kitchen stock. The program renders the photograph procedurally,
pixel by pixel, and writes it to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png): PNG, 1024x1024, at most 1 MiB.

Standard library only. No network, no files read except this source.
Fully deterministic: a fixed seed drives every speckle, so two runs
write identical bytes.
"""
import hashlib
import math
import os
import random
import struct
import sys
import zlib

W, H = 1024, 1024
MAX_BYTES = 1048576
OUT_NAME = "entry.png"
SEED = 20261206

# ---------------------------------------------------------------- buffer
buf = bytearray(W * H * 3)
_row = [i * W * 3 for i in range(H)]


def _px(o, r, g, b):
    buf[o] = r
    buf[o + 1] = g
    buf[o + 2] = b


def hspan(y, x0, x1, rgb):
    """Solid horizontal span, clipped. Fast path via slice assignment."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    n = x1 - x0 + 1
    o = _row[y] + x0 * 3
    buf[o:o + n * 3] = bytes(rgb) * n


def _lerp(a, b, t):
    return a + (b - a) * t


def _mix(c1, c2, t):
    return (int(_lerp(c1[0], c2[0], t)),
            int(_lerp(c1[1], c2[1], t)),
            int(_lerp(c1[2], c2[2], t)))


def hgrad(y, x0, x1, c_left, c_right):
    """Horizontal linear-gradient span."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    span = x1 - x0
    o = _row[y] + x0 * 3
    if span == 0:
        _px(o, *c_left)
        return
    for i in range(span + 1):
        t = i / span
        _px(o + i * 3, int(_lerp(c_left[0], c_right[0], t)),
            int(_lerp(c_left[1], c_right[1], t)),
            int(_lerp(c_left[2], c_right[2], t)))


def ellipse(cx, cy, rx, ry, rgb):
    """Solid filled ellipse (axis-aligned)."""
    rx = abs(rx)
    ry = abs(ry)
    if rx < 0.5 or ry < 0.5:
        return
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        hspan(y, cx - dx, cx + dx, rgb)


def radial_disc(cx, cy, r, stops, steps=16):
    """Disc shaded by concentric ellipses: stops = [(pos, rgb), ...]
    pos 0.0 = centre, 1.0 = edge. Cheap smooth radial gradient."""
    stops = sorted(stops)
    prev = None
    for i in range(steps, -1, -1):
        t = i / steps
        # colour at radius fraction t
        c = stops[-1][1]
        for j in range(len(stops) - 1):
            p0, c0 = stops[j]
            p1, c1 = stops[j + 1]
            if p0 <= t <= p1:
                f = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
                c = _mix(c0, c1, f)
                break
        else:
            if t < stops[0][0]:
                c = stops[0][1]
        if prev is None or c != prev:
            ellipse(cx, cy, r * t, r * t, c)
            prev = c


def soft_ellipse(cx, cy, rx, ry, rgb, steps=10):
    """Ellipse fading to transparent at the edge, drawn as concentric
    ellipses blended toward the colour already in the buffer. The
    caller picks rgb as the *shadow* colour; blending is against a
    fixed reference background colour supplied via _blend_bg."""
    for i in range(steps, 0, -1):
        t = i / steps
        a = 1.0 - t  # 0 at edge, ~1 at centre
        c = _mix(_blend_bg, rgb, a * _soft_alpha)
        ellipse(cx, cy, rx * t, ry * t, c)


_blend_bg = (120, 80, 45)
_soft_alpha = 0.35


def poly(points, rgb):
    """Scanline fill of a simple polygon (list of (x, y))."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, y0p = points[i]
            x1, y1p = points[(i + 1) % n]
            if (y0p <= y < y1p) or (y1p <= y < y0p):
                t = (y - y0p) / (y1p - y0p)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hspan(y, xs[i], xs[i + 1], rgb)


def disc(x, y, r, rgb):
    ellipse(x, y, r, r, rgb)


def band(points, half_width, rgb):
    """Filled band along a polyline (offset by the local normal)."""
    left, right = [], []
    n = len(points)
    for i, (x, y) in enumerate(points):
        x0, y0 = points[max(0, i - 1)]
        x1, y1 = points[min(n - 1, i + 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * half_width, dx / ln * half_width
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    poly(left + right[::-1], rgb)


def contact_shadow(cx, cy, rx, ry, alpha=0.28):
    """Soft grounding shadow on the plate (blends toward plate white)."""
    global _blend_bg, _soft_alpha
    _blend_bg = (244, 242, 238)
    _soft_alpha = alpha
    soft_ellipse(cx + 6, cy + 9, rx, ry, (60, 50, 40), steps=8)



def speckle(rng, cx, cy, rx, ry, count, colors, rmin=1, rmax=3):
    """Deterministic dots inside an ellipse, for food texture."""
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        d = math.sqrt(rng.uniform(0, 1))
        x = cx + math.cos(a) * rx * d
        y = cy + math.sin(a) * ry * d
        disc(x, y, rng.uniform(rmin, rmax), rng.choice(colors))


def line_pts(x0, y0, x1, y1, width, rgb):
    """Thick line as a chain of discs (simple, deterministic)."""
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / (width * 0.5)) + 1)
    for i in range(steps + 1):
        t = i / steps
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, rgb)


def rot(x, y, cx, cy, ang):
    c, s = math.cos(ang), math.sin(ang)
    dx, dy = x - cx, y - cy
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


# ---------------------------------------------------------------- scene
rng = random.Random(SEED)

# Palette
WOOD_TOP = (96, 58, 32)
WOOD_BOT = (146, 96, 52)
WOOD_DARK = (74, 44, 24)
NAPKIN = (238, 228, 205)
NAPKIN_SHADE = (214, 200, 172)
PLATE = (250, 248, 244)
PLATE_RIM = (226, 222, 214)
PLATE_SHADE = (214, 209, 200)
SHADOW = (52, 30, 16)


def table():
    """Warm wooden table: vertical gradient, plank seams, grain."""
    for y in range(H):
        t = y / (H - 1)
        c = _mix(WOOD_TOP, WOOD_BOT, t ** 1.15)
        hspan(y, 0, W - 1, c)
    # plank seams (horizontal, faint)
    for y in (212, 470, 728, 930):
        hspan(y, 0, W - 1, WOOD_DARK)
        hspan(y + 1, 0, W - 1, _mix(WOOD_DARK, WOOD_BOT, 0.45))
    # grain: a few soft wavy streaks, darker and lighter, never uniform
    for _ in range(22):
        y0 = rng.uniform(0, H)
        amp = rng.uniform(4, 12)
        ph = rng.uniform(0, math.tau)
        dark = rng.random() < 0.6
        col = _mix(WOOD_TOP, (52, 30, 14), 0.35) if dark else \
            _mix(WOOD_BOT, (186, 142, 94), 0.35)
        x = 0
        while x < W:
            seg = rng.uniform(40, 130)
            x1 = min(W, x + seg)
            y1 = y0 + math.sin(x / 190.0 + ph) * amp
            line_pts(x, y0 + math.sin(x / 190.0 + ph) * amp,
                     x1, y1, rng.uniform(1.5, 3.5), col)
            x = x1


def napkin():
    """Cream linen napkin, bottom-right corner, slight rotation."""
    cx, cy, ang = 830, 880, math.radians(-14)
    pts = [rot(x, y, cx, cy, ang) for (x, y) in
           [(640, 790), (1010, 790), (1010, 1010), (640, 1010)]]
    poly(pts, NAPKIN)
    # fold shadow along the top edge
    p0, p1 = pts[0], pts[1]
    line_pts(p0[0], p0[1] + 4, p1[0], p1[1] + 4, 7, NAPKIN_SHADE)
    # weave: a few faint lines, barely there
    for i in range(7):
        t = 0.08 + i * 0.13
        ax = _lerp(pts[0][0], pts[1][0], t)
        ay = _lerp(pts[0][1], pts[1][1], t)
        bx = _lerp(pts[3][0], pts[2][0], t)
        by = _lerp(pts[3][1], pts[2][1], t)
        line_pts(ax, ay, bx, by, 1.2,
                 _mix(NAPKIN, NAPKIN_SHADE, 0.5))


def fork():
    """Simple steel fork on the left, tines up, clear of the plate."""
    base_x, top_y = 82, 300
    # handle
    poly([(base_x - 13, 700), (base_x + 13, 700),
          (base_x + 9, 430), (base_x - 9, 430)], (178, 182, 186))
    # neck widening into the head
    poly([(base_x - 9, 440), (base_x + 9, 440),
          (base_x + 26, 380), (base_x - 26, 380)], (190, 194, 198))
    # four tines
    for i in range(4):
        tx = base_x - 21 + i * 14
        poly([(tx - 5, 382), (tx + 5, 382),
              (tx + 3, top_y), (tx - 3, top_y)], (196, 200, 204))


def plate(cx=512, cy=480, rx=405, ry=330):
    """White ceramic plate with rim, soft drop shadow on the table."""
    global _blend_bg, _soft_alpha
    _blend_bg = (128, 84, 46)
    _soft_alpha = 0.4
    soft_ellipse(cx + 16, cy + 26, rx + 6, ry + 6, (30, 16, 8), steps=12)
    # outer rim ring
    ellipse(cx, cy, rx, ry, PLATE_RIM)
    ellipse(cx, cy, rx - 16, ry - 13, PLATE_SHADE)
    # face with a gentle radial light falloff
    radial_disc(cx, cy - 8, max(rx, ry) - 18,
                [(0.0, (255, 253, 250)), (0.75, PLATE),
                 (1.0, (232, 228, 220))], steps=14)
    # thin inner rim line (soft solid ring, not dotted)
    ellipse(cx, cy, rx - 34, ry - 28, (226, 221, 212))
    ellipse(cx, cy, rx - 38, ry - 32, PLATE)


# ---------------------------------------------------------------- the dish
CRUST = (176, 118, 52)
CRUST_DARK = (146, 92, 34)
CRUMB = (232, 196, 132)
CRUMB_LIGHT = (244, 214, 158)
EGG_WHITE = (253, 251, 246)
EGG_EDGE = (238, 222, 188)
BACON = (158, 46, 32)
BACON_FAT = (214, 138, 96)
AVO = (148, 178, 82)
AVO_LIGHT = (196, 210, 124)
TOMATO = (198, 52, 36)
HERB = (74, 128, 52)


def rounded_poly(cx, cy, w, h, r, ang):
    """Chamfered-corner rectangle as a rotated polygon."""
    hw, hh = w / 2, h / 2
    pts = [(cx - hw + r, cy - hh), (cx + hw - r, cy - hh),
           (cx + hw, cy - hh + r), (cx + hw, cy + hh - r),
           (cx + hw - r, cy + hh), (cx - hw + r, cy + hh),
           (cx - hw, cy + hh - r), (cx - hw, cy - hh + r)]
    return [rot(x, y, cx, cy, ang) for (x, y) in pts]


def toast(cx=470, cy=470, w=350, h=300, ang=math.radians(-8)):
    """Sourdough slice, golden crust, toasted crumb, speckled."""
    contact_shadow(cx, cy, w // 2 + 6, h // 2 + 6, alpha=0.22)
    poly(rounded_poly(cx, cy, w, h, 64, ang), CRUST)
    poly(rounded_poly(cx, cy, w - 26, h - 26, 52, ang), CRUMB)
    # toasted spots and crumb pores
    speckle(rng, cx, cy, w // 2 - 20, h // 2 - 20, 260,
            [(206, 164, 96), (214, 176, 110), (188, 140, 78),
             (222, 186, 122)], rmin=1, rmax=4)
    speckle(rng, cx, cy, w // 2 - 30, h // 2 - 30, 60,
            [(160, 112, 58), (146, 98, 48)], rmin=1, rmax=2)


def egg(cx=450, cy=452, hole_r=96):
    """One egg fried in the toast hole: crisped white, glossy yolk."""
    # the hole's toasted inner edge, broken and irregular, drawn first
    # so the white covers most of it and only hints remain
    for t in range(0, 360, 5):
        if rng.random() < 0.38:
            continue
        a = math.radians(t)
        rr = hole_r + rng.uniform(2, 8)
        x = cx + rr * math.cos(a)
        y = cy + rr * math.sin(a) * 0.92
        disc(x, y, rng.uniform(1.8, 3.0), CRUST_DARK)
    # golden crisped fringe under the white
    ellipse(cx, cy, 132, 110, EGG_EDGE)
    # white: a union of overlapping ellipses, deliberately lopsided
    # so it reads as a fried egg, not a drawn circle
    blobs = [(0, 0, 122, 100), (-58, 30, 70, 54), (64, 34, 62, 50),
             (-44, -48, 60, 46), (56, -44, 56, 44), (8, 50, 56, 36),
             (-84, -6, 46, 38), (86, -4, 44, 36), (-20, 62, 50, 28),
             (30, -62, 44, 30)]
    for (dx, dy, rx, ry) in blobs:
        ellipse(cx + dx, cy + dy, rx, ry, EGG_WHITE)
    # yolk: glossy radial disc
    radial_disc(cx, cy - 4, 64,
                [(0.0, (255, 196, 74)), (0.45, (248, 164, 44)),
                 (0.8, (232, 132, 26)), (1.0, (214, 104, 18))],
                steps=18)
    # yolk gloss: bright crescent + specular dot, upper left
    radial_disc(cx - 20, cy - 22, 26,
                [(0.0, (255, 232, 150)), (1.0, (248, 170, 52))],
                steps=8)
    disc(cx - 26, cy - 28, 7, (255, 244, 196))
    disc(cx - 26, cy - 28, 3, (255, 252, 230))


def bacon_strip(x0, y0, x1, y1, phase, width=34):
    """One wavy crispy bacon strip: a filled band with fat streaks
    running along it, charred spots and a gloss line."""
    n = 48
    pts = []
    for i in range(n + 1):
        t = i / n
        x = _lerp(x0, x1, t)
        y = _lerp(y0, y1, t) + math.sin(t * math.tau * 1.6 + phase) * 13
        pts.append((x, y))
    band(pts, width / 2, BACON)
    # darker crisped rim: a slightly narrower band on top leaves a rim
    band(pts, width / 2, (122, 32, 22))
    band(pts, width / 2 - 4, BACON)
    # fat streaks: long thin bands offset across the strip
    for off, wdt in ((-8, 2.6), (3, 2.2), (10, 2.0)):
        streak = [(x, y + off) for (x, y) in pts]
        band(streak, wdt, BACON_FAT)
    # charred spots and crisped highlights
    for _ in range(16):
        x, y = rng.choice(pts)
        disc(x + rng.uniform(-8, 8), y + rng.uniform(-10, 10),
             rng.uniform(2, 4.5), (96, 24, 16))
    for i in range(0, n, 4):
        x, y = pts[i]
        disc(x, y - 9, 2.2, (228, 122, 82))


def avocado(cx, cy, ang_deg):
    """Fanned avocado slices: wide flat crescents, overlapping like
    a hand fan, pale flesh in the middle."""
    for k, (dx, dy, tilt) in enumerate(
            ((-58, 26, -24), (-6, 6, -6), (48, -14, 14))):
        ex, ey = cx + dx, cy + dy
        ellipse(ex, ey, 52, 30, (120, 150, 62))
        ellipse(ex, ey - 2, 46, 24, AVO)
        ellipse(ex, ey - 4, 36, 17, AVO_LIGHT)
        ellipse(ex, ey - 5, 22, 10, (216, 226, 150))
    speckle(rng, cx, cy, 80, 44, 12, [(120, 150, 60)], rmin=1, rmax=2)


def tomato_half(cx, cy):
    """Cherry tomato half, cut side up: flesh, seed pockets, juice."""
    contact_shadow(cx, cy, 44, 38, alpha=0.25)
    # slightly off-round: two overlapping discs
    radial_disc(cx, cy, 42,
                [(0.0, (232, 96, 62)), (0.7, (206, 58, 38)),
                 (1.0, (172, 40, 26))], steps=12)
    ellipse(cx + 8, cy + 4, 34, 32, (214, 64, 42))
    ellipse(cx, cy, 33, 29, (238, 122, 88))
    for (dx, dy) in ((-13, -7), (12, -8), (1, 12)):
        ellipse(cx + dx, cy + dy, 10, 8, (244, 200, 158))
        disc(cx + dx, cy + dy, 3, (250, 226, 190))
    disc(cx - 15, cy - 17, 5, (255, 170, 130))


def toast_round(cx, cy, r=56):
    """The cut-out bread round, buttered, resting on the plate."""
    global _blend_bg, _soft_alpha
    _blend_bg = (240, 236, 228)
    _soft_alpha = 0.3
    soft_ellipse(cx + 5, cy + 7, r + 2, r + 2, (40, 24, 12), steps=8)
    radial_disc(cx, cy, r,
                [(0.0, CRUMB_LIGHT), (0.8, CRUMB), (1.0, CRUST)],
                steps=12)
    speckle(rng, cx, cy, r - 8, r - 8, 40,
            [(206, 164, 96), (188, 140, 78)], rmin=1, rmax=3)
    # melting butter pat
    poly(rounded_poly(cx - 6, cy - 8, 34, 24, 6, math.radians(12)),
         (246, 216, 110))
    poly(rounded_poly(cx - 6, cy - 8, 26, 16, 5, math.radians(12)),
         (252, 232, 150))
    disc(cx - 12, cy - 13, 3, (255, 246, 200))


def herbs():
    """Chive bits and parsley over the egg, toast and plate."""
    for _ in range(34):
        x = rng.uniform(330, 620)
        y = rng.uniform(360, 580)
        a = math.radians(rng.uniform(0, 180))
        x1 = x + math.cos(a) * rng.uniform(6, 12)
        y1 = y + math.sin(a) * rng.uniform(6, 12)
        line_pts(x, y, x1, y1, rng.uniform(2.5, 4), HERB)
    for (x, y, s) in [(560, 380, 9), (620, 520, 8), (360, 540, 8),
                      (700, 420, 7), (420, 600, 8)]:
        poly([(x, y - s), (x + s * 0.7, y), (x, y + s),
              (x - s * 0.7, y)], (88, 148, 62))


# ---------------------------------------------------------------- finish
def steam():
    """Three thin steam wisps rising off the hot egg, blended into
    whatever is behind them (read from the buffer)."""
    for (sx, top, phase) in ((430, 140, 0.0), (470, 130, 2.1),
                             (505, 150, 4.2)):
        for y in range(top, 305):
            t = (305 - y) / (305 - top)  # 0 at base, 1 at top
            wob = math.sin(y / 34.0 + phase) * 9
            w = 7 + 18 * math.sin(t * math.pi)  # swell mid-column
            alpha = 0.20 * math.sin(t * math.pi) ** 0.7
            x0 = int(sx + wob - w)
            x1 = int(sx + wob + w)
            o = _row[y] + max(0, x0) * 3
            for x in range(max(0, x0), min(W, x1 + 1)):
                # fade the wisp toward its edges
                edge = 1.0 - abs(x - (sx + wob)) / max(1.0, w)
                a = alpha * max(0.0, edge)
                buf[o] = int(buf[o] + (236 - buf[o]) * a)
                buf[o + 1] = int(buf[o + 1] + (242 - buf[o + 1]) * a)
                buf[o + 2] = int(buf[o + 2] + (248 - buf[o + 2]) * a)
                o += 3


def grade():
    """Warm morning light from the upper left + gentle vignette.
    One pass, integer math, factor as 0..256 fixed point."""
    lx, ly = 300, 210
    for y in range(H):
        dy = y - 512
        ly2 = (y - ly) * (y - ly)
        o = _row[y]
        # per-row light factor base (depends on y only, folded below)
        for x in range(W):
            dx = x - 512
            r2 = dx * dx + dy * dy
            vig = 256 - int(62 * min(1.0, r2 / 524288.0))
            lx2 = (x - lx) * (x - lx)
            light = 256 + int(26 * max(0.0, 1.0 - (lx2 + ly2) / 900000.0))
            f = (vig * light) >> 8
            # warm tint: lift red a touch, ease blue a touch
            r = buf[o] * f >> 8
            g = buf[o + 1] * f >> 8
            b = buf[o + 2] * f * 242 >> 16
            buf[o] = 255 if r > 255 else r
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if b > 255 else b
            o += 3


def encode_png():
    """Raw RGB scanlines, filter 0, zlib level 9 -> PNG bytes."""
    raw = bytearray()
    raw_append = raw.append
    for y in range(H):
        raw_append(0)
        raw.extend(buf[_row[y]:_row[y] + W * 3])

    def chunk(ctype, data):
        c = struct.pack(">I", len(data)) + ctype + data
        return c + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    return png


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def main():
    table()
    napkin()
    fork()
    plate()
    # the dish, composed on the plate
    toast()
    egg()
    contact_shadow(740, 470, 110, 60, alpha=0.2)
    bacon_strip(648, 392, 836, 470, 0.6)
    bacon_strip(636, 452, 828, 548, 2.4)
    contact_shadow(300, 648, 90, 44, alpha=0.2)
    avocado(300, 640, -38)
    tomato_half(716, 656)
    tomato_half(796, 612)
    toast_round(768, 296)
    herbs()
    steam()
    grade()

    png = encode_png()
    if len(png) > MAX_BYTES:
        fail(f"image is {len(png)} bytes, over the 1 MiB limit")
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    dst = os.path.join(outdir, OUT_NAME)
    with open(dst, "wb") as f:
        f.write(png)
    print(f"entry.png: {len(png)} bytes, {W}x{H}, "
          f"sha256 {hashlib.sha256(png).hexdigest()}")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
