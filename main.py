#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — a kitten mid-yawn, wedged snugly in a
cardboard box, paws draped over the front edge.

Everything is drawn in code: a small 2x-supersampled vector rasterizer
(ellipses, polygons, rounded rectangles, bezier strokes, gradients) on a
plain RGB buffer, encoded to PNG with the standard library only
(zlib + struct). No randomness, no external assets, no network: two runs
produce byte-identical output.

Layout (1024x1024, final coordinates):
  - warm cream background with a soft glow behind the cat
  - kraft cardboard box across the lower half, open flaps at the top
  - a ginger kitten inside it: big round head, big dark eyes with
    highlights, pink nose, open mid-yawn mouth with a tiny tongue,
    whiskers, blush cheeks, tabby forehead stripes, and two front paws
    draped over the box's front edge; a striped tail curls out at the
    right side of the box.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

# ---------------------------------------------------------------------------
# PNG encoding (stdlib only)
# ---------------------------------------------------------------------------

def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(width, height, rgb):
    """rgb: bytes of width*height*3. Returns the PNG file bytes."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter: None
        raw += rgb[y * stride:(y + 1) * stride]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", idat) + _chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Canvas: a 2x-supersampled RGB buffer with alpha-blended vector shapes.
# All public coordinates are in final (1024) space; SS scales them.
# ---------------------------------------------------------------------------

SS = 2  # supersampling factor
W = 1024 * SS
H = 1024 * SS


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    # -- low level ---------------------------------------------------------
    def _blend_px(self, x, y, r, g, b, a):
        if x < 0 or x >= W or y < 0 or y >= H or a <= 0.0:
            return
        i = (y * W + x) * 3
        buf = self.buf
        if a >= 1.0:
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b
        else:
            inv = 1.0 - a
            buf[i] = int(r * a + buf[i] * inv + 0.5)
            buf[i + 1] = int(g * a + buf[i + 1] * inv + 0.5)
            buf[i + 2] = int(b * a + buf[i + 2] * inv + 0.5)

    def _span(self, y, x0, x1, r, g, b, a):
        if y < 0 or y >= H:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= W:
            x1 = W - 1
        if x1 < x0:
            return
        buf = self.buf
        if a >= 1.0:
            i = (y * W + x0) * 3
            for x in range(x0, x1 + 1):
                buf[i] = r
                buf[i + 1] = g
                buf[i + 2] = b
                i += 3
        else:
            inv = 1.0 - a
            i = (y * W + x0) * 3
            for x in range(x0, x1 + 1):
                buf[i] = int(r * a + buf[i] * inv + 0.5)
                buf[i + 1] = int(g * a + buf[i + 1] * inv + 0.5)
                buf[i + 2] = int(b * a + buf[i + 2] * inv + 0.5)
                i += 3

    # -- fills -------------------------------------------------------------
    def fill_rect(self, x0, y0, x1, y1, color, alpha=1.0):
        r, g, b = color
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), r, g, b, alpha)

    def fill_ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        """Filled ellipse; rx/ry in final-space units."""
        r, g, b = color
        cx2, cy2, rx2, ry2 = cx * SS, cy * SS, rx * SS, ry * SS
        y0 = int(cy2 - ry2)
        y1 = int(cy2 + ry2)
        for y in range(y0, y1 + 1):
            dy = (y - cy2) / ry2
            rem = 1.0 - dy * dy
            if rem <= 0.0:
                continue
            hw = rx2 * math.sqrt(rem)
            self._span(y, int(cx2 - hw), int(cx2 + hw), r, g, b, alpha)

    def circle(self, cx, cy, rad, color, alpha=1.0):
        self.fill_ellipse(cx, cy, rad, rad, color, alpha)

    def fill_polygon(self, points, color, alpha=1.0):
        """Scanline fill of a polygon (even-odd), points in final space."""
        r, g, b = color
        pts = [(x * SS, y * SS) for x, y in points]
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = int(max(0, math.floor(min(ys))))
        y1 = int(min(H - 1, math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                    t = (yc - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self._span(y, int(xs[j]), int(xs[j + 1]), r, g, b, alpha)

    def round_rect(self, x0, y0, x1, y1, rad, color, alpha=1.0):
        """Filled rectangle with rounded corners, final-space units."""
        self.fill_rect(x0, y0 + rad, x1, y1 - rad, color, alpha)
        self.fill_rect(x0 + rad, y0, x1 - rad, y1, color, alpha)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.circle(cx, cy, rad, color, alpha)

    # -- strokes -----------------------------------------------------------
    def _stamp(self, cx, cy, rad, color, alpha):
        self.circle(cx, cy, rad, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        """Thick polyline drawn as overlapping circles (round caps)."""
        step = max(1.0, width / 3.0)
        for i in range(len(points) - 1):
            x1, y1 = points[i]
            x2, y2 = points[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            n = max(1, int(dist / step))
            for k in range(n + 1):
                t = k / n
                self._stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                            width / 2.0, color, alpha)

    def bezier(self, p0, p1, p2, width, color, alpha=1.0, steps=40):
        pts = []
        for k in range(steps + 1):
            t = k / steps
            u = 1.0 - t
            x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.polyline(pts, width, color, alpha)

    def ellipse_stroke(self, cx, cy, rx, ry, width, color, alpha=1.0,
                       a0=0.0, a1=2 * math.pi):
        n = 72
        pts = []
        for k in range(n + 1):
            a = a0 + (a1 - a0) * k / n
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    # -- gradients ---------------------------------------------------------
    def vgrad(self, y0, y1, top, bottom):
        """Vertical linear gradient over final-space rows y0..y1."""
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            t = max(0.0, min(1.0, t))
            r = int(top[0] + (bottom[0] - top[0]) * t + 0.5)
            g = int(top[1] + (bottom[1] - top[1]) * t + 0.5)
            b = int(top[2] + (bottom[2] - top[2]) * t + 0.5)
            self._span(y, 0, W - 1, r, g, b, 1.0)

    def radial_glow(self, cx, cy, rad, color, peak_alpha):
        """Soft radial glow, alpha fading to 0 at rad (final-space units)."""
        cx2, cy2, rad2 = cx * SS, cy * SS, rad * SS
        r, g, b = color
        x0 = max(0, int(cx2 - rad2))
        x1 = min(W - 1, int(cx2 + rad2))
        y0 = max(0, int(cy2 - rad2))
        y1 = min(H - 1, int(cy2 + rad2))
        inv = 1.0 / (rad2 * rad2)
        for y in range(y0, y1 + 1):
            dy = y - cy2
            for x in range(x0, x1 + 1):
                dx = x - cx2
                d2 = (dx * dx + dy * dy) * inv
                if d2 >= 1.0:
                    continue
                fall = 1.0 - d2
                a = peak_alpha * fall * fall
                self._blend_px(x, y, r, g, b, a)

    # -- finish ------------------------------------------------------------
    def to_rgb(self):
        """Box-downsample 2x -> 1024x1024 RGB bytes."""
        out = bytearray(1024 * 1024 * 3)
        buf = self.buf
        for y in range(1024):
            sy = y * SS
            for x in range(1024):
                sx = x * SS
                i0 = (sy * W + sx) * 3
                i1 = i0 + 3
                i2 = i0 + W * 3
                i3 = i2 + 3
                o = (y * 1024 + x) * 3
                out[o] = (buf[i0] + buf[i1] + buf[i2] + buf[i3] + 2) // 4
                out[o + 1] = (buf[i0 + 1] + buf[i1 + 1] + buf[i2 + 1]
                              + buf[i3 + 1] + 2) // 4
                out[o + 2] = (buf[i0 + 2] + buf[i1 + 2] + buf[i2 + 2]
                              + buf[i3 + 2] + 2) // 4
        return bytes(out)

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

CREAM_TOP = (247, 231, 204)
CREAM_BOT = (235, 207, 166)
GLOW = (255, 246, 226)
FLOOR = (226, 193, 147)
SHADOW = (166, 124, 78)
BOX_BACK = (192, 138, 82)
BOX_FRONT = (210, 160, 107)
BOX_DARK = (190, 138, 80)
BOX_RIM = (233, 196, 140)
BOX_LINE = (185, 138, 86)
FUR = (233, 174, 98)
FUR_DARK = (201, 133, 63)
FUR_LIGHT = (246, 221, 182)
MUZZLE = (251, 238, 220)
PINK_EAR = (240, 168, 160)
EYE_DARK = (74, 44, 26)
PUPIL = (22, 11, 5)
NOSE = (232, 126, 140)
MOUTH = (110, 47, 36)
TONGUE = (242, 139, 155)
BLUSH = (242, 165, 148)
WHISKER = (255, 246, 232)


def draw_background(c):
    c.vgrad(0, 1024, CREAM_TOP, CREAM_BOT)
    c.radial_glow(512, 470, 660, GLOW, 0.55)
    # floor band + soft shadow where the box sits
    c.fill_rect(0, 905, 1024, 1024, FLOOR)
    c.fill_ellipse(512, 940, 345, 30, SHADOW, 0.35)


def draw_box_back(c):
    # inside of the box, behind the kitten
    c.round_rect(168, 560, 856, 948, 14, BOX_BACK)
    # open flaps, angled outward
    c.fill_polygon([(168, 566), (268, 502), (318, 558), (232, 600)],
                   BOX_DARK)
    c.fill_polygon([(856, 566), (756, 502), (706, 558), (792, 600)],
                   BOX_DARK)
    # inner top edge of the back panel
    c.polyline([(176, 568), (848, 568)], 5, (172, 122, 70), 0.6)


def draw_tail(c):
    # striped tail curling out of the box's right side
    c.bezier((866, 836), (936, 792), (924, 664), 36, FUR)
    c.bezier((866, 836), (936, 792), (924, 664), 36, FUR, 1.0, 40)
    # stripes across the tail
    c.polyline([(886, 798), (912, 786)], 30, FUR_DARK, 0.85)
    c.polyline([(912, 740), (932, 722)], 30, FUR_DARK, 0.85)
    # tail tip
    c.circle(924, 660, 18, FUR)


def draw_body_and_head(c):
    # chest (mostly hidden behind the front panel later)
    c.fill_ellipse(512, 690, 185, 145, FUR)
    c.fill_ellipse(512, 732, 118, 88, FUR_LIGHT, 0.9)

    # ears: wide triangles, pink inner ear (tips left sharp — the 2x
    # supersampling rounds them just enough)
    c.fill_polygon([(318, 338), (392, 228), (482, 338)], FUR)
    c.fill_polygon([(356, 310), (394, 258), (438, 310)], PINK_EAR)
    c.fill_polygon([(706, 338), (632, 228), (542, 338)], FUR)
    c.fill_polygon([(668, 310), (630, 258), (586, 310)], PINK_EAR)

    # head
    c.fill_ellipse(512, 440, 196, 180, FUR)
    # soft light upper-left, soft shade lower-right
    c.fill_ellipse(430, 345, 95, 60, (255, 243, 220), 0.22)
    c.fill_ellipse(600, 540, 90, 55, FUR_DARK, 0.16)

    # forehead tabby stripes
    c.bezier((466, 302), (474, 318), (478, 336), 13, FUR_DARK)
    c.bezier((512, 296), (512, 314), (512, 332), 13, FUR_DARK)
    c.bezier((558, 302), (550, 318), (546, 336), 13, FUR_DARK)

    # cream muzzle patches
    c.fill_ellipse(476, 510, 52, 44, MUZZLE, 0.95)
    c.fill_ellipse(548, 510, 52, 44, MUZZLE, 0.95)


def draw_face(c):
    # big round eyes with glossy highlights
    for ex in (438, 586):
        c.circle(ex, 432, 39, (217, 154, 85))          # warm ring
        c.circle(ex, 432, 34, EYE_DARK)                # iris
        c.circle(ex, 432, 17, PUPIL)                   # pupil
        c.circle(ex - 12, 420, 10, (255, 255, 255))    # main highlight
        c.circle(ex + 10, 444, 4, (255, 255, 255), 0.9)
    # blush cheeks
    c.fill_ellipse(388, 512, 34, 20, BLUSH, 0.5)
    c.fill_ellipse(636, 512, 34, 20, BLUSH, 0.5)
    # pink nose
    c.fill_ellipse(512, 498, 21, 14, NOSE)
    c.circle(505, 493, 4, (247, 184, 192), 0.9)
    # philtrum + mid-yawn mouth with a tiny tongue
    c.polyline([(512, 512), (512, 524)], 4, (185, 106, 94))
    c.fill_ellipse(512, 548, 23, 26, MOUTH)
    c.fill_ellipse(512, 559, 14, 12, TONGUE)
    c.ellipse_stroke(512, 548, 23, 26, 3, (90, 36, 27), 0.6)
    # whiskers, bowed slightly (left three, then right three)
    c.bezier((462, 505), (410, 486), (352, 472), 3.5, WHISKER, 0.95)
    c.bezier((460, 518), (404, 512), (348, 508), 3.5, WHISKER, 0.95)
    c.bezier((464, 530), (410, 542), (356, 548), 3.5, WHISKER, 0.95)
    c.bezier((562, 505), (614, 486), (672, 472), 3.5, WHISKER, 0.95)
    c.bezier((564, 518), (620, 512), (676, 508), 3.5, WHISKER, 0.95)
    c.bezier((560, 530), (614, 542), (668, 548), 3.5, WHISKER, 0.95)


def draw_box_front(c):
    # front panel of the box, over the kitten's chest
    c.round_rect(148, 705, 876, 952, 10, BOX_FRONT)
    # rim highlight along the top edge
    c.polyline([(152, 708), (872, 708)], 6, BOX_RIM)
    # faint corrugation lines
    c.polyline([(172, 792), (852, 792)], 3, BOX_LINE, 0.25)
    c.polyline([(172, 872), (852, 872)], 3, BOX_LINE, 0.25)


def draw_paws(c):
    for px in (405, 619):
        # soft shadow of the paw on the box front
        c.fill_ellipse(px, 748, 56, 12, SHADOW, 0.3)
        # paw draped over the rim
        c.round_rect(px - 50, 668, px + 50, 742, 30, FUR)
        c.fill_ellipse(px, 700, 50, 34, FUR_LIGHT, 0.35)
        # toe separations
        c.polyline([(px - 17, 712), (px - 17, 736)], 4, FUR_DARK, 0.7)
        c.polyline([(px + 17, 712), (px + 17, 736)], 4, FUR_DARK, 0.7)


def render():
    c = Canvas()
    draw_background(c)
    draw_box_back(c)
    draw_tail(c)
    draw_body_and_head(c)
    draw_face(c)
    draw_box_front(c)
    draw_paws(c)
    return c.to_rgb()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    rgb = render()
    png = encode_png(1024, 1024, rgb)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes, sha256 %s)"
          % (path, len(png), hashlib.sha256(png).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
