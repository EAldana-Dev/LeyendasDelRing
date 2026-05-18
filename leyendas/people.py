"""Personas que no pelean: réferi, entrenador y cutman (poses y dibujo).
"""

import math

from .config import DEPTH_K
from .util import mix, shade
from .surface import composite, Surface
from .fighter_gfx import hull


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
