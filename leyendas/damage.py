"""Daño visible: hinchazón de ojos, niveles tipo semáforo y la silueta de daño.
"""

import time

from .config import CUT_DOCTOR, EYE_DOCTOR, EYE_FULL, EYE_START, LIVER_FULL
from .util import clamp, mix, shade


def eye_swell(f, side):
    """Hinchazón del ojo (0..1). side: -1 izquierdo, +1 derecho."""
    e = getattr(f, 'eye', None)
    if not e:
        return 0.0
    return clamp((e[0 if side < 0 else 1] - EYE_START) / (EYE_FULL - EYE_START), 0, 1)


def blood_vis(f, side):
    """Cuánto le tapa la vista la sangre de un corte abierto en esa ceja (0..1)."""
    cut = getattr(f, 'cut', None)
    if not cut:
        return 0.0
    i = 0 if side < 0 else 1
    if not f.bleeding[i]:
        return 0.0
    return 0.15 + 0.6 * clamp(cut[i] / CUT_DOCTOR, 0, 1)


def blind(f, side):
    """Qué tan poco ve por ese lado (ojo hinchado o sangre): 0 ve bien, 1 no ve nada."""
    return max(eye_swell(f, side), blood_vis(f, side))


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
                ribs=clamp(f.ribs / (LIVER_FULL * 1.3), 0, 1),
                cut_l=clamp(f.cut[0] / CUT_DOCTOR, 0, 1) if hasattr(f, 'cut') else 0.0,
                cut_r=clamp(f.cut[1] / CUT_DOCTOR, 0, 1) if hasattr(f, 'cut') else 0.0)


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
        cl = lv['cut_' + key[-1]]
        if cl > 0:
            # corte en la ceja: rayita roja encima del ojo (parpadea cerca del médico)
            cc = 0xC8102E if cl < 0.7 else col(max(0.9, cl))
            cv.rect(ex - 1.8 * k, y0 + 3.6 * k, ex + 1.8 * k, y0 + 3.6 * k + max(1.0, 0.8 * k), cc)
    return w, h
