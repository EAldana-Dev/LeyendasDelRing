"""Esqueleto, poses y dibujo 2.5D de los boxeadores.
"""

import math

from .config import DEPTH_K
from .util import clamp, mix, shade
from .surface import composite, Surface
from .data import PUNCHES
from .damage import eye_swell


#  Poses (esqueleto 3D en metros; origen en los pies)
#    f = hacia adelante (hacia donde mira), u = arriba, s = lateral (+ = derecha)
#  Guardia ortodoxa: mano y pie izquierdos adelante (lado s negativo).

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
# amarre: el que amarra abraza por encima de los brazos; el amarrado queda con los brazos atrapados
CLINCH_POSE = {'lg': (0.40, 1.36, 0.16), 'le': (0.26, 1.30, -0.12), 'rg': (0.38, 1.42, -0.18),
               're': (0.22, 1.32, 0.18), 'hd': (0.20, 1.55)}
HELD_POSE = {'lg': (0.30, 1.20, 0.06), 'le': (0.14, 1.16, -0.18), 'rg': (0.28, 1.18, -0.06),
             're': (0.12, 1.14, 0.18), 'hd': (0.17, 1.56)}
LUNGE_POSE = {'lg': (0.46, 1.40, -0.24), 'le': (0.26, 1.32, -0.26), 'rg': (0.46, 1.40, 0.24),
              're': (0.26, 1.32, 0.26)}
HURT_POSE = {'lg': (0.18, 0.98, -0.08), 'le': (0.10, 1.12, -0.20), 'rg': (0.16, 0.96, 0.08),
             're': (0.08, 1.10, 0.20)}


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
    if kind == 'bjab':
        return ({'lg': (b + k * R, 1.10, -0.02), 'le': (0.14 + 0.30 * R, 1.20, -0.14)},
                (0.08, -0.14), None, (0, 0), 0.12)
    if kind == 'bcross':
        return ({'rg': (b + k * R, 1.10, 0.0), 're': (0.12 + 0.32 * R, 1.20, 0.10),
                 'rs': (0.04, 1.42, 0.09), 'ls': (0.02, 1.40, -0.17)},
                (0.12, -0.16), None, (0, 0), 0.14)
    if kind == 'bupper':
        return ({'rg': (b + k * R, 1.24, 0.02), 're': (0.10 + 0.14 * R, 1.02, 0.12)}, (0.07, -0.08),
                {'rg': (0.12, 0.92, 0.15), 're': (-0.02, 1.02, 0.22)}, (0.02, -0.16), 0.14)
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
    elif st == 'clinch':
        held = getattr(f, 'clinch_role', 'holder') == 'held'
        apply_pose(P, HELD_POSE if held else CLINCH_POSE, min(1.0, f.st * 6))
        shift(P, UPPER, 0.05, -0.04 - 0.01 * math.sin(f.anim * 4))
    elif st == 'clinch_miss':
        p = min(1.0, f.st / f.sdur) if f.sdur > 0 else 1.0
        k = math.sin(math.pi * p)
        apply_pose(P, LUNGE_POSE, k)
        shift(P, UPPER + ('wa',), 0.08 * k, -0.04 * k)
    elif st == 'hurt':
        k = min(1.0, f.st * 5)
        apply_pose(P, HURT_POSE, k)
        shift(P, UPPER, 0.10 * k, -0.18 * k)
        shift(P, ('wa', 'hp'), 0.04 * k, -0.06 * k)
        shift(P, ('lk', 'rk'), 0.05 * k, -0.05 * k)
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
    face_cam = math.sin(f.ang)          # 1 = de frente a la cámara, -1 = de espaldas, 0 = de perfil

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
        cut = getattr(f, 'cut', None)
        if cut:
            bleeding = getattr(f, 'bleeding', (False, False))
            for i, sg in enumerate((-1, 1)):
                if cut[i] <= 0:
                    continue
                c0, ok = vis(0.092, 0.05, sg * 0.05, -0.01)
                if not ok:
                    continue
                red = mix(0x8A0A14, 0xE0182A, clamp(cut[i] / 60, 0, 1))
                L.put(c0[0], c0[1], red)
                if bleeding[i]:
                    # hilo de sangre que baja por la mejilla
                    c1 = J('hd', 0.105, -0.03 - 0.05 * clamp(cut[i] / 80, 0, 1), sg * 0.055)
                    L.capsule(c0[0], c0[1], c1[0], c1[1], R(0.011), shade(red, 0.85))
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
