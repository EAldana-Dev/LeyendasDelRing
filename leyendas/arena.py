"""El ring y el público (fondo pre-dibujado y proyección 2.5D), y el fondo de los menús.
"""

import math
import random

from .config import C_GOLD, DEPTH_K, RING_D, RING_W
from .util import clamp, mix, shade
from .font import big_text
from .surface import Surface


CROWD_SKIN = [0xF0C8A8, 0xE0AC80, 0xB07848, 0x8A5A38, 0x5C3A24, 0xD8A07A]
CROWD_SHIRT = [0x8C1C1C, 0x1C3C8C, 0x2A2A2A, 0xDDDDDD, 0x2E6B2E, 0x6B4F1C, 0x5A2A6B, 0x9A9A9A]


class Arena:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.y_near = H * 0.945
        self.far_k = 0.76
        ppm_h = (self.y_near - 3) / (RING_D * DEPTH_K + 2.2 * self.far_k)
        ppm_w = W * 0.84 / RING_W
        self.ppm = max(4.0, min(ppm_h, ppm_w))
        self.depth_px = RING_D * self.ppm * DEPTH_K
        self.y_far = self.y_near - self.depth_px
        self.cx = W / 2
        self.bg = Surface(W, H, 0)
        self.front = []
        self.crowd_top = 4
        self.crowd = []          # (x, y, piel, camisa) de la gente que se ve detrás del ring
        self._build()

    def proj(self, x, z):
        t = z / RING_D
        k = self.far_k + (1 - self.far_k) * t
        ppm = self.ppm * k
        return self.cx + (x - RING_W / 2) * ppm, self.y_far + self.depth_px * t, ppm

    def _build(self):
        W, H = self.W, self.H
        cv = self.bg
        rnd = random.Random(7)
        for y in range(H):
            cv.rect(0, y, W, y + 1, mix(0x040408, 0x16121F, y / max(1, H - 1)))
        for x in range(6, W, 16):
            cv.rect(x, 0, x + 3, 1, 0xFFF6D5)
            cv.rect(x - 1, 1, x + 4, 2, 0x5A5238)
        top = max(3, int(H * 0.07))
        self.crowd_top = top
        y = top
        while y < H - 1:
            prox = clamp((y - top) / max(1.0, self.y_far - top), 0, 1.3)
            k0 = 0.20 + 0.42 * prox
            x = rnd.randint(0, 3)
            while x < W:
                k = k0 * rnd.uniform(0.55, 1.0)
                sk = shade(rnd.choice(CROWD_SKIN), k)
                shirt = shade(rnd.choice(CROWD_SHIRT), k * 0.8)
                cv.rect(x - 1, y + 1, x + 2, y + 3, shirt)
                cv.put(x, y, sk)
                self.crowd.append((x, y, sk, shirt))
                if rnd.random() < 0.5:
                    cv.put(x + 1, y, sk)
                x += rnd.randint(3, 5)
            y += 3

        Lx, Rx, Fz, Nz = -0.30, RING_W + 0.30, -0.25, RING_D + 0.25
        yf = self.proj(0, Fz)[1]
        # sólo la gente por encima de la cuerda de arriba (lo demás lo tapan el ring y las cuerdas)
        self.crowd = [c for c in self.crowd if c[1] + 3 < yf - 1.25 * self.ppm * self.far_k]
        yn = self.proj(0, Nz)[1]
        # apron (faldón del ring)
        axl = self.proj(Lx - 0.1, Nz)[0]
        axr = self.proj(Rx + 0.1, Nz)[0]
        for yy in range(int(yn), H):
            cv.rect(axl, yy, axr + 1, yy + 1, mix(0x1E3370, 0x0E1838, (yy - yn) / max(1, H - yn)))
        cv.rect(axl, int(yn), axr + 1, int(yn) + 1, 0xC9A43A)
        # lona
        for yy in range(int(yf), int(yn) + 1):
            z = (yy + 0.5 - self.y_far) * RING_D / self.depth_px
            xl = self.proj(Lx, z)[0]
            xr = self.proj(Rx, z)[0]
            t = clamp((z - Fz) / (Nz - Fz), 0, 1)
            cv.rect(xl, yy, xr + 1, yy + 1, mix(0x8F949E, 0xD5D8DE, t))
        mx_, my_, mp = self.proj(RING_W / 2, RING_D / 2)
        ry = 1.15 * self.depth_px / RING_D
        cv.tint_ellipse(mx_, my_, 1.15 * mp, ry, toward=0x23407A, t=0.30)
        cv.tint_ellipse(mx_, my_, 0.85 * mp, ry * 0.74, toward=0xD5D8DE, t=0.45)
        # postes y cuerdas del fondo y laterales
        ropes = [(0.42, 0x2E5CB8), (0.82, 0xEEEEEE), (1.22, 0xC0392B)]

        def post_pt(x, z, h):
            px_, py_, pp = self.proj(x, z)
            return px_, py_ - h * pp

        def draw_post(surf, x, z, pad):
            px_, py_, pp = self.proj(x, z)
            w = max(2.0, 0.11 * pp)
            surf.rect(px_ - w / 2, py_ - 1.40 * pp, px_ + w / 2, py_, 0x8D93A3)
            surf.rect(px_ - w / 2, py_ - 1.40 * pp, px_ - w / 2 + 1, py_, 0xC9CED8)
            surf.rect(px_ - w / 2 - 1, py_ - 1.36 * pp, px_ + w / 2 + 1, py_ - 0.32 * pp, pad)
            surf.rect(px_ - w / 2 - 1, py_ - 1.36 * pp, px_ - w / 2, py_ - 0.32 * pp, shade(pad, 1.25))

        for h, c in ropes:
            a = post_pt(Lx, Fz, h)
            b = post_pt(Rx, Fz, h)
            cv.line(a[0], a[1], b[0], b[1], shade(c, 0.8))
        draw_post(cv, Lx, Fz, 0xB02020)
        draw_post(cv, Rx, Fz, 0x2040B0)
        for h, c in ropes:
            for xx in (Lx, Rx):
                a = post_pt(xx, Fz, h)
                b = post_pt(xx, Nz, h)
                cv.line(a[0], a[1], b[0], b[1], shade(c, 0.9))
        # capa frontal (por delante de los peleadores)
        fl = Surface(W, H, -1)
        for h, c in ropes:
            a = post_pt(Lx, Nz, h)
            b = post_pt(Rx, Nz, h)
            fl.line(a[0], a[1], b[0], b[1], c)
            fl.line(a[0], a[1] + 1, b[0], b[1] + 1, shade(c, 0.6))
        draw_post(fl, Lx, Nz, 0xD02828)
        draw_post(fl, Rx, Nz, 0x2850D0)
        self.front = [(i, c) for i, c in enumerate(fl.px) if c != -1]
        # textos del faldón
        if H - yn >= 7:
            big_text(cv, "LEYENDAS DEL RING", self.cx, yn + 2, 1, C_GOLD)

    def draw_crowd(self, cv, excite, t):
        """El público se levanta, salta y alza los brazos según la emoción (0..1)."""
        if excite < 0.05 or not self.crowd:
            return
        thr = int(1000 * min(1.0, excite * 1.1))
        arms = excite > 0.45
        for i, (x, y, sk, shirt) in enumerate(self.crowd):
            if (i * 2654435761) % 1000 >= thr:
                continue
            up = 1 if math.sin(t * 11 + i * 1.7) > 0 else 0
            skb = shade(sk, 1.25)
            cv.rect(x - 1, y + 1 - up, x + 2, y + 3 - up, shade(shirt, 1.2))
            cv.put(x, y - up, skb)
            if arms:
                cv.put(x - 1, y - 1 - up, skb)
                cv.put(x + 2, y - 1 - up, skb)

    def draw_front(self, cv):
        px = cv.px
        for i, c in self.front:
            px[i] = c


def menu_bg(W, H):
    cv = Surface(W, H, 0)
    for y in range(H):
        cv.rect(0, y, W, y + 1, mix(0x07060C, 0x1C1626, y / max(1, H - 1)))
    rnd = random.Random(3)
    for _ in range(W * H // 60):
        cv.put(rnd.randrange(W), rnd.randrange(int(H * 0.7)), shade(0x8888AA, rnd.uniform(0.15, 0.45)))
    return cv
