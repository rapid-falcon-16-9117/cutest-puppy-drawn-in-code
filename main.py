#!/usr/bin/env python3
"""Draw the Cutest Puppy -- entirely in code, zero dependencies.

A cartoon puppy face fills the frame: big round golden head, floppy ears,
oversized glossy eyes with white highlights, tiny dark nose, small mouth
with a little pink tongue peeking out, blush cheeks, small paws at the
bottom, on a warm cream-to-peach gradient with one small red heart accent.

Python 3.13 standard library only (struct, zlib, math, os). The program
draws pixel by pixel into an RGB buffer and encodes a real PNG by hand.
Deterministic: fixed geometry, no randomness, no timestamps, so two runs
produce byte-identical output.

Writes to $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""

import math
import os
import struct
import zlib

W = H = 1024
MAX_BYTES = 1048576

# RGB frame buffer, row-major.
buf = bytearray(W * H * 3)


def _blend(idx, r, g, b, a):
    """Blend colour (r, g, b) onto pixel at flat index idx with coverage a."""
    if a >= 1.0:
        buf[idx] = r
        buf[idx + 1] = g
        buf[idx + 2] = b
    elif a > 0.0:
        inv = 1.0 - a
        buf[idx] = int(buf[idx] * inv + r * a + 0.5)
        buf[idx + 1] = int(buf[idx + 1] * inv + g * a + 0.5)
        buf[idx + 2] = int(buf[idx + 2] * inv + b * a + 0.5)


def _fill_background():
    """Warm vertical gradient: cream at the top, soft peach at the bottom."""
    top = (255, 244, 228)
    bottom = (255, 216, 180)
    for y in range(H):
        t = y / (H - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t + 0.5)
        g = int(top[1] + (bottom[1] - top[1]) * t + 0.5)
        b = int(top[2] + (bottom[2] - top[2]) * t + 0.5)
        row = y * W * 3
        for x in range(W):
            i = row + x * 3
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b


def _ellipse(cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
    """Filled ellipse (rotated by rot radians), 2x2 supersampled edges."""
    r, g, b = color
    cosr = math.cos(rot)
    sinr = math.sin(rot)
    # Rotated bounding box: half-extents of a rotated ellipse.
    ex = math.sqrt((rx * cosr) ** 2 + (ry * sinr) ** 2)
    ey = math.sqrt((rx * sinr) ** 2 + (ry * cosr) ** 2)
    x0 = max(0, int(cx - ex - 2))
    x1 = min(W - 1, int(cx + ex + 2))
    y0 = max(0, int(cy - ey - 2))
    y1 = min(H - 1, int(cy + ey + 2))
    irx = 1.0 / rx
    iry = 1.0 / ry
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            cov = 0
            for dy in (-0.25, 0.25):
                py = y + dy - cy
                for dx in (-0.25, 0.25):
                    px = x + dx - cx
                    u = px * cosr + py * sinr
                    v = -px * sinr + py * cosr
                    if (u * irx) * (u * irx) + (v * iry) * (v * iry) <= 1.0:
                        cov += 1
            if cov:
                _blend((y * W + x) * 3, r, g, b, alpha * cov * 0.25)


def _circle(cx, cy, radius, color, alpha=1.0):
    _ellipse(cx, cy, radius, radius, color, 0.0, alpha)


def _triangle(p1, p2, p3, color, alpha=1.0):
    """Filled triangle, 2x2 supersampled edges."""
    r, g, b = color
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3

    def sign(ax, ay, bx, by, cx, cy):
        return (ax - cx) * (by - cy) - (bx - cx) * (ay - cy)

    x0 = max(0, int(min(x1, x2, x3)))
    x1b = min(W - 1, int(max(x1, x2, x3)) + 1)
    y0 = max(0, int(min(y1, y2, y3)))
    y1b = min(H - 1, int(max(y1, y2, y3)) + 1)
    for y in range(y0, y1b + 1):
        for x in range(x0, x1b + 1):
            cov = 0
            for dy in (-0.25, 0.25):
                for dx in (-0.25, 0.25):
                    px = x + dx
                    py = y + dy
                    d1 = sign(px, py, x1, y1, x2, y2)
                    d2 = sign(px, py, x2, y2, x3, y3)
                    d3 = sign(px, py, x3, y3, x1, y1)
                    neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
                    pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
                    if not (neg and pos):
                        cov += 1
            if cov:
                _blend((y * W + x) * 3, r, g, b, alpha * cov * 0.25)


def _stamp_circle(cx, cy, radius, color, alpha=1.0):
    """Small filled circle used to stamp thick curves dot by dot."""
    _circle(cx, cy, radius, color, alpha)


def _quad_bezier(p0, p1, p2, radius, color, steps=48):
    """Thick quadratic Bezier curve, drawn as stamped circles."""
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        _stamp_circle(x, y, radius, color)


def _heart(cx, cy, s, color):
    """Small heart: two circles plus a downward triangle."""
    _circle(cx - 0.48 * s, cy - 0.18 * s, 0.52 * s, color)
    _circle(cx + 0.48 * s, cy - 0.18 * s, 0.52 * s, color)
    _triangle((cx - 0.98 * s, cy - 0.05 * s),
              (cx + 0.98 * s, cy - 0.05 * s),
              (cx, cy + 1.05 * s), color)


def draw():
    # Palette.
    fur = (240, 180, 94)        # golden puppy fur
    fur_dark = (214, 143, 58)   # outline / ear shadow
    ear = (178, 110, 46)        # floppy ears
    ear_inner = (206, 138, 69)
    cream = (255, 243, 220)     # muzzle, paws
    dark = (58, 36, 21)         # eyes, nose, mouth
    pink = (244, 143, 168)      # tongue
    pink_dark = (226, 110, 138)
    blush = (250, 170, 165)
    red = (232, 74, 95)         # heart accent
    white = (255, 255, 255)

    _fill_background()

    # Soft background polka dots, barely-there pastel, corners only.
    for (dx, dy, dr) in ((120, 130, 34), (905, 880, 30), (150, 850, 24),
                         (880, 120, 22), (70, 480, 18), (955, 500, 18)):
        _circle(dx, dy, dr, (255, 226, 196), alpha=0.55)

    # One small red heart accent, top right.
    _heart(845, 175, 34, red)
    _heart(845, 175, 34, red)  # second pass deepens the colour

    # ---- Floppy ears (drawn first so the head overlaps their tops) ----
    # More tilt + narrower inner ear so the tips read as rounded floppy
    # ears, not flat slabs.
    _ellipse(228, 575, 88, 232, ear, rot=0.55)
    _ellipse(796, 575, 88, 232, ear, rot=-0.55)
    _ellipse(238, 600, 50, 148, ear_inner, rot=0.55)
    _ellipse(786, 600, 50, 148, ear_inner, rot=-0.55)

    # ---- Head: darker outline, then golden face ----
    _ellipse(512, 470, 338, 308, fur_dark)
    _ellipse(512, 470, 328, 298, fur)

    # Forehead tuft: three tiny spikes on top of the head.
    _triangle((470, 178), (492, 178), (481, 140), fur_dark)
    _triangle((502, 172), (524, 172), (513, 132), fur_dark)
    _triangle((534, 178), (556, 178), (545, 140), fur_dark)

    # ---- Muzzle: two cream cheeks + chin ----
    _ellipse(452, 622, 98, 72, cream)
    _ellipse(572, 622, 98, 72, cream)
    _ellipse(512, 660, 88, 52, cream)

    # ---- Blush cheeks under the eyes ----
    _ellipse(322, 560, 48, 26, blush, alpha=0.75)
    _ellipse(702, 560, 48, 26, blush, alpha=0.75)

    # ---- Oversized glossy eyes ----
    for ecx in (398, 626):
        _circle(ecx, 432, 66, dark)
        _circle(ecx - 20, 410, 24, white)
        _circle(ecx + 16, 452, 9, white)

    # ---- Tiny dark nose (rounded heart shape) ----
    _circle(484, 578, 30, dark)
    _circle(540, 578, 30, dark)
    _triangle((458, 582), (566, 582), (512, 632), dark)
    _ellipse(492, 572, 12, 7, white, rot=-0.35, alpha=0.9)

    # ---- Mouth: two gentle curves from the nose ----
    _quad_bezier((512, 632), (490, 668), (452, 664), 6.5, dark)
    _quad_bezier((512, 632), (534, 668), (572, 664), 6.5, dark)

    # ---- Little pink tongue peeking out below the mouth ----
    _ellipse(512, 700, 40, 46, pink)
    _ellipse(512, 692, 5, 34, pink_dark, alpha=0.8)

    # ---- Small paws at the bottom ----
    for pcx in (388, 636):
        _ellipse(pcx, 908, 100, 58, fur_dark)
        _ellipse(pcx, 904, 92, 52, cream)
        for tx in (-38, 0, 38):
            _ellipse(pcx + tx, 890, 6, 20, (226, 178, 130), alpha=0.9)

    # ---- Tiny paw print accent, bottom left ----
    _ellipse(150, 880, 26, 20, (226, 178, 130), alpha=0.85)
    for (tx, ty) in ((-26, -26), (0, -32), (26, -26)):
        _circle(150 + tx, 880 + ty, 9, (226, 178, 130), alpha=0.85)


def _png_chunk(chunk_type, data):
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += _png_chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _png_chunk(b"IEND", b"")
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def _self_check(path, n_bytes):
    """Verify the written file is a whole 1024x1024 PNG within the 1 MiB cap."""
    with open(path, "rb") as f:
        head = f.read(33)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert head[12:16] == b"IHDR", "missing IHDR"
    w, h = struct.unpack(">II", head[16:24])
    assert (w, h) == (W, H), "wrong size: %dx%d" % (w, h)
    assert n_bytes <= MAX_BYTES, "over 1 MiB: %d bytes" % n_bytes
    print("self-check ok: PNG %dx%d, %d bytes (<= %d)" % (w, h, n_bytes, MAX_BYTES))


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    out_path = os.path.join(out_dir, "entry.png")
    n = write_png(out_path)
    _self_check(out_path, n)
    print("wrote %s %dx%d %d bytes" % (out_path, W, H, n))


if __name__ == "__main__":
    main()
