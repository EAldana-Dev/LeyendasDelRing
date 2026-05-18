"""Lienzo de píxeles (Surface) con primitivas de dibujo y composición de capas.
"""

import math

from .util import mix, shade


class Surface:
    def __init__(self, w, h, fill=-1):
        self.w = w
        self.h = h
        self.px = [fill] * (w * h)
        self.bx0, self.by0, self.bx1, self.by1 = w, h, -1, -1

    def _bb(self, x0, y0, x1, y1):
        if x0 < self.bx0:
            self.bx0 = x0
        if y0 < self.by0:
            self.by0 = y0
        if x1 > self.bx1:
            self.bx1 = x1
        if y1 > self.by1:
            self.by1 = y1

    def put(self, x, y, c):
        if x < 0 or y < 0:
            return
        x = int(x)
        y = int(y)
        if x < self.w and y < self.h:
            self.px[y * self.w + x] = c
            self._bb(x, y, x, y)

    def get(self, x, y):
        x = int(x)
        y = int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y * self.w + x]
        return -1

    def rect(self, x0, y0, x1, y1, c):
        x0 = max(0, int(round(x0)))
        x1 = min(self.w, int(round(x1)))
        y0 = max(0, int(round(y0)))
        y1 = min(self.h, int(round(y1)))
        if x1 <= x0 or y1 <= y0:
            return
        row = [c] * (x1 - x0)
        w = self.w
        for y in range(y0, y1):
            self.px[y * w + x0:y * w + x1] = row
        self._bb(x0, y0, x1 - 1, y1 - 1)

    def line(self, x0, y0, x1, y1, c):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for k in range(n + 1):
            t = k / n
            self.put(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, c)

    def capsule(self, ax, ay, bx, by, r, c):
        w, h = self.w, self.h
        x0 = max(0, int(min(ax, bx) - r))
        x1 = min(w - 1, int(max(ax, bx) + r) + 1)
        y0 = max(0, int(min(ay, by) - r))
        y1 = min(h - 1, int(max(ay, by) + r) + 1)
        if x1 < x0 or y1 < y0:
            return
        dx = bx - ax
        dy = by - ay
        l2 = dx * dx + dy * dy
        r2 = r * r
        px = self.px
        hit = False
        for y in range(y0, y1 + 1):
            cy = y + 0.5
            row = y * w
            for x in range(x0, x1 + 1):
                cx = x + 0.5
                if l2 > 1e-9:
                    t = ((cx - ax) * dx + (cy - ay) * dy) / l2
                    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                else:
                    t = 0.0
                ex = ax + t * dx - cx
                ey = ay + t * dy - cy
                if ex * ex + ey * ey <= r2:
                    px[row + x] = c
                    hit = True
        if hit:
            self._bb(x0, y0, x1, y1)

    def ellipse(self, cx, cy, rx, ry, c):
        w = self.w
        px = self.px
        y0 = max(0, int(cy - ry))
        y1 = min(self.h - 1, int(cy + ry) + 1)
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if dy * dy > 1:
                continue
            hw = rx * math.sqrt(1 - dy * dy)
            a = int(math.ceil(cx - hw - 0.5))
            b = int(math.floor(cx + hw - 0.5))
            if b < a:
                a = b = int(cx)
            a = max(0, a)
            b = min(w - 1, b)
            for x in range(a, b + 1):
                px[y * w + x] = c
            self._bb(a, y, b, y)

    def poly(self, pts, cd, cm, cl, facing):
        """Polígono convexo con sombreado lateral (atrás oscuro, frente claro)."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)) + 1)
        n = len(pts)
        w = self.w
        px = self.px
        for y in range(y0, y1 + 1):
            cy = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= cy < by) or (by <= cy < ay):
                    xs.append(ax + (cy - ay) * (bx - ax) / (by - ay))
            if len(xs) < 2:
                continue
            xl = min(xs)
            xr = max(xs)
            a = max(0, int(math.ceil(xl - 0.5)))
            b = min(w - 1, int(math.floor(xr - 0.5)))
            if b < a:
                continue
            span = max(1e-6, xr - xl)
            row = y * w
            for x in range(a, b + 1):
                u = (x + 0.5 - xl) / span
                if facing < 0:
                    u = 1 - u
                px[row + x] = cd if u < 0.22 else (cl if u > 0.70 else cm)
            self._bb(a, y, b, y)

    def tint_ellipse(self, cx, cy, rx, ry, k=None, toward=None, t=0.0):
        w = self.w
        px = self.px
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, int(cy - ry)), min(self.h - 1, int(cy + ry) + 1) + 1):
            dy = (y + 0.5 - cy) / ry
            if dy * dy > 1:
                continue
            hw = rx * math.sqrt(1 - dy * dy)
            for x in range(max(0, int(cx - hw)), min(w - 1, int(cx + hw)) + 1):
                i = y * w + x
                if k is not None:
                    px[i] = shade(px[i], k)
                else:
                    px[i] = mix(px[i], toward, t)


def composite(dst, layer, dx, dy, outline=0x0B0908):
    """Pega una capa (pixeles -1 = transparentes) con contorno oscuro."""
    if layer.bx1 < 0:
        return
    dx = int(round(dx))
    dy = int(round(dy))
    lw, lh = layer.w, layer.h
    src = layer.px
    out = dst.px
    dw, dh = dst.w, dst.h
    for y in range(max(0, layer.by0 - 1), min(lh, layer.by1 + 2)):
        cy = y + dy
        if cy < 0 or cy >= dh:
            continue
        row = y * lw
        crow = cy * dw
        for x in range(max(0, layer.bx0 - 1), min(lw, layer.bx1 + 2)):
            cx = x + dx
            if cx < 0 or cx >= dw:
                continue
            v = src[row + x]
            if v != -1:
                out[crow + cx] = v
            elif ((x > 0 and src[row + x - 1] != -1) or (x < lw - 1 and src[row + x + 1] != -1)
                  or (y > 0 and src[row - lw + x] != -1) or (y < lh - 1 and src[row + lw + x] != -1)):
                out[crow + cx] = outline
