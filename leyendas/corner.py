"""La esquina entre rounds: consejos del entrenador, opciones y escena.
"""

import math
import random

from .config import (
    C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_HUD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE, CUT_DOCTOR,
    EYE_FULL, LIVER_FULL,
)
from .util import mix, shade, wrap
from .surface import Surface
from .damage import draw_doll, eye_swell
from .fighter_gfx import draw_fighter, fighter_pose, fighter_xf
from .people import CUTMAN_LOOK, TRAINER_LOOK, draw_person, person_pose, person_pt
from .arena import CROWD_SHIRT, CROWD_SKIN
from .controls import label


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
    'cut': "Quieto, no te muevas... vaselina, presión y el hierro frío. Ya, con eso aguanta.",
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
    cut = max(f.cut)
    rec = [('cut', max(f.eye) / EYE_FULL * 1.3 + cut / CUT_DOCTOR * 2.2 + (0.5 if any(f.bleeding) else 0)),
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
        if oid == 'cut' and cut > 0:
            d['title'] = "Cutman: ciérrame el corte"
            d['desc'] = "para la sangre y baja la hinchazón de los ojos"
        d['id'] = oid
        d['score'] = sc
        out.append(d)
    return out


def apply_corner(f, oid):
    if oid == 'cut':
        f.eye = [e * 0.45 for e in f.eye]
        f.face_dmg *= 0.75
        f.cut = [c * 0.55 for c in f.cut]
        f.bleeding = [False, False]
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
    for i, side in enumerate((-1, 1)):
        if f.bleeding[i]:
            obs.append(f"Te abrió la ceja {'izquierda' if side < 0 else 'derecha'}. Si sigue sangrando, "
                       "el médico para la pelea: cuida ese lado.")
        if o.cut[i] > 0:
            obs.append(f"¡Le abriste la ceja {'izquierda' if side < 0 else 'derecha'}! Pégale ahí, la sangre no lo deja ver.")
    if f.deducted:
        obs.append(f"¡Ya te quitaron {f.deducted} punto(s)! Pelea limpio o te descalifican.")
    elif f.fouls == 1:
        obs.append("Ya tienes una advertencia del réferi. Una falta más y te quitan un punto.")
    if o.deducted:
        obs.append("Le quitaron un punto: eso nos pone arriba en las tarjetas.")
    if f.health < 45 or f.max_stamina < 70:
        obs.append(f"Si te lastima, amárralo ({label('clinch')}) y respira. Pero no más de dos veces por round.")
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
