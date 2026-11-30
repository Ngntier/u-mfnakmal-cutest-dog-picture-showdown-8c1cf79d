# Cutest Dog Picture Showdown — entry program (Python 3.13, stdlib only).
#
# One big endearing golden puppy peeking over a soft sage blanket, head
# tilted, big round eyes with catchlights, wet nose, tongue peeking out.
# Renders at 2x supersampling (2048x2048) and downsamples to 1024x1024
# for anti-aliased edges. Fully deterministic: fixed constants only.
#
# Writes os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")/entry.png

import math
import os
import struct
import zlib

SS = 2
OUT = 1024
W = OUT * SS
H = OUT * SS

buf = bytearray(W * H * 3)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t) + 0.5),
            int(lerp(c1[1], c2[1], t) + 0.5),
            int(lerp(c1[2], c2[2], t) + 0.5))


def put(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            buf[i] = color[0]
            buf[i + 1] = color[1]
            buf[i + 2] = color[2]
        else:
            inv = 1.0 - alpha
            buf[i] = int(buf[i] * inv + color[0] * alpha + 0.5)
            buf[i + 1] = int(buf[i + 1] * inv + color[1] * alpha + 0.5)
            buf[i + 2] = int(buf[i + 2] * inv + color[2] * alpha + 0.5)


def fill_row(y, color):
    i = y * W * 3
    row = bytes(color) * W
    buf[i:i + W * 3] = row


def _row_run(buf_row, y, x0, x1, color, alpha):
    if x0 > x1:
        return
    if alpha >= 1.0:
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        buf[i:i + n * 3] = bytes(color) * n
    else:
        for x in range(x0, x1 + 1):
            put(x, y, color, alpha)


def fill_disc(cx, cy, r, color, alpha=1.0):
    r2 = r * r
    y0 = max(0, int(cy - r))
    y1 = min(H - 1, int(cy + r) + 1)
    for y in range(y0, y1 + 1):
        dy = y - cy
        rem = r2 - dy * dy
        if rem < 0:
            continue
        hw = int(math.sqrt(rem))
        _row_run(buf, y, max(0, int(cx) - hw), min(W - 1, int(cx) + hw),
                 color, alpha)


def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    cosr = math.cos(rot)
    sinr = math.sin(rot)
    irx2 = 1.0 / (rx * rx)
    iry2 = 1.0 / (ry * ry)
    a = cosr * cosr * irx2 + sinr * sinr * iry2
    bcoef = 2.0 * cosr * sinr * (irx2 - iry2)
    ccoef = sinr * sinr * irx2 + cosr * cosr * iry2
    ext = max(rx, ry)
    y0 = max(0, int(cy - ext))
    y1 = min(H - 1, int(cy + ext) + 1)
    for y in range(y0, y1 + 1):
        dy = y - cy
        b = bcoef * dy
        c = ccoef * dy * dy - 1.0
        disc = b * b - 4.0 * a * c
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        xa = int((-b - sq) / (2.0 * a)) + int(cx)
        xb = int((-b + sq) / (2.0 * a)) + int(cx)
        _row_run(buf, y, max(0, xa), min(W - 1, xb), color, alpha)


def fill_polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)) + 1)
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for k in range(n):
            x1, y1p = points[k]
            x2, y2p = points[(k + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            xa = max(0, int(xs[j]))
            xb = min(W - 1, int(xs[j + 1]))
            _row_run(buf, y, xa, xb, color, alpha)


def bezier_discs(p0, p1, p2, r, color, alpha=1.0, steps=40):
    for s in range(steps + 1):
        t = s / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        fill_disc(x, y, r, color, alpha)


def rot_pt(x, y, cx, cy, ang):
    dx = x - cx
    dy = y - cy
    c = math.cos(ang)
    s = math.sin(ang)
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 240, 213)
CREAM_BOT = (243, 217, 164)
GLOW = (255, 248, 231)
FUR = (233, 180, 92)
FUR_LIGHT = (247, 220, 168)
FUR_DARK = (201, 138, 62)
EAR_INNER = (180, 113, 47)
MUZZLE = (251, 235, 196)
BLANKET = (167, 190, 155)
BLANKET_DARK = (143, 169, 131)
BLANKET_LIGHT = (196, 214, 184)
NOSE = (51, 36, 26)
MOUTH = (74, 50, 38)
TONGUE = (244, 154, 165)
TONGUE_LINE = (217, 123, 135)
EYE_DARK = (46, 31, 20)
IRIS = (107, 68, 35)
BLUSH = (242, 160, 160)
WHITE = (255, 255, 255)

HEAD_C = (1024.0, 1000.0)
TILT = -0.18  # radians; head tilts to its left, one ear flops lower


def tp(x, y):
    return rot_pt(x, y, HEAD_C[0], HEAD_C[1], TILT)


# ---------------------------------------------------------------- background
def draw_background():
    for y in range(H):
        t = y / (H - 1)
        fill_row(y, lerp_color(CREAM_TOP, CREAM_BOT, t * t * 0.7 + t * 0.3))
    # the warm glow behind the head is added in downsample() (cheap there)
    # a few faint bokeh dots, low alpha, out of focus feel
    fill_disc(300, 420, 90, WHITE, 0.10)
    fill_disc(1760, 500, 70, WHITE, 0.08)
    fill_disc(1880, 1300, 110, WHITE, 0.07)
    fill_disc(180, 1500, 80, WHITE, 0.07)


# ---------------------------------------------------------------- blanket
def draw_blanket():
    # big soft rounded blanket across the bottom third
    fill_polygon([(0, 2048), (0, 1560), (120, 1490), (700, 1482),
                  (1024, 1476), (1350, 1482), (1928, 1490),
                  (2048, 1560), (2048, 2048)], BLANKET)
    # top fold highlight
    fill_polygon([(0, 1560), (120, 1490), (700, 1482), (1024, 1476),
                  (1350, 1482), (1928, 1490), (2048, 1560),
                  (2048, 1600), (0, 1600)], BLANKET_LIGHT)
    # gentle fold curves
    bezier_discs((300, 2048), (500, 1780), (760, 1700), 16, BLANKET_DARK, 0.35)
    bezier_discs((1750, 2048), (1560, 1800), (1300, 1720), 16, BLANKET_DARK, 0.35)
    bezier_discs((60, 2048), (260, 1900), (420, 1840), 12, BLANKET_DARK, 0.25)


# ---------------------------------------------------------------- puppy
def draw_ears():
    # long floppy ears drooping down beside the head; the tilt makes
    # the right one sit lower than the left
    ex1, ey1 = tp(360, 1000)
    ex2, ey2 = tp(1688, 1000)
    fill_ellipse(ex1, ey1, 205, 470, FUR_DARK, 1.0, rot=0.85)
    fill_ellipse(ex2, ey2, 205, 470, FUR_DARK, 1.0, rot=-0.85)
    ix1, iy1 = tp(392, 1010)
    ix2, iy2 = tp(1656, 1010)
    fill_ellipse(ix1, iy1, 120, 330, EAR_INNER, 1.0, rot=0.85)
    fill_ellipse(ix2, iy2, 120, 330, EAR_INNER, 1.0, rot=-0.85)


def draw_head():
    fill_ellipse(HEAD_C[0], HEAD_C[1], 640, 570, FUR)
    # forehead tuft: three little discs at the top
    for dx, dy, r in ((-52, 0, 42), (0, -22, 46), (52, 0, 42)):
        tx, ty = tp(1024 + dx, 462 + dy)
        fill_disc(tx, ty, r, FUR_LIGHT, 0.9)


def draw_eye(cx, cy):
    # big round dark eye with iris ring, pupil and two catchlights
    fill_disc(cx, cy, 118, (250, 236, 205))
    fill_disc(cx, cy, 108, IRIS)
    fill_disc(cx, cy, 74, EYE_DARK)
    fill_disc(cx - 38, cy - 40, 30, WHITE, 0.95)
    fill_disc(cx + 30, cy + 34, 13, WHITE, 0.85)
    # soft upper lid shadow so the eye sits in the face
    fill_ellipse(cx, cy - 78, 118, 46, FUR, 0.55)


def draw_eyes():
    ex1, ey1 = tp(790, 880)
    ex2, ey2 = tp(1258, 880)
    draw_eye(ex1, ey1)
    draw_eye(ex2, ey2)


def draw_muzzle_nose():
    mx, my = tp(1024, 1200)
    fill_ellipse(mx, my, 310, 205, MUZZLE)
    # blush cheeks
    bx1, by1 = tp(700, 1150)
    bx2, by2 = tp(1348, 1150)
    fill_disc(bx1, by1, 92, BLUSH, 0.26)
    fill_disc(bx2, by2, 92, BLUSH, 0.26)
    # wet dark nose
    nx, ny = tp(1024, 1100)
    fill_ellipse(nx, ny, 118, 84, NOSE)
    fill_polygon([(nx - 118, ny + 6), (nx + 118, ny + 6), (nx, ny + 84)], NOSE)
    fill_disc(nx - 42, ny - 30, 24, WHITE, 0.75)
    # nostrils
    fill_disc(nx - 62, ny + 18, 13, (20, 12, 8))
    fill_disc(nx + 62, ny + 18, 13, (20, 12, 8))
    # whisker dots
    for dx, dy in ((-190, -40), (-215, 10), (-185, 55),
                   (190, -40), (215, 10), (185, 55)):
        wx, wy = tp(1024 + dx, 1200 + dy)
        fill_disc(wx, wy, 7, MOUTH, 0.45)


def draw_tongue_mouth():
    # tongue peeking out below the muzzle
    tx, ty = tp(1024, 1375)
    fill_ellipse(tx, ty, 96, 118, TONGUE)
    fill_ellipse(tx, ty - 30, 96, 60, TONGUE)
    lx, ly = tp(1024, 1400)
    bezier_discs((lx, ly - 60), (lx, ly), (lx, ly + 55), 7, TONGUE_LINE, 0.8)
    # mouth: line down from the nose, then a smile curving both ways
    nx, ny = tp(1024, 1185)
    bezier_discs((nx, ny), (nx, ny + 45), (nx, ny + 78), 13, MOUTH)
    bezier_discs((nx, ny + 78), (nx - 90, ny + 130), (nx - 185, ny + 108),
                 13, MOUTH)
    bezier_discs((nx, ny + 78), (nx + 90, ny + 130), (nx + 185, ny + 108),
                 13, MOUTH)


def draw_paws():
    # two front paws resting on the blanket edge, in front of the head
    px1, py1 = tp(792, 1560)
    px2, py2 = tp(1256, 1560)
    fill_ellipse(px1, py1, 155, 98, MUZZLE)
    fill_ellipse(px2, py2, 155, 98, MUZZLE)
    for px, py in ((px1, py1), (px2, py2)):
        for dx in (-52, 0, 52):
            fill_ellipse(px + dx, py + 34, 9, 30, MOUTH, 0.30)


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(OUT * OUT * 3)
    dx2 = [((ox - OUT / 2) / (OUT / 2)) ** 2 for ox in range(OUT)]
    for oy in range(OUT):
        sy = oy * SS
        dy = (oy - OUT / 2) / (OUT / 2)
        dy2 = dy * dy
        # warm glow centred behind the head (output-space coords)
        gy = (oy - 450) / 650.0
        for ox in range(OUT):
            sx = ox * SS
            # gentle vignette: darken the corners a touch
            d2 = dx2[ox] + dy2
            vig = clamp(1.0 - 0.10 * max(0.0, (d2 - 0.55) / 0.45) ** 2,
                        0.85, 1.0)
            gx = (ox - 512) / 650.0
            gd = gx * gx + gy * gy
            glow = 0.14 * max(0.0, 1.0 - gd) ** 2 if gd < 1.0 else 0.0
            for c in range(3):
                i0 = ((sy * W) + sx) * 3 + c
                i1 = i0 + 3
                i2 = ((sy + 1) * W + sx) * 3 + c
                i3 = i2 + 3
                v = (buf[i0] + buf[i1] + buf[i2] + buf[i3]) * 0.25
                v = v * (1.0 - glow) + 255.0 * glow
                v *= vig
                out[(oy * OUT + ox) * 3 + c] = int(v + 0.5)
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = OUT * 3
    for y in range(OUT):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_blanket()
    draw_ears()
    draw_head()
    draw_muzzle_nose()
    draw_tongue_mouth()
    draw_eyes()
    draw_paws()
    pixels = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, pixels)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, OUT, OUT))


if __name__ == "__main__":
    main()
