"""Utilidades: matemáticas, manejo de color (RGB, sombreado, 256 colores) y texto.
"""

import math


def clamp(v, a, b):
    return a if v < a else (b if v > b else v)


def angdiff(a, b):
    """a - b normalizado a [-pi, pi]."""
    return (a - b + math.pi) % math.tau - math.pi


def rgb(c):
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def pack(r, g, b):
    return (int(clamp(r, 0, 255)) << 16) | (int(clamp(g, 0, 255)) << 8) | int(clamp(b, 0, 255))


_SHADE = {}


def shade(c, k):
    key = (c, k)
    v = _SHADE.get(key)
    if v is None:
        r, g, b = rgb(c)
        v = pack(r * k, g * k, b * k)
        if len(_SHADE) > 60000:
            _SHADE.clear()
        _SHADE[key] = v
    return v


def mix(a, b, t):
    ar, ag, ab = rgb(a)
    br, bg, bb = rgb(b)
    return pack(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)


_LV = [0, 95, 135, 175, 215, 255]


def to256(c):
    r, g, b = rgb(c)

    def ci(v):
        return min(range(6), key=lambda i: abs(_LV[i] - v))

    ri, gi, bi = ci(r), ci(g), ci(b)
    cr, cg, cb = _LV[ri], _LV[gi], _LV[bi]
    cidx = 16 + 36 * ri + 6 * gi + bi
    gray = (r + g + b) // 3
    g2 = int(clamp(round((gray - 8) / 10), 0, 23))
    gv = 8 + 10 * g2
    dc = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
    dg = (r - gv) ** 2 + (g - gv) ** 2 + (b - gv) ** 2
    return cidx if dc <= dg else 232 + g2


def wrap(text, width):
    out = []
    for para in text.split('\n'):
        line = ''
        for w in para.split(' '):
            if len(line) + len(w) + (1 if line else 0) > width:
                out.append(line)
                line = w
            else:
                line = (line + ' ' + w) if line else w
        out.append(line)
    return out
