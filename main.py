#!/usr/bin/env python3
"""One image: a penguin on the night shift at a tiny lighthouse.

Original code-drawn picture, pure Python standard library only.
A span rasteriser (ellipses, polygons, capsules) renders at 2x and
box-downsamples to a 1024x1024 PNG written to /output/entry.png.
No external assets, no image libraries, no fonts.
"""
import math
import os
import struct
import zlib

S = 2            # supersample factor
W = H = 1024
FW = FH = W * S  # frame size


def C(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (0, 2, 4))


# palette: deep night blues, one warm lamp, penguin ink and cream
SKY_TOP = C("101a3d")
SKY_BOT = C("2b3a6e")
SEA_TOP = C("1d3a63")
SEA_BOT = C("12264a")
MOON = C("f6e7bd")
STAR = C("ffeec4")
BEAM = C("ffcf5c")
LAMP = C("fff3b0")
ROCK = C("3c4a6b")
ROCK_D = C("2c3854")
TOWER = C("f4ead8")
TOWER_RED = C("d64550")
ROOF = C("31406e")
INK = C("1d2438")       # penguin back
INK_SOFT = C("2c3652")
BELLY = C("fff6e6")
BEAK = C("f59a3c")
FEET = C("e8833a")
CAP = C("31517d")
CAP_BAND = C("fff6e6")
SCARF = C("2ea8a0")
SCARF_D = C("23857e")
COCOA = C("8a5a3b")
MUG = C("d64550")
HULL = C("7a4a2f")
HULL_D = C("5d3822")
SAIL = C("f7ecd4")
CHEEK = C("f2a0a0")
WHITE = C("ffffff")


class Canvas:
    def __init__(self):
        self.rows = [bytearray(FW * 3) for _ in range(FH)]

    def span(self, y, x0, x1, col, alpha=1.0):
        if y < 0 or y >= FH:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(FW - 1, int(round(x1)))
        if x1 < x0:
            return
        row = self.rows[y]
        r, g, b = col
        if alpha >= 1.0:
            seg = bytes((r, g, b)) * (x1 - x0 + 1)
            row[x0 * 3:(x1 + 1) * 3] = seg
        else:
            ia = 1.0 - alpha
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(r * alpha + row[i] * ia)
                row[i + 1] = int(g * alpha + row[i + 1] * ia)
                row[i + 2] = int(b * alpha + row[i + 2] * ia)

    def vgrad(self, y0, y1, top, bot):
        for y in range(int(y0 * S), int(y1 * S)):
            t = (y / S - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, FW - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if rot == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                d = (y - cy) / ry
                if abs(d) > 1:
                    continue
                dx = rx * math.sqrt(1 - d * d)
                self.span(y, cx - dx, cx + dx, col, alpha)
        else:
            # rotated ellipse by sampling rows of the bounding box
            ca, sa = math.cos(rot), math.sin(rot)
            ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
            exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
            for y in range(int(cy - exty), int(cy + exty) + 1):
                xs = []
                for x in range(int(cx - ext), int(cx + ext) + 1, 2):
                    px, py = x - cx, y - cy
                    u = (px * ca + py * sa) / rx
                    v = (-px * sa + py * ca) / ry
                    if u * u + v * v <= 1.0:
                        xs.append(x)
                if xs:
                    self.span(y, min(xs), max(xs) + 1, col, alpha)

    def poly(self, pts, col, alpha=1.0):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], col, alpha)

    def capsule(self, x0, y0, x1, y1, r, col, alpha=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / (r * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, col, alpha)

    def ring(self, cx, cy, rx, ry, thick, col, alpha=1.0):
        # outline by drawing outer then punching with background is wrong
        # over gradients, so stamp small circles along the ellipse path
        steps = 90
        for i in range(steps):
            a = 2 * math.pi * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         thick, thick, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, thick, col, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * 40))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         thick, thick, col, alpha)

    def downsample_png(self, path):
        raw = bytearray()
        for y in range(H):
            raw.append(0)
            r0 = self.rows[2 * y]
            r1 = self.rows[2 * y + 1]
            for x in range(W):
                i = 6 * x
                raw.append((r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) // 4)
                raw.append((r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) // 4)
                raw.append((r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) // 4)
        comp = zlib.compress(bytes(raw), 9)

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", comp)
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


def star(cv, x, y, r):
    cv.poly([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
             (x + r * 0.28, y + r * 0.28), (x, y + r),
             (x - r * 0.28, y + r * 0.28), (x - r, y),
             (x - r * 0.28, y - r * 0.28)], STAR)


def boat(cv, x, y, scale, flip=1):
    """A sleepy little boat: hull, mast, droopy sail, closed-eye Zzz."""
    s = scale
    # wake
    cv.ellipse(x, y + 34 * s, 78 * s, 10 * s, C("7fa6d9"), 0.35)
    # hull
    cv.poly([(x - 72 * s, y), (x + 72 * s, y), (x + 48 * s, y + 34 * s),
             (x - 48 * s, y + 34 * s)], HULL)
    cv.poly([(x - 72 * s, y), (x + 72 * s, y), (x + 66 * s, y + 12 * s),
             (x - 66 * s, y + 12 * s)], HULL_D)
    # mast and droopy sail (sagging like a sleepy eyelid)
    cv.capsule(x, y, x, y - 104 * s, 4 * s, HULL_D)
    cv.poly([(x + 6 * s * flip, y - 100 * s),
             (x + 58 * s * flip, y - 34 * s),
             (x + 34 * s * flip, y - 52 * s),
             (x + 6 * s * flip, y - 44 * s)], SAIL)
    # closed eye on the hull: a happy sleeping curve
    cv.arc(x - 26 * s * flip, y + 8 * s, 13 * s, 9 * s,
           math.radians(15), math.radians(165), 3.2 * s, C("2c1c10"))
    # Zzz drifting up, drawn as three strokes each
    for i, (zx, zy, zs) in enumerate([(44, -104, 12), (64, -128, 15),
                                      (88, -156, 19)]):
        zx = x + zx * s * flip
        zy = y + zy * s
        zs = zs * s
        col = C("cfe0ff")
        cv.capsule(zx - zs / 2, zy - zs / 2, zx + zs / 2, zy - zs / 2,
                   3.4 * s, col, 0.9)
        cv.capsule(zx + zs / 2, zy - zs / 2, zx - zs / 2, zy + zs / 2,
                   3.4 * s, col, 0.9)
        cv.capsule(zx - zs / 2, zy + zs / 2, zx + zs / 2, zy + zs / 2,
                   3.4 * s, col, 0.9)


def draw():
    cv = Canvas()
    # night sky and sea
    cv.vgrad(0, 700, SKY_TOP, SKY_BOT)
    cv.vgrad(700, 1024, SEA_TOP, SEA_BOT)

    # stars, fixed pattern so the picture is deterministic
    stars = [(70, 90, 7), (180, 160, 5), (300, 70, 6), (430, 130, 5),
             (90, 300, 5), (240, 260, 4), (560, 80, 6), (660, 170, 4),
             (760, 90, 5), (950, 300, 6), (880, 420, 4), (60, 470, 4),
             (150, 560, 5), (960, 560, 4), (520, 220, 4), (380, 330, 4)]
    for x, y, r in stars:
        star(cv, x, y, r)
    # moon, top right, with a sleepy closed eye
    cv.ellipse(892, 128, 62, 62, MOON)
    cv.ellipse(868, 112, 12, 12, C("e8d5a8"))
    cv.ellipse(916, 150, 9, 9, C("e8d5a8"))
    cv.arc(892, 122, 26, 18, math.radians(20), math.radians(160), 4,
           C("8a743f"))

    # distant wave lines
    for i, (wy, wx, wl) in enumerate([(742, 120, 90), (780, 860, 110),
                                      (824, 90, 70), (880, 900, 80),
                                      (930, 160, 100), (960, 820, 90),
                                      (760, 480, 60), (900, 520, 70)]):
        cv.arc(wx, wy, wl / 2, 12, math.radians(200), math.radians(340),
               3.5, C("6f97c8"), 0.55)

    # warm lamp beams first, so everything else sits on top
    lamp_x, lamp_y = 742, 318
    glow = C("ffe9a8")  # pale warm tint: alpha yellow over navy reads grey
    cv.poly([(lamp_x, lamp_y), (30, 560), (30, 760)], glow, 0.72)
    cv.poly([(lamp_x, lamp_y), (1010, 470), (1010, 660)], glow, 0.62)
    cv.poly([(lamp_x, lamp_y), (120, 610), (120, 720)], glow, 0.68)
    cv.ellipse(lamp_x, lamp_y, 96, 96, glow, 0.45)
    cv.ellipse(lamp_x, lamp_y, 66, 66, glow, 0.50)

    # rocky island
    cv.poly([(250, 800), (330, 706), (520, 668), (740, 676),
             (862, 736), (884, 812), (760, 852), (420, 852), (282, 836)],
            ROCK)
    cv.poly([(330, 706), (520, 668), (740, 676), (862, 736),
             (700, 742), (460, 730), (356, 744)], ROCK_D, 0.55)
    cv.ellipse(560, 856, 330, 26, C("7fa6d9"), 0.30)

    # ---- tiny lighthouse, right side, shorter than the penguin ----
    tx = 742  # tower centre
    # tapered tower with red bands
    cv.poly([(tx - 58, 700), (tx + 58, 700), (tx + 42, 392),
             (tx - 42, 392)], TOWER)
    for band_y, half in [(640, 54), (540, 49), (446, 45)]:
        cv.poly([(tx - half, band_y + 44), (tx + half, band_y + 44),
                 (tx + half - 3, band_y), (tx - half + 3, band_y)],
                TOWER_RED)
    # little door and window, both glowing warm
    cv.poly([(tx - 20, 700), (tx + 20, 700), (tx + 20, 646),
             (tx - 20, 646)], ROOF)
    cv.ellipse(tx, 646, 20, 16, ROOF)
    cv.ellipse(tx, 676, 5, 5, LAMP)
    cv.ellipse(tx, 500, 13, 17, LAMP)
    cv.ring(tx, 500, 13, 17, 3, ROOF)
    # gallery deck, lamp room, roof
    cv.poly([(tx - 64, 396), (tx + 64, 396), (tx + 56, 372),
             (tx - 56, 372)], ROOF)
    for rx in range(-52, 56, 13):  # railing posts
        cv.capsule(tx + rx, 372, tx + rx, 348, 2.6, ROOF)
    cv.capsule(tx - 56, 348, tx + 56, 348, 3, ROOF)
    cv.poly([(tx - 40, 372), (tx + 40, 372), (tx + 40, 282),
             (tx - 40, 282)], C("ffe9a8"))
    cv.ellipse(lamp_x, lamp_y, 30, 32, LAMP)
    cv.ellipse(lamp_x, lamp_y, 15, 15, WHITE)
    for mx in (-40, 40):  # lamp-room corner posts only, bulb stays visible
        cv.capsule(tx + mx, 372, tx + mx, 282, 3.4, ROOF)
    cv.capsule(tx - 40, 282, tx + 40, 282, 3.4, ROOF)
    cv.poly([(tx - 58, 284), (tx + 58, 284), (tx, 218)], TOWER_RED)
    cv.ellipse(tx, 216, 9, 9, LAMP)

    # ---- the penguin: big, round, on tiptoe, half asleep ----
    px, py = 408, 520  # body centre
    # feet first, one flat, one tiptoe reaching up toward the lamp
    cv.ellipse(px - 74, 806, 56, 17, FEET)
    cv.ellipse(px + 82, 800, 54, 16, FEET, rot=-0.28)
    # body
    cv.ellipse(px, py + 40, 168, 252, INK)
    cv.ellipse(px - 18, py + 96, 118, 182, BELLY)
    # left flipper down, holding a mug of cocoa
    cv.ellipse(px - 168, py + 96, 42, 118, INK, rot=0.42)
    # right flipper stretched up to the lamp-room crank
    cv.capsule(px + 128, py - 30, 648, 392, 34, INK)
    cv.ellipse(656, 388, 30, 24, INK, rot=-0.5)
    # crank handle the flipper is turning
    cv.capsule(668, 372, 700, 348, 6, C("8a743f"))
    cv.ellipse(704, 346, 11, 11, TOWER_RED)
    # head merged with body: face patch
    cv.ellipse(px + 6, py - 128, 104, 96, BELLY)
    # cheeks
    cv.ellipse(px - 72, py - 92, 24, 15, CHEEK, 0.75)
    cv.ellipse(px + 84, py - 92, 24, 15, CHEEK, 0.75)
    # sleepy half-closed eyes: heavy lids, one eye nearly shut
    cv.ellipse(px - 40, py - 140, 15, 17, INK)
    cv.ellipse(px + 52, py - 140, 15, 17, INK)
    cv.ellipse(px - 35, py - 147, 5, 6, WHITE)
    cv.ellipse(px + 57, py - 147, 5, 6, WHITE)
    cv.poly([(px - 62, py - 168), (px - 18, py - 168),
             (px - 18, py - 146), (px - 62, py - 140)], BELLY)
    cv.poly([(px + 30, py - 168), (px + 74, py - 168),
             (px + 74, py - 138), (px + 30, py - 146)], BELLY)
    cv.arc(px - 40, py - 152, 22, 12, math.radians(180),
           math.radians(360), 4, INK)
    cv.arc(px + 52, py - 152, 22, 12, math.radians(180),
           math.radians(360), 4, INK)
    # small yawning beak, open
    cv.ellipse(px + 8, py - 96, 30, 20, BEAK)
    cv.ellipse(px + 8, py - 90, 17, 11, C("7a3b2e"))
    cv.ellipse(px + 8, py - 84, 10, 6, C("e88a8a"))
    # nightcap, flopped over, pompom dangling by one ear
    cv.poly([(px - 104, py - 196), (px + 104, py - 196),
             (px + 40, py - 300), (px - 30, py - 316),
             (px - 120, py - 262)], CAP)
    cv.capsule(px - 30, py - 312, px - 138, py - 238, 26, CAP)
    cv.ellipse(px - 146, py - 226, 27, 27, CAP_BAND)
    cv.poly([(px - 112, py - 214), (px + 112, py - 214),
             (px + 104, py - 178), (px - 104, py - 178)], CAP_BAND)
    star(cv, px + 10, py - 262, 17)
    # scarf round the neck, tail flying in the sea breeze
    cv.poly([(px - 118, py - 34), (px + 124, py - 34),
             (px + 112, py + 14), (px - 106, py + 14)], SCARF)
    for sx in (-70, -24, 22, 68):
        cv.poly([(px + sx, py - 34), (px + sx + 16, py - 34),
                 (px + sx + 12, py + 14), (px + sx - 4, py + 14)], SCARF_D)
    cv.poly([(px - 106, py + 2), (px - 196, py + 66),
             (px - 168, py + 104), (px - 88, py + 34)], SCARF_D)
    for i in range(4):
        cv.capsule(px - 192 + i * 9, py + 72 + i * 8,
                   px - 204 + i * 9, py + 96 + i * 8, 3.4, SCARF)
    # mug of cocoa in the low flipper, steam curling
    mx, my = px - 196, py + 196
    cv.poly([(mx - 34, my - 30), (mx + 34, my - 30), (mx + 28, my + 34),
             (mx - 28, my + 34)], MUG)
    cv.ellipse(mx, my - 30, 34, 10, COCOA)
    cv.ellipse(mx - 8, my - 32, 12, 5, C("c99b72"))
    cv.arc(mx + 40, my + 2, 17, 22, math.radians(-80),
           math.radians(80), 6, MUG)
    for sx in (-14, 10):  # steam: two short wavy vertical strokes
        pts = [(mx + sx, my - 44), (mx + sx - 7, my - 62),
               (mx + sx + 6, my - 80), (mx + sx - 4, my - 98)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            cv.capsule(ax, ay, bx, by, 3.4, C("dfe9ff"), 0.85)
    # flipper tip tucked behind the mug handle, holding it
    cv.ellipse(mx + 38, my - 18, 16, 30, INK, rot=0.6)
    # belly pocket patch with a tiny spare bulb: the joke in one detail
    cv.ellipse(px + 44, py + 168, 40, 34, C("f3e2c2"))
    cv.ellipse(px + 44, py + 160, 15, 15, LAMP)
    cv.poly([(px + 36, py + 172), (px + 52, py + 172),
             (px + 50, py + 184), (px + 38, py + 184)], C("8a743f"))

    # sleepy boats in the beam, foreground corners
    boat(cv, 150, 896, 1.0, flip=-1)
    boat(cv, 892, 922, 0.82, flip=1)
    # a third tiny boat far off, right in the light path
    boat(cv, 96, 726, 0.46, flip=1)

    # foreground wave sparkles where the beam lands
    for wx, wy in [(210, 820), (300, 900), (820, 820), (700, 940),
                   (120, 960), (940, 780)]:
        cv.arc(wx, wy, 34, 10, math.radians(200), math.radians(340),
               3.5, C("a9c8ee"), 0.7)

    return cv


def main():
    cv = draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    n = cv.downsample_png(out)
    print(f"wrote {out}: {n} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
