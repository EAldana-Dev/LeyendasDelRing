#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LEYENDAS DEL RING  -  boxeo en la terminal
==========================================
Un juego de Salchicharito.

Pelea de box 2.5D con gráficos de "pixel art" en la terminal (medios bloques
a color), rounds con reloj, jueces, derribos con cuenta de protección,
cansancio (aire), estadísticas de golpes conectados y boxeadores reales.

Ejecuta:   python3 boxing.py          (terminal grande: 160x48 o más se ve mejor)
           python3 boxing.py --demo   (CPU vs CPU)

Controles en pelea
------------------
  A / D  o  ← / →   moverse a la izquierda / derecha
  W / S  o  ↑ / ↓   moverse por el ring (hacia el fondo / hacia el frente)
                    Los boxeadores giran en 3D: se ven de perfil, de frente y
                    de espaldas. Siempre te volteas hacia el rival, pero con
                    velocidad limitada: si te pivotea, quedas de costado.
  Q / E             pivote / pivote dinámico: giras ALREDEDOR del rival
                    (W/A/S/D eligen el lado) para zafarte y abrir ángulo
  F / R / C         finta / entrada / salida
  J  jab            K  recto            L  gancho
  I  uppercut       U  gancho al cuerpo O  esquiva (slip) -> abre contragolpe
  ESPACIO           guardia alta (se mantiene presionada en terminales con
                    protocolo de teclado kitty: Ghostty, Kitty, WezTerm, Foot,
                    Alacritty...; en las demás, la guardia se alterna)
  P / ESC           pausa

Además
------
  · Modo CARRERA: vence a 8 leyendas en escalera (se guarda en
    ~/.local/share/leyendas_del_ring/carrera.json).
  · Entre rounds tu entrenador te habla y eliges qué hacer (20 s para decidir).
  · Siluetas de daño tipo semáforo (cabeza, ojos, cuerpo). Un ojo cerrado no
    ve venir los golpes de ese lado; si llega al rojo, el médico para la pelea.
  · Réferi en el ring (separa los amarres y cuenta), cuerdas que castigan y una
    CPU que aprende tus patrones. Repetición en cámara lenta de los KO.

Variables de entorno: BOXEO_COLOR=256 (forzar 256 colores),
                      BOXEO_NO_KITTY=1 (no usar protocolo de teclado kitty)
"""

import collections
import json
import math
import os
import random
import re
import select
import sys
import termios
import time
import tty
import types

# ════════════════════════════════════════════════════════════════════════════
#  Configuración
# ════════════════════════════════════════════════════════════════════════════

FPS = 30
MIN_COLS, MIN_ROWS = 100, 30
HUD_TOP, HUD_BOT = 4, 2
RING_W, RING_D = 5.8, 4.4          # metros (ancho x profundidad del ring)
DEPTH_K = 0.32                     # cuánto se aplasta la profundidad en pantalla (vista elevada)
RING_MIN = 0.35                    # distancia mínima a las cuerdas
DMG_SCALE = 0.52
EYE_START, EYE_FULL, EYE_DOCTOR = 18.0, 60.0, 95.0   # daño acumulado en cada ojo
LIVER_FULL = 45.0                                     # daño acumulado en el hígado para el rojo

ROUND_OPTS = [3, 6, 12]
LEN_OPTS = [60, 90, 180]

C_RED = 0xFF5A4E
C_BLUE = 0x5AA0FF
C_GOOD = 0x7CFC8A
C_BAD = 0xFF6B6B
C_WARN = 0xFFD166
C_INFO = 0x9ECBFF
C_GOLD = 0xF5C542
C_WHITE = 0xF0F0F0
C_DIM = 0x8A8A9A
C_PANEL = 0x10101A
C_HUD = 0x0B0B12


# ════════════════════════════════════════════════════════════════════════════
#  Color
# ════════════════════════════════════════════════════════════════════════════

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


# ════════════════════════════════════════════════════════════════════════════
#  Fuente pixel 3x5 para textos grandes
# ════════════════════════════════════════════════════════════════════════════

_F = {
    'A': ".#.|#.#|###|#.#|#.#", 'B': "##.|#.#|##.|#.#|##.", 'C': ".##|#..|#..|#..|.##",
    'D': "##.|#.#|#.#|#.#|##.", 'E': "###|#..|##.|#..|###", 'F': "###|#..|##.|#..|#..",
    'G': ".##|#..|#.#|#.#|.##", 'H': "#.#|#.#|###|#.#|#.#", 'I': "###|.#.|.#.|.#.|###",
    'J': "..#|..#|..#|#.#|.#.", 'K': "#.#|#.#|##.|#.#|#.#", 'L': "#..|#..|#..|#..|###",
    'M': "#.#|###|###|#.#|#.#", 'N': "##.|#.#|#.#|#.#|#.#", 'O': ".#.|#.#|#.#|#.#|.#.",
    'P': "##.|#.#|##.|#..|#..", 'Q': ".#.|#.#|#.#|##.|.##", 'R': "##.|#.#|##.|#.#|#.#",
    'S': ".##|#..|.#.|..#|##.", 'T': "###|.#.|.#.|.#.|.#.", 'U': "#.#|#.#|#.#|#.#|###",
    'V': "#.#|#.#|#.#|#.#|.#.", 'W': "#.#|#.#|###|###|#.#", 'X': "#.#|#.#|.#.|#.#|#.#",
    'Y': "#.#|#.#|.#.|.#.|.#.", 'Z': "###|..#|.#.|#..|###",
    '0': "###|#.#|#.#|#.#|###", '1': ".#.|##.|.#.|.#.|###", '2': "##.|..#|.#.|#..|###",
    '3': "##.|..#|.#.|..#|##.", '4': "#.#|#.#|###|..#|..#", '5': "###|#..|##.|..#|##.",
    '6': ".##|#..|###|#.#|###", '7': "###|..#|.#.|.#.|.#.", '8': "###|#.#|###|#.#|###",
    '9': "###|#.#|###|..#|##.", '!': ".#.|.#.|.#.|...|.#.", '¡': ".#.|...|.#.|.#.|.#.",
    ' ': "...|...|...|...|...", '-': "...|...|###|...|...", '.': "...|...|...|...|.#.",
    ':': "...|.#.|...|.#.|...",
}
FONT = {k: v.split('|') for k, v in _F.items()}


def big_text_width(text, scale):
    return len(text) * 4 * scale - scale


_NOACC = str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN")


def big_text(cv, text, cx, y, scale, color, outline=0x0A0A0A):
    text = text.upper().translate(_NOACC)
    x0 = int(cx - big_text_width(text, scale) / 2)
    y0 = int(y)
    pts = {}
    hh = 5 * scale
    for i, ch in enumerate(text):
        g = FONT.get(ch)
        if not g:
            continue
        gx = x0 + i * 4 * scale
        for ry, row in enumerate(g):
            for rx, c in enumerate(row):
                if c == '#':
                    for sy in range(scale):
                        for sx in range(scale):
                            yy = y0 + ry * scale + sy
                            pts[(gx + rx * scale + sx, yy)] = shade(color, 1.18 - 0.38 * (yy - y0) / hh)
    for (x, yy) in pts:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1), (2, 1), (1, 2)):
            if (x + dx, yy + dy) not in pts:
                cv.put(x + dx, yy + dy, outline)
    for (x, yy), c in pts.items():
        cv.put(x, yy, c)


# ════════════════════════════════════════════════════════════════════════════
#  Superficie de pixeles (2 pixeles por celda de terminal)
# ════════════════════════════════════════════════════════════════════════════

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


# ════════════════════════════════════════════════════════════════════════════
#  Boxeadores
# ════════════════════════════════════════════════════════════════════════════

class Boxer:
    def __init__(self, **kw):
        self.beard = None
        self.mustache = False
        self.socks = None
        self.__dict__.update(kw)


BOXERS = [
    Boxer(name="Muhammad Ali", short="ALI", nick="The Greatest", country="EE.UU.", style="estilista",
          height=1.91, reach=1.08, bulk=1.00, speed=10, power=8, chin=9, stamina=9, defense=9,
          skin=0x6B4228, hair="short", hair_c=0x17100C,
          trunks=0xF0F0F0, stripe=0x161616, gloves=0xC0201E, shoes=0xF2F2F2, socks=0xF2F2F2,
          desc="Flota como mariposa, pica como abeja. Pies rapidísimos y jab letal."),
    Boxer(name="Mike Tyson", short="TYSON", nick="Iron Mike", country="EE.UU.", style="fajador",
          height=1.78, reach=0.95, bulk=1.17, speed=9, power=10, chin=8, stamina=7, defense=8,
          skin=0x4E3020, hair="buzz", hair_c=0x120C09,
          trunks=0x151515, stripe=0x3A3A3A, gloves=0x9A1212, shoes=0x151515,
          desc="Peek-a-boo, ganchos y uppercuts devastadores. Letal en distancia corta."),
    Boxer(name="Julio César Chávez", short="CHÁVEZ", nick="El César del Boxeo", country="México", style="presionador",
          height=1.71, reach=0.97, bulk=1.03, speed=7, power=8, chin=10, stamina=10, defense=7,
          skin=0xA86F48, hair="short", hair_c=0x120D0A, mustache=True,
          trunks=0xC41E1E, stripe=0x1B8A3C, gloves=0xEDEDED, shoes=0xF0F0F0, socks=0xF0F0F0,
          desc="Presión constante y el mejor gancho al hígado de la historia."),
    Boxer(name="Saúl 'Canelo' Álvarez", short="CANELO", nick="Canelo", country="México", style="contragolpeador",
          height=1.73, reach=0.98, bulk=1.12, speed=8, power=9, chin=10, stamina=8, defense=9,
          skin=0xE6B591, hair="short", hair_c=0xB4471C, beard=0xA13F18,
          trunks=0x1B6B3A, stripe=0xE8C547, gloves=0xB8181E, shoes=0xF0F0F0, socks=0xF0F0F0,
          desc="Contragolpe quirúrgico, cintura de seda y castigo brutal al cuerpo."),
    Boxer(name="Floyd Mayweather Jr.", short="MAYWEATHER", nick="Money", country="EE.UU.", style="defensivo",
          height=1.73, reach=1.00, bulk=0.95, speed=10, power=6, chin=9, stamina=9, defense=10,
          skin=0x4A2E1E, hair="bald", hair_c=0x111111,
          trunks=0xD4A72C, stripe=0x101010, gloves=0xA01010, shoes=0x151515,
          desc="Defensa con el hombro, reflejos imposibles y contragolpe preciso."),
    Boxer(name="Manny Pacquiao", short="PACQUIAO", nick="Pac-Man", country="Filipinas", style="presionador",
          height=1.66, reach=0.95, bulk=0.92, speed=10, power=8, chin=8, stamina=10, defense=7,
          skin=0xB07848, hair="short", hair_c=0x0F0B09,
          trunks=0x1D3F9C, stripe=0xD01C1C, gloves=0xD01C1C, shoes=0xF5F5F5,
          desc="Velocidad de manos explosiva y combinaciones desde ángulos imposibles."),
    Boxer(name="Tyson Fury", short="FURY", nick="The Gypsy King", country="Reino Unido", style="estilista",
          height=2.06, reach=1.12, bulk=1.18, speed=7, power=9, chin=10, stamina=8, defense=8,
          skin=0xF0C8A8, hair="short", hair_c=0x3D2A1C, beard=0x4A3322,
          trunks=0x5B2A86, stripe=0xD8D8D8, gloves=0xE6E6E6, shoes=0x151515,
          desc="Un gigante con pies ligeros. Jab largo y se levanta de cualquier caída."),
    Boxer(name="Oleksandr Usyk", short="USYK", nick="The Cat", country="Ucrania", style="contragolpeador",
          height=1.91, reach=1.04, bulk=1.04, speed=9, power=8, chin=9, stamina=10, defense=9,
          skin=0xEFCAA8, hair="topknot", hair_c=0x5C4630,
          trunks=0x1F5BD0, stripe=0xFFD400, gloves=0xF5D000, shoes=0xF5F5F5,
          desc="Ritmo, ángulos y volumen. Imposible de leer durante 12 rounds."),
    Boxer(name="Juan Manuel Márquez", short="MÁRQUEZ", nick="Dinamita", country="México", style="contragolpeador",
          height=1.70, reach=0.96, bulk=0.97, speed=8, power=8, chin=9, stamina=9, defense=8,
          skin=0xB27A50, hair="short", hair_c=0x100C0A,
          trunks=0x141414, stripe=0x1B8A3C, gloves=0xC41E1E, shoes=0x151515,
          desc="Maestro del contragolpe. Lee al rival y castiga cada error."),
]

PUNCHES = {
    'jab':   dict(name='Jab', arm='lead', target='head', cone=0.40, s=0.10, a=0.06, r=0.17, dmg=4.2,
                  cost=2.6, base=0.12, k=0.60, power=False),
    'cross': dict(name='Recto', arm='rear', target='head', cone=0.40, s=0.17, a=0.07, r=0.25, dmg=8.6,
                  cost=5.6, base=0.12, k=0.64, power=True),
    'hook':  dict(name='Gancho', arm='lead', target='head', cone=0.70, s=0.20, a=0.08, r=0.28, dmg=10.5,
                  cost=7.0, base=0.14, k=0.42, power=True),
    'upper': dict(name='Uppercut', arm='rear', target='head', cone=0.50, s=0.23, a=0.08, r=0.32, dmg=12.5,
                  cost=8.6, base=0.12, k=0.40, power=True),
    'body':  dict(name='Gancho al cuerpo', arm='lead', target='body', cone=0.62, s=0.18, a=0.08, r=0.27, dmg=8.2,
                  cost=6.0, base=0.10, k=0.46, power=True),
}

# Juego de pies: dx = avance hacia el rival (m); deg = giro alrededor del rival
# (grados, limitado a 'arc' metros de recorrido). angle: abre ángulo (el golpe
# siguiente alcanza aunque no estés alineado y atraviesa la guardia); lost: el
# rival queda desorientado y tarda en voltear hacia ti.
FOOTWORK = {
    'pivot':    dict(name='Pivote', key='Q', dur=0.30, dx=0.04, deg=55, arc=0.80, cost=5.0, angle=1, lost=0.70),
    'dpivot':   dict(name='Pivote dinámico', key='E', dur=0.40, dx=0.28, deg=70, arc=1.00, cost=8.0, angle=2, lost=0.90),
    'feint':    dict(name='Finta', key='F', dur=0.24, dx=0.0, dz=0.0, cost=2.5),
    'stepin':   dict(name='Entrada', key='R', dur=0.20, dx=0.38, dz=0.0, cost=3.5),
    'stepback': dict(name='Salida', key='C', dur=0.22, dx=-0.42, dz=0.0, cost=3.5),
}
FOOT_KEYS = (('q', 'pivot'), ('e', 'dpivot'), ('f', 'feint'), ('r', 'stepin'), ('c', 'stepback'))

STYLES = {
    'estilista': dict(label='Estilista', fwp=0.35, feet={'pivot': 3, 'feint': 2, 'dpivot': 1, 'stepin': 1.5, 'stepback': 2}, dist=0.88, aggr=0.50, combo=(1, 3), guard=0.45, slip=0.55,
                      counter=0.45, circle=0.55,
                      mix={'jab': 5.0, 'cross': 3.0, 'hook': 1.4, 'upper': 0.7, 'body': 1.2}),
    'fajador': dict(label='Fajador / pegador', fwp=0.4, feet={'feint': 3, 'stepin': 2.5, 'dpivot': 2, 'pivot': 1, 'stepback': 0.5}, dist=0.66, aggr=0.70, combo=(1, 3), guard=0.65, slip=0.60,
                    counter=0.50, circle=0.2,
                    mix={'jab': 1.8, 'cross': 2.5, 'hook': 3.5, 'upper': 3.0, 'body': 2.2}),
    'presionador': dict(label='Presionador', fwp=0.3, feet={'stepin': 3, 'feint': 1.5, 'pivot': 1, 'stepback': 0.3}, dist=0.64, aggr=0.78, combo=(2, 4), guard=0.55, slip=0.30,
                        counter=0.30, circle=0.12,
                        mix={'jab': 2.4, 'cross': 2.4, 'hook': 3.0, 'upper': 1.4, 'body': 3.6}),
    'contragolpeador': dict(label='Contragolpeador', fwp=0.3, feet={'feint': 2, 'pivot': 2.5, 'dpivot': 1, 'stepback': 2.5}, dist=0.80, aggr=0.42, combo=(1, 3), guard=0.65,
                            slip=0.65, counter=0.75, circle=0.35,
                            mix={'jab': 3.0, 'cross': 3.4, 'hook': 2.6, 'upper': 1.6, 'body': 1.8}),
    'defensivo': dict(label='Defensivo', fwp=0.3, feet={'pivot': 3, 'feint': 1.5, 'stepback': 3}, dist=0.90, aggr=0.36, combo=(1, 2), guard=0.80, slip=0.75,
                      counter=0.70, circle=0.5,
                      mix={'jab': 4.5, 'cross': 3.4, 'hook': 1.2, 'upper': 0.8, 'body': 1.0}),
}

DIFFICULTIES = [
    ('Fácil', dict(react=0.15, think=0.30, aggr=0.65, dmg=0.85, read=0.25)),
    ('Normal', dict(react=0.35, think=0.20, aggr=0.90, dmg=1.00, read=0.55)),
    ('Difícil', dict(react=0.55, think=0.14, aggr=1.05, dmg=1.10, read=0.80)),
    ('Leyenda', dict(react=0.72, think=0.10, aggr=1.20, dmg=1.20, read=1.00)),
]

CROWD_SKIN = [0xF0C8A8, 0xE0AC80, 0xB07848, 0x8A5A38, 0x5C3A24, 0xD8A07A]
CROWD_SHIRT = [0x8C1C1C, 0x1C3C8C, 0x2A2A2A, 0xDDDDDD, 0x2E6B2E, 0x6B4F1C, 0x5A2A6B, 0x9A9A9A]


# ════════════════════════════════════════════════════════════════════════════
#  Poses (esqueleto 3D en metros; origen en los pies)
#    f = hacia adelante (hacia donde mira), u = arriba, s = lateral (+ = derecha)
#  Guardia ortodoxa: mano y pie izquierdos adelante (lado s negativo).
# ════════════════════════════════════════════════════════════════════════════

UPPER = ('hd', 'sh', 'ls', 'rs', 'le', 'lg', 're', 'rg')

SIDE = {'hd': 0.0, 'sh': 0.0, 'wa': 0.0, 'hp': 0.0,
        'ls': -0.17, 'rs': 0.17, 'le': -0.21, 'lg': -0.08, 're': 0.22, 'rg': 0.10,
        'lk': -0.13, 'lf': -0.14, 'rk': 0.14, 'rf': 0.17}

BASE_POSE = {
    'hd': (0.10, 1.63), 'sh': (0.03, 1.44), 'wa': (0.0, 1.03), 'hp': (0.0, 0.93),
    'ls': (0.10, 1.43), 'rs': (-0.05, 1.45),
    'le': (0.22, 1.20), 'lg': (0.37, 1.44),
    're': (0.05, 1.17), 'rg': (0.22, 1.50),
    'lk': (0.24, 0.49), 'lf': (0.30, 0.0),
    'rk': (-0.18, 0.48), 'rf': (-0.30, 0.0),
}
GUARD_POSE = {'lg': (0.27, 1.60, -0.06), 'le': (0.22, 1.27, -0.16), 'rg': (0.20, 1.58, 0.07),
              're': (0.07, 1.24, 0.18), 'hd': (0.07, 1.60)}
LYING = {'lg': (0.25, 1.75, -0.30), 'le': (0.22, 1.50, -0.30), 'rg': (-0.15, 1.80, 0.32),
         're': (-0.14, 1.52, 0.30), 'lf': (0.06, 0.0, -0.20), 'rf': (-0.06, 0.0, 0.22),
         'lk': (0.05, 0.48, -0.16), 'rk': (-0.05, 0.48, 0.18)}
SIT_POSE = {'hp': (-0.05, 0.55), 'wa': (-0.04, 0.66), 'sh': (-0.03, 1.07), 'hd': (0.0, 1.26),
            'ls': (0.0, 1.05, -0.19), 'rs': (0.0, 1.05, 0.19),
            'le': (0.10, 0.82, -0.25), 'lg': (0.34, 0.72, -0.19), 're': (0.10, 0.82, 0.25), 'rg': (0.34, 0.72, 0.19),
            'lk': (0.42, 0.53, -0.20), 'lf': (0.46, 0.0, -0.25), 'rk': (0.42, 0.53, 0.20), 'rf': (0.46, 0.0, 0.25)}
WIN_POSE = {'lg': (0.16, 2.10, -0.34), 'le': (0.18, 1.78, -0.30), 'rg': (-0.06, 2.12, 0.34),
            're': (-0.08, 1.80, 0.30), 'hd': (0.06, 1.66)}


def apply_pose(P, target, t):
    for k, v in target.items():
        a = P[k]
        if len(v) == 3:
            P[k] = (a[0] + (v[0] - a[0]) * t, a[1] + (v[1] - a[1]) * t, a[2] + (v[2] - a[2]) * t)
        else:
            P[k] = (a[0] + (v[0] - a[0]) * t, a[1] + (v[1] - a[1]) * t, a[2])


def shift(P, keys, dx, dy, ds=0.0):
    for k in keys:
        x, y, s = P[k]
        P[k] = (x + dx, y + dy, s + ds)


def mv(P, k, dx, dy, ds=0.0):
    x, y, s = P[k]
    P[k] = (x + dx, y + dy, s + ds)


def punch_shape(kind, R):
    """(pose final, desplazamiento del tronco, pose de carga, desplaz. de carga, flexión)"""
    p = PUNCHES[kind]
    b, k = p['base'], p['k']
    if kind == 'jab':
        return ({'lg': (b + k * R, 1.50, -0.03), 'le': (0.14 + 0.32 * R, 1.47, -0.13)},
                (0.06, -0.01), None, (0, 0), 0)
    if kind == 'cross':
        return ({'rg': (b + k * R, 1.52, 0.0), 're': (0.12 + 0.34 * R, 1.47, 0.09),
                 'rs': (0.04, 1.45, 0.09), 'ls': (0.02, 1.43, -0.17)},
                (0.12, -0.03), None, (0, 0), 0)
    if kind == 'hook':
        return ({'lg': (b + k * R, 1.56, 0.05), 'le': (0.24 + 0.12 * R, 1.52, -0.26)}, (0.08, -0.03),
                {'lg': (0.16, 1.40, -0.32), 'le': (0.04, 1.30, -0.30)}, (-0.05, 0.0), 0)
    if kind == 'upper':
        return ({'rg': (b + k * R, 1.68, 0.02), 're': (0.12 + 0.16 * R, 1.36, 0.11)}, (0.07, 0.02),
                {'rg': (0.14, 1.06, 0.15), 're': (0.0, 1.16, 0.22)}, (0.02, -0.12), 0.08)
    return ({'lg': (b + k * R, 1.12, 0.02), 'le': (0.14 + 0.20 * R, 1.24, -0.24)}, (0.08, -0.16),
            {'lg': (0.20, 1.30, -0.28), 'le': (0.08, 1.18, -0.28)}, (0.0, -0.06), 0.10)


def fighter_pose(f):
    bk = f.prof.bulk
    P = {k: (x, y, SIDE[k] * bk) for k, (x, y) in BASE_POSE.items()}
    st = f.state
    g = f.guard_amt
    if g > 0.01:
        apply_pose(P, GUARD_POSE, g)
    tired = clamp((30 - f.stamina) / 30, 0, 1) if st not in ('win', 'down', 'ko', 'rise') else 0.0
    if st == 'lose':
        tired = 1.0
    if tired > 0:
        for k in ('lg', 'rg'):
            mv(P, k, -0.04 * tired, -0.20 * tired)
        for k in ('le', 're'):
            mv(P, k, 0, -0.06 * tired)
        shift(P, ('hd',), 0.04 * tired, -0.05 * tired)
        shift(P, ('sh', 'ls', 'rs'), 0.02 * tired, -0.03 * tired)
    t = f.anim
    amp = 0.010 + 0.028 * tired
    fr = 2.2 + 1.6 * tired
    breath = amp * math.sin(t * fr * 2)
    bounce = 0.018 * math.sin(t * 6.5) if st in ('idle', 'punch', 'block') else 0.0
    shift(P, UPPER + ('wa', 'hp'), 0, breath + bounce)
    shift(P, ('lk', 'rk'), 0, bounce * 0.5)
    sp = math.hypot(f.vx, f.vz)
    if sp > 0.15 and st in ('idle', 'punch', 'block'):
        # los pies se mueven en la dirección real del desplazamiento (adelante, atrás o de lado)
        ca, sa = math.cos(f.ang), math.sin(f.ang)
        df = (f.vx * ca + f.vz * sa) / sp
        ds = (-f.vx * sa + f.vz * ca) / sp
        w = math.sin(f.walk)
        mv(P, 'lf', 0.07 * w * df, max(0.0, 0.06 * w), 0.07 * w * ds)
        mv(P, 'rf', -0.07 * w * df, max(0.0, -0.06 * w), -0.07 * w * ds)
        mv(P, 'lk', 0.05 * w * df, max(0.0, 0.03 * w), 0.05 * w * ds)
        mv(P, 'rk', -0.05 * w * df, max(0.0, -0.03 * w), -0.05 * w * ds)
    rot = 0.0
    lift = 0.0
    if st == 'punch' and f.cur:
        targ, shf, wind, wshf, dip = punch_shape(f.cur, f.vis_R)
        s, a, r = f.durs
        wv = ev = 0.0
        if f.phase == 'startup':
            p = min(1.0, f.pt / s) if s > 0 else 1.0
            if wind:
                if p < 0.5:
                    wv = p / 0.5
                else:
                    wv = 1 - (p - 0.5) / 0.5
                    ev = (p - 0.5) / 0.5
            else:
                ev = p * p * (3 - 2 * p)
        elif f.phase == 'active':
            ev = 1.0
        else:
            ev = 1.0 - min(1.0, f.pt / r) if r > 0 else 0.0
        if wind and wv > 0:
            apply_pose(P, wind, wv)
            shift(P, UPPER, wshf[0] * wv, wshf[1] * wv)
        if dip:
            dd = dip * max(wv, ev)
            shift(P, UPPER + ('wa', 'hp'), 0, -dd)
            shift(P, ('lk', 'rk'), 0, -dd * 0.6)
        if ev > 0:
            apply_pose(P, targ, ev)
            shift(P, UPPER, shf[0] * ev, shf[1] * ev)
    elif st == 'hit':
        k = max(0.0, 1 - f.st / f.sdur) if f.sdur > 0 else 0.0
        if f.hit_kind == 'head':
            shift(P, UPPER, -0.10 * k, 0.01 * k)
            shift(P, ('hd',), -0.07 * k, 0.04 * k)
            for gk in ('lg', 'rg'):
                mv(P, gk, -0.10 * k, -0.05 * k)
        else:
            shift(P, UPPER, 0.06 * k, -0.12 * k)
            apply_pose(P, {'lg': (0.20, 1.12), 'rg': (0.12, 1.10)}, k * 0.7)
    elif st == 'block':
        k = max(0.0, 1 - f.st / f.sdur) if f.sdur > 0 else 0.0
        shift(P, UPPER, -0.05 * k, 0)
    elif st == 'stagger':
        w = math.sin(f.st * 10)
        shift(P, UPPER, 0.07 * w - 0.04, -0.08, 0.05 * math.cos(f.st * 7))
        mv(P, 'lg', -0.08, -0.25, -0.06)
        mv(P, 'rg', -0.05, -0.25, 0.06)
        mv(P, 'le', 0, -0.08)
        mv(P, 're', 0, -0.08)
        shift(P, ('wa', 'hp', 'lk', 'rk'), 0, -0.05)
    elif st == 'foot':
        p = min(1.0, f.st / f.sdur) if f.sdur > 0 else 1.0
        k = math.sin(math.pi * p)
        if f.fw in ('pivot', 'dpivot'):
            # gira sobre el pie adelantado: el pie de atrás barre en arco hacia el lado del giro
            side = 1 if f.fw_th >= 0 else -1
            mv(P, 'rf', 0.20 * k, 0.05 * k, 0.18 * k * side)
            mv(P, 'rk', 0.10 * k, -0.02 * k, 0.10 * k * side)
            shift(P, UPPER, 0.03 * k, -0.06 * k, 0.04 * k * side)
            shift(P, ('wa', 'hp'), 0.02 * k, -0.03 * k)
            if f.guard_on:
                apply_pose(P, GUARD_POSE, 0.8 * k)
            if f.fw == 'dpivot':
                lift = 0.05 * k
                mv(P, 'lf', 0.06 * k, 0.05 * k)
        elif f.fw == 'feint':
            # media extensión de jab con caída de hombro
            apply_pose(P, {'lg': (0.12 + 0.30 * f.reach, 1.47, -0.04), 'le': (0.14 + 0.16 * f.reach, 1.38, -0.14)}, k)
            shift(P, UPPER, 0.07 * k, -0.07 * k)
            shift(P, ('hd',), 0.02 * k, -0.03 * k)
            shift(P, ('lk',), 0.02 * k, -0.04 * k)
        elif f.fw == 'stepin':
            shift(P, UPPER + ('wa', 'hp'), 0.06 * k, -0.04 * k)
            mv(P, 'lf', 0.10 * k, 0.07 * k)
            mv(P, 'lk', 0.06 * k, 0.04 * k)
        elif f.fw == 'stepback':
            shift(P, UPPER, -0.09 * k, -0.02 * k)
            mv(P, 'rf', -0.08 * k, 0.06 * k)
            mv(P, 'rk', -0.05 * k, 0.03 * k)
    elif st == 'slip':
        p = min(1.0, f.st / f.sdur) if f.sdur > 0 else 1.0
        k = math.sin(math.pi * p)
        # se agacha y saca la cabeza hacia afuera (lado izquierdo/derecho según slip_side)
        shift(P, UPPER, -0.10 * k, -0.26 * k, 0.12 * k * f.slip_side)
        shift(P, ('wa', 'hp'), -0.03 * k, -0.12 * k, 0.03 * k * f.slip_side)
        shift(P, ('lk', 'rk'), 0.02 * k, -0.08 * k)
    elif st in ('down', 'ko'):
        p = min(1.0, f.st / 0.55) if st == 'down' else 1.0
        e = p * p
        rot = 1.42 * e
        lift = 0.15 * e
        apply_pose(P, LYING, e)
    elif st == 'rise':
        p = min(1.0, f.st / 0.9)
        e = 1 - (1 - p) * (1 - p)
        rot = 1.42 * (1 - e)
        lift = 0.15 * (1 - e)
        apply_pose(P, LYING, 1 - e)
    elif st == 'win':
        apply_pose(P, WIN_POSE, min(1.0, f.st * 4))
        lift = abs(math.sin(f.st * 5)) * 0.06
    elif st == 'sit':
        apply_pose(P, SIT_POSE, 1.0)
        dk = getattr(f, 'drink', 0.0)       # >0 bebe (cabeza atrás), <0 escupe (cabeza al cubo)
        if dk > 0:
            mv(P, 'hd', -0.05 * dk, 0.03 * dk)
        elif dk < 0:
            shift(P, ('hd', 'sh'), 0.07 * -dk, -0.04 * -dk, 0.06 * -dk)
        b = 0.012 * math.sin(f.anim * 3.2) * (1.6 if f.stamina < 60 else 1.0)
        shift(P, ('hd', 'sh', 'ls', 'rs', 'le', 're'), 0, b)
    return P, rot, lift


def eye_swell(f, side):
    """Hinchazón del ojo (0..1). side: -1 izquierdo, +1 derecho."""
    e = getattr(f, 'eye', None)
    if not e:
        return 0.0
    return clamp((e[0 if side < 0 else 1] - EYE_START) / (EYE_FULL - EYE_START), 0, 1)


def fighter_xf(f, sx, sy, ppm, rot, lift, ox=None, oy=None):
    """Transformación local (f, u, s) -> (x pantalla, y pantalla, profundidad z en metros)."""
    s = ppm * f.prof.height / 1.80
    ca, sa = math.cos(f.ang), math.sin(f.ang)
    cr, sr = math.cos(rot), math.sin(rot)
    ox = sx if ox is None else ox
    oy = sy if oy is None else oy
    dk = DEPTH_K

    def X(x, y, sd=0.0):
        if rot:
            x, y = x * cr - y * sr, x * sr + y * cr
        y += lift
        wx = x * ca - sd * sa
        wz = x * sa + sd * ca
        return ox + wx * s, oy - y * s + wz * s * dk, wz

    return X, s


def hull(pts):
    pts = sorted(set((round(p[0], 2), round(p[1], 2)) for p in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def draw_fighter(cv, f, sx, sy, ppm):
    prof = f.prof
    P, rot, lift = fighter_pose(f)
    sc = ppm * prof.height / 1.80
    bulk = prof.bulk
    lw = int(4.8 * sc) + 14
    lh = int((2.5 + 4 * DEPTH_K) * sc) + 14
    ox = lw / 2.0
    oy = lh - 7.0 - 2 * DEPTH_K * sc
    L = Surface(lw, lh, -1)
    X, s = fighter_xf(f, sx, sy, ppm, rot, lift, ox, oy)
    ca, sa = math.cos(f.ang), math.sin(f.ang)
    face_cam = sa          # 1 = de frente a la cámara, -1 = de espaldas, 0 = de perfil

    def J(k, df=0.0, du=0.0, ds=0.0):
        x, y, sd = P[k]
        return X(x + df, y + du, sd + ds)

    def R(m):
        return max(0.8, m * sc)

    def cap(a, b, r, c, hl=None, edge=None):
        if edge is not None:
            L.capsule(a[0], a[1], b[0], b[1], r + 0.9, edge)
        L.capsule(a[0], a[1], b[0], b[1], r, c)
        if hl is not None and r >= 1.3:
            L.capsule(a[0], a[1] - r * 0.4, b[0], b[1] - r * 0.4, r * 0.42, hl)

    sk = prof.skin
    sk_l = mix(sk, 0xFFFFFF, 0.16)
    sk_d = shade(sk, 0.74)
    sk_far = shade(sk, 0.80)
    sk_edge = shade(sk, 0.55)
    face = mix(sk, 0x8B1A1A, min(0.45, f.face_dmg / 200))
    tr = prof.trunks
    tr_d = shade(tr, 0.74)
    gl = prof.gloves
    gl_l = mix(gl, 0xFFFFFF, 0.5)
    zc = J('sh')[2]

    def is_far(z):
        return z < zc - 0.04

    # ── piernas (siempre detrás del short) ────────────────────────────────
    def leg(side):
        hp_s = (-0.09 if side == 'l' else 0.09) * bulk
        hp_f = 0.03 if side == 'l' else -0.03
        hip = J('hp', hp_f, 0.0, hp_s)
        knee = J(side + 'k')
        fx, fy, fs = P[side + 'f']
        ankle = X(fx, fy + 0.12, fs)
        far = is_far(knee[2])
        c = sk_far if far else sk
        cap(hip, knee, R(0.09 * bulk), c, None if far else sk_l)
        cap(knee, ankle, R(0.068 * bulk), c, None if far else sk_l)
        shoe = shade(prof.shoes, 0.8) if far else prof.shoes
        if prof.socks is not None:
            so = shade(prof.socks, 0.8) if far else prof.socks
            cap(X(fx - 0.01, fy + 0.30, fs), X(fx - 0.01, fy + 0.18, fs), R(0.064 * bulk), so)
        cap(X(fx - 0.01, fy + 0.20, fs), X(fx - 0.02, fy + 0.05, fs), R(0.062), shoe)
        cap(X(fx - 0.05, fy + 0.05, fs), X(fx + 0.15, fy + 0.04, fs), R(0.052), shoe)

    legs = sorted(('l', 'r'), key=lambda sd: J(sd + 'k')[2])
    for sd in legs:
        leg(sd)

    # ── short ─────────────────────────────────────────────────────────────
    def trunks():
        b = bulk
        for side in legs:
            hp_s = (-0.09 if side == 'l' else 0.09) * b
            hp_ = J('hp', 0.0, 0.0, hp_s)
            kn = J(side + 'k')
            far = is_far(kn[2])
            mx_ = hp_[0] + (kn[0] - hp_[0]) * 0.40
            my_ = hp_[1] + (kn[1] - hp_[1]) * 0.40
            L.capsule(hp_[0], hp_[1], mx_, my_, R(0.118 * b), tr_d if far else tr)
        ring_w, ring_h = [], []
        for i in range(12):
            a = math.tau * i / 12
            cf, cs = math.cos(a), math.sin(a)
            ring_w.append(J('wa', 0.12 * b * cf, 0.04, 0.15 * b * cs))
            ring_h.append(J('hp', 0.13 * b * cf, -0.08, 0.17 * b * cs))
        pts = hull([(p[0], p[1]) for p in ring_w + ring_h])
        if len(pts) >= 3:
            L.poly(pts, tr_d, tr, mix(tr, 0xFFFFFF, 0.15), 1)
        # pretina: sólo la mitad visible del cinturón
        for i in range(12):
            a, c2 = ring_w[i], ring_w[(i + 1) % 12]
            if a[2] >= zc - 0.06 and c2[2] >= zc - 0.06:
                L.capsule(a[0], a[1], c2[0], c2[1], R(0.032), prof.stripe)
        # franja lateral en el lado que mira a la cámara
        for side in ('l', 'r'):
            sg = -1 if side == 'l' else 1
            top = J('hp', 0.0, 0.08, sg * 0.165 * b)
            if top[2] > zc + 0.06:
                bot = J('hp', 0.0, -0.20, sg * 0.165 * b)
                L.capsule(top[0], top[1], bot[0], bot[1], R(0.022), prof.stripe)

    trunks()

    # ── parte superior: piezas ordenadas por profundidad ──────────────────
    items = []

    def torso():
        b = bulk
        pts = []
        for k in ('ls', 'rs'):
            x, y, sd = P[k]
            sg = -1 if k == 'ls' else 1
            pts.append(X(x, y + 0.02, sd + sg * 0.03))
            pts.append(X(x - 0.02, y - 0.12, sd))
        for i in range(10):
            a = math.tau * i / 10
            pts.append(J('sh', 0.13 * b * math.cos(a), -0.15, 0.17 * b * math.sin(a)))
            pts.append(J('wa', 0.11 * b * math.cos(a), 0.03, 0.14 * b * math.sin(a)))
        hp_ = hull([(p[0], p[1]) for p in pts])
        if len(hp_) >= 3:
            L.poly(hp_, sk_d, sk, sk_l, 1)
        if face_cam > 0.25:
            # pectorales y línea del abdomen
            for sg in (-1, 1):
                a1 = J('sh', 0.13 * b, -0.17, sg * 0.02)
                a2 = J('sh', 0.11 * b, -0.17, sg * 0.13 * b)
                L.line(a1[0], a1[1], a2[0], a2[1], shade(sk, 0.84))
            m1 = J('sh', 0.13 * b, -0.22)
            m2 = J('wa', 0.11 * b, 0.10)
            L.line(m1[0], m1[1], m2[0], m2[1], shade(sk, 0.88))
        elif face_cam < -0.25:
            # espalda: columna y omóplatos
            m1 = J('sh', -0.12 * b, -0.04)
            m2 = J('wa', -0.10 * b, 0.06)
            L.line(m1[0], m1[1], m2[0], m2[1], shade(sk, 0.80))
            for sg in (-1, 1):
                o1 = J('sh', -0.12 * b, -0.10, sg * 0.05)
                o2 = J('sh', -0.11 * b, -0.18, sg * 0.10 * b)
                L.line(o1[0], o1[1], o2[0], o2[1], shade(sk, 0.86))
        else:
            a1 = J('sh', 0.03 * b, -0.17)
            a2 = J('sh', 0.14 * b, -0.17)
            L.line(a1[0], a1[1], a2[0], a2[1], shade(sk, 0.86))

    def neck():
        n1 = J('sh', 0.0, 0.0)
        n2 = J('hd', -0.02, -0.07)
        L.capsule(n1[0], n1[1], n2[0], n2[1], R(0.066 * bulk), sk_d)

    def head():
        hs = prof.hair
        hd = J('hd')
        hz = hd[2]

        def vis(df, du, ds, lim=0.0):
            p = J('hd', df, du, ds)
            return p, p[2] - hz >= lim

        def topknot():
            a = J('hd', -0.05, 0.10)
            b2 = J('hd', -0.12, 0.17)
            L.capsule(a[0], a[1], b2[0], b2[1], R(0.032), prof.hair_c)

        tk_behind = hs == 'topknot' and J('hd', -0.10, 0.15)[2] < hz
        if tk_behind:
            topknot()
        if hs in ('short', 'buzz'):
            ext = 0.014 if hs == 'short' else 0.0
            c = J('hd', -0.025, 0.022)
            L.ellipse(c[0], c[1], R(0.112 + ext), R(0.118 + ext), prof.hair_c)
            if face_cam > -0.55:
                # la cara se corre hacia el frente: de espaldas sólo se ve el pelo
                fc_ = J('hd', 0.018 + 0.03 * max(0.0, -face_cam), -0.02 - 0.01 * max(0.0, face_cam))
                rx = 0.098 * (1.0 - 0.35 * max(0.0, -face_cam))
                L.ellipse(fc_[0], fc_[1], R(rx), R(0.112), face)
        else:
            L.ellipse(hd[0], hd[1], R(0.108), R(0.125), face)
            sh_ = J('hd', -0.02, 0.085)
            L.put(sh_[0], sh_[1], mix(face, 0xFFFFFF, 0.25))
        if hs == 'topknot' and not tk_behind:
            topknot()
        # orejas
        for sg in (-1, 1):
            p, ok = vis(-0.01, -0.005, sg * 0.105, -0.02)
            if ok:
                L.put(p[0], p[1], shade(face, 0.68))
        if face_cam < -0.55:
            return
        if prof.beard is not None and face_cam > -0.4:
            bx = J('hd', 0.03, -0.08)
            L.ellipse(bx[0], bx[1], R(0.088), R(0.05), prof.beard)
        if prof.mustache:
            m0 = J('hd', 0.065, -0.045, -0.045)
            m1 = J('hd', 0.112, -0.045, 0.0)
            m2 = J('hd', 0.065, -0.045, 0.045)
            L.capsule(m0[0], m0[1], m1[0], m1[1], R(0.018), prof.hair_c)
            L.capsule(m1[0], m1[1], m2[0], m2[1], R(0.018), prof.hair_c)
        knocked = f.state in ('ko', 'down', 'stagger')
        for sg in (-1, 1):
            e, ok = vis(0.085, 0.015, sg * 0.04, -0.005)
            if ok:
                sw_ = eye_swell(f, sg)
                if sw_ > 0.08:
                    # hinchazón: bulto morado que crece y termina cerrando el ojo
                    bump = J('hd', 0.09, 0.03, sg * 0.045)
                    L.ellipse(bump[0], bump[1], R(0.025 + 0.03 * sw_), R(0.02 + 0.025 * sw_),
                              mix(face, 0x6A2A5A, 0.35 + 0.45 * sw_))
                if sw_ > 0.8:
                    L.put(e[0], e[1], shade(mix(face, 0x6A2A5A, 0.7), 0.7))
                else:
                    L.put(e[0], e[1], 0x2A1010 if knocked else 0x0E0A08)
                br = J('hd', 0.087, 0.048, sg * 0.04)
                L.put(br[0], br[1], shade(prof.hair_c if hs != 'bald' else face, 0.6))
        nose = J('hd', 0.118, -0.005)
        L.put(nose[0], nose[1], shade(face, 0.82) if face_cam > 0.6 else face)
        if f.state == 'hit' and f.hit_kind == 'head':
            mg = J('hd', 0.10, -0.06)
            L.put(mg[0], mg[1], 0xF0F0F0)

    def upper_arm(side):
        a = J(side + 's')
        e = J(side + 'e')
        far = is_far((a[2] + e[2]) / 2)
        c = sk_far if far else sk
        cap(a, e, R(0.062 * bulk), c, None if far else sk_l, sk_edge)

    def fore_arm(side):
        e = J(side + 'e')
        g = J(side + 'g')
        far = is_far(g[2])
        c = sk_far if far else sk
        wx = e[0] + (g[0] - e[0]) * 0.72
        wy = e[1] + (g[1] - e[1]) * 0.72
        cap(e, (wx, wy), R(0.054 * bulk), c, None if far else sk_l, sk_edge)
        cx2 = e[0] + (g[0] - e[0]) * 0.62
        cy2 = e[1] + (g[1] - e[1]) * 0.62
        L.capsule(cx2, cy2, wx, wy, R(0.062), 0xBFBFBF if far else 0xEDEDED)
        gc = shade(gl, 0.78) if far else gl
        rg_ = R(0.108)
        L.ellipse(g[0], g[1], rg_ + 0.9, R(0.100) + 0.9, shade(gc, 0.5))
        L.ellipse(g[0], g[1], rg_, R(0.100), gc)
        if rg_ >= 1.6:
            L.ellipse(g[0] - rg_ * 0.22, g[1] - rg_ * 0.40, max(0.6, rg_ * 0.38), max(0.5, rg_ * 0.28),
                      mix(gc, 0xFFFFFF, 0.5) if far else gl_l)

    items.append((zc - 0.06, 0, torso))
    items.append((zc - 0.055, 1, neck))
    items.append((J('hd')[2], 2, head))
    for i, side in enumerate(('l', 'r')):
        a, e, g = J(side + 's'), J(side + 'e'), J(side + 'g')
        items.append(((a[2] + e[2]) / 2, 3 + i, lambda sd=side: upper_arm(sd)))
        items.append((e[2] * 0.4 + g[2] * 0.6, 5 + i, lambda sd=side: fore_arm(sd)))
    for _, _, fn in sorted(items, key=lambda it: (it[0], it[1])):
        fn()
    composite(cv, L, sx - ox, sy - oy)
    return L, int(round(sx - ox)), int(round(sy - oy))


def draw_xray(cv, layer, dx, dy, col):
    """Contorno del boxeador en las partes que quedaron tapadas por el otro."""
    if layer.bx1 < 0:
        return
    src = layer.px
    lw, lh = layer.w, layer.h
    out = cv.px
    W, H = cv.w, cv.h
    for y in range(max(1, layer.by0), min(lh - 1, layer.by1 + 1)):
        cy = y + dy
        if cy < 0 or cy >= H:
            continue
        row = y * lw
        for x in range(max(1, layer.bx0), min(lw - 1, layer.bx1 + 1)):
            v = src[row + x]
            if v == -1:
                continue
            if src[row + x - 1] != -1 and src[row + x + 1] != -1 and src[row - lw + x] != -1 and src[row + lw + x] != -1:
                continue
            cx = x + dx
            if 0 <= cx < W and out[cy * W + cx] != v:
                out[cy * W + cx] = col


# ════════════════════════════════════════════════════════════════════════════
#  Personas (réferi, entrenador, cutman) y silueta de daño
# ════════════════════════════════════════════════════════════════════════════

PERSON_POSE = {
    'hd': (0.02, 1.62, 0.0), 'sh': (0.0, 1.44, 0.0), 'wa': (0.0, 1.02, 0.0), 'hp': (0.0, 0.92, 0.0),
    'ls': (0.0, 1.42, -0.19), 'rs': (0.0, 1.42, 0.19),
    'le': (0.02, 1.15, -0.23), 'lh': (0.06, 0.90, -0.21),
    're': (0.02, 1.15, 0.23), 'rh': (0.06, 0.90, 0.21),
    'lk': (0.02, 0.48, -0.10), 'lf': (0.04, 0.0, -0.11),
    'rk': (0.02, 0.48, 0.10), 'rf': (0.04, 0.0, 0.11),
}

REF_LOOK = dict(skin=0xC99A74, shirt=0xF2F2F2, pants=0x1A1A1E, hair='short', hair_c=0x8A8A8A,
                bow=True, shoes=0x111111, height=1.78)


def person_pose(t=0.0, walk=0.0, moving=False, over=None, crouch=0.0):
    P = dict(PERSON_POSE)
    b = 0.008 * math.sin(t * 2.2)
    for k in ('hd', 'sh', 'ls', 'rs', 'le', 're', 'lh', 'rh'):
        x, y, s_ = P[k]
        P[k] = (x, y + b, s_)
    if moving:
        w = math.sin(walk)
        for k, sg in (('lf', 1), ('rf', -1), ('lk', 1), ('rk', -1)):
            x, y, s_ = P[k]
            P[k] = (x + 0.10 * w * sg, y + max(0.0, 0.05 * w * sg), s_)
        for k, sg in (('lh', -1), ('rh', 1)):
            x, y, s_ = P[k]
            P[k] = (x + 0.08 * w * sg, y, s_)
    if crouch:
        # se agacha (rodillas al frente, tronco abajo)
        for k in ('hd', 'sh', 'ls', 'rs', 'le', 're', 'lh', 'rh', 'wa', 'hp'):
            x, y, s_ = P[k]
            P[k] = (x + 0.10 * crouch, y - 0.42 * crouch, s_)
        for k in ('lk', 'rk'):
            x, y, s_ = P[k]
            P[k] = (x + 0.30 * crouch, y - 0.06 * crouch, s_)
    if over:
        for k, v in over.items():
            P[k] = v
    return P


def draw_person(cv, x0, y0, ppm, ang, look, P, talking=False, extra=None):
    """Dibuja una persona 'civil' en 3D. extra(X, L, R): dibuja objetos en sus manos."""
    sc = ppm * look.get('height', 1.75) / 1.80
    lw = int(3.6 * sc) + 14
    lh = int((2.3 + 4 * DEPTH_K) * sc) + 14
    ox = lw / 2.0
    oy = lh - 7.0 - 2 * DEPTH_K * sc
    L = Surface(lw, lh, -1)
    ca, sa = math.cos(ang), math.sin(ang)

    def X(x, y, sd=0.0):
        wx = x * ca - sd * sa
        wz = x * sa + sd * ca
        return ox + wx * sc, oy - y * sc + wz * sc * DEPTH_K, wz

    def J(k, df=0.0, du=0.0, ds=0.0):
        x, y, sd = P[k]
        return X(x + df, y + du, sd + ds)

    def R(m):
        return max(0.8, m * sc)

    sk = look['skin']
    shirt = look['shirt']
    pants = look['pants']
    zc = J('sh')[2]
    edge = shade(shirt, 0.6)
    for side in sorted(('l', 'r'), key=lambda sd_: J(sd_ + 'k')[2]):
        far = J(side + 'k')[2] < zc - 0.04
        c = shade(pants, 0.8) if far else pants
        hip = J('hp', 0.0, 0.0, -0.09 if side == 'l' else 0.09)
        kn = J(side + 'k')
        fx, fy, fs = P[side + 'f']
        an = X(fx, fy + 0.08, fs)
        L.capsule(hip[0], hip[1], kn[0], kn[1], R(0.085), c)
        L.capsule(kn[0], kn[1], an[0], an[1], R(0.07), c)
        sh_ = look.get('shoes', 0x151515)
        a1, a2 = X(fx - 0.05, fy + 0.04, fs), X(fx + 0.14, fy + 0.03, fs)
        L.capsule(a1[0], a1[1], a2[0], a2[1], R(0.05), sh_)
    # cadera / pantalón
    pts = []
    for i in range(10):
        a = math.tau * i / 10
        pts.append(J('wa', 0.11 * math.cos(a), 0.0, 0.15 * math.sin(a)))
        pts.append(J('hp', 0.12 * math.cos(a), -0.08, 0.16 * math.sin(a)))
    hp_ = hull([(p[0], p[1]) for p in pts])
    if len(hp_) >= 3:
        L.poly(hp_, shade(pants, 0.8), pants, mix(pants, 0xFFFFFF, 0.1), 1)
    items = []

    def torso():
        pts = []
        for k in ('ls', 'rs'):
            x, y, sd = P[k]
            sg = -1 if k == 'ls' else 1
            pts.append(X(x, y + 0.02, sd + sg * 0.03))
        for i in range(10):
            a = math.tau * i / 10
            pts.append(J('sh', 0.12 * math.cos(a), -0.12, 0.18 * math.sin(a)))
            pts.append(J('wa', 0.11 * math.cos(a), 0.02, 0.15 * math.sin(a)))
        h = hull([(p[0], p[1]) for p in pts])
        if len(h) >= 3:
            L.poly(h, shade(shirt, 0.78), shirt, mix(shirt, 0xFFFFFF, 0.2), 1)
        if sa > -0.2:
            if look.get('bow'):
                b1, b2 = J('sh', 0.10, -0.03, -0.035), J('sh', 0.10, -0.03, 0.035)
                L.capsule(b1[0], b1[1], b2[0], b2[1], R(0.02), 0x101010)
            if look.get('logo'):
                lg_ = J('sh', 0.12, -0.12, 0.08)
                L.ellipse(lg_[0], lg_[1], R(0.03), R(0.025), look['logo'])
        if look.get('towel'):
            t1, t2 = J('ls', 0.0, 0.03), J('ls', 0.05, -0.30, -0.02)
            L.capsule(t1[0], t1[1], t2[0], t2[1], R(0.05), 0xF4F4F4)

    def head():
        hd = J('hd')
        L.capsule(*J('sh')[:2], *J('hd', -0.01, -0.07)[:2], R(0.055), shade(sk, 0.8))
        hs = look.get('hair', 'short')
        if hs != 'bald':
            c = J('hd', -0.02, 0.02)
            L.ellipse(c[0], c[1], R(0.112), R(0.118), look['hair_c'])
            if sa > -0.55:
                fc_ = J('hd', 0.02 + 0.03 * max(0.0, -sa), -0.02)
                L.ellipse(fc_[0], fc_[1], R(0.098 * (1 - 0.35 * max(0.0, -sa))), R(0.11), sk)
        else:
            L.ellipse(hd[0], hd[1], R(0.105), R(0.122), sk)
        if look.get('cap'):
            c1 = J('hd', -0.01, 0.07)
            L.ellipse(c1[0], c1[1], R(0.11), R(0.06), look['cap'])
            v1, v2 = J('hd', 0.06, 0.05), J('hd', 0.16, 0.045)
            L.capsule(v1[0], v1[1], v2[0], v2[1], R(0.025), shade(look['cap'], 0.8))
        if sa < -0.55:
            return
        for sg in (-1, 1):
            e = J('hd', 0.085, 0.015, sg * 0.04)
            if e[2] - hd[2] >= -0.005:
                L.put(e[0], e[1], 0x0E0A08)
        if look.get('mustache'):
            m0, m1 = J('hd', 0.09, -0.045, -0.04), J('hd', 0.09, -0.045, 0.04)
            L.capsule(m0[0], m0[1], m1[0], m1[1], R(0.016), look['hair_c'])
        if talking:
            m = J('hd', 0.10, -0.06)
            L.put(m[0], m[1], 0x3A1010)

    def arm(side):
        a, e, h = J(side + 's'), J(side + 'e'), J(side + 'h')
        far = (a[2] + h[2]) / 2 < zc - 0.04
        sl = shade(shirt, 0.8) if far else shirt
        skc = shade(sk, 0.85) if far else sk
        L.capsule(a[0], a[1], e[0], e[1], R(0.06) + 0.9, edge)
        L.capsule(a[0], a[1], e[0], e[1], R(0.06), sl)
        if look.get('long_sleeve'):
            L.capsule(e[0], e[1], h[0], h[1], R(0.05), sl)
        else:
            L.capsule(e[0], e[1], h[0], h[1], R(0.045), skc)
        L.ellipse(h[0], h[1], R(0.045), R(0.05), skc)

    items.append((zc - 0.06, 0, torso))
    items.append((J('hd')[2], 1, head))
    for i, side in enumerate(('l', 'r')):
        items.append(((J(side + 's')[2] + J(side + 'h')[2]) / 2, 2 + i, lambda sd=side: arm(sd)))
    if extra is not None:
        items.append((J('rh')[2] + 0.01, 9, lambda: extra(X, L, R, J)))
    for _, _, fn in sorted(items, key=lambda it: (it[0], it[1])):
        fn()
    composite(cv, L, x0 - ox, y0 - oy)


def traffic(lvl):
    """Semáforo: verde (sano) → amarillo → rojo (grave)."""
    lvl = clamp(lvl, 0, 1)
    if lvl < 0.5:
        return mix(0x3CCB5A, 0xF2C230, lvl / 0.5)
    return mix(0xF2C230, 0xE8423A, (lvl - 0.5) / 0.5)


def damage_levels(f):
    return dict(head=clamp(f.face_dmg / 80.0, 0, 1),
                eye_l=clamp(f.eye[0] / EYE_DOCTOR, 0, 1),
                eye_r=clamp(f.eye[1] / EYE_DOCTOR, 0, 1),
                chest=clamp((100 - f.max_stamina) / 50.0, 0, 1),        # el aire que ya no recupera
                liver=clamp(f.liver / LIVER_FULL, 0, 1),
                ribs=clamp(f.ribs / (LIVER_FULL * 1.3), 0, 1))


def draw_doll(cv, x0, y0, f, k=1.0):
    """Silueta de frente hasta el abdomen, coloreada como semáforo según el daño.
    Como la ves de frente, el lado derecho del boxeador (ojo derecho, hígado) queda a tu izquierda."""
    lv = damage_levels(f)
    blink = int(time.monotonic() * 4) % 2 == 0

    def col(v):
        c = traffic(v)
        return shade(c, 0.55) if (v > 0.85 and blink) else c

    w, h = int(round(20 * k)), int(round(33 * k))
    cv.rect(x0, y0, x0 + w, y0 + h, 0x0D0D16)
    cx = x0 + w / 2
    edge = 0x0D0D16
    # pecho y hombros (aire perdido)
    cc = col(lv['chest'])
    cv.poly([(cx - 8.5 * k, y0 + 14 * k), (cx + 8.5 * k, y0 + 14 * k), (cx + 7 * k, y0 + 21.5 * k),
             (cx - 7 * k, y0 + 21.5 * k)], cc, cc, cc, 1)
    cv.ellipse(cx - 7.2 * k, y0 + 15.2 * k, 2.6 * k, 2.0 * k, cc)
    cv.ellipse(cx + 7.2 * k, y0 + 15.2 * k, 2.6 * k, 2.0 * k, cc)
    # abdomen: hígado (derecha del boxeador = tu izquierda) y costillas
    for half, key in ((-1, 'liver'), (1, 'ribs')):
        ac = col(lv[key])
        xa, xb = (cx - 7 * k, cx) if half < 0 else (cx, cx + 7 * k)
        xc = cx - 6 * k if half < 0 else cx + 6 * k
        cv.poly([(xa, y0 + 22 * k), (xb, y0 + 22 * k), (xb if half < 0 else xc, y0 + h - 2.5 * k),
                 (xc if half < 0 else xa, y0 + h - 2.5 * k)], ac, ac, ac, 1)
    cv.rect(cx - 0.5, y0 + 22 * k, cx + 0.5, y0 + h - 2.5 * k, edge)        # línea alba
    cv.rect(cx - 7 * k, y0 + 21.5 * k, cx + 7 * k, y0 + 22 * k + 0.5, edge)  # separa pecho / abdomen
    cv.rect(cx - 6 * k, y0 + h - 2.5 * k, cx + 6 * k, y0 + h - 1, 0x3A3A48)  # pretina del short
    # cuello y cabeza
    hc = col(lv['head'])
    cv.rect(cx - 1.5 * k, y0 + 10.5 * k, cx + 1.5 * k, y0 + 14 * k, shade(hc, 0.8))
    cv.ellipse(cx, y0 + 6.5 * k, 4.8 * k, 5.6 * k, hc)
    for side, key in ((-1, 'eye_l'), (1, 'eye_r')):
        ex = cx - side * 2.0 * k
        ec = col(lv[key])
        cv.ellipse(ex, y0 + 6 * k, 1.5 * k, 1.1 * k, ec)
        cv.rect(ex - 1.5 * k, y0 + 6 * k - 1.1 * k - 1, ex + 1.5 * k, y0 + 6 * k - 1.1 * k, 0x202028)
        cv.put(ex, y0 + 6 * k, 0x101010 if lv[key] < 0.85 else shade(ec, 0.5))
    return w, h


# ════════════════════════════════════════════════════════════════════════════
#  Escenario (ring, público, cuerdas)
# ════════════════════════════════════════════════════════════════════════════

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
                if rnd.random() < 0.5:
                    cv.put(x + 1, y, sk)
                x += rnd.randint(3, 5)
            y += 3

        Lx, Rx, Fz, Nz = -0.30, RING_W + 0.30, -0.25, RING_D + 0.25
        yf = self.proj(0, Fz)[1]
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

    def draw_front(self, cv):
        px = cv.px
        for i, c in self.front:
            px[i] = c


# ════════════════════════════════════════════════════════════════════════════
#  Peleador
# ════════════════════════════════════════════════════════════════════════════

def new_stats():
    return {'thrown': 0, 'landed': 0, 'pthrown': 0, 'planded': 0, 'dmg': 0.0, 'kd': 0, 'blocked': 0,
            'fw': 0}


class Fighter:
    def __init__(self, prof, corner, x, z, cpu=False):
        self.prof = prof
        self.corner = corner
        self.cpu = cpu
        self.x, self.z = x, z
        self.ang = 0.0 if corner == 'red' else math.pi   # hacia dónde mira (rad, plano del ring)
        self.lock_ang = None                               # orientación fija (pantalla de selección)
        self.reach = prof.reach
        self.speed_mult = 1.25 - 0.035 * prof.speed
        self.move_speed = 1.45 + 0.09 * prof.speed
        self.power_mult = 0.62 + 0.058 * prof.power
        self.chin_mult = 1.35 - 0.05 * prof.chin
        self.cost_mult = 1.30 - 0.04 * prof.stamina
        self.regen_mult = 0.62 + 0.055 * prof.stamina
        self.dmg_mult = 1.0
        self.ts = new_stats()
        self.kd_total = 0
        self.health = 100.0
        self.cap = 100.0
        self.stamina = 100.0
        self.max_stamina = 100.0
        self.face_dmg = 0.0
        self.eye = [0.0, 0.0]          # daño en ojo izquierdo / derecho
        self.eye_warned = [False, False]
        self.body_dmg = 0.0
        self.liver = 0.0               # abdomen derecho (hígado)
        self.ribs = 0.0                # abdomen izquierdo (costillas / bazo)
        self.mods = {}                 # plan de la esquina para este round
        self.drink = 0.0
        self.punch_id = 0
        self.fw_id = 0
        self.opp = None
        self.match = None
        self.reset_round_state()

    def reset_round_state(self):
        self.state = 'idle'
        self.st = 0.0
        self.sdur = 0.0
        self.cur = None
        self.phase = None
        self.pt = 0.0
        self.durs = (0.1, 0.1, 0.1)
        self.weak = False
        self.queued = None
        self.queued_t = 0.0
        self.queued_dir = 0
        self.guard_on = False
        self.guard_amt = 0.0
        self.mx = self.mz = 0
        self.vx = self.vz = 0.0
        self.kb = 0.0
        self.walk = 0.0
        self.anim = random.random() * 10
        self.hit_kind = 'head'
        self.counter_t = 0.0
        self.since_hit = 10.0
        self.vis_R = self.reach
        self.kd_round = 0
        self.rs = new_stats()
        self.no_air = 0.0
        self.sweat_t = 0.0
        # juego de pies
        self.fw = None            # movimiento de pies en curso
        self.fw_dx = 0.0
        self.fw_th = 0.0          # giro alrededor del rival durante un pivote (rad)
        self.slip_side = 1
        self.chain = []           # cadena de movimientos de pies encadenados
        self.chain_t = 0.0        # ventana para encadenar otro movimiento o golpear
        self.feint_bit = False    # el rival mordió la finta
        self.feint_snap = None
        self.reacted_fw = -1      # id de la finta rival a la que reaccioné
        self.lost_t = 0.0         # desorientado por un pivote del rival
        self.pbonus = None        # bonus activo de la cadena de pies para los golpes
        self.bonus_t = 0.0
        self.ropes = 0            # 0 centro, 1 cuerdas, 2 esquina
        self.ropes_t = 0.0        # tiempo acorralado en este round

    @property
    def short(self):
        return self.prof.short

    def add(self, key, n=1):
        self.rs[key] += n
        self.ts[key] += n

    def max_range(self, kind):
        p = PUNCHES[kind]
        return p['base'] + p['k'] * self.reach + 0.22

    def fatigue(self):
        return 1.0 if self.stamina >= 30 else 0.55 + 0.45 * self.stamina / 30

    def is_guarding(self):
        if self.state == 'foot':
            return self.guard_on and self.fw in ('pivot', 'dpivot', 'stepback')
        return self.guard_on and self.state in ('idle', 'block')

    def tired(self):
        return self.stamina < 25

    # ── geometría ─────────────────────────────────────────────────────────
    def side_of(self, o):
        """Ángulo (rad) en que veo a o: >0 a mi derecha, <0 a mi izquierda."""
        return angdiff(math.atan2(o.z - self.z, o.x - self.x), self.ang)

    def hit_side(self, att, kind):
        """Qué lado de mi cara recibe el golpe de att: -1 izquierdo, +1 derecho."""
        a = self.side_of(att)
        if abs(a) > 0.25:
            return 1 if a > 0 else -1
        # de frente: la mano adelantada (izquierda) del rival cae en mi lado derecho
        return 1 if PUNCHES[kind]['arm'] == 'lead' else -1

    def to(self, o):
        """(distancia, ux, uz) hacia el rival."""
        dx, dz = o.x - self.x, o.z - self.z
        d = math.hypot(dx, dz)
        if d < 1e-6:
            return 0.0, math.cos(self.ang), math.sin(self.ang)
        return d, dx / d, dz / d

    def aim_off(self, o):
        """Cuánto está desviado el rival de mi línea de frente (rad, 0 = justo enfrente)."""
        a = math.atan2(o.z - self.z, o.x - self.x)
        return abs(angdiff(a, self.ang))

    def in_reach(self, o, kind, margin=0.0, cone_extra=0.0):
        p = PUNCHES[kind]
        d = math.hypot(o.x - self.x, o.z - self.z)
        return d <= self.max_range(kind) + margin and self.aim_off(o) <= p['cone'] + cone_extra

    def arc_sign(self, dirv):
        """Sentido del pivote alrededor del rival (+1 antihorario). dirv: ±1 o vector (mx, mz)."""
        o = self.opp
        if o is None:
            return 1
        tx, tz = -(self.z - o.z), self.x - o.x
        if isinstance(dirv, tuple):
            n = math.hypot(*dirv) * math.hypot(tx, tz)
            if n > 1e-6:
                dp = (tx * dirv[0] + tz * dirv[1]) / n
                if abs(dp) > 0.25:
                    return 1 if dp > 0 else -1
        elif dirv:
            return 1 if dirv > 0 else -1
        # sin dirección: hacia el centro del ring (salir de las cuerdas)
        cx, cz = RING_W / 2 - self.x, RING_D / 2 - self.z
        return 1 if tx * cx + tz * cz >= 0 else -1

    def arc_dest(self, o, th, dx):
        rx, rz = self.x - o.x, self.z - o.z
        r = math.hypot(rx, rz) or 1e-6
        c, s_ = math.cos(th), math.sin(th)
        nr = max(0.5, r - dx)
        return o.x + (rx * c - rz * s_) * nr / r, o.z + (rx * s_ + rz * c) * nr / r

    def angle(self):
        """Ángulo extra (por pivotes) del golpe en curso o de la cadena lista para golpear."""
        if self.state == 'punch':
            return self.pbonus['angle'] if (self.pbonus and self.bonus_t > 0) else 0
        if self.chain and (self.chain_t > 0 or self.state == 'foot'):
            return min(3, sum(FOOTWORK[k].get('angle', 0) for k in self.chain))
        return 0

    # ── acciones ──────────────────────────────────────────────────────────
    def request(self, kind, dirv=0):
        """Golpe o movimiento de pies; si estoy ocupado, se encola."""
        if self.state == 'idle':
            return self.start(kind, dirv)
        if self.state in ('punch', 'block', 'hit', 'foot'):
            self.queued = kind
            self.queued_dir = dirv
            self.queued_t = 0.40
        return False

    request_punch = request

    def start(self, kind, dirv=0):
        if kind in FOOTWORK:
            return self.start_foot(kind, dirv)
        return self.start_punch(kind)

    def start_punch(self, kind):
        p = PUNCHES[kind]
        cost = p['cost'] * self.cost_mult * (1.10 if 'press' in self.mods else 1.0)
        o = self.opp
        if o is not None and o.ropes and math.hypot(o.x - self.x, o.z - self.z) < 1.4:
            cost *= 1.2           # acorralar cansa: hay que rematar
        if self.stamina < 3:
            self.no_air = 0.9
            return False
        self.weak = self.stamina < cost
        self.stamina = max(0.0, self.stamina - cost)
        sm = self.speed_mult * (1.35 if self.stamina < 25 else 1.0)
        self.durs = (p['s'] * sm, p['a'], p['r'] * sm)
        self.state = 'punch'
        self.cur = kind
        self.phase = 'startup'
        self.pt = 0.0
        self.punch_id += 1
        self.queued = None
        self.add('thrown')
        if p['power']:
            self.add('pthrown')
        # el primer golpe tras una cadena de pies se lleva el bonus
        # (y los golpes del mismo combo durante 0.7 s)
        if self.chain and self.chain_t > 0:
            self.pbonus = self.chain_bonus()
            self.bonus_t = 0.5
            self.chain = []
            self.chain_t = 0.0
            self.feint_bit = False
        return True

    def start_foot(self, kind, dirv=0):
        F = FOOTWORK[kind]
        cost = F['cost'] * self.cost_mult * (0.65 if 'move' in self.mods else 1.0)
        if self.stamina < cost:
            self.no_air = 0.9
            return False
        self.stamina -= cost
        if self.chain_t <= 0:
            self.chain = []
            self.feint_bit = False
        self.chain = (self.chain + [kind])[-3:]
        self.chain_t = 0.0
        self.state = 'foot'
        self.fw = kind
        self.fw_id += 1
        self.st = 0.0
        self.sdur = F['dur'] * (0.88 + 0.025 * (10 - self.prof.speed))
        self.queued = None
        self.fw_dx = F['dx']
        self.fw_th = 0.0
        o = self.opp
        if F.get('deg') and o is not None:
            r = max(0.5, math.hypot(self.x - o.x, self.z - o.z))
            th = min(math.radians(F['deg']), F['arc'] / r)
            d = self.arc_sign(dirv)
            nx, nz = self.arc_dest(o, d * th, F['dx'])
            if not (0.4 <= nx <= RING_W - 0.4 and 0.35 <= nz <= RING_D - 0.35):
                d = -d          # contra las cuerdas: pivotea hacia el otro lado
            self.fw_th = d * th
        if o is not None:
            if kind == 'feint':
                self.feint_snap = (o.guard_on, o.punch_id)
            if F.get('lost'):
                o.lost_t = max(o.lost_t, F['lost'])
        if self.match is not None:
            self.match.on_foot(self)
        return True

    def chain_bonus(self):
        ch = self.chain
        angle = min(3, sum(FOOTWORK[k].get('angle', 0) for k in ch))
        entry = 'stepin' in ch
        open_ = self.feint_bit
        variety = len(set(ch))
        mult = (1 + 0.12 * angle) * (1.10 if entry else 1.0) * (1.25 if open_ else 1.0) * (1 + 0.10 * (variety - 1))
        tags = []
        if angle:
            tags.append('ÁNGULO')
        if open_:
            tags.append('ABIERTO')
        if entry:
            tags.append('ENTRADA')
        return dict(angle=angle, open=open_, mult=mult, tags=tags, shown=False,
                    names=[FOOTWORK[k]['name'] for k in ch], n=len(ch))

    def try_slip(self):
        if self.state != 'idle':
            return False
        if self.stamina < 5:
            self.no_air = 0.9
            return False
        self.stamina -= 5 * self.cost_mult
        self.slip_side = random.choice((-1, 1))
        self.state = 'slip'
        self.st = 0.0
        self.sdur = 0.40 * (0.85 + 0.02 * (10 - self.prof.speed))
        return True

    # ── actualización ─────────────────────────────────────────────────────
    def update(self, dt, opp, match):
        self.opp = opp
        self.match = match
        self.anim += dt
        self.since_hit += dt
        self.counter_t = max(0.0, self.counter_t - dt)
        self.no_air = max(0.0, self.no_air - dt)
        self.lost_t = max(0.0, self.lost_t - dt)
        self.bonus_t = max(0.0, self.bonus_t - dt)
        if self.state != 'foot' and self.chain_t > 0:
            self.chain_t -= dt
            if self.chain_t <= 0:
                self.chain = []
                self.feint_bit = False
        if self.queued:
            self.queued_t -= dt
            if self.queued_t <= 0:
                self.queued = None
        st = self.state
        if st == 'punch':
            self.pt += dt
            s, a, r = self.durs
            if self.phase == 'startup' and self.pt >= s:
                self.phase = 'active'
                self.pt -= s
                match.resolve(self, opp)
            if self.state == 'punch' and self.phase == 'active' and self.pt >= a:
                self.phase = 'recovery'
                self.pt -= a
            if self.state == 'punch' and self.phase == 'recovery':
                if self.queued and self.pt >= r * 0.45:
                    k = self.queued
                    self.queued = None
                    self.state = 'idle'
                    self.start(k, self.queued_dir)
                elif self.pt >= r:
                    self.state = 'idle'
        elif st == 'foot':
            prev = self.st
            self.st += dt
            T = self.sdur
            a0 = min(1.0, prev / T)
            a1 = min(1.0, self.st / T)
            d = (math.cos(math.pi * a0) - math.cos(math.pi * a1)) / 2
            if self.fw_th:
                # el pivote es explosivo al inicio: te saca de la línea del golpe enseguida
                d = (1 - (1 - a1) ** 2) - (1 - (1 - a0) ** 2)
                # pivote: gira alrededor del rival (y se acerca fw_dx)
                self.x, self.z = self.arc_dest(opp, self.fw_th * d, self.fw_dx * d)
            else:
                _, ux, uz = self.to(opp)
                self.x += ux * self.fw_dx * d
                self.z += uz * self.fw_dx * d
            if self.fw == 'feint' and not self.feint_bit and self.feint_snap:
                g0, pid0 = self.feint_snap
                if (opp.reacted_fw == self.fw_id or opp.state == 'slip' or opp.punch_id != pid0
                        or (opp.state == 'foot' and opp.fw == 'stepback')
                        or (not opp.cpu and opp.guard_on and not g0)):
                    self.feint_bit = True
                    match.on_feint_bit(self, opp)
            if self.st >= T:
                self.state = 'idle'
                self.chain_t = 0.9
        elif st in ('hit', 'block', 'stagger', 'slip'):
            self.st += dt
            if self.st >= self.sdur:
                self.state = 'idle'
        elif st in ('down', 'rise', 'ko', 'win', 'lose'):
            self.st += dt
        if self.state == 'idle' and self.queued:
            k = self.queued
            self.queued = None
            self.start(k, self.queued_dir)
        if self.state == 'punch' and self.cur:
            p = PUNCHES[self.cur]
            dist = math.hypot(opp.x - self.x, opp.z - self.z)
            if self.aim_off(opp) < p['cone'] + 0.15 * self.angle() + 0.1 and opp.state not in ('down', 'ko'):
                need = (dist - (0.20 if p['target'] == 'head' else 0.14) - p['base']) / p['k']
                self.vis_R = clamp(need, 0.3, self.reach)
            else:
                self.vis_R = self.reach
        g = 1.0 if self.is_guarding() else 0.0
        self.guard_amt += (g - self.guard_amt) * min(1.0, dt * 14)
        if self.state in ('idle', 'punch', 'block'):
            spd = self.move_speed * (0.62 if self.guard_amt > 0.5 else 1.0) * (0.7 if self.tired() else 1.0)
            if self.state == 'punch':
                spd *= 0.3
            elif self.state == 'block':
                spd *= 0.2
            n = math.hypot(self.mx, self.mz)
            n = n if n > 1.0 else 1.0
            tvx = self.mx / n * spd
            tvz = self.mz / n * spd
        else:
            tvx = tvz = 0.0
        k = min(1.0, dt * 12)
        self.vx += (tvx - self.vx) * k
        self.vz += (tvz - self.vz) * k
        ca, sa = math.cos(self.ang), math.sin(self.ang)
        self.x += (self.vx - ca * self.kb) * dt
        self.z += (self.vz - sa * self.kb) * dt
        self.kb *= max(0.0, 1 - dt * 7)
        self.x = clamp(self.x, RING_MIN, RING_W - RING_MIN)
        self.z = clamp(self.z, RING_MIN, RING_D - RING_MIN)
        self.turn(dt, opp)
        m_ = 0.62
        nx = self.x < m_ or self.x > RING_W - m_
        nz = self.z < m_ or self.z > RING_D - m_
        self.ropes = 2 if (nx and nz) else (1 if (nx or nz) else 0)
        close = math.hypot(opp.x - self.x, opp.z - self.z) < 1.8
        if self.ropes and close and self.state not in ('down', 'ko', 'win', 'lose'):
            self.ropes_t += dt
        sp = math.hypot(self.vx, self.vz)
        if sp > 0.15:
            self.walk += dt * sp * 7
        if self.state in ('punch', 'foot'):
            regen = 0.0
        elif self.state == 'idle':
            regen = 5.0 if self.guard_amt > 0.5 else (6.5 if sp > 0.3 else 9.0)
            if self.ropes and close:
                regen *= (1.0, 0.55, 0.35)[self.ropes]      # acorralado no se respira
        elif self.state in ('down', 'ko'):
            regen = 4.0
        else:
            regen = 3.0
        self.stamina = min(self.max_stamina, self.stamina + regen * self.regen_mult * dt)
        if self.since_hit > 2.5 and self.state not in ('down', 'ko'):
            self.health = min(self.cap, self.health + 1.0 * dt)

    def turn(self, dt, opp):
        """Gira hacia el rival con velocidad limitada: si te pivotean, tardas en voltear."""
        if self.lock_ang is not None:
            self.ang = self.lock_ang
            return
        st = self.state
        if st in ('down', 'ko', 'rise'):
            return
        if st == 'foot' and self.fw in ('pivot', 'dpivot'):
            rate = 14.0                         # el que pivotea gira rapidísimo
        elif st == 'punch' and self.phase in ('startup', 'active'):
            rate = 1.2                          # golpe comprometido: casi no corrige
        elif st in ('hit', 'stagger'):
            rate = 1.6
        else:
            rate = 4.2 + 0.25 * self.prof.speed + 0.1 * self.prof.defense
        if 'move' in self.mods:
            rate *= 1.25
        if self.lost_t > 0:
            rate = min(rate, 1.1)
        if st in ('win', 'lose'):
            rate = 2.0
        if math.hypot(opp.x - self.x, opp.z - self.z) < 0.05:
            return
        target = math.atan2(opp.z - self.z, opp.x - self.x)
        diff = angdiff(target, self.ang)
        sw = eye_swell(self, 1 if diff > 0 else -1)
        if sw > 0:
            rate *= 1 - 0.5 * sw          # no ve bien de ese lado: voltea más lento
        step = rate * dt
        self.ang += clamp(diff, -step, step)
        self.ang = angdiff(self.ang, 0.0)

    def between_rounds(self):
        rec = 12 + 1.2 * self.prof.chin
        self.max_stamina = max(40.0, self.max_stamina - 3)
        self.cap = min(100.0, self.cap + 6)
        self.health = min(self.cap, self.health + rec)
        self.max_stamina = min(100.0, self.max_stamina + 10)
        self.stamina = self.max_stamina
        self.face_dmg *= 0.85
        self.eye = [e * 0.88 for e in self.eye]
        self.body_dmg *= 0.85
        self.liver *= 0.85
        self.ribs *= 0.85
        self.mods = {}
        self.drink = 0.0
        self.reset_round_state()


# ════════════════════════════════════════════════════════════════════════════
#  Inteligencia artificial
# ════════════════════════════════════════════════════════════════════════════

def weighted_choice(opts, weights):
    tot = sum(weights.get(o, 1.0) for o in opts)
    r = random.random() * tot
    for o in opts:
        r -= weights.get(o, 1.0)
        if r <= 0:
            return o
    return opts[-1]


class AI:
    def __init__(self, me, op, diff):
        self.f = me
        self.o = op
        self.d = diff
        self.s = STYLES[me.prof.style]
        self.think = 0.5
        self.plan = []
        self.seen = -1
        self.seen_fw = -1
        self.guard_hold = 0.0
        self.retreat = 0.0
        self.circle = 0.0
        self.circle_dir = 1
        self.mx = 0.0
        self.mz = 0.0
        # lectura de patrones del rival: qué suele hacer después de cada acción
        self.hist = []
        self.trans = {}
        self.last_pid = op.punch_id
        self.last_fid = op.fw_id
        self.reads = 0
        self.reads_round = 0

    def observe(self):
        """Registra la acción nueva del rival; devuelve (acción, confianza si la vi venir)."""
        o = self.o
        act = None
        if o.punch_id != self.last_pid:
            self.last_pid = o.punch_id
            act = o.cur
        if o.fw_id != self.last_fid:
            self.last_fid = o.fw_id
            act = o.fw + ('+' if o.fw_th > 0 else ('-' if o.fw_th < 0 else ''))
        if not act:
            return None, 0.0
        conf = 0.0
        if self.hist:
            prev = self.hist[-1]
            nxt = self.trans.get(prev)
            if nxt:
                tot = sum(nxt.values())
                best = max(nxt, key=nxt.get)
                if tot >= 4 and best == act:
                    conf = nxt[best] / tot
            row = self.trans.setdefault(prev, {})
            row[act] = row.get(act, 0) + 1
        # repetir lo mismo una y otra vez también se lee
        if len(self.hist) >= 3 and all(h == act for h in self.hist[-3:]):
            conf = max(conf, 0.75)
        self.hist = (self.hist + [act])[-40:]
        return act, (conf if conf >= 0.45 else 0.0)

    def on_read(self, act, conf):
        f, o, d = self.f, self.o, self.d
        if random.random() > conf * d['read']:
            return
        hit = False
        if act in PUNCHES and o.state == 'punch' and o.phase == 'startup':
            self.seen = o.punch_id
            if f.state == 'idle':
                # sabía lo que venía: lo esquiva y le responde
                if PUNCHES[act]['target'] == 'head' and f.stamina > 8 and random.random() < 0.8:
                    f.try_slip()
                    self.plan = [random.choice(['cross', 'hook', 'upper'])]
                elif PUNCHES[act]['target'] == 'head':
                    f.guard_on = True
                    self.guard_hold = 0.5
                else:
                    f.request('stepback')
                    self.plan = ['stepin', 'cross']
                hit = True
        elif act[:-1] in ('pivot', 'dpivot') or act in ('pivot', 'dpivot'):
            f.lost_t *= 0.25           # sabía que ibas a pivotear para ese lado
            self.circle_dir = 1 if act.endswith('+') else -1
            hit = True
        elif act == 'feint':
            self.seen_fw = o.fw_id     # no muerde la finta
            hit = True
        if hit:
            self.reads += 1
            self.reads_round += 1
            if f.match is not None and hasattr(f.match, 'on_read'):
                f.match.on_read(f, o, act)

    def react_head(self):
        f, s = self.f, self.s
        if f.state == 'idle' and f.stamina > 12 and random.random() < s['slip']:
            f.try_slip()
            if random.random() < s['counter']:
                self.plan = [random.choice(['cross', 'hook', 'upper'])]
        elif f.state == 'idle' and f.stamina > 15 and random.random() < s['feet'].get('pivot', 0) * 0.10:
            f.request('pivot', 0)                      # se zafa pivoteando
            self.plan = ['hook'] if random.random() < s['counter'] else []
        elif f.state == 'idle' and f.stamina > 15 and random.random() < s['feet'].get('stepback', 0) * 0.15:
            f.request('stepback')
            self.plan = ['stepin', 'cross'] if random.random() < s['counter'] else []
        else:
            f.guard_on = True
            self.guard_hold = 0.55

    def update(self, dt):
        f, o, s, d = self.f, self.o, self.s, self.d
        if f.state in ('down', 'rise', 'ko', 'win', 'lose'):
            f.mx = f.mz = 0
            self.plan = []
            return
        self.guard_hold -= dt
        self.retreat -= dt
        self.circle -= dt
        dist, ux, uz = f.to(o)
        act, conf = self.observe()
        if act and conf > 0:
            self.on_read(act, conf)
        lost = f.lost_t > 0          # me sacaron de ángulo con un pivote
        if not lost and o.state == 'punch' and o.phase == 'startup' and o.punch_id != self.seen:
            self.seen = o.punch_id
            p = PUNCHES[o.cur]
            if o.in_reach(f, o.cur, 0.1, 0.15 * o.angle() + 0.1):
                blind = eye_swell(f, f.hit_side(o, o.cur))      # por el lado del ojo cerrado no lo ve
                if random.random() < d['react'] * (0.55 + 0.05 * f.prof.defense) * (1 - 0.6 * blind):
                    if p['target'] == 'head':
                        self.react_head()
                    elif f.state == 'idle' and random.random() < 0.4:
                        f.request('stepback')
                    else:
                        self.retreat = 0.4
        # las fintas se ven como un golpe real... salvo que la lea
        if not lost and o.state == 'foot' and o.fw == 'feint' and o.fw_id != self.seen_fw:
            self.seen_fw = o.fw_id
            if o.in_reach(f, 'cross', 0.2, 0.1):
                reads = random.random() < 0.03 * f.prof.defense * (0.5 + d['react'])
                if not reads and random.random() < d['react'] * (0.55 + 0.05 * f.prof.defense) + 0.15:
                    f.reacted_fw = o.fw_id
                    self.react_head()
        if (not lost and o.state == 'punch' and o.phase == 'recovery' and not self.plan
                and f.aim_off(o) < 0.4 and random.random() < d['react'] * s['counter'] * dt * 8):
            opts = [k for k in ('cross', 'hook', 'upper', 'jab') if f.in_reach(o, k, -0.02)]
            if opts:
                self.plan = [opts[0]]
        self.think -= dt
        if self.think <= 0:
            self.think = d['think'] * random.uniform(0.7, 1.4)
            self.decide(dist, ux, uz)
        if self.plan:
            if f.state == 'idle':
                k = self.plan.pop(0)
                if k in FOOTWORK:
                    f.request(k, self.circle_dir if k in ('pivot', 'dpivot') else 0)
                elif f.in_reach(o, k, 0.05, 0.15 * f.angle()):
                    f.guard_on = False
                    f.request(k)
                elif PUNCHES[k]['cone'] < f.aim_off(o) < 1.3:
                    self.plan.insert(0, k)       # aún girando hacia el rival: espera
                    if len(self.plan) > 4:
                        self.plan = []
            elif f.state == 'punch' and f.phase == 'recovery' and not f.queued and self.plan[0] in PUNCHES:
                k = self.plan.pop(0)
                if f.in_reach(o, k, 0.05, 0.1):
                    f.request(k)
        if f.state == 'foot':
            f.mx = f.mz = 0
        else:
            k = 0.35 if lost else 1.0
            f.mx = self.mx * k
            f.mz = self.mz * k

    def eye_side_dir(self):
        """Sentido del pivote que me lleva al lado del ojo más cerrado del rival (0 si no hay)."""
        f, o = self.f, self.o
        sl, sr = eye_swell(o, -1), eye_swell(o, 1)
        if max(sl, sr) < 0.2 or random.random() > 0.4 + 0.6 * self.d['read']:
            return 0
        side = 1 if sr > sl else -1
        rx, rz = -math.sin(o.ang) * side, math.cos(o.ang) * side     # su lado ciego
        tx, tz = -(f.z - o.z), f.x - o.x
        return 1 if tx * rx + tz * rz >= 0 else -1

    def corner_choice(self, opts):
        """La esquina de la CPU elige según lo que más necesita."""
        return max(opts, key=lambda o: o['score'] + random.uniform(0, 0.3))['id']

    def decide(self, dist, ux, uz):
        f, o, s, d = self.f, self.o, self.s, self.d
        tired = f.stamina < 28 or f.health < 25
        hurt = o.health < 30 or o.state == 'stagger' or o.stamina < 15
        want = s['dist'] + (0.45 if tired else 0.0) - (0.12 if hurt else 0.0)
        if self.retreat > 0:
            want = 1.7
        err = dist - want
        radial = 1 if err > 0.08 else (-1 if err < -0.10 else 0)
        px, pz = -uz, ux                         # perpendicular: rodear al rival
        # ¿contra las cuerdas o en una esquina?
        m = 0.75
        wx = (1 if f.x < m else 0) - (1 if f.x > RING_W - m else 0)
        wz = (1 if f.z < m else 0) - (1 if f.z > RING_D - m else 0)
        trapped = (wx or wz) and (radial < 0 or self.retreat > 0 or tired)
        if trapped and self.circle <= 0:
            # sale rodeando hacia el centro (y a veces con un pivote)
            self.circle = 0.7
            cx, cz = RING_W / 2 - f.x, RING_D / 2 - f.z
            self.circle_dir = 1 if px * cx + pz * cz >= 0 else -1
            if f.state == 'idle' and f.stamina > 15 and dist < 1.6 and random.random() < 0.45 + 0.1 * (wx != 0 and wz != 0):
                f.request('pivot', self.circle_dir)
        lat = 0.0
        if self.circle > 0:
            lat = self.circle_dir
        elif random.random() < s['circle'] * 0.18 and not hurt:
            self.circle = random.uniform(0.3, 0.7)
            self.circle_dir = random.choice((-1, 1))
            lat = self.circle_dir
        elif abs(uz) > 0.72 and not trapped:
            # alineados con la cámara (uno tapa al otro): rodea para abrir la vista
            lat = (1 if ux * uz > 0 else -1) if abs(ux) > 0.05 else self.circle_dir
            lat *= 0.7
        if radial > 0:
            # los presionadores cortan el ring: caminan hacia el lado del rival que da al centro
            cut = 0.45 if s['circle'] < 0.3 else 0.0
            cx, cz = RING_W / 2 - o.x, RING_D / 2 - o.z
            cn = math.hypot(cx, cz)
            if cut and cn > 0.6:
                tx = o.x + cx / cn * min(0.7, dist * 0.35) * cut * 2 - f.x
                tz = o.z + cz / cn * min(0.7, dist * 0.35) * cut * 2 - f.z
                tn = math.hypot(tx, tz) or 1.0
                mx, mz = tx / tn, tz / tn
            else:
                mx, mz = ux, uz
        else:
            mx, mz = ux * radial, uz * radial
        mx += px * lat * (0.9 if radial == 0 else 0.6)
        mz += pz * lat * (0.9 if radial == 0 else 0.6)
        # empujón suave para no pegarse a las cuerdas
        mx += wx * 0.6 * (1 if radial <= 0 else 0.3)
        mz += wz * 0.6 * (1 if radial <= 0 else 0.3)
        n = math.hypot(mx, mz)
        if n > 1:
            mx, mz = mx / n, mz / n
        self.mx, self.mz = mx, mz
        if f.lost_t > 0:
            return
        if self.guard_hold <= 0:
            f.guard_on = random.random() < min(0.95, s['guard'] + (0.3 if tired else 0) - (0.2 if hurt else 0))
        aggr = s['aggr'] * d['aggr'] * (1.5 if hurt else 1.0) * (0.35 if tired else 1.0) * 0.45
        # si el rival quedó de costado (lo pivotearon o se descuidó), ¡a castigar!
        if o.aim_off(f) > 0.6 and dist < 1.3:
            aggr *= 2.2
        if not self.plan and f.state == 'idle' and f.stamina > 10 and f.aim_off(o) < 0.5:
            # ¿abrir con juego de pies? (entrada desde lejos, pivote/finta en corto)
            feet = None
            if f.stamina > 30 and random.random() < s['fwp'] * d['aggr'] * 0.45:
                fo = [k for k, w in s['feet'].items() if k != 'stepback'
                      and (k != 'stepin' or 0.75 < dist < 1.45)
                      and (k not in ('pivot', 'dpivot') or dist < 1.1)]
                if fo:
                    feet = weighted_choice(fo, s['feet'])
            eff = dist - (FOOTWORK[feet]['dx'] if feet else 0.0)
            opts = [k for k in PUNCHES if eff <= f.max_range(k) - 0.04]
            if opts and (feet or random.random() < aggr):
                n = random.randint(*s['combo'])
                if f.stamina < 35:
                    n = 1
                if feet in ('pivot', 'dpivot'):
                    self.circle_dir = self.eye_side_dir() or random.choice((-1, 1))
                    # desde el ángulo, ganchos y uppercuts
                    opts = [k for k in opts if k != 'jab'] or opts
                plan = [weighted_choice(opts, s['mix']) for _ in range(n)]
                if feet:
                    plan = [feet] + plan
                    if feet == 'feint' and random.random() < 0.35:
                        plan = ['feint', 'pivot'] + plan[1:]     # finta + pivote + golpe
                self.plan = plan


# ════════════════════════════════════════════════════════════════════════════
#  Esquina entre rounds: el entrenador te habla y eliges qué hacer
# ════════════════════════════════════════════════════════════════════════════

CORNER_TIME = 20.0       # segundos para decidir

CORNER_OPTS = {
    'cut':     dict(title="Cutman: bájame la hinchazón", desc="los ojos se desinflan mucho"),
    'air':     dict(title="Respira: recupera el aire", desc="+10 de aire máximo y aire lleno"),
    'ice':     dict(title="Hielo y agua: recupérate", desc="+salud y +aguante"),
    'eye':     dict(title="Plan: atácale el ojo {lado}", desc="+15% de daño por su lado ciego"),
    'body':    dict(title="Plan: trabájalo al cuerpo", desc="+15% de daño al cuerpo"),
    'move':    dict(title="Plan: muévete y pivotea", desc="pies gastan -35% de aire; giras más rápido"),
    'press':   dict(title="Plan: presiónalo", desc="+8% de daño, pero gastas más aire"),
    'counter': dict(title="Plan: espéralo y contragolpea", desc="los contragolpes pegan x1.75"),
}

CORNER_REPLY = {
    'cut': "Quieto, no te muevas... el hierro frío le baja la hinchazón. Ya, con eso aguanta.",
    'air': "Respira por la nariz... lento... eso. Saca todo el aire. Así vas a llegar entero.",
    'ice': "Hielo en la nuca y agua. Ya estás mejor, se te nota en los ojos.",
    'eye': "Pivotea hacia su ojo malo y suelta el gancho: por ese lado no te ve venir.",
    'body': "Abajo, abajo, abajo. Cuando baje los codos, sube al rostro.",
    'move': "Piernas, campeón. Pivotea, sal de las cuerdas y pégale desde el ángulo.",
    'press': "Encima de él, que no respire. Pero no te quedes plantado sin soltar las manos.",
    'counter': "Déjalo venir. Cuando falle, ahí lo castigas. Paciencia.",
}


def eye_word(side):
    return "izquierdo" if side < 0 else "derecho"


def corner_options(f, o, reads=0):
    sw_o = max(eye_swell(o, -1), eye_swell(o, 1))
    o_side = 1 if eye_swell(o, 1) > eye_swell(o, -1) else -1
    rec = [('cut', max(f.eye) / EYE_FULL * 1.3),
           ('air', (100 - f.max_stamina) / 25 + 0.15),
           ('ice', (100 - f.health) / 70 + (100 - f.cap) / 60)]
    plans = [('body', 0.3 + f.rs['blocked'] / 8 + max(0.0, o.max_stamina - 70) / 60),
             ('move', 0.3 + f.ropes_t / 15 + reads / 5 + 0.2 * o.rs['landed'] / (f.rs['landed'] + 5)),
             ('press', 0.25 + (100 - o.stamina) / 100 + (0.3 if o.health < 50 else 0)),
             ('counter', 0.25 + o.rs['thrown'] / 40)]
    if sw_o > 0.15:
        plans.append(('eye', 0.6 + sw_o))
    best_rec = max(rec, key=lambda r: r[1])
    plans.sort(key=lambda r: -r[1])
    out = []
    for oid, sc in [best_rec] + plans[:2]:
        d = dict(CORNER_OPTS[oid])
        d['title'] = d['title'].format(lado=eye_word(o_side))
        d['id'] = oid
        d['score'] = sc
        out.append(d)
    return out


def apply_corner(f, oid):
    if oid == 'cut':
        f.eye = [e * 0.45 for e in f.eye]
        f.face_dmg *= 0.75
    elif oid == 'air':
        f.max_stamina = min(100.0, f.max_stamina + 10)
        f.stamina = f.max_stamina
    elif oid == 'ice':
        f.cap = min(100.0, f.cap + 8)
        f.health = min(f.cap, f.health + 12)
    elif oid in CORNER_OPTS:
        f.mods[oid] = True


def trainer_speech(m, f, o, reads):
    rs, ors = f.rs, o.rs
    out = []
    if rs['kd']:
        out.append("Te mandó a la lona, pero ya pasó. Mírame. Respira hondo.")
    elif ors['kd']:
        out.append("¡Lo tumbaste! No te aceleres: herido también es peligroso.")
    elif rs['dmg'] > ors['dmg'] + 6:
        out.append("¡Ese round fue tuyo! Así se hace, pero no te confíes.")
    elif ors['dmg'] > rs['dmg'] + 6:
        out.append("Escúchame bien: ese round se lo llevó él.")
    else:
        out.append("Round parejo. Los jueces pueden irse para cualquier lado.")
    obs = []
    for side in (-1, 1):
        if eye_swell(f, side) > 0.3:
            obs.append(f"Tu ojo {eye_word(side)} se está hinchando. Si se cierra, el médico para la pelea.")
        if eye_swell(o, side) > 0.3:
            obs.append(f"Su ojo {eye_word(side)} ya casi no ve: pivotea hacia ese lado y conecta.")
    if f.ropes_t > 6:
        obs.append("Pasaste mucho tiempo en las cuerdas. ¡Ahí no se respira!")
    if reads >= 2:
        obs.append("Te está leyendo: repites lo mismo. ¡Cambia el ritmo y los ángulos!")
    if rs['thrown'] >= 8 and rs['landed'] / rs['thrown'] < 0.28:
        obs.append("Estás tirando al aire. Acorta distancia antes de soltar las manos.")
    if f.max_stamina < 80 or f.stamina < 40:
        obs.append("Estás gastando mucho aire. Controla el ritmo.")
    if f.liver > LIVER_FULL * 0.5:
        obs.append("Te está castigando el hígado. Baja el codo derecho y no te quedes quieto.")
    if o.liver > LIVER_FULL * 0.5:
        obs.append("Su hígado ya no aguanta: un gancho de zurda abajo y se dobla.")
    if o.max_stamina < 80 and rs['landed'] > 3:
        obs.append("El trabajo al cuerpo le está pesando, se le nota en la cara.")
    if ors['fw'] >= 3:
        obs.append("Te está sacando de ángulo con los pies. Gira con él.")
    if rs['fw'] >= 2:
        obs.append("Muy bien con los pies: así se abren los ángulos.")
    random.shuffle(obs)
    out += obs[:2]
    out.append("¿Qué hacemos este round?")
    return " ".join(out)


TRAINER_LOOK = dict(skin=0xB98A62, shirt=0xB01818, pants=0x22222A, hair='short', hair_c=0x2A2A2A,
                    cap=0x161616, mustache=True, logo=0xF0F0F0, height=1.76)
CUTMAN_LOOK = dict(skin=0xE0B490, shirt=0x1C1C22, pants=0x22222A, hair='bald', hair_c=0x555555,
                   towel=True, height=1.70)


def person_pt(x0, y0, ppm, ang, look, pt):
    sc = ppm * look.get('height', 1.75) / 1.80
    x, y, sd = pt
    ca, sa = math.cos(ang), math.sin(ang)
    wx = x * ca - sd * sa
    wz = x * sa + sd * ca
    return x0 + wx * sc, y0 - y * sc + wz * sc * DEPTH_K


class Corner:
    OPT_H = 9

    def __init__(self, match):
        self.m = match
        p, c = match.p, match.c
        self.f = p
        reads = match.ai_c.reads_round if hasattr(match.ai_c, 'reads_round') else 0
        self.opts = corner_options(p, c, reads)
        self.rec = max(range(len(self.opts)), key=lambda i: self.opts[i]['score'])
        self.sel = self.rec
        self.speech = trainer_speech(match, p, c, reads)
        self.reply = ''
        self.t = 0.0
        self.chosen = None
        self.done_t = 0.0
        self.auto = match.demo
        # la esquina rival
        c_opts = corner_options(c, p, 0)
        self.c_choice = match.ai_c.corner_choice(c_opts)
        self.c_title = next(o['title'] for o in c_opts if o['id'] == self.c_choice)
        self.parts = []
        self.bg = None
        for f in (p, c):
            f.state = 'sit'
            f.st = 0.0
            f.guard_amt = 0.0

    # ── lógica ──
    def choose(self, i, timeout=False):
        self.chosen = self.opts[i]['id']
        self.sel = i
        r = CORNER_REPLY[self.chosen]
        self.reply = ("¡Se acabó el tiempo! Hacemos lo mío. " if timeout else "") + r
        self.done_t = 0.0

    def update(self, dt, inp):
        self.t += dt
        f = self.f
        f.anim += dt
        if self.chosen is None:
            if self.auto and self.t > 2.5:
                self.choose(self.rec)
            elif self.t >= CORNER_TIME:
                self.choose(self.rec, timeout=True)
            else:
                for i, k in enumerate(('1', '2', '3')):
                    if inp.pressed(k) and i < len(self.opts):
                        self.choose(i)
                if self.chosen is None:
                    if inp.pressed('w', 'up'):
                        self.sel = (self.sel - 1) % len(self.opts)
                    if inp.pressed('s', 'down'):
                        self.sel = (self.sel + 1) % len(self.opts)
                    if inp.pressed('enter', ' ') and self.t > 0.4:
                        self.choose(self.sel)
        else:
            self.done_t += dt
            if (self.done_t > 1.0 and inp.pressed('enter', ' ')) or self.done_t > (3.0 if self.auto else 9.0):
                return 'done'
        # animación de hidratación (ciclo de 8 s)
        c = self.t % 8.0
        if 0.5 <= c < 2.0:
            f.drink = (c - 0.5) / 1.5
        elif 2.0 <= c < 3.2:
            f.drink = 1.0
        elif 3.2 <= c < 3.8:
            f.drink = 1.0 - (c - 3.2) / 0.6
        elif 4.2 <= c < 5.0:
            f.drink = -math.sin(math.pi * (c - 4.2) / 0.8)
        else:
            f.drink = 0.0
        for pa in self.parts:
            pa[0] += pa[2] * dt
            pa[1] += pa[3] * dt
            pa[3] += 140 * dt
            pa[4] -= dt
        self.parts = [pa for pa in self.parts if pa[4] > 0]
        self.cycle = c
        return None

    # ── dibujo ──
    def scene_bg(self, W, H, layout):
        if self.bg is not None and self.bg.w == W and self.bg.h == H:
            return self.bg
        cv = Surface(W, H, 0)
        rnd = random.Random(11)
        for y in range(H):
            cv.rect(0, y, W, y + 1, mix(0x050509, 0x1A1424, y / max(1, H - 1)))
        y = 2
        while y < H:
            k0 = 0.18 + 0.25 * y / H
            x = rnd.randint(0, 3)
            while x < W:
                k = k0 * rnd.uniform(0.5, 1.0)
                cv.rect(x - 1, y + 1, x + 2, y + 3, shade(rnd.choice(CROWD_SHIRT), k * 0.8))
                cv.put(x, y, shade(rnd.choice(CROWD_SKIN), k))
                x += rnd.randint(3, 5)
            y += 3
        px, ppm, floor_y, y_h = layout
        # lona de la esquina
        spread = 0.40 * ppm
        cv.poly([(px, y_h), (W, y_h + spread), (W, H), (0, H), (0, y_h + spread)],
                0x9EA3AD, 0xB9BDC6, 0xCBCED6, 1)
        # poste y almohadilla roja
        w = max(3.0, 0.14 * ppm)
        cv.rect(px - w / 2, y_h - 1.55 * ppm, px + w / 2, y_h, 0x8D93A3)
        cv.rect(px - w / 2 - 1, y_h - 1.50 * ppm, px + w / 2 + 1, y_h - 0.35 * ppm, 0xC02424)
        cv.rect(px - w / 2 - 1, y_h - 1.50 * ppm, px - w / 2, y_h - 0.35 * ppm, 0xE04848)
        for h, col in ((0.45, 0x2E5CB8), (0.85, 0xEEEEEE), (1.25, 0xC0392B)):
            ay = y_h - h * ppm
            for ex in (-0.2 * W, 1.2 * W):
                by = ay + spread * 1.6 + h * ppm * 0.35
                cv.line(px, ay, ex, by, col)
                cv.line(px, ay + 1, ex, by + 1, shade(col, 0.6))
        self.bg = cv
        return cv

    def render(self, fr):
        m = self.m
        cols, rows = fr.cols, fr.rows
        top = 1
        H = (rows - top - self.OPT_H) * 2
        W = cols
        ppm = max(8.0, H / (2.9 if H >= 60 else 3.4))
        px = W * 0.30
        floor_y = H * 0.97
        y_h = floor_y - 0.42 * ppm
        cv = Surface(W, H, 0)
        cv.px = self.scene_bg(W, H, (px, ppm, floor_y, y_h)).px[:]
        f = self.f
        cyc = getattr(self, 'cycle', 0.0)
        # banquito y cubeta
        bx, by = px, floor_y - 0.12 * ppm
        cv.rect(bx - 0.25 * ppm, by - 0.56 * ppm, bx + 0.25 * ppm, by - 0.49 * ppm, 0x6B4A2E)
        for dx_ in (-0.2, 0.2):
            cv.rect(bx + dx_ * ppm - 1, by - 0.50 * ppm, bx + dx_ * ppm + 1, by, 0x4A3220)
        kx, ky = px + 0.62 * ppm, floor_y - 0.02 * ppm
        cv.rect(kx - 0.13 * ppm, ky - 0.30 * ppm, kx + 0.13 * ppm, ky, 0x6E7686)
        cv.ellipse(kx, ky - 0.30 * ppm, 0.13 * ppm, 0.04 * ppm, 0x2A3A55)
        cv.rect(kx - 0.13 * ppm, ky - 0.30 * ppm, kx - 0.11 * ppm, ky, 0x9AA2B2)
        # cutman (a la izquierda) y entrenador (a la derecha)
        chosen = self.chosen
        cut_x, cut_y = px - 0.62 * ppm, floor_y + 0.02 * ppm
        cut_ang = 0.35
        if chosen == 'cut':
            cut_over = {'rh': (0.52, 1.18, 0.12), 're': (0.25, 1.25, 0.22)}
        else:
            w = math.sin(self.t * 9)
            cut_over = {'rh': (0.30, 1.30 + 0.12 * w, 0.30), 're': (0.12, 1.30, 0.26)}
        cutP = person_pose(self.t + 1.3, over=cut_over)

        def towel(X, L, R, J):
            if chosen == 'cut':
                a, b = J('rh'), J('rh', 0.07, 0.0)
                L.capsule(a[0], a[1], b[0], b[1], R(0.035), 0xC8CCD4)       # el "enswell" de hierro
            else:
                a, b = J('rh'), J('rh', 0.10, -0.28, 0.05)
                L.capsule(a[0], a[1], b[0], b[1], R(0.06), 0xF4F4F4)

        draw_person(cv, cut_x, cut_y, ppm, cut_ang, CUTMAN_LOOK, cutP, extra=towel)
        # boxeador sentado
        f.ang = math.pi / 2 - 0.25
        draw_fighter(cv, f, bx, floor_y - 0.08 * ppm, ppm)
        P, rot, lift = fighter_pose(f)
        X, _ = fighter_xf(f, bx, floor_y - 0.08 * ppm, ppm, 0.0, 0.0)
        hx, hy, hz = P['hd']
        mouth = X(hx + 0.10, hy - 0.06, hz)
        if chosen == 'ice':
            nk = X(P['sh'][0] - 0.04, P['sh'][1] + 0.06, 0.0)
            cv.ellipse(nk[0], nk[1], 0.07 * ppm, 0.04 * ppm, 0xBFE4FF)
        # entrenador con la botella
        tr_x, tr_y = px + 1.05 * ppm, floor_y + 0.06 * ppm
        tr_ang = math.pi - 0.75
        dk = max(0.0, f.drink)
        talking = self.chosen is None or self.done_t < 3.0
        tr_over = {'rh': (0.30 + 0.25 * dk, 0.95 + 0.25 * dk, 0.20 - 0.05 * dk),
                   're': (0.12 + 0.12 * dk, 1.10 + 0.05 * dk, 0.24)}
        if talking and dk == 0:
            g = math.sin(self.t * 5)
            tr_over['lh'] = (0.30, 1.15 + 0.06 * g, -0.18)
            tr_over['le'] = (0.12, 1.15, -0.25)
        trP = person_pose(self.t, over=tr_over, crouch=0.25)
        look = dict(TRAINER_LOOK)
        draw_person(cv, tr_x, tr_y, ppm, tr_ang, look, trP,
                    talking=talking and int(self.t * 8) % 2 == 0)
        hand = person_pt(tr_x, tr_y, ppm, tr_ang, look, trP['rh'])
        # botella: en la mano, o de la mano a la boca cuando bebe
        if dk > 0.05:
            ex = hand[0] + (mouth[0] - hand[0]) * dk
            ey = hand[1] + (mouth[1] - hand[1]) * dk
            cv.capsule(hand[0], hand[1], ex, ey, max(1.0, 0.05 * ppm), 0xD8ECFF)
            cv.put(ex, ey, 0x2A6FD0)
            if dk >= 0.99 and random.random() < 0.7:
                self.parts.append([ex, ey, random.uniform(-8, 8), random.uniform(-6, 4), 0.15, 0x7FC4FF])
        else:
            cv.capsule(hand[0], hand[1], hand[0], hand[1] - 0.22 * ppm, max(1.0, 0.05 * ppm), 0xD8ECFF)
            cv.put(hand[0], hand[1] - 0.22 * ppm - 1, 0x2A6FD0)
        if f.drink < -0.6 and random.random() < 0.8:
            self.parts.append([mouth[0], mouth[1], (kx - mouth[0]) * random.uniform(1.2, 1.8),
                               random.uniform(-15, -5), 0.45, random.choice((0x9AD0FF, 0xC8E6FF))])
        if chosen == 'cut':
            side = -1 if f.eye[0] >= f.eye[1] else 1
            e = X(hx + 0.085, hy + 0.02, hz + side * 0.04)
            cv.rect(e[0] - 1, e[1] - 1, e[0] + 1, e[1] + 1, 0xC8CCD4)
        for pa in self.parts:
            cv.put(pa[0], pa[1], pa[5])
        # siluetas de daño
        k = 1.0 if H > 70 else (0.8 if H >= 56 else 0.6)
        dw, dh = int(round(20 * k)), int(round(33 * k))
        dx0 = W - dw - 3
        draw_doll(cv, dx0, 3, f, k)
        rk = 0.7
        rdx = dx0 - int(round(20 * rk)) - 4
        show_rival = rdx > W * 0.62
        if show_rival:
            draw_doll(cv, rdx, 3, m.c, rk)
        fr.fill(0, rows, 0x000000)
        fr.blit(cv, top, 0)
        # ── textos ──
        title = f" ESQUINA ROJA · DESCANSO  ·  round {m.round} de {m.rounds} terminado "
        fr.fill(0, 1, C_HUD)
        fr.text(cols // 2 - len(title) // 2, 0, title, C_GOLD, C_HUD, True)
        ty = top + 3 + (dh + 3) // 2
        fr.text(dx0, top + 2 + dh // 2, "TÚ", C_RED, None, True)
        if show_rival:
            fr.text(rdx, top + 2 + int(round(33 * rk)) // 2, m.c.short[:10], C_BLUE, None, True)
        rp, rc = m.last_rs
        info = [f"Round: tú {rp['landed']}/{rp['thrown']}  ·  él {rc['landed']}/{rc['thrown']}",
                f"Salud {int(f.health)}  ·  Aire máx. {int(f.max_stamina)}",
                "Tarjetas: " + m.cards_text().replace("Juez ", "")]
        for i, ln in enumerate(info):
            if ty + i < rows - self.OPT_H:
                fr.text(max(0, cols - len(ln) - 2), ty + i, ln, C_WHITE if i < 2 else C_INFO, None)
        # globo del entrenador
        bw = max(36, min(int(cols * 0.56), (rdx if show_rival else dx0) - 4))
        txt = self.speech if self.chosen is None else self.reply
        shown = txt[:int((self.t if self.chosen is None else self.done_t) * 45)]
        lines = wrap(shown, bw - 4)
        bx0 = 2
        by0 = top + 1
        bh = max(3, len(wrap(txt, bw - 4))) + 3
        for yy in range(by0, by0 + bh):
            fr.text(bx0, yy, ' ' * bw, C_WHITE, 0xF4F0E6)
        fr.text(bx0 + 2, by0, "TU ENTRENADOR:", 0x8A1010, 0xF4F0E6, True)
        for i, ln in enumerate(lines):
            fr.text(bx0 + 2, by0 + 1 + i, ln, 0x1A1A1A, 0xF4F0E6)
        tail_x = int(tr_x) - 2
        fr.text(min(bx0 + bw - 3, max(bx0 + 2, tail_x)), by0 + bh, "▼", 0xF4F0E6, None)
        # opciones y reloj
        oy = rows - self.OPT_H
        fr.fill(oy, rows, C_PANEL)
        fr.text(0, oy, '─' * cols, 0x5A5A7A, C_PANEL)
        if self.chosen is None:
            rem = max(0.0, CORNER_TIME - self.t)
            bar_w = min(40, cols - 30)
            n = int(bar_w * rem / CORNER_TIME)
            col = C_GOOD if rem > 10 else (C_WARN if rem > 5 else C_BAD)
            lbl = f"DECIDE · {int(math.ceil(rem)):2d} s "
            fr.text(2, oy + 1, lbl, col, C_PANEL, True)
            fr.text(2 + len(lbl), oy + 1, '█' * n + '░' * (bar_w - n), col, C_PANEL)
        else:
            lbl = "[ENTER] ¡Segundos fuera! Al centro del ring"
            if int(self.done_t * 2) % 2 == 0 or self.done_t < 1.0:
                fr.text(2, oy + 1, lbl, C_GOOD, C_PANEL, True)
        for i, o in enumerate(self.opts):
            yy = oy + 2 + i * 2
            sel = i == self.sel
            star = "   ◀ te lo recomiendo" if i == self.rec else ""
            if self.chosen is not None and not sel:
                fg = 0x55556A
            else:
                fg = C_GOLD if sel else C_WHITE
            mark = "▶" if sel else " "
            fr.text(2, yy, f"{mark} {i + 1}. {o['title']}", fg, C_PANEL, sel)
            fr.text(6, yy + 1, o['desc'] + star, C_DIM if not star else 0x9ECB7A, C_PANEL)
        side_txt = f"Esquina azul: {self.c_title.lower()}"
        fr.text(max(2, cols - len(side_txt) - 2), oy + 2, side_txt, C_BLUE, C_PANEL)
        hint = "1/2/3 o W/S + ENTER para elegir"
        if self.chosen is None:
            fr.text(max(2, cols - len(hint) - 2), oy + 4, hint, C_DIM, C_PANEL)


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


SNAP_KEYS = ('x', 'z', 'ang', 'state', 'st', 'sdur', 'cur', 'phase', 'pt', 'durs', 'vis_R', 'guard_amt',
             'guard_on', 'stamina', 'anim', 'vx', 'vz', 'walk', 'hit_kind', 'fw', 'fw_th', 'face_dmg',
             'slip_side', 'reach', 'lost_t')


def snap_fighter(f):
    d = {k: getattr(f, k) for k in SNAP_KEYS}
    d['eye'] = list(f.eye)
    return d


# ════════════════════════════════════════════════════════════════════════════
#  Pelea (rounds, jueces, derribos, render)
# ════════════════════════════════════════════════════════════════════════════

PUNCH_KEYS = (('j', 'jab'), ('k', 'cross'), ('l', 'hook'), ('i', 'upper'), ('u', 'body'))
MASH_KEYS = ('j', 'k', 'l', 'i', 'u', 'o', ' ')


class Match:
    def __init__(self, app, p_prof, c_prof, rounds, round_len, diff_idx, demo=False, career=False):
        self.app = app
        self.demo = demo
        self.career = career
        self.ref = dict(x=RING_W / 2, z=0.5, ang=math.pi / 2, walk=0.0, moving=False, t=0.0, count=None)
        self.break_t = 0.0
        self.clinch_t = 0.0
        self.ropes_warned = False
        self.reads_shown = 0
        self.rec = collections.deque(maxlen=110)
        self.ko_src = None
        self.replay = None
        self.corner = None
        self.params = (p_prof, c_prof, rounds, round_len, diff_idx)
        self.p = Fighter(p_prof, 'red', 1.8, RING_D / 2, cpu=False)
        self.c = Fighter(c_prof, 'blue', RING_W - 1.8, RING_D / 2, cpu=True)
        dname, dset = DIFFICULTIES[diff_idx]
        self.diff_name = dname
        self.c.dmg_mult = dset['dmg']
        self.ai_c = AI(self.c, self.p, dset)
        self.ai_p = AI(self.p, self.c, DIFFICULTIES[1][1]) if demo else None
        self.rounds = rounds
        self.round_len = round_len
        self.round = 1
        self.clock = float(round_len)
        self.phase = 'intro'
        self.pt = 0.0
        self.cards = [[], [], []]
        self.kd = None
        self.particles = []
        self.floats = []
        self.flashes = []
        self.msg_text = ''
        self.msg_col = C_WHITE
        self.msg_t = 0.0
        self.hitstop = 0.0
        self.shake = 0.0
        self.paused = False
        self.result = None
        self.banner = None
        self.arena = None
        self.advice = ''
        self.last_rs = None
        self.reset_positions()

    # ── utilidades ────────────────────────────────────────────────────────
    def reset_positions(self):
        self.p.x, self.p.z = 1.5, RING_D / 2
        self.c.x, self.c.z = RING_W - 1.5, RING_D / 2
        self.p.ang, self.c.ang = 0.0, math.pi
        if hasattr(self, 'ref'):
            self.ref.update(x=RING_W / 2, z=0.5)

    def msg(self, text, col=C_WHITE, dur=2.4):
        self.msg_text = text
        self.msg_col = col
        self.msg_t = dur

    def set_banner(self, text, col, dur, scale=None):
        self.banner = [text, col, dur, scale]

    def ai_controls(self, f):
        return f.cpu or self.demo

    def point(self, f, part):
        ar = self.arena
        if ar is None:
            return 0, 0
        sx, sy, ppm = ar.proj(f.x, f.z)
        P, rot, lift = fighter_pose(f)
        X, _ = fighter_xf(f, sx, sy, ppm, rot, lift)
        if part == 'head':
            x, y, sd = P['hd']
            p = X(x + 0.08, y, sd)
        else:
            x, y, sd = P['wa']
            p = X(x + 0.14, y + 0.18, sd)
        return p[0], p[1]

    def sparks(self, x, y, n, cols, speed=50.0):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            self.particles.append([x, y, math.cos(a) * v, math.sin(a) * v * 0.7 - 10,
                                   random.uniform(0.12, 0.35), random.choice(cols)])

    def float_text(self, text, x, y, col):
        self.floats.append([text, x, y, col, 1.0])

    def is_human(self, f):
        return f is self.p and not self.demo

    def on_foot(self, f):
        """Empieza un movimiento de pies: polvo en los pies y el nombre flotando."""
        if self.arena is None:
            return
        sx, sy, ppm = self.arena.proj(f.x, f.z)
        for _ in range(6):
            self.particles.append([sx + random.uniform(-0.3, 0.3) * ppm, sy - 1, random.uniform(-25, 25),
                                   -random.uniform(5, 18), random.uniform(0.2, 0.4),
                                   random.choice((0xB8B4AA, 0x9A968C, 0xD8D4CA))])
        hx, hy = self.point(f, 'head')
        name = FOOTWORK[f.fw]['name'].upper()
        if len(f.chain) > 1:
            name += f" x{len(f.chain)}"
        self.float_text(name, hx, hy - 8, C_GOLD if self.is_human(f) else C_INFO)

    def on_feint_bit(self, f, o):
        hx, hy = self.point(o, 'head')
        self.float_text("¡MORDIÓ!", hx, hy - 10, C_GOLD)
        if self.is_human(f):
            self.msg(f"¡{o.short} mordió la finta! Golpea YA: va abierto", C_GOOD, 1.6)
        elif self.is_human(o):
            self.msg(f"Caíste en la finta de {f.short}... ¡cuidado!", C_BAD, 1.6)

    # ── combate ───────────────────────────────────────────────────────────
    def resolve(self, att, dfn):
        p = PUNCHES[att.cur]
        if dfn.state in ('down', 'rise', 'ko'):
            return
        player_att = att is self.p and not self.demo
        dist = math.hypot(dfn.x - att.x, dfn.z - att.z)
        head = p['target'] == 'head'
        cost = p['cost'] * att.cost_mult
        bonus = att.pbonus if (att.pbonus and att.bonus_t > 0) else None
        angle = bonus['angle'] if bonus else 0
        # flanco: qué tan de lado (o de espaldas) quedó el defensor respecto al atacante
        flank = dfn.aim_off(att)
        if dist > att.max_range(att.cur) or att.aim_off(dfn) > p['cone'] + 0.15 * angle:
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            if dfn.state == 'foot' and dfn.fw in ('stepback', 'pivot', 'dpivot') and dist < 1.8:
                # lo hiciste fallar con los pies: ventana de contragolpe
                dfn.counter_t = 0.75
                hx, hy = self.point(dfn, 'head')
                self.float_text("¡FALLÓ!", hx, hy - 10, C_INFO)
                if self.is_human(dfn):
                    self.msg("¡Lo hiciste fallar con los pies! Contragolpea YA", C_GOOD, 1.6)
                return
            if player_att and p['power']:
                self.msg(f"{p['name']} al aire... fallar cansa", C_DIM, 1.2)
            return
        if head and dfn.state == 'slip' and 0.03 <= dfn.st <= dfn.sdur * 0.85:
            dfn.counter_t = 0.75
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            hx, hy = self.point(dfn, 'head')
            self.float_text("ESQUIVA", hx, hy - 6, C_INFO)
            if dfn is self.p and not self.demo:
                self.msg("¡ESQUIVA! Contragolpea YA (bonus de daño)", C_GOOD, 1.6)
            else:
                self.msg(f"{dfn.short} esquiva el {p['name'].lower()}", C_INFO, 1.4)
            return
        dmg = p['dmg'] * DMG_SCALE * att.power_mult * att.dmg_mult * dfn.chin_mult * att.fatigue()
        if att.weak:
            dmg *= 0.6
        counter = dfn.state == 'punch' and dfn.phase in ('startup', 'active')
        if att.counter_t > 0:
            counter = True
            att.counter_t = 0.0
        if counter:
            dmg *= 1.75 if 'counter' in att.mods else 1.45
        if 'press' in att.mods:
            dmg *= 1.08
        if not head and 'body' in att.mods:
            dmg *= 1.15
        dmg *= (1.0, 1.10, 1.20)[dfn.ropes]          # contra las cuerdas no hay a dónde ceder
        hs = dfn.hit_side(att, att.cur)
        sw = eye_swell(dfn, hs)
        if head and sw > 0:
            dmg *= 1 + 0.35 * sw                      # golpe que no ve venir
            if 'eye' in att.mods:
                dmg *= 1.15
        if dfn.state == 'stagger':
            dmg *= 1.15
        if bonus:
            dmg *= bonus['mult']
        side = flank > 0.55          # le pegas por el costado: no te ve venir
        if side:
            dmg *= 1 + 0.45 * clamp((flank - 0.55) / 0.9, 0, 1) + 0.10
        guarding = dfn.is_guarding()
        through = False
        blind = head and sw > 0.5 and random.random() < sw * 0.6
        if head and guarding and (side or blind or (bonus and (bonus['open'] or angle >= 2 or (angle == 1 and random.random() < 0.5)))):
            through = True          # entra por un lado de la guardia
            dmg *= 0.85
        if head and guarding and not through:
            def_k = 1.25 - 0.05 * dfn.prof.defense
            dfn.health = max(0.5, dfn.health - dmg * 0.10 * def_k)
            dfn.stamina = max(0.0, dfn.stamina - dmg * 0.55 * def_k)
            dfn.state = 'block'
            dfn.st = 0.0
            dfn.sdur = 0.14
            dfn.kb = 0.5
            att.add('blocked')
            hx, hy = self.point(dfn, 'head')
            self.sparks(hx, hy, 4, [0xBFD7FF, 0xFFFFFF], 30)
            self.hitstop = 0.02
            return
        if not head and guarding:
            dmg *= 0.65
        att.add('landed')
        if p['power']:
            att.add('planded')
        att.add('dmg', dmg)
        if bonus:
            att.add('fw')
        dfn.since_hit = 0.0
        if head:
            dfn.health -= dmg
            dfn.cap -= dmg * 0.28
            dfn.face_dmg += dmg
            ei = 0 if hs < 0 else 1
            dfn.eye[ei] += dmg * (0.34 if att.cur in ('hook', 'cross') else 0.24)
        else:
            dfn.health -= dmg * 0.5
            dfn.cap -= dmg * 0.10
            dfn.body_dmg += dmg
            liver = hs > 0             # el gancho de zurda cae en el lado derecho: el hígado
            if liver:
                dfn.liver += dmg
            else:
                dfn.ribs += dmg
            lk = 1.0 + (0.4 + 0.6 * clamp(dfn.liver / LIVER_FULL, 0, 1) if liver else 0.0)
            dfn.stamina = max(0.0, dfn.stamina - dmg * 1.6 * lk)
            dfn.max_stamina = max(35.0, dfn.max_stamina - dmg * 0.35 * lk)
        dfn.cap = max(15.0, dfn.cap)
        dfn.queued = None
        doubled = (not head and hs > 0 and dfn.liver > LIVER_FULL * 0.6
                   and random.random() < 0.35 * clamp(dfn.liver / LIVER_FULL, 0, 1))
        if (head and p['power'] and dmg >= 10 and random.random() < 0.55) or doubled:
            dfn.state = 'stagger'          # o se dobla por el golpe al hígado
            dfn.sdur = 0.55 + dmg * 0.02
        else:
            dfn.state = 'hit'
            dfn.sdur = 0.16 + dmg * 0.014
        dfn.st = 0.0
        dfn.hit_kind = 'head' if head else 'body'
        dfn.kb = 0.8 + dmg * 0.08
        self.hitstop = min(0.10, 0.03 + dmg * 0.004)
        if dmg > 9:
            self.shake = 0.16
        hx, hy = self.point(dfn, 'head' if head else 'body')
        self.sparks(hx, hy, int(5 + dmg * 0.8), [0xFFFFFF, 0xFFF1A8, 0xFFC94A], 45 + dmg * 3)
        if head and dmg > 8:
            self.sparks(hx, hy, 5, [0xCFE8FF, 0xA8D4FF], 35)
        good = att is self.p
        col = C_GOOD if good else C_BAD
        self.float_text(f"-{int(round(dmg))}", hx, hy - 4, col)
        if counter:
            self.float_text("¡CONTRA!", hx, hy - 10, C_GOLD)
        elif side and not bonus:
            self.float_text("¡DE LADO!", hx, hy - 10, C_GOLD)
        if bonus and not bonus['shown']:
            bonus['shown'] = True
            tag = " + ".join(bonus['tags']) or "COMBO"
            self.float_text(f"¡{tag}!", hx, hy - 14, C_GOLD)
            seq = " + ".join(bonus['names'] + [p['name'].lower()])
            self.msg(f"¡{att.short}: {seq}!  x{bonus['mult']:.2f}" + ("  ¡POR UN LADO DE LA GUARDIA!" if through else ""),
                     col, 2.4)
        elif counter and p['power']:
            self.msg(f"¡CONTRAGOLPE! {att.short} conecta un {p['name'].lower()} tremendo", col)
        elif side and self.is_human(att):
            self.msg(f"¡Lo agarraste de costado! {p['name']} sin que lo viera venir", col, 1.8)
        elif side and self.is_human(dfn):
            self.msg("¡Te sacó de ángulo! Gira hacia él antes de soltar las manos", col, 1.8)
        elif p['power'] and dmg >= 9:
            self.msg(f"¡{att.short} conecta un {p['name'].lower()} limpio!", col)
        elif doubled:
            self.float_text("¡AL HÍGADO!", hx, hy - 10, C_GOLD)
            self.msg(f"¡Gancho al hígado! {dfn.short} se dobla de dolor", col, 2.0)
        elif not head:
            self.msg(f"{att.short} trabaja al cuerpo — le roba el aire", col, 1.6)
        if head:
            self.check_eye(att, dfn, hs, hx, hy)
            if self.phase == 'over':
                return
        if dfn.health <= 0:
            self.start_kd(dfn, att)
        elif counter and p['power'] and dmg >= 11 and dfn.health < 35 and random.random() < 0.3:
            self.start_kd(dfn, att)

    def check_eye(self, att, dfn, hs, hx, hy):
        ei = 0 if hs < 0 else 1
        lado = "izquierdo" if hs < 0 else "derecho"
        if dfn.eye[ei] >= EYE_DOCTOR:
            self.float_text("¡MÉDICO!", hx, hy - 16, C_WARN)
            self.finish(f'TKO (el médico detiene: ojo {lado} cerrado)', att, dfn)
            return
        if eye_swell(dfn, hs) > 0.5 and not dfn.eye_warned[ei]:
            dfn.eye_warned[ei] = True
            self.float_text("¡OJO CERRÁNDOSE!", hx, hy - 16, C_WARN)
            if self.is_human(att):
                self.msg(f"¡Se le está cerrando el ojo {lado}! Pivotea hacia ese lado: no te ve venir", C_GOOD, 3.0)
            elif self.is_human(dfn):
                self.msg(f"¡Tu ojo {lado} se está cerrando! Cuida ese lado o te van a parar la pelea", C_BAD, 3.0)
            else:
                self.msg(f"¡El ojo {lado} de {dfn.short} se está cerrando!", C_WARN, 2.5)

    def start_kd(self, f, o):
        f.health = 0.0
        f.state = 'down'
        f.st = 0.0
        f.queued = None
        f.guard_on = False
        f.kd_round += 1
        f.kd_total += 1
        f.rs['kd'] += 1
        f.ts['kd'] += 1
        tko = f.kd_round >= 3
        need = 10 + 7 * f.kd_total + max(0.0, 60 - f.cap) * 0.25
        rise_at = None
        if self.ai_controls(f):
            ch = 0.97 - 0.17 * (f.kd_total - 1) - (0.15 if f.cap < 40 else 0) + 0.03 * (f.prof.chin - 8)
            if random.random() < ch:
                rise_at = random.randint(4 if f.kd_total > 1 else 2, 9)
        self.kd = dict(f=f, o=o, t=0.0, count=0, meter=0.0, need=need, rise_at=rise_at, tko=tko, rising=False)
        self.ko_src = dict(pre=list(self.rec), post=[])
        self.phase = 'kd'
        self.shake = 0.35
        self.hitstop = 0.12
        self.msg(f"¡{f.short} A LA LONA!  ¡DERRIBO!", C_WARN, 3.0)

    def update_kd(self, dt, inp):
        k = self.kd
        f, o = k['f'], k['o']
        k['t'] += dt
        if 'corner' not in k:
            cs = [(0.7, 0.7), (RING_W - 0.7, 0.7), (0.7, RING_D - 0.7), (RING_W - 0.7, RING_D - 0.7)]
            k['corner'] = max(cs, key=lambda c: math.hypot(c[0] - f.x, c[1] - f.z))
        tx, tz = k['corner'][0] - o.x, k['corner'][1] - o.z
        tn = math.hypot(tx, tz)
        o.mx, o.mz = (tx / tn, tz / tn) if tn > 0.15 else (0, 0)
        o.guard_on = False
        o.update(dt, f, self)
        f.update(dt, o, self)
        self.collide()
        if k['rising']:
            if f.st >= 0.9:
                f.state = 'idle'
                f.st = 0.0
                f.health = max(12.0, f.cap * (0.62 - 0.1 * f.kd_total))
                f.stamina = max(f.stamina, f.max_stamina * 0.5)
                f.since_hit = 0.0
                self.kd = None
                self.phase = 'fight'
                self.msg("El réferi revisa... ¡SIGUE LA PELEA!", C_WARN, 2.0)
            return
        if k['tko'] and k['t'] > 1.5:
            self.finish('TKO (3 derribos)', o, f)
            return
        if k['count'] < 10 and k['t'] >= 0.8 + (k['count'] + 1) * 1.0:
            k['count'] += 1
            self.set_banner(str(k['count']), C_WHITE, 0.9)
        if k['tko']:
            return
        if self.ai_controls(f):
            if k['rise_at'] and k['count'] >= k['rise_at']:
                self.rise(f)
        else:
            k['meter'] = max(0.0, k['meter'] - dt * 1.2)
            if k['count'] >= 1:
                for key in MASH_KEYS:
                    if inp.pressed(key):
                        k['meter'] += 1
                if k['meter'] >= k['need']:
                    self.rise(f)
        if not k['rising'] and k['count'] >= 10 and k['t'] >= 0.8 + 10 + 0.4:
            f.state = 'ko'
            self.finish('KO', o, f)

    def rise(self, f):
        self.kd['rising'] = True
        f.state = 'rise'
        f.st = 0.0
        self.banner = None
        self.msg(f"¡{f.short} SE LEVANTA!", C_WARN, 2.0)

    def collide(self):
        p, c = self.p, self.c
        MIN = 0.55
        for _ in range(3):
            dx, dz = c.x - p.x, c.z - p.z
            d = math.hypot(dx, dz)
            if d >= MIN:
                break
            if d < 1e-6:
                dx, dz, d = math.cos(p.ang), math.sin(p.ang), 1.0
            ux, uz = dx / d, dz / d
            push = (MIN - d) / 2
            p.x -= ux * push
            p.z -= uz * push
            c.x += ux * push
            c.z += uz * push
            for f in (p, c):
                f.x = clamp(f.x, RING_MIN, RING_W - RING_MIN)
                f.z = clamp(f.z, RING_MIN, RING_D - RING_MIN)

    def player_input(self, inp):
        f = self.p
        if f.state in ('down', 'ko', 'rise'):
            f.mx = f.mz = 0
            return
        mx = (1 if inp.held('d') or inp.held('right') else 0) - (1 if inp.held('a') or inp.held('left') else 0)
        mz = (1 if inp.held('s') or inp.held('down') else 0) - (1 if inp.held('w') or inp.held('up') else 0)
        f.mx, f.mz = mx, mz
        if f.state == 'foot':
            f.mx = f.mz = 0
        if inp.kitty:
            f.guard_on = inp.held(' ')
        elif inp.pressed(' '):
            f.guard_on = not f.guard_on
        for key, kind in FOOT_KEYS:
            if inp.pressed(key):
                f.request(kind, (mx, mz))
        for key, kind in PUNCH_KEYS:
            if inp.pressed(key):
                f.request(kind)
        if inp.pressed('o'):
            f.try_slip()
        if f.no_air > 0.85:
            self.msg("¡SIN AIRE! Respira: aléjate y guarda energía", C_WARN, 1.2)

    def step(self, dt, inp):
        if self.ai_p:
            self.ai_p.update(dt)
        else:
            self.player_input(inp)
        self.ai_c.update(dt)
        self.p.update(dt, self.c, self)
        if self.phase == 'fight':
            self.c.update(dt, self.p, self)
        else:
            return
        self.collide()
        self.check_clinch(dt)
        self.check_ropes()

    # ── réferi ────────────────────────────────────────────────────────────
    def update_ref(self, dt):
        r = self.ref
        p, c = self.p, self.c
        mx, mz = (p.x + c.x) / 2, (p.z + c.z) / 2
        look = (mx, mz)
        r['count'] = None
        if self.phase == 'kd' and self.kd:
            f = self.kd['f']
            tz = f.z - 0.9 if f.z > 1.3 else f.z + 0.9
            tx = f.x + (0.35 if f.x < RING_W / 2 else -0.35)
            look = (f.x, f.z)
            if self.kd['count'] >= 1 and not self.kd['rising']:
                r['count'] = (self.kd['t'] - 0.8) % 1.0
        elif self.phase == 'over' and self.result and self.result['winner']:
            w = self.result['winner']
            tx, tz = w.x + 0.55, w.z - 0.35
            look = (w.x, w.z)
        elif self.break_t > 0:
            tx, tz = mx, mz - 0.25
        else:
            d, ux, uz = p.to(c)
            px_, pz_ = -uz, ux
            best = None
            for sg in (1, -1):
                cx_, cz_ = mx + px_ * sg * 1.25, mz + pz_ * sg * 1.25
                inside = 0.45 <= cx_ <= RING_W - 0.45 and 0.45 <= cz_ <= RING_D - 0.45
                key = (not inside, cz_)          # dentro del ring y del lado del fondo
                if best is None or key < best[0]:
                    best = (key, cx_, cz_)
            tx, tz = best[1], best[2]
        tx = clamp(tx, 0.4, RING_W - 0.4)
        tz = clamp(tz, 0.4, RING_D - 0.4)
        dx, dz = tx - r['x'], tz - r['z']
        dist = math.hypot(dx, dz)
        spd = 2.6 if self.break_t > 0 or self.phase == 'kd' else 1.9
        r['moving'] = dist > 0.12
        if dist > 0.05:
            st = min(dist, spd * dt * min(1.0, dist * 2.5))
            r['x'] += dx / dist * st
            r['z'] += dz / dist * st
            r['walk'] += st * 9
        for f in (p, c):
            ex, ez = r['x'] - f.x, r['z'] - f.z
            e = math.hypot(ex, ez)
            if 1e-6 < e < 0.5:
                r['x'] += ex / e * (0.5 - e)
                r['z'] += ez / e * (0.5 - e)
        r['x'] = clamp(r['x'], 0.3, RING_W - 0.3)
        r['z'] = clamp(r['z'], 0.3, RING_D - 0.3)
        target = math.atan2(look[1] - r['z'], look[0] - r['x'])
        r['ang'] += clamp(angdiff(target, r['ang']), -6 * dt, 6 * dt)
        r['t'] += dt

    def ref_pose(self):
        r = self.ref
        over = {}
        if r.get('count') is not None:
            ph = r['count']
            up = 1.0 - min(1.0, ph / 0.35) if ph < 0.35 else 0.0
            over = {'rh': (0.35 + 0.1 * up, 1.0 + 0.85 * up, 0.25), 're': (0.15, 1.30 + 0.25 * up, 0.27)}
        elif self.break_t > 0:
            over = {'rh': (0.45, 1.30, 0.12), 'lh': (0.45, 1.30, -0.12), 're': (0.25, 1.30, 0.22),
                    'le': (0.25, 1.30, -0.22)}
        elif self.phase == 'over' and self.result and self.result['winner']:
            over = {'lh': (0.05, 2.05, -0.30), 'le': (0.0, 1.75, -0.28)}
        return person_pose(r['t'], r['walk'], r['moving'], over)

    def check_clinch(self, dt):
        p, c = self.p, self.c
        self.break_t = max(0.0, self.break_t - dt)
        d = math.hypot(p.x - c.x, p.z - c.z)
        ok = all(f.state not in ('down', 'ko', 'rise') for f in (p, c))
        if d < 0.6 and ok:
            self.clinch_t += dt
        else:
            self.clinch_t = max(0.0, self.clinch_t - dt * 2)
        if self.clinch_t > 1.8:
            self.clinch_t = 0.0
            self.break_t = 0.7
            for f in (p, c):
                f.kb = 2.4
                f.queued = None
            if self.arena:
                sx, sy, ppm = self.arena.proj(self.ref['x'], self.ref['z'])
                self.float_text("¡BREAK!", sx, sy - 2.0 * ppm, C_WHITE)
            self.msg("¡BREAK! El réferi los separa", C_WHITE, 1.5)

    def check_ropes(self):
        f = self.p
        if self.demo:
            return
        if f.ropes and not self.ropes_warned and math.hypot(f.x - self.c.x, f.z - self.c.z) < 1.6:
            self.ropes_warned = True
            where = "¡En la esquina!" if f.ropes == 2 else "¡Contra las cuerdas!"
            self.msg(f"{where} Aquí no recuperas aire y los golpes duelen más: sal pivoteando (Q)", C_WARN, 2.2)
        elif not f.ropes:
            self.ropes_warned = False

    def on_read(self, f, o, act):
        """La CPU (f) leyó el patrón de o."""
        hx, hy = self.point(f, 'head')
        if self.is_human(o):
            self.float_text("¡TE LEYÓ!", hx, hy - 12, C_WARN)
            self.reads_shown += 1
            if self.reads_shown in (1, 3) or self.reads_shown % 5 == 0:
                self.msg(f"{f.short} te está leyendo: repites lo mismo. ¡Varía golpes y ángulos!", C_WARN, 2.4)

    # ── repetición del KO ─────────────────────────────────────────────────
    def record(self):
        self.rec.append((snap_fighter(self.p), snap_fighter(self.c), dict(self.ref)))
        if self.ko_src is not None and len(self.ko_src['post']) < 50:
            self.ko_src['post'].append(self.rec[-1])

    def start_replay(self):
        src = self.ko_src
        pre = src['pre'][-75:]
        clip = pre + src['post']
        if len(clip) < 20:
            return False
        imp = min(len(clip) - 1, len(pre))
        a, b = clip[imp][0], clip[imp][1]
        self.replay = dict(clip=clip, impact=imp, t=0.0, mid=((a['x'] + b['x']) / 2, (a['z'] + b['z']) / 2),
                           flash=False)
        self.phase = 'replay'
        return True

    def update_replay(self, dt, inp):
        rp = self.replay
        i = rp['t'] * 30
        near = abs(i - rp['impact'])
        speed = 0.15 if near < 8 else (0.35 if near < 25 else 0.5)
        rp['t'] += dt * speed
        if inp.pressed('enter', ' ', 'esc') or rp['t'] * 30 >= len(rp['clip']) - 1:
            self.phase = 'over'
            self.replay = None

    def render_replay(self, fr):
        rp = self.replay
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        cv = Surface(W, H, 0)
        horizon = int(H * 0.40)
        for y in range(H):
            if y < horizon:
                c = mix(0x040407, 0x141020, y / max(1, horizon))
            else:
                c = mix(0x5A5E68, 0xA8ACB6, (y - horizon) / max(1, H - horizon))
            cv.rect(0, y, W, y + 1, c)
        n = len(rp['clip'])
        fi = min(n - 1, int(rp['t'] * 30))
        u = fi / max(1, n - 1)
        e = u * u * (3 - 2 * u)
        phi = -0.35 - 1.7 * e                  # la cámara gira alrededor del golpe
        zoom = 1.0 + 0.22 * math.exp(-((fi - rp['impact']) / 18.0) ** 2)
        bar = max(2, H // 9)
        ppm = (H - 2 * bar) / 2.75 * zoom
        base = H - bar - 0.35 * ppm
        cx = W / 2
        mx, mz = rp['mid']
        cv.tint_ellipse(cx, base, 2.2 * ppm, 0.55 * ppm, toward=0xFFF4D0, t=0.25)
        cph, sph = math.cos(phi), math.sin(phi)
        sp, sc_, rf = rp['clip'][fi]
        ents = []
        for snap, f in ((sp, self.p), (sc_, self.c)):
            rx, rz = snap['x'] - mx, snap['z'] - mz
            x2, z2 = rx * cph - rz * sph, rx * sph + rz * cph
            pr = types.SimpleNamespace(**snap)
            pr.prof = f.prof
            pr.ang = snap['ang'] + phi
            pr.vx = snap['vx'] * cph - snap['vz'] * sph
            pr.vz = snap['vx'] * sph + snap['vz'] * cph
            pr.max_stamina = 100.0
            ents.append((z2, 'f', pr, x2))
        rx, rz = rf['x'] - mx, rf['z'] - mz
        ents.append((rx * sph + rz * cph, 'r', rf, rx * cph - rz * sph))
        for z2, kind, obj, x2 in sorted(ents, key=lambda q: q[0]):
            k = 1.0 + 0.10 * z2
            sx, sy = cx + x2 * ppm, base + z2 * ppm * DEPTH_K * 1.6
            cv.tint_ellipse(sx, sy, 0.45 * ppm * k, 0.10 * ppm * k, k=0.6)
            if kind == 'f':
                draw_fighter(cv, obj, sx, sy, ppm * k)
            else:
                rr = dict(obj)
                Pp = person_pose(rr['t'], rr['walk'], rr['moving'])
                draw_person(cv, sx, sy, ppm * k, rr['ang'] + phi, REF_LOOK, Pp)
        if abs(fi - rp['impact']) <= 1:
            for i in range(0, len(cv.px), 3):
                if cv.px[i] >= 0:
                    cv.px[i] = mix(cv.px[i], 0xFFFFFF, 0.6)
        cv.rect(0, 0, W, bar, 0x000000)
        cv.rect(0, H - bar, W, H, 0x000000)
        fr.blit(cv, 0, 0)
        blink = int(time.monotonic() * 2) % 2 == 0
        fr.text(3, 0, ("● " if blink else "  ") + "REPETICIÓN", C_BAD, 0x000000, True)
        sp_txt = "x0.15" if abs(fi - rp['impact']) < 8 else ("x0.35" if abs(fi - rp['impact']) < 25 else "x0.5")
        fr.text(cols - len(sp_txt) - 3, 0, sp_txt, C_WHITE, 0x000000, True)
        w = self.result['winner'] if self.result else None
        if w:
            t = f"{w.prof.name.upper()} — {self.result['method']}"
            fr.text(cols // 2 - len(t) // 2, rows - 1, t, C_GOLD, 0x000000, True)
        hint = "[ENTER] saltar"
        fr.text(3, rows - 1, hint, C_DIM, 0x000000)

    # ── rounds y puntuación ──────────────────────────────────────────────
    def end_round(self):
        self.phase = 'round_end'
        self.pt = 0.0
        self.app.bell()
        for f in (self.p, self.c):
            f.mx = f.mz = 0
            f.guard_on = False
            f.queued = None
        self.ai_c.plan = []
        if self.ai_p:
            self.ai_p.plan = []
        self.set_banner("FIN DEL ROUND", C_GOLD, 2.0)
        self.msg("¡DING DING! Termina el round", C_GOLD, 2.0)

    def score_round(self):
        p, c = self.p, self.c
        pk, ck = p.kd_round, c.kd_round
        for j in range(3):
            if pk != ck:
                # quien cae pierde el round y 1 punto extra por derribo (10-8, 10-7...)
                if pk > ck:
                    a, b = max(6, 9 - (pk - ck)), 10
                else:
                    a, b = 10, max(6, 9 - (ck - pk))
            else:
                sp = p.rs['dmg'] * random.uniform(0.85, 1.15) + p.rs['landed'] * 0.6 + p.rs['planded'] * 0.4
                sc = c.rs['dmg'] * random.uniform(0.85, 1.15) + c.rs['landed'] * 0.6 + c.rs['planded'] * 0.4
                if abs(sp - sc) < 2.0 and random.random() < 0.2:
                    a, b = 10, 10
                elif sp >= sc:
                    a, b = 10, 9
                else:
                    a, b = 9, 10
            self.cards[j].append((a, b))
        self.last_rs = (dict(p.rs), dict(c.rs))

    def make_advice(self):
        p, c = self.p, self.c
        tips = []
        rs = p.rs
        pct = rs['landed'] / rs['thrown'] if rs['thrown'] else 0
        if p.max_stamina < 75 or p.stamina < 35:
            tips.append("Estás gastando mucho aire. Controla el ritmo y respira lejos de él.")
        if rs['thrown'] >= 8 and pct < 0.28:
            tips.append("Estás tirando al aire. Acorta distancia antes de soltar las manos.")
        if c.rs['landed'] > rs['landed'] + 5:
            tips.append("¡Te están conectando! Sube la guardia (ESPACIO) y esquiva con O.")
        if c.rs['blocked'] > 6:
            tips.append("Se cubre arriba: ¡ve al cuerpo con U, le bajará la guardia!")
        if c.max_stamina < 80:
            tips.append("El trabajo al cuerpo está funcionando, se está cansando. ¡Sigue!")
        if p.health < 40:
            tips.append("Estás lastimado. Amarra, muévete y sobrevive este round.")
        if rs['dmg'] > c.rs['dmg'] + 8:
            tips.append("¡Vas ganando, campeón! Mantén el jab y no te confíes.")
        if c.tired():
            tips.append("¡Está fundido! Es el momento de apretar.")
        if rs['fw'] == 0:
            tips.append("Usa los pies: pivotea con Q y suelta el gancho desde el ángulo.")
            tips.append("Fíntale con F: si muerde, entra con R y castiga.")
        if c.rs['fw'] >= 3:
            tips.append("Te está sacando de ángulo con los pies. Gira con él y pivotea tú también.")
        if not tips:
            tips.append("Jab, jab y recto. Después de esquivar, contragolpea.")
        return random.choice(tips)

    def next_round(self):
        self.round += 1
        self.clock = float(self.round_len)
        for f in (self.p, self.c):
            f.between_rounds()
        if self.corner is not None:
            co = self.corner
            apply_corner(self.p, co.chosen or co.opts[co.rec]['id'])
            apply_corner(self.c, co.c_choice)
            self.corner = None
        for ai in (self.ai_c, self.ai_p):
            if ai:
                ai.reads_round = 0
        self.reset_positions()
        self.phase = 'intro'
        self.pt = 0.0
        self.banner = None

    def decision(self):
        tp = [sum(r[0] for r in card) for card in self.cards]
        tc = [sum(r[1] for r in card) for card in self.cards]
        wp = sum(1 for j in range(3) if tp[j] > tc[j])
        wc = sum(1 for j in range(3) if tc[j] > tp[j])
        if wp >= 2:
            kind = 'unánime' if wp == 3 else ('dividida' if wc == 1 else 'mayoritaria')
            self.finish(f'Decisión {kind}', self.p, self.c)
        elif wc >= 2:
            kind = 'unánime' if wc == 3 else ('dividida' if wp == 1 else 'mayoritaria')
            self.finish(f'Decisión {kind}', self.c, self.p)
        else:
            self.finish('Empate', None, None)

    def finish(self, method, winner, loser):
        self.phase = 'over'
        self.kd = None
        self.result = dict(method=method, winner=winner, loser=loser, round=self.round,
                           time=self.round_len - self.clock)
        self.app.bell()
        for f in (self.p, self.c):
            f.mx = f.mz = 0
            f.queued = None
            f.guard_on = False
        if winner:
            winner.state = 'win'
            winner.st = 0.0
            if loser.state not in ('ko', 'down'):
                loser.state = 'lose'
                loser.st = 0.0
            elif loser.state == 'down':
                loser.state = 'ko'
        else:
            for f in (self.p, self.c):
                f.state = 'lose'
                f.st = 0.0
        if method.startswith('KO') or method.startswith('TKO'):
            self.set_banner('KO!' if method == 'KO' else 'TKO', C_RED, 99.0)
            if (method == 'KO' or method.startswith('TKO (3')) and self.ko_src:
                self.start_replay()
        elif winner is None:
            self.set_banner('EMPATE', C_GOLD, 99.0)
        else:
            self.set_banner('DECISION', C_GOLD, 99.0)

    # ── bucle ─────────────────────────────────────────────────────────────
    def tick_fx(self, dt):
        for pa in self.particles:
            pa[0] += pa[2] * dt
            pa[1] += pa[3] * dt
            pa[3] += 90 * dt
            pa[4] -= dt
        self.particles = [pa for pa in self.particles if pa[4] > 0]
        for fl in self.floats:
            fl[2] -= 9 * dt
            fl[4] -= dt
        self.floats = [fl for fl in self.floats if fl[4] > 0]
        self.msg_t -= dt
        self.shake = max(0.0, self.shake - dt)
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        for f in (self.p, self.c):
            if f.stamina < 22 and f.state not in ('down', 'ko') and self.arena:
                f.sweat_t -= dt
                if f.sweat_t <= 0:
                    f.sweat_t = random.uniform(0.15, 0.45)
                    hx, hy = self.point(f, 'head')
                    self.particles.append([hx + random.uniform(-2, 2), hy - 2, random.uniform(-12, 12),
                                           -random.uniform(10, 25), 0.6, 0xA8D8FF])

    def update(self, dt, inp):
        if inp.pressed('ctrl-c'):
            return 'quit'
        if self.phase == 'replay':
            self.update_replay(dt, inp)
            self.tick_fx(dt)
            return None
        if self.phase == 'over':
            for f in (self.p, self.c):
                f.update(dt, self.c if f is self.p else self.p, self)
            self.update_ref(dt)
            self.tick_fx(dt)
            if self.career:
                if inp.pressed('enter', ' ', 'esc', 'm'):
                    return 'career'
                return None
            if inp.pressed('r'):
                return 'rematch'
            if inp.pressed('m', 'esc', 'enter'):
                return 'menu'
            if inp.pressed('q'):
                return 'quit'
            return None
        if self.paused:
            if inp.pressed('p', 'esc'):
                self.paused = False
            elif inp.pressed('q'):
                return 'menu'
            return None
        if inp.pressed('p', 'esc') and self.phase in ('fight', 'intro', 'kd', 'round_end'):
            self.paused = True
            return None
        if self.phase == 'corner':
            if self.corner.update(dt, inp) == 'done':
                self.next_round()
            return None
        if self.hitstop > 0:
            self.hitstop -= dt
            self.tick_fx(dt)
            return None
        self.pt += dt
        if self.phase == 'intro':
            first = self.round == 1
            dur = 4.2 if first else 1.8
            for f in (self.p, self.c):
                f.mx = f.mz = 0
                f.update(dt, self.c if f is self.p else self.p, self)
            if self.pt >= dur - 1.6 and (self.banner is None or not self.banner[0].startswith('ROUND')):
                self.set_banner(f"ROUND {self.round}", C_GOLD, 1.6)
                if self.pt < dur - 1.5:
                    self.app.bell()
            if self.pt >= dur or (inp.pressed('enter') and self.pt > 0.3):
                self.phase = 'fight'
                self.pt = 0.0
                self.set_banner("¡PELEA!", C_RED, 0.9)
                self.msg("¡A pelear!", C_GOLD, 1.5)
        elif self.phase == 'fight':
            self.clock -= dt
            self.step(dt, inp)
            if self.phase == 'fight' and self.clock <= 0:
                self.clock = 0.0
                self.end_round()
        elif self.phase == 'kd':
            self.update_kd(dt, inp)
        elif self.phase == 'round_end':
            for f in (self.p, self.c):
                f.mx = f.mz = 0
                f.update(dt, self.c if f is self.p else self.p, self)
            if self.pt >= 2.2:
                self.score_round()
                if self.round >= self.rounds:
                    self.decision()
                else:
                    self.advice = self.make_advice()
                    self.corner = Corner(self)
                    self.phase = 'corner'
                    self.banner = None
        if self.phase in ('intro', 'fight', 'kd', 'round_end'):
            self.update_ref(dt)
        if self.phase in ('fight', 'kd'):
            self.record()
        self.tick_fx(dt)
        return None

    # ── dibujo ────────────────────────────────────────────────────────────
    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        if self.phase == 'replay' and self.replay:
            self.render_replay(fr)
            return
        if self.phase == 'corner' and self.corner:
            self.corner.render(fr)
            if self.paused:
                self.draw_pause_panel(fr)
            return
        ar_rows = rows - HUD_TOP - HUD_BOT
        arena = self.app.get_arena(cols, ar_rows * 2)
        self.arena = arena
        cv = Surface(arena.W, arena.H, 0)
        cv.px = arena.bg.px[:]
        # flashes de cámaras en el público
        if random.random() < 0.5:
            self.flashes.append([random.randint(0, arena.W - 2),
                                 random.randint(arena.crowd_top, max(arena.crowd_top + 1, int(arena.y_far) - 6)), 2])
        for fl in self.flashes:
            cv.rect(fl[0], fl[1], fl[0] + 2, fl[1] + 1, 0xFFFFFF)
            cv.put(fl[0], fl[1] - 1, 0x9A9A9A)
            cv.put(fl[0] + 1, fl[1] + 1, 0x9A9A9A)
            fl[2] -= 1
        self.flashes = [fl for fl in self.flashes if fl[2] > 0]
        for f in (self.p, self.c):
            sx, sy, ppm = arena.proj(f.x, f.z)
            lying = f.state in ('down', 'ko')
            ox_ = -math.cos(f.ang) * 0.7 * ppm if lying else 0
            oy_ = -math.sin(f.ang) * 0.7 * ppm * DEPTH_K if lying else 0
            cv.tint_ellipse(sx + ox_, sy + oy_, (0.95 if lying else 0.45) * ppm, 0.12 * ppm, k=0.68)
        r = self.ref
        rsx, rsy, rppm = arena.proj(r['x'], r['z'])
        cv.tint_ellipse(rsx, rsy, 0.40 * rppm, 0.11 * rppm, k=0.72)
        drawn = []
        for z, kind, f in sorted([(self.p.z, 'f', self.p), (self.c.z, 'f', self.c), (r['z'], 'r', None)],
                                 key=lambda q: q[0]):
            if kind == 'r':
                draw_person(cv, rsx, rsy, rppm, r['ang'], REF_LOOK, self.ref_pose())
                continue
            sx, sy, ppm = arena.proj(f.x, f.z)
            drawn.append((f, draw_fighter(cv, f, sx, sy, ppm)))
        arena.draw_front(cv)
        # el de atrás se marca con su color de esquina donde lo tapa el de adelante
        f, (lay, dx, dy) = drawn[0]
        draw_xray(cv, lay, dx, dy, shade(C_RED if f.corner == 'red' else C_BLUE, 0.85))
        # siluetas de daño (semáforo)
        dk = 0.6 if arena.H >= 70 else 0.48
        dw, dh = draw_doll(cv, 2, 2, self.p, dk)
        draw_doll(cv, arena.W - dw - 2, 2, self.c, dk)
        self.doll_rows = (dh + 3) // 2
        for pa in self.particles:
            cv.put(pa[0], pa[1], pa[5])
        if self.banner:
            text, col, _, scale = self.banner
            if scale is None:
                scale = 3 if arena.W >= big_text_width(text, 3) + 8 and arena.H > 60 else 2
                if arena.W < big_text_width(text, 2) + 4:
                    scale = 1
            big_text(cv, text, arena.W / 2, arena.H * 0.16, scale, col)
        off = random.choice((-1, 1)) if self.shake > 0 else 0
        fr.blit(cv, HUD_TOP, off)
        self.draw_hud(fr)
        for text, x, y, col, life in self.floats:
            r = HUD_TOP + int(y / 2)
            c = int(x - len(text) / 2)
            if HUD_TOP <= r < rows - HUD_BOT:
                fr.text(c, r, text, col, None, True)
        dr = HUD_TOP + getattr(self, 'doll_rows', 12)
        if dr < rows - HUD_BOT:
            fr.text(2, dr, "TÚ" if not self.demo else self.p.short[:8], C_RED, None, True)
            lab = self.c.short[:10]
            fr.text(cols - len(lab) - 2, dr, lab, C_BLUE, None, True)
        self.draw_bottom(fr)
        if self.phase == 'intro' and self.round == 1 and self.pt < 2.6:
            self.draw_intro_panel(fr)
        if self.phase == 'kd' and self.kd:
            self.draw_kd_panel(fr)
        if self.phase == 'over' and self.result:
            self.draw_over_panel(fr)
        if self.paused:
            self.draw_pause_panel(fr)

    def draw_bar(self, fr, x, y, width, val, cap, maxv, right, col):
        n_val = int(round(width * clamp(val, 0, maxv) / maxv))
        n_cap = int(round(width * clamp(cap, 0, maxv) / maxv))
        cells = []
        for i in range(width):
            if i < n_val:
                cells.append(('█', col))
            elif i < n_cap:
                cells.append(('▒', shade(col, 0.55)))
            else:
                cells.append(('░', 0x4A1E22))
        if right:
            cells.reverse()
        for i, (ch, c) in enumerate(cells):
            fr.text(x + i, y, ch, c, C_HUD)

    def draw_hud(self, fr):
        cols = fr.cols
        fr.fill(0, HUD_TOP, C_HUD)
        p, c = self.p, self.c
        fr.text(1, 0, f" ◆ {p.prof.name.upper()}  ", C_RED, C_HUD, True)
        rt = f"  {c.prof.name.upper()} ◆ "
        fr.text(cols - len(rt) - 1, 0, rt, C_BLUE, C_HUD, True)
        t = max(0, int(math.ceil(self.clock)))
        center = f"ROUND {self.round}/{self.rounds}   {t // 60}:{t % 60:02d}"
        fr.text(cols // 2 - len(center) // 2, 0, center, C_GOLD, C_HUD, True)
        bw = max(10, (cols - 34) // 2)
        xl = 8
        xr = cols - 8 - bw

        def hcol(f):
            return 0x4CD964 if f.health > 60 else (0xF5C542 if f.health > 30 else 0xFF4040)

        fr.text(1, 1, "SALUD", C_DIM, C_HUD)
        self.draw_bar(fr, xl, 1, bw, p.health, p.cap, 100, False, hcol(p))
        self.draw_bar(fr, xr, 1, bw, c.health, c.cap, 100, True, hcol(c))
        fr.text(cols - 6, 1, "SALUD", C_DIM, C_HUD)
        fr.text(1, 2, "AIRE", C_DIM, C_HUD)
        self.draw_bar(fr, xl, 2, bw, p.stamina, p.max_stamina, 100, False, 0x3FA9F5)
        self.draw_bar(fr, xr, 2, bw, c.stamina, c.max_stamina, 100, True, 0x3FA9F5)
        fr.text(cols - 6, 2, "AIRE", C_DIM, C_HUD)
        kd = f"DERRIBOS {p.kd_total} - {c.kd_total}"
        fr.text(cols // 2 - len(kd) // 2, 1, kd, C_WHITE, C_HUD)
        dif = f"CPU: {self.diff_name}" if not self.demo else "DEMO"
        fr.text(cols // 2 - len(dif) // 2, 2, dif, C_DIM, C_HUD)

        def info(f):
            ts = f.ts
            pct = int(100 * ts['landed'] / ts['thrown']) if ts['thrown'] else 0
            s = f"Conectes {ts['landed']}/{ts['thrown']} ({pct}%)"
            if f.guard_on:
                s += "  GUARDIA▲"
            if f.ropes == 2:
                s += "  ¡ESQUINA!"
            elif f.ropes == 1:
                s += "  CUERDAS"
            return s

        blink = int(time.monotonic() * 3) % 2 == 0
        li = info(p)
        fr.text(1, 3, li, C_WHITE, C_HUD)
        if p.tired() and blink:
            fr.text(2 + len(li), 3, " ¡CANSADO!", C_WARN, C_HUD, True)
        ri = info(c)
        fr.text(cols - len(ri) - 1, 3, ri, C_WHITE, C_HUD)
        hp = self.p
        if hp.chain and (hp.chain_t > 0 or hp.state == 'foot'):
            names = " › ".join(FOOTWORK[k]['name'].upper() for k in hp.chain)
            s = f"PIES: {names}"
            ang = hp.angle()
            if ang:
                s += f"  ÁNGULO {'▲' * ang}"
            if hp.feint_bit:
                s += "  ¡ABIERTO!"
            if hp.chain_t > 0:
                s += "  → ¡GOLPEA!"
            fr.text(cols // 2 - len(s) // 2, 3, s, C_GOLD, C_HUD, True)
        if c.tired() and blink:
            fr.text(cols - len(ri) - 12, 3, "¡CANSADO! ", C_WARN, C_HUD, True)

    def draw_bottom(self, fr):
        cols, rows = fr.cols, fr.rows
        fr.fill(rows - HUD_BOT, rows, C_HUD)
        if self.msg_t > 0 and self.msg_text:
            fr.text(cols // 2 - len(self.msg_text) // 2, rows - 2, self.msg_text, self.msg_col, C_HUD, True)
        if self.demo:
            help_ = "MODO DEMO  ·  P pausa  ·  Q (en pausa) salir al menú"
        else:
            g = "ESPACIO guardia (mantener)" if self.app.inp.kitty else "ESPACIO guardia (on/off)"
            if int(time.monotonic() / 5) % 2 == 0:
                help_ = (f"A/D/W/S moverse · J jab · K recto · L gancho · I uppercut · U cuerpo · "
                         f"O esquiva · {g} · P pausa")
            else:
                help_ = ("PIES: Q pivote (+dirección) · E pivote dinámico · F finta · R entrada · C salida  "
                         "→ pega desde el costado (P = ayuda)")
        if len(help_) > cols - 2:
            help_ = help_[:cols - 3] + "…"
        fr.text(max(1, cols // 2 - len(help_) // 2), rows - 1, help_, C_DIM, C_HUD)

    def panel(self, fr, w, h, y0=None):
        cols, rows = fr.cols, fr.rows
        w = min(w, cols - 2)
        x0 = cols // 2 - w // 2
        if y0 is None:
            y0 = max(HUD_TOP, rows // 2 - h // 2)
        for y in range(y0, min(rows, y0 + h)):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        for y in range(y0 + 1, min(rows, y0 + h - 1)):
            fr.text(x0, y, '│', 0x5A5A7A, C_PANEL)
            fr.text(x0 + w - 1, y, '│', 0x5A5A7A, C_PANEL)
        if y0 + h - 1 < rows:
            fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)
        return x0, y0, w

    def ctext(self, fr, y, text, col, bold=False):
        fr.text(fr.cols // 2 - len(text) // 2, y, text, col, C_PANEL, bold)

    def draw_intro_panel(self, fr):
        p, c = self.p, self.c
        x0, y0, w = self.panel(fr, 64, 9, HUD_TOP + 1)
        self.ctext(fr, y0 + 1, "¡ESTA NOCHE, PELEA ESTELAR!", C_GOLD, True)
        self.ctext(fr, y0 + 3, f"En la esquina roja: {p.prof.name}  «{p.prof.nick}»", C_RED, True)
        self.ctext(fr, y0 + 4, f"({p.prof.country})", C_DIM)
        self.ctext(fr, y0 + 5, f"En la esquina azul: {c.prof.name}  «{c.prof.nick}»", C_BLUE, True)
        self.ctext(fr, y0 + 6, f"({c.prof.country})  ·  {self.rounds} rounds", C_DIM)
        self.ctext(fr, y0 + 7, "[ENTER] saltar", C_DIM)

    def draw_kd_panel(self, fr):
        k = self.kd
        f = k['f']
        rows = fr.rows
        if k['tko']:
            self.ctext_plain(fr, rows - HUD_BOT - 2, "¡Tercer derribo del round! El réferi detiene la pelea", C_BAD)
            return
        if not self.ai_controls(f) and not k['rising']:
            w = 40
            filled = int(w * clamp(k['meter'] / k['need'], 0, 1))
            bar = '█' * filled + '░' * (w - filled)
            self.ctext_plain(fr, rows - HUD_BOT - 3, "¡LEVÁNTATE! Machaca J/K/L/I/U/O/ESPACIO", C_WARN, True)
            self.ctext_plain(fr, rows - HUD_BOT - 2, f"[{bar}]", 0xFF8C42)

    def ctext_plain(self, fr, y, text, col, bold=False):
        fr.text(fr.cols // 2 - len(text) // 2, y, text, col, 0x000000, bold)

    def stats_rows(self, rs_p, rs_c, ts_p, ts_c):
        def pct(s):
            return f"{int(100 * s['landed'] / s['thrown'])}%" if s['thrown'] else "0%"
        return [
            ("Golpes lanzados", str(rs_p['thrown']), str(ts_p['thrown']), str(rs_c['thrown']), str(ts_c['thrown'])),
            ("Golpes conectados", str(rs_p['landed']), str(ts_p['landed']), str(rs_c['landed']), str(ts_c['landed'])),
            ("Precisión", pct(rs_p), pct(ts_p), pct(rs_c), pct(ts_c)),
            ("Golpes de poder", f"{rs_p['planded']}/{rs_p['pthrown']}", f"{ts_p['planded']}/{ts_p['pthrown']}",
             f"{rs_c['planded']}/{rs_c['pthrown']}", f"{ts_c['planded']}/{ts_c['pthrown']}"),
            ("Derribos sufridos", str(rs_p['kd']), str(ts_p['kd']), str(rs_c['kd']), str(ts_c['kd'])),
            ("Conectes tras pies", str(rs_p['fw']), str(ts_p['fw']), str(rs_c['fw']), str(ts_c['fw'])),
        ]

    def draw_table(self, fr, x0, y, w, rows_, header_round=True):
        p, c = self.p, self.c
        lx = x0 + 3
        c1 = x0 + 25
        c2 = c1 + 18
        fr.text(c1, y, p.short[:16], C_RED, C_PANEL, True)
        fr.text(c2, y, c.short[:16], C_BLUE, C_PANEL, True)
        if header_round:
            fr.text(c1, y + 1, "round  total", C_DIM, C_PANEL)
            fr.text(c2, y + 1, "round  total", C_DIM, C_PANEL)
        for i, (lab, a, b, cc, d) in enumerate(rows_):
            yy = y + 2 + i
            fr.text(lx, yy, lab, C_WHITE, C_PANEL)
            if header_round:
                fr.text(c1, yy, f"{a:>5}  {b:>5}", C_WHITE, C_PANEL)
                fr.text(c2, yy, f"{cc:>5}  {d:>5}", C_WHITE, C_PANEL)
            else:
                fr.text(c1, yy, f"{b:>8}", C_WHITE, C_PANEL)
                fr.text(c2, yy, f"{d:>8}", C_WHITE, C_PANEL)
        return y + 2 + len(rows_)

    def cards_text(self):
        parts = []
        for j, name in enumerate(("Juez A", "Juez B", "Juez C")):
            a = sum(r[0] for r in self.cards[j])
            b = sum(r[1] for r in self.cards[j])
            parts.append(f"{name} {a}-{b}")
        return "   ".join(parts)

    def draw_break_panel(self, fr):
        p, c = self.p, self.c
        x0, y0, w = self.panel(fr, 70, 18)
        self.ctext(fr, y0 + 1, f"FIN DEL ROUND {self.round} DE {self.rounds}", C_GOLD, True)
        rp, rc = self.last_rs
        y = self.draw_table(fr, x0, y0 + 3, w, self.stats_rows(rp, rc, p.ts, c.ts))
        self.ctext(fr, y + 1, "Tarjetas (rojo-azul):  " + self.cards_text(), C_INFO)
        adv = f"Tu esquina: «{self.advice}»"
        lines = [adv]
        if len(adv) > w - 4:
            cut = adv.rfind(' ', 0, w - 4)
            lines = [adv[:cut], adv[cut + 1:]]
        for i, ln in enumerate(lines):
            self.ctext(fr, y + 2 + i, ln, C_WARN)
        self.ctext(fr, y + 5, "[ENTER] Siguiente round", C_GOOD, True)

    def draw_over_panel(self, fr):
        p, c = self.p, self.c
        res = self.result
        x0, y0, w = self.panel(fr, 70, 17, max(HUD_TOP + 8, fr.rows // 2 - 6))
        win = res['winner']
        if win is None:
            title = "¡EMPATE!"
            col = C_GOLD
        else:
            youwin = win is p and not self.demo
            title = f"GANADOR: {win.prof.name.upper()}" + ("  —  ¡GANASTE!" if youwin else "")
            col = C_GOOD if youwin else (C_BAD if not self.demo else C_GOLD)
        self.ctext(fr, y0 + 1, title, col, True)
        t = int(res['time'])
        how = f"{res['method']}"
        if res['method'].startswith(('KO', 'TKO')):
            how += f" en el round {res['round']} ({t // 60}:{t % 60:02d})"
        self.ctext(fr, y0 + 2, how, C_WHITE)
        rows_ = self.stats_rows(p.rs, c.rs, p.ts, c.ts)
        y = self.draw_table(fr, x0, y0 + 4, w, rows_, header_round=False)
        if self.cards[0]:
            self.ctext(fr, y + 1, "Tarjetas (rojo-azul):  " + self.cards_text(), C_INFO)
        if self.career:
            self.ctext(fr, y0 + 15, "[ENTER] Continuar la carrera", C_GOOD, True)
        else:
            self.ctext(fr, y0 + 15, "[R] Revancha   [M/ENTER] Menú   [Q] Salir", C_GOOD, True)

    def draw_pause_panel(self, fr):
        x0, y0, w = self.panel(fr, 78, 25)
        self.ctext(fr, y0 + 1, "PAUSA", C_GOLD, True)
        lines = [
            "A / D / W / S   moverse por todo el ring (también en diagonal)",
            "Siempre giras hacia el rival; si te pivotea, tardas en voltear",
            "J jab   K recto   L gancho   I uppercut   U gancho al cuerpo",
            "O esquiva: si esquivas, tu siguiente golpe es CONTRA",
            "ESPACIO guardia alta (bloquea golpes a la cabeza)",
            "",
            "JUEGO DE PIES (se encadenan y potencian el golpe que sigue)",
            "Q pivote: gira alrededor del rival (la dirección que mantengas",
            "  elige el lado; sin dirección, hacia el centro). Te zafa y abre ÁNGULO",
            "E pivote dinámico: avanza girando. Ángulo doble",
            "F finta: amaga el golpe; si muerde, tu golpe entra ABIERTO",
            "R entrada: paso explosivo hacia adentro",
            "C salida: paso atrás; si te falla, contragolpe",
            "Ej.: F → Q → L   (finta, pivote y gancho por un lado)",
            "",
            "Siluetas: cabeza, ojos, pecho (aire), hígado y costillas · verde→rojo",
            "Ojo cerrado: no ves ese lado. Si llega al rojo, el médico para la pelea",
            "Cuerdas/esquina: no recuperas aire y los golpes duelen más",
            "",
            "[P/ESC] Continuar     [Q] Abandonar al menú",
        ]
        for i, l in enumerate(lines):
            col = C_GOOD if l.startswith('[') else (C_GOLD if l.startswith(('JUEGO', 'Ej.')) else C_WHITE)
            self.ctext(fr, y0 + 3 + i, l, col, l.startswith(('[', 'JUEGO')))


# ════════════════════════════════════════════════════════════════════════════
#  Menú: selección de peleadores y opciones
# ════════════════════════════════════════════════════════════════════════════

class DummyMatch:
    def resolve(self, att, dfn):
        pass

    def on_foot(self, f):
        pass

    def on_feint_bit(self, f, o):
        pass


class SelectScene:
    def __init__(self, app, prev=None, career_pick=False):
        self.app = app
        if prev:
            self.ip, self.ic, self.opts = prev
        else:
            self.ip, self.ic, self.opts = 0, 1, [1, 1, 1]
        self.step = 0
        self.row = 0
        self.t = 0.0
        self.bg_cache = None
        self.career_pick = career_pick
        self.make_previews()

    def make_previews(self):
        self.fp = Fighter(BOXERS[self.ip], 'red', 0, 1.5)
        self.fc = Fighter(BOXERS[self.ic], 'blue', 0, 1.5, cpu=True)
        self.fp.lock_ang, self.fc.lock_ang = 0.55, math.pi - 0.55     # vista 3/4
        self.fp.guard_on = self.fc.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'red', 99, 1.5)
        self.show_t = [random.uniform(1.0, 2.5), random.uniform(2.0, 3.5)]

    def update(self, dt, inp):
        self.t += dt
        n = len(BOXERS)
        if inp.pressed('ctrl-c'):
            return 'quit'
        left = inp.pressed('a', 'left')
        right = inp.pressed('d', 'right')
        if self.step == 0:
            if left or right:
                self.ip = (self.ip + (1 if right else -1)) % n
                self.make_previews()
            if inp.pressed('enter', ' '):
                if self.career_pick:
                    return ('career_new', self.ip)
                self.step = 1
            if inp.pressed('esc', 'backspace', 'q'):
                return 'menu'
        elif self.step == 1:
            if left or right:
                self.ic = (self.ic + (1 if right else -1)) % n
                self.make_previews()
            if inp.pressed('r'):
                self.ic = random.randrange(n)
                self.make_previews()
            if inp.pressed('enter', ' '):
                self.step = 2
                self.row = 0
            if inp.pressed('esc', 'backspace'):
                self.step = 0
            if inp.pressed('q'):
                return 'quit'
        else:
            if inp.pressed('w', 'up'):
                self.row = (self.row - 1) % 4
            if inp.pressed('s', 'down'):
                self.row = (self.row + 1) % 4
            if self.row < 3 and (left or right):
                lens = [len(ROUND_OPTS), len(LEN_OPTS), len(DIFFICULTIES)]
                self.opts[self.row] = (self.opts[self.row] + (1 if right else -1)) % lens[self.row]
            if inp.pressed('enter'):
                return ('start', self.ip, self.ic, self.opts[:])
            if inp.pressed('esc', 'backspace'):
                self.step = 1
            if inp.pressed('q'):
                return 'quit'
        dm = DummyMatch()
        for i, f in enumerate((self.fp, self.fc)):
            f.stamina = 100.0
            f.update(dt, self.dummy, dm)
            self.show_t[i] -= dt
            if self.show_t[i] <= 0 and f.state == 'idle':
                self.show_t[i] = random.uniform(1.8, 3.5)
                f.guard_on = False
                combo = random.choice([['jab', 'cross'], ['jab', 'jab', 'cross'], ['hook', 'upper'],
                                       ['body', 'hook'], ['cross', 'hook', 'cross']])
                f.request_punch(combo[0])
                f.queued = combo[1]
                f.queued_t = 1.0
            elif f.state == 'idle' and not f.queued:
                f.guard_on = True
        return None

    def get_bg(self, W, H):
        if self.bg_cache and self.bg_cache.w == W and self.bg_cache.h == H:
            return self.bg_cache
        self.bg_cache = menu_bg(W, H)
        return self.bg_cache

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        cv = Surface(W, H, 0)
        cv.px = self.get_bg(W, H).px[:]
        text_rows = 12
        title_scale = 2 if W >= big_text_width("LEYENDAS DEL RING", 2) + 6 else 1
        title_h = 5 * title_scale + 4
        big_text(cv, "LEYENDAS DEL RING", W / 2, 2, title_scale, C_GOLD)
        feet = H - 2 * (text_rows + 1)
        ppm = max(6.0, (feet - title_h - 6) / 2.2)
        lx, rx = W * 0.27, W * 0.73
        solo = self.career_pick and self.step == 0
        if solo:
            lx = W * 0.5
        for x, f in ((lx, self.fp), (rx, self.fc)):
            if solo and f is self.fc:
                continue
            cv.tint_ellipse(x, feet, 1.1 * ppm, 0.22 * ppm, toward=0xFFF2C0, t=0.18)
            for yy in range(int(title_h), int(feet)):
                t = (yy - title_h) / max(1, feet - title_h)
                hw = (0.15 + 0.95 * t) * ppm
                cv.tint_ellipse(x, yy, hw, 0.6, toward=0xFFF2C0, t=0.05)
            cv.tint_ellipse(x, feet, 0.5 * ppm, 0.12 * ppm, k=0.5)
            draw_fighter(cv, f, x, feet, ppm)
        if not solo:
            big_text(cv, "VS", W / 2, feet - 1.3 * ppm, 3 if W > 120 else 2, C_RED)
        fr.blit(cv, 0, 0)
        if solo:
            sub = "CARRERA: ELIGE TU BOXEADOR"
        else:
            sub = ["ELIGE A TU PELEADOR", "ELIGE A TU RIVAL (CPU)", "CONFIGURA LA PELEA"][self.step]
        fr.text(cols // 2 - len(sub) // 2, title_h // 2 + 1, sub, C_WHITE, None, True)
        ty = int(feet / 2) + 1
        for side, (x, f, idx) in enumerate(((lx, self.fp, self.ip), (rx, self.fc, self.ic))):
            if solo and side == 1:
                continue
            self.draw_card(fr, int(x), ty, f.prof, side, active=(self.step == side))
        if self.step == 2:
            self.draw_options(fr)
        if self.step == 0:
            hint = "A/D cambiar   ENTER elegir   ESC menú"
        elif self.step == 1:
            hint = "A/D cambiar   R aleatorio   ENTER elegir   ESC atrás"
        else:
            hint = "W/S opción   A/D cambiar   ENTER ¡a pelear!   ESC atrás"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_DIM, 0x000000)

    def draw_card(self, fr, cx, y, prof, side, active):
        col = C_RED if side == 0 else C_BLUE
        name = prof.name.upper()
        if active:
            name = f"◀  {name}  ▶"
        fr.text(cx - len(name) // 2, y, name, col if active else shade(col, 0.75), None, True)
        sub = f"«{prof.nick}» · {prof.country} · {prof.height:.2f} m"
        fr.text(cx - len(sub) // 2, y + 1, sub, C_WHITE, None)
        st = f"Estilo: {STYLES[prof.style]['label']}"
        fr.text(cx - len(st) // 2, y + 2, st, C_DIM, None)
        reach10 = int(clamp(round((prof.reach - 0.88) / 0.025), 1, 10))
        stats = [("Velocidad", prof.speed), ("Potencia", prof.power), ("Mentón", prof.chin),
                 ("Resistencia", prof.stamina), ("Defensa", prof.defense), ("Alcance", reach10)]
        x0 = cx - 12
        for i, (lab, v) in enumerate(stats):
            fr.text(x0, y + 3 + i, f"{lab:<12}", C_DIM, None)
            c = 0x4CD964 if v >= 9 else (0xF5C542 if v >= 7 else 0xFF8C42)
            fr.text(x0 + 12, y + 3 + i, '█' * v, c, None)
            fr.text(x0 + 12 + v, y + 3 + i, '░' * (10 - v), 0x3A3A4A, None)
        d = prof.desc
        if len(d) > 46:
            cut = d.rfind(' ', 0, 46)
            l1, l2 = d[:cut], d[cut + 1:]
        else:
            l1, l2 = d, ''
        fr.text(cx - len(l1) // 2, y + 9, l1, 0xB8B8C8, None)
        if l2:
            fr.text(cx - len(l2) // 2, y + 10, l2, 0xB8B8C8, None)

    def draw_options(self, fr):
        cols, rows = fr.cols, fr.rows
        w = 44
        h = 9
        x0 = cols // 2 - w // 2
        y0 = max(3, rows // 2 - h // 2 - 2)
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)
        vals = [f"{ROUND_OPTS[self.opts[0]]} rounds",
                f"{LEN_OPTS[self.opts[1]] // 60}:{LEN_OPTS[self.opts[1]] % 60:02d} min por round",
                DIFFICULTIES[self.opts[2]][0]]
        labels = ["Rounds", "Duración", "Dificultad"]
        for i in range(3):
            sel = self.row == i
            line = f"{labels[i]:<11} {'◀ ' if sel else '  '}{vals[i]:<20}{' ▶' if sel else ''}"
            fr.text(x0 + 3, y0 + 2 + i, line, C_GOLD if sel else C_WHITE, C_PANEL, sel)
        go = "»  ¡A PELEAR!  «" if self.row == 3 else "   ¡A PELEAR!   "
        fr.text(cols // 2 - len(go) // 2, y0 + 6, go, C_GOOD if self.row == 3 else C_DIM, C_PANEL, True)


# ════════════════════════════════════════════════════════════════════════════
#  Modo carrera: escalera de leyendas (se guarda entre partidas)
# ════════════════════════════════════════════════════════════════════════════

CAREER_PATH = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'),
                           'leyendas_del_ring', 'carrera.json')
CAREER_ROUNDS = [3, 3, 4, 4, 5, 6, 6, 8]
CAREER_DIFF = [0, 0, 1, 1, 2, 2, 3, 3]
CAREER_TITLES = ["Pelea de preparación", "Pelea de preparación", "Eliminatoria regional",
                 "Eliminatoria regional", "Eliminatoria mundial", "Semifinal mundial",
                 "Final eliminatoria", "PELEA POR EL TÍTULO MUNDIAL"]


def boxer_rating(b):
    return b.speed + b.power + b.chin + b.stamina + b.defense


def load_career():
    try:
        with open(CAREER_PATH, encoding='utf-8') as fh:
            c = json.load(fh)
        if not (0 <= c['boxer'] < len(BOXERS)) or any(not (0 <= i < len(BOXERS)) for i in c['ladder']):
            return None
        return c
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_career(c):
    try:
        os.makedirs(os.path.dirname(CAREER_PATH), exist_ok=True)
        tmp = CAREER_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(c, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, CAREER_PATH)
        return True
    except OSError:
        return False


def new_career(ip):
    ladder = sorted((i for i in range(len(BOXERS)) if i != ip), key=lambda i: (boxer_rating(BOXERS[i]), i))
    return dict(boxer=ip, ladder=ladder, pos=0, w=0, l=0, d=0, ko=0, log=[], champ=False)


def career_record(c):
    return f"{c['w']}-{c['l']}-{c['d']}  ({c['ko']} KO)"


def career_fight_params(c):
    i = min(c['pos'], len(c['ladder']) - 1)
    k = min(i, len(CAREER_ROUNDS) - 1)
    return c['ladder'][i], CAREER_ROUNDS[k], CAREER_DIFF[k], CAREER_TITLES[k]


def career_register(c, m):
    """Anota el resultado de la pelea m en la carrera c. Devuelve un texto para mostrar."""
    res = m.result
    if not res:
        return ""
    opp = m.c.prof.short
    win = res['winner']
    if win is m.p:
        c['w'] += 1
        if res['method'].startswith(('KO', 'TKO')):
            c['ko'] += 1
        c['pos'] += 1
        out = 'G'
        if c['pos'] >= len(c['ladder']):
            c['champ'] = True
        txt = f"¡Venciste a {opp} por {res['method']}!"
    elif win is None:
        c['d'] += 1
        out = 'E'
        txt = f"Empate con {opp}. Hay que ganarle para avanzar."
    else:
        c['l'] += 1
        out = 'P'
        txt = f"Perdiste con {opp} ({res['method']}). Revancha cuando quieras."
    c['log'].append(dict(opp=m.c.prof.short, res=out, method=res['method'], round=res['round']))
    c['log'] = c['log'][-40:]
    save_career(c)
    return txt


def menu_bg(W, H):
    cv = Surface(W, H, 0)
    for y in range(H):
        cv.rect(0, y, W, y + 1, mix(0x07060C, 0x1C1626, y / max(1, H - 1)))
    rnd = random.Random(3)
    for _ in range(W * H // 60):
        cv.put(rnd.randrange(W), rnd.randrange(int(H * 0.7)), shade(0x8888AA, rnd.uniform(0.15, 0.45)))
    return cv


class CareerScene:
    def __init__(self, app, career, note=""):
        self.app = app
        self.c = career
        self.note = note
        self.t = 0.0
        self.bg = None
        self.me = Fighter(BOXERS[career['boxer']], 'red', 0, 1.5)
        self.me.lock_ang = 0.55
        self.me.guard_on = True
        if career['champ']:
            self.me.state = 'win'
        self.opp = None
        if not career['champ']:
            oi = career_fight_params(career)[0]
            self.opp = Fighter(BOXERS[oi], 'blue', 0, 1.5, cpu=True)
            self.opp.lock_ang = math.pi - 0.55
            self.opp.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'red', 99, 1.5)

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        dm = DummyMatch()
        for f in (self.me, self.opp):
            if f is not None:
                f.stamina = 100.0
                f.update(dt, self.dummy, dm)
        if inp.pressed('esc', 'm', 'q'):
            return 'menu'
        if inp.pressed('enter', ' ') and self.t > 0.3:
            return 'menu' if self.c['champ'] else 'career_fight'
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        c = self.c
        title = "CAMPEÓN DEL MUNDO" if c['champ'] else "CARRERA"
        sc = 2 if W >= big_text_width(title, 2) + 6 else 1
        big_text(cv, title, W / 2, 2, sc, C_GOLD)
        feet = H - 8
        ppm = max(6.0, (feet - 5 * sc - 10) / 2.5)
        lx, rx = W * 0.15, W * 0.84
        for x, f in ((lx, self.me), (rx, self.opp)):
            if f is None:
                continue
            cv.tint_ellipse(x, feet, 1.0 * ppm, 0.2 * ppm, toward=0xFFF2C0, t=0.18)
            draw_fighter(cv, f, x, feet, ppm)
        if c['champ']:
            # cinturón de campeón
            bx, by = lx, feet - 1.0 * ppm
            cv.rect(bx - 0.3 * ppm, by - 0.06 * ppm, bx + 0.3 * ppm, by + 0.06 * ppm, 0x2A1A10)
            cv.ellipse(bx, by, 0.12 * ppm, 0.10 * ppm, C_GOLD)
        fr.blit(cv, 0, 0)
        me = BOXERS[c['boxer']]
        y0 = 5 * sc // 2 + 3
        t1 = f"{me.name.upper()}  ·  Récord {career_record(c)}"
        fr.text(cols // 2 - len(t1) // 2, y0, t1, C_RED, None, True)
        if self.note:
            fr.text(cols // 2 - len(self.note) // 2, y0 + 1, self.note, C_GOOD if self.note.startswith('¡V') else C_WARN, None, True)
        # escalera
        w = 52
        x0 = cols // 2 - w // 2
        yy = y0 + 3
        for i, oi in enumerate(c['ladder']):
            b = BOXERS[oi]
            if i < c['pos']:
                mark, col = "✓", C_GOOD
            elif i == c['pos'] and not c['champ']:
                mark, col = "▶", C_GOLD
            else:
                mark, col = "·", C_DIM
            k = min(i, len(CAREER_ROUNDS) - 1)
            line = f"{mark} {i + 1}. {b.name:<24} {CAREER_ROUNDS[k]:>2} rounds  {DIFFICULTIES[CAREER_DIFF[k]][0]:<8}"
            fr.text(x0, yy + i, line[:w + 6], col, C_PANEL if i == c['pos'] else None, i == c['pos'])
        yy += len(c['ladder']) + 1
        if c['champ']:
            msg = "¡Venciste a todas las leyendas! Eres el campeón indiscutible."
            fr.text(cols // 2 - len(msg) // 2, yy, msg, C_GOLD, None, True)
        else:
            oi, rnds, diff, ttl = career_fight_params(c)
            s1 = f"Próxima: {ttl}"
            s2 = f"vs {BOXERS[oi].name}  «{BOXERS[oi].nick}»  ·  {rnds} rounds  ·  {DIFFICULTIES[diff][0]}"
            fr.text(cols // 2 - len(s1) // 2, yy, s1, C_GOLD, None, True)
            fr.text(cols // 2 - len(s2) // 2, yy + 1, s2, C_BLUE, None)
        if c['log']:
            last = "  ".join(f"{e['res']}:{e['opp']}" for e in c['log'][-6:])
            s3 = f"Últimas: {last}"
            fr.text(cols // 2 - len(s3) // 2, yy + 3, s3[:cols - 2], C_DIM, None)
        hint = "[ENTER] Volver al menú" if c['champ'] else "[ENTER] ¡A pelear!   [ESC] Menú (se guarda tu carrera)"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_GOOD, 0x000000, True)


# ════════════════════════════════════════════════════════════════════════════
#  Menú principal
# ════════════════════════════════════════════════════════════════════════════

AUTHOR = "Salchicharito"

HOWTO_LINES = [
    ("MOVIMIENTO", None),
    ("A/D/W/S o flechas", "moverte por todo el ring (también en diagonal)"),
    ("", "giras solo hacia el rival, con velocidad limitada"),
    ("GOLPES", None),
    ("J  K  L", "jab · recto · gancho"),
    ("I  U", "uppercut · gancho al cuerpo (al hígado)"),
    ("O · ESPACIO", "esquiva (abre contragolpe) · guardia alta"),
    ("PIES", None),
    ("Q / E", "pivote / pivote dinámico alrededor del rival"),
    ("F · R · C", "finta · entrada · salida"),
    ("CONSEJOS", None),
    ("", "pega desde el costado: atraviesa la guardia"),
    ("", "no te quedes en las cuerdas: ahí no respiras"),
    ("", "varía tus combinaciones o la CPU te va a leer"),
]


class _QuietApp:
    """Envoltura para la pelea de fondo: sin campana."""

    def __init__(self, app):
        self.app = app
        self.inp = app.inp

    def bell(self):
        pass

    def get_arena(self, W, H):
        return self.app.get_arena(W, H)


class _NoInput:
    kitty = False

    def pressed(self, *k):
        return False

    def held(self, k):
        return False


class MainMenu:
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.sel = 0
        self.panel = None            # None, 'howto', 'credits', 'confirm_new'
        self.saved = load_career()
        self.bg_match = None
        self.new_bg_match()

    def new_bg_match(self):
        a, b = random.sample(range(len(BOXERS)), 2)
        m = Match(_QuietApp(self.app), BOXERS[a], BOXERS[b], 99, 99999, 2, demo=True)
        m.phase = 'fight'
        self.bg_match = m
        self.bg_t = 0.0

    def items(self):
        out = [('quick', "PELEA RÁPIDA")]
        if self.saved:
            b = BOXERS[self.saved['boxer']]
            tag = "campeón" if self.saved['champ'] else career_record(self.saved)
            out.append(('continue', f"CONTINUAR CARRERA  ({b.short} · {tag})"))
        out.append(('new', "NUEVA CARRERA"))
        out += [('demo', "VER UNA PELEA (CPU vs CPU)"), ('howto', "CÓMO JUGAR"),
                ('credits', "CRÉDITOS"), ('quit', "SALIR")]
        return out

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        # pelea de fondo
        m = self.bg_match
        self.bg_t += dt
        m.update(dt, _NoInput())
        if m.phase not in ('fight', 'kd') or self.bg_t > 40:
            self.new_bg_match()
        if self.panel == 'confirm_new':
            if inp.pressed('s', 'y', 'enter'):
                self.panel = None
                return 'career_pick'
            if inp.pressed('n', 'esc', 'backspace'):
                self.panel = None
            return None
        if self.panel:
            if inp.pressed('enter', 'esc', ' ', 'backspace'):
                self.panel = None
            return None
        items = self.items()
        if inp.pressed('w', 'up'):
            self.sel = (self.sel - 1) % len(items)
        if inp.pressed('s', 'down'):
            self.sel = (self.sel + 1) % len(items)
        if inp.pressed('esc', 'q'):
            self.sel = len(items) - 1
            if inp.pressed('q'):
                return 'quit'
        if inp.pressed('enter', ' ') and self.t > 0.2:
            act = items[self.sel][0]
            if act == 'quick':
                return 'quick'
            if act == 'continue':
                return 'career'
            if act == 'new':
                if self.saved:
                    self.panel = 'confirm_new'
                    return None
                return 'career_pick'
            if act == 'demo':
                return 'demo'
            if act in ('howto', 'credits'):
                self.panel = act
                return None
            if act == 'quit':
                return 'quit'
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        m = self.bg_match
        arena = self.app.get_arena(W, H)
        m.arena = arena
        cv = Surface(W, H, 0)
        cv.px = arena.bg.px[:]
        r = m.ref
        ents = [(m.p.z, m.p), (m.c.z, m.c), (r['z'], None)]
        for _, f in sorted(ents, key=lambda e: e[0]):
            if f is None:
                sx, sy, ppm = arena.proj(r['x'], r['z'])
                draw_person(cv, sx, sy, ppm, r['ang'], REF_LOOK, m.ref_pose())
            else:
                sx, sy, ppm = arena.proj(f.x, f.z)
                cv.tint_ellipse(sx, sy, 0.45 * ppm, 0.12 * ppm, k=0.68)
                draw_fighter(cv, f, sx, sy, ppm)
        arena.draw_front(cv)
        # oscurecer el fondo para que el menú se lea
        px = cv.px
        for i in range(len(px)):
            px[i] = shade(px[i], 0.38)
        # título
        sc = 3 if W >= big_text_width("LEYENDAS DEL RING", 3) + 8 and H >= 70 else (
            2 if W >= big_text_width("LEYENDAS DEL RING", 2) + 6 else 1)
        pulse = 0.92 + 0.08 * math.sin(self.t * 2.5)
        big_text(cv, "LEYENDAS DEL RING", W / 2, 3, sc, shade(C_GOLD, pulse))
        fr.blit(cv, 0, 0)
        title_rows = (3 + 5 * sc + 3) // 2 + 1
        sub = "B O X E O   E N   L A   T E R M I N A L"
        fr.text(cols // 2 - len(sub) // 2, title_rows, sub, 0xC9B98A, None, True)
        # opciones
        items = self.items()
        w = max(len(t) for _, t in items) + 12
        h = len(items) * 2 + 3
        x0 = cols // 2 - w // 2
        y0 = max(title_rows + 2, (rows - h) // 2 + 2)
        if y0 + h > rows - 2:
            y0 = max(title_rows + 1, rows - 2 - h)
        self.box(fr, x0, y0, w, h)
        for i, (act, t) in enumerate(items):
            sel = i == self.sel
            line = f"»  {t}  «" if sel else t
            col = C_GOLD if sel else (C_BAD if act == 'quit' else C_WHITE)
            fr.text(cols // 2 - len(line) // 2, y0 + 2 + 2 * i, line, col, C_PANEL, sel)
        hint = "W/S elegir · ENTER aceptar · Q salir"
        fr.text(cols // 2 - len(hint) // 2, rows - 2, hint, C_DIM, None)
        cred = f"Un juego de {AUTHOR}"
        fr.text(cols // 2 - len(cred) // 2, rows - 1, cred, C_GOLD, None, True)
        if self.panel == 'howto':
            self.draw_howto(fr)
        elif self.panel == 'credits':
            self.draw_credits(fr)
        elif self.panel == 'confirm_new':
            pw, ph = 56, 7
            px0, py0 = cols // 2 - pw // 2, rows // 2 - ph // 2
            self.box(fr, px0, py0, pw, ph)
            b = BOXERS[self.saved['boxer']]
            l1 = "¿Empezar una carrera nueva?"
            l2 = f"Se borra la actual ({b.short} · {career_record(self.saved)})"
            l3 = "[S] Sí, empezar de cero     [N] No"
            fr.text(cols // 2 - len(l1) // 2, py0 + 2, l1, C_GOLD, C_PANEL, True)
            fr.text(cols // 2 - len(l2) // 2, py0 + 3, l2, C_WARN, C_PANEL)
            fr.text(cols // 2 - len(l3) // 2, py0 + 5, l3, C_GOOD, C_PANEL, True)

    def box(self, fr, x0, y0, w, h):
        for y in range(y0, y0 + h):
            fr.text(x0, y, ' ' * w, C_WHITE, C_PANEL)
        fr.text(x0, y0, '╭' + '─' * (w - 2) + '╮', 0x5A5A7A, C_PANEL)
        for y in range(y0 + 1, y0 + h - 1):
            fr.text(x0, y, '│', 0x5A5A7A, C_PANEL)
            fr.text(x0 + w - 1, y, '│', 0x5A5A7A, C_PANEL)
        fr.text(x0, y0 + h - 1, '╰' + '─' * (w - 2) + '╯', 0x5A5A7A, C_PANEL)

    def draw_howto(self, fr):
        cols, rows = fr.cols, fr.rows
        w, h = min(fr.cols - 2, 78), len(HOWTO_LINES) + 6
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        t = "CÓMO JUGAR"
        fr.text(cols // 2 - len(t) // 2, y0 + 1, t, C_GOLD, C_PANEL, True)
        for i, (k, d) in enumerate(HOWTO_LINES):
            y = y0 + 3 + i
            if d is None:
                fr.text(x0 + 3, y, k, C_RED, C_PANEL, True)
            else:
                fr.text(x0 + 5, y, k, C_INFO, C_PANEL, True)
                fr.text(x0 + 25, y, d, C_WHITE, C_PANEL)
        b = "[ENTER] Volver"
        fr.text(cols // 2 - len(b) // 2, y0 + h - 2, b, C_GOOD, C_PANEL, True)

    def draw_credits(self, fr):
        cols, rows = fr.cols, fr.rows
        lines = [
            ("CRÉDITOS", C_GOLD, True),
            ("", None, False),
            ("LEYENDAS DEL RING", C_WHITE, True),
            ("boxeo en la terminal", C_DIM, False),
            ("", None, False),
            ("Creado por", C_DIM, False),
            (AUTHOR.upper(), C_RED, True),
            ("", None, False),
            ("Idea, diseño y dirección", C_DIM, False),
            (AUTHOR, C_WHITE, True),
            ("", None, False),
            ("Hecho con Python, pura terminal y mucho corazón", C_INFO, False),
            ("", None, False),
            ("¡Gracias por jugar!", C_GOOD, True),
        ]
        w, h = 58, len(lines) + 5
        x0, y0 = cols // 2 - w // 2, max(1, rows // 2 - h // 2)
        self.box(fr, x0, y0, w, h)
        for i, (t, c, b) in enumerate(lines):
            if t:
                fr.text(cols // 2 - len(t) // 2, y0 + 2 + i, t, c, C_PANEL, b)
        bt = "[ENTER] Volver"
        fr.text(cols // 2 - len(bt) // 2, y0 + h - 2, bt, C_GOOD, C_PANEL, True)


# ════════════════════════════════════════════════════════════════════════════
#  Terminal: entrada, salida y fotogramas
# ════════════════════════════════════════════════════════════════════════════

class Frame:
    def __init__(self, cols, rows):
        n = cols * rows
        self.cols = cols
        self.rows = rows
        self.ch = [' '] * n
        self.fg = [0xDDDDDD] * n
        self.bg = [0] * n
        self.bo = [False] * n

    def fill(self, y0, y1, bg):
        a = max(0, y0) * self.cols
        b = min(self.rows, y1) * self.cols
        if b > a:
            self.ch[a:b] = [' '] * (b - a)
            self.bg[a:b] = [bg] * (b - a)
            self.bo[a:b] = [False] * (b - a)

    def text(self, x, y, s, fg, bg=None, bold=False):
        if y < 0 or y >= self.rows:
            return
        cols = self.cols
        base = y * cols
        for k, c in enumerate(s):
            xx = x + k
            if 0 <= xx < cols:
                i = base + xx
                if bg is None and self.ch[i] == '▀':
                    self.bg[i] = self.fg[i]
                self.ch[i] = c
                self.fg[i] = fg
                self.bo[i] = bold
                if bg is not None:
                    self.bg[i] = bg

    def blit(self, cv, row0, xoff=0):
        cols = self.cols
        W = cv.w
        px = cv.px
        ch, fg, bg, bo = self.ch, self.fg, self.bg, self.bo
        for r in range(cv.h // 2):
            y = row0 + r
            if y >= self.rows:
                break
            base = y * cols
            t0 = 2 * r * W
            b0 = t0 + W
            for x in range(cols):
                sx = x - xoff
                if sx < 0 or sx >= W:
                    continue
                t = px[t0 + sx]
                b = px[b0 + sx]
                i = base + x
                if t == b:
                    ch[i] = ' '
                    bg[i] = t
                else:
                    ch[i] = '▀'
                    fg[i] = t
                    bg[i] = b
                bo[i] = False


class Display:
    def __init__(self, write, truecolor):
        self.write = write
        self.tc = truecolor
        self.fgc = {}
        self.bgc = {}
        self.prev = None
        self.bell_pending = False

    def _fg(self, c):
        if self.tc:
            r, g, b = rgb(c)
            v = f"\x1b[38;2;{r};{g};{b}m"
        else:
            v = f"\x1b[38;5;{to256(c)}m"
        self.fgc[c] = v
        return v

    def _bg(self, c):
        if self.tc:
            r, g, b = rgb(c)
            v = f"\x1b[48;2;{r};{g};{b}m"
        else:
            v = f"\x1b[48;5;{to256(c)}m"
        self.bgc[c] = v
        return v

    def present(self, fr):
        cols, rows = fr.cols, fr.rows
        out = []
        prev = self.prev
        if prev is None or prev.cols != cols or prev.rows != rows:
            out.append("\x1b[0m\x1b[2J")
            prev = None
        ch, fg, bg, bo = fr.ch, fr.fg, fr.bg, fr.bo
        fgc, bgc = self.fgc, self.bgc
        for y in range(rows):
            i0 = y * cols
            i1 = i0 + cols
            if (prev is not None and prev.ch[i0:i1] == ch[i0:i1] and prev.bg[i0:i1] == bg[i0:i1]
                    and prev.fg[i0:i1] == fg[i0:i1] and prev.bo[i0:i1] == bo[i0:i1]):
                continue
            parts = [f"\x1b[{y + 1};1H\x1b[0m"]
            cf = cb = -1
            cbo = False
            for i in range(i0, i1):
                c = ch[i]
                b = bg[i]
                if c == ' ':
                    if b != cb:
                        parts.append(bgc.get(b) or self._bg(b))
                        cb = b
                    parts.append(' ')
                    continue
                f = fg[i]
                o = bo[i]
                if o != cbo:
                    parts.append("\x1b[1m" if o else "\x1b[22m")
                    cbo = o
                if f != cf:
                    parts.append(fgc.get(f) or self._fg(f))
                    cf = f
                if b != cb:
                    parts.append(bgc.get(b) or self._bg(b))
                    cb = b
                parts.append(c)
            out.append(''.join(parts))
        if self.bell_pending:
            out.append("\a")
            self.bell_pending = False
        self.prev = fr
        if out:
            self.write(''.join(out))


class Terminal:
    KEYNAMES = {13: 'enter', 10: 'enter', 27: 'esc', 32: ' ', 127: 'backspace', 8: 'backspace', 9: 'tab'}
    ARROWS = {'A': 'up', 'B': 'down', 'C': 'right', 'D': 'left'}
    CSI = re.compile(rb"\x1b\[([0-9;:?<>=]*)([A-Za-z~])")

    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.ofd = sys.stdout.fileno()
        self.kitty = False
        self.buf = b""
        self.old = None

    def write(self, s):
        data = s.encode('utf-8')
        while data:
            try:
                n = os.write(self.ofd, data)
                data = data[n:]
            except BlockingIOError:
                time.sleep(0.001)
            except InterruptedError:
                continue

    def __enter__(self):
        self.old = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
        cols, rows = self.size()
        if cols < 150 or rows < 44:
            self.write("\x1b[8;48;170t")      # pide agrandar la ventana (si la terminal lo permite)
        self.kitty = self._detect_kitty()
        if self.kitty:
            self.write("\x1b[>11u")
        return self

    def __exit__(self, *exc):
        if self.kitty:
            self.write("\x1b[<u")
        self.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
        return False

    def _read(self, timeout):
        r, _, _ = select.select([self.fd], [], [], timeout)
        if r:
            try:
                return os.read(self.fd, 4096)
            except OSError:
                return b""
        return b""

    def _detect_kitty(self):
        if os.environ.get('BOXEO_NO_KITTY'):
            return False
        self.write("\x1b[?u\x1b[c")
        data = b""
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            data += self._read(0.05)
            if re.search(rb"\x1b\[\?[\d;]*c", data):
                break
        return re.search(rb"\x1b\[\?\d*u", data) is not None

    def size(self):
        try:
            s = os.get_terminal_size(self.ofd)
            return s.columns, s.lines
        except OSError:
            return 80, 24

    def _csi(self, params, final):
        if params[:1] in ('?', '>', '<', '='):
            return []
        parts = params.split(';') if params else []
        ev = 1
        mods = 1
        if len(parts) >= 2:
            mp = parts[1].split(':')
            try:
                mods = int(mp[0]) if mp[0] else 1
            except ValueError:
                mods = 1
            if len(mp) > 1 and mp[1]:
                try:
                    ev = int(mp[1])
                except ValueError:
                    ev = 1
        if final in self.ARROWS:
            return [(self.ARROWS[final], ev)]
        if final == 'u' and parts:
            try:
                cp = int(parts[0].split(':')[0])
            except ValueError:
                return []
            if cp in self.KEYNAMES:
                key = self.KEYNAMES[cp]
            elif 32 < cp < 0xE000:
                key = chr(cp).lower()
            else:
                return []
            if (mods - 1) & 4 and key == 'c':
                key = 'ctrl-c'
            return [(key, ev)]
        return []

    def poll(self):
        self.buf += self._read(0)
        events = []
        b = self.buf
        n = len(b)
        i = 0
        while i < n:
            c = b[i]
            if c == 0x1B:
                if i + 1 < n and b[i + 1] == 0x5B:
                    m = self.CSI.match(b, i)
                    if m is None:
                        if n - i < 32:
                            break
                        i += 1
                        continue
                    events.extend(self._csi(m.group(1).decode(), m.group(2).decode()))
                    i = m.end()
                    continue
                if i + 2 < n and b[i + 1] == 0x4F:
                    k = self.ARROWS.get(chr(b[i + 2]))
                    if k:
                        events.append((k, 1))
                    i += 3
                    continue
                events.append(('esc', 1))
                i += 1
                continue
            if c < 0x80:
                if c in self.KEYNAMES:
                    events.append((self.KEYNAMES[c], 1))
                elif c == 3:
                    events.append(('ctrl-c', 1))
                elif c >= 32:
                    events.append((chr(c).lower(), 1))
                i += 1
            else:
                ln = 2 if c < 0xE0 else (3 if c < 0xF0 else 4)
                if i + ln > n:
                    break
                i += ln
        self.buf = b[i:]
        return events


class Input:
    """Estado del teclado. Con protocolo kitty hay eventos reales de soltar
    tecla; si no, se simula 'mantener' con la auto-repetición del teclado."""

    def __init__(self, kitty):
        self.kitty = kitty
        self.down = set()
        self.until = {}
        self.presses = []
        self.now = 0.0

    def feed(self, events, now):
        self.now = now
        self.presses = []
        for key, typ in events:
            if typ == 1:
                self.presses.append(key)
                if self.kitty:
                    self.down.add(key)
                else:
                    self.until[key] = now + 0.16
            elif typ == 2:
                self.down.add(key)
            elif typ == 3:
                self.down.discard(key)

    def held(self, key):
        if self.kitty:
            return key in self.down
        return self.until.get(key, 0.0) > self.now

    def pressed(self, *keys):
        return any(k in self.presses for k in keys)


def detect_truecolor():
    if os.environ.get('BOXEO_COLOR') == '256':
        return False
    ct = os.environ.get('COLORTERM', '').lower()
    if 'truecolor' in ct or '24bit' in ct:
        return True
    term = os.environ.get('TERM', '')
    return any(x in term for x in ('kitty', 'alacritty', 'foot', 'wezterm', 'ghostty', 'direct'))


# ════════════════════════════════════════════════════════════════════════════
#  Aplicación
# ════════════════════════════════════════════════════════════════════════════

class App:
    def __init__(self, term=None, demo=False):
        self.term = term
        self.inp = Input(term.kitty if term else False)
        self.display = Display(term.write, detect_truecolor()) if term else None
        self.arenas = {}
        self.demo = demo
        self.sel_state = None
        self.career = None
        if demo:
            a, b = random.sample(range(len(BOXERS)), 2)
            self.start_match(a, b, [0, 0, 2], demo=True)
        else:
            self.scene = MainMenu(self)

    def bell(self):
        if self.display:
            self.display.bell_pending = True

    def get_arena(self, W, H):
        key = (W, H)
        ar = self.arenas.get(key)
        if ar is None:
            self.arenas.clear()
            ar = Arena(W, H)
            self.arenas[key] = ar
        return ar

    def start_match(self, ip, ic, opts, demo=False):
        self.sel_state = (ip, ic, opts)
        self.scene = Match(self, BOXERS[ip], BOXERS[ic], ROUND_OPTS[opts[0]], LEN_OPTS[opts[1]], opts[2],
                           demo=demo)

    def start_career_fight(self):
        c = self.career
        oi, rounds, diff, _ = career_fight_params(c)
        self.scene = Match(self, BOXERS[c['boxer']], BOXERS[oi], rounds, 60, diff, career=True)

    def handle(self, res):
        if res is None:
            return True
        if res == 'quit':
            return False
        if isinstance(res, tuple) and res[0] == 'start':
            self.start_match(res[1], res[2], res[3])
        elif isinstance(res, tuple) and res[0] == 'career_new':
            self.career = new_career(res[1])
            save_career(self.career)
            self.scene = CareerScene(self, self.career, "¡Empieza tu camino! Vence a las 8 leyendas.")
        elif res == 'career':
            note = ""
            if isinstance(self.scene, Match) and self.scene.career:
                note = career_register(self.career, self.scene)
            else:
                self.career = load_career()
            if self.career is None:
                self.scene = MainMenu(self)
            else:
                self.scene = CareerScene(self, self.career, note)
        elif res == 'career_fight':
            self.start_career_fight()
        elif res == 'rematch':
            ip, ic, opts = self.sel_state
            self.start_match(ip, ic, opts, demo=self.demo)
        elif res == 'menu':
            if self.demo:
                self.demo = False
            self.scene = MainMenu(self)
        elif res == 'quick':
            self.scene = SelectScene(self, self.sel_state)
        elif res == 'career_pick':
            self.scene = SelectScene(self, self.sel_state, career_pick=True)
        elif res == 'demo':
            self.demo = True
            a, b = random.sample(range(len(BOXERS)), 2)
            self.start_match(a, b, [0, 0, 2], demo=True)
        return True

    def frame(self, cols, rows):
        fr = Frame(cols, rows)
        if cols < MIN_COLS or rows < MIN_ROWS:
            msgs = ["LEYENDAS DEL RING",
                    f"La ventana es muy chica: {cols}x{rows}",
                    f"Agranda la terminal a mínimo {MIN_COLS}x{MIN_ROWS}",
                    "(recomendado 160x48 o más; prueba pantalla completa o reducir la fuente con Ctrl -)"]
            for i, m in enumerate(msgs):
                fr.text(max(0, cols // 2 - len(m) // 2), rows // 2 - 2 + i, m, C_GOLD if i == 0 else C_WHITE)
        else:
            self.scene.render(fr)
        return fr

    def run(self):
        last = time.monotonic()
        while True:
            t0 = time.monotonic()
            dt = min(0.05, t0 - last)
            last = t0
            self.inp.feed(self.term.poll(), t0)
            if self.inp.pressed('ctrl-c'):
                return
            cols, rows = self.term.size()
            if cols >= MIN_COLS and rows >= MIN_ROWS:
                if not self.handle(self.scene.update(dt, self.inp)):
                    return
            elif self.inp.pressed('q', 'esc'):
                return
            self.display.present(self.frame(cols, rows))
            rem = 1.0 / FPS - (time.monotonic() - t0)
            if rem > 0:
                time.sleep(rem)


def main():
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Este juego necesita ejecutarse en una terminal interactiva.")
        return
    demo = '--demo' in sys.argv
    try:
        with Terminal() as term:
            App(term, demo=demo).run()
    except KeyboardInterrupt:
        pass
    print(f"¡Gracias por jugar LEYENDAS DEL RING! — un juego de {AUTHOR}")


if __name__ == '__main__':
    main()
