"""Dibujo de la pelea: ring, boxeadores, HUD, paneles y repetición en cámara lenta.
"""

import math
import random
import time
import types

from .config import (
    C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_HUD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE, DEPTH_K, HUD_BOT,
    HUD_TOP,
)
from .util import clamp, mix, shade
from .font import big_text, big_text_width
from .surface import Surface
from .data import FOOTWORK, SPAR_MODES, weight_name
from .controls import label, label_key, vs_help
from .damage import draw_doll
from .fighter_gfx import draw_fighter, draw_xray
from .people import REF_LOOK, draw_person, person_pose


class MatchView:
    """Dibujo de la pelea: escena, HUD, paneles y repetición. Se mezcla en Match."""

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
        arena.draw_crowd(cv, self.crowd, time.monotonic())
        # flashes de cámaras en el público
        if random.random() < 0.5 + 0.5 * self.crowd:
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
        if getattr(self, 'slowmo', 0) > 0:
            self.slowmo_fx(cv)
        fr.blit(cv, HUD_TOP, off)
        self.draw_hud(fr)
        for text, x, y, col, life in self.floats:
            r = HUD_TOP + int(y / 2)
            c = int(x - len(text) / 2)
            if HUD_TOP <= r < rows - HUD_BOT:
                fr.text(c, r, text, col, None, True)
        dr = HUD_TOP + getattr(self, 'doll_rows', 12)
        if dr < rows - HUD_BOT:
            me = "J1" if self.versus else ("TÚ" if not self.demo else self.p.short[:8])
            fr.text(2, dr, me, C_RED, None, True)
            lab = ("J2 " if self.versus else "") + self.c.short[:10]
            fr.text(cols - len(lab) - 2, dr, lab, C_BLUE, None, True)
            for f, right in ((self.p, False), (self.c, True)):
                for i, (txt, col) in enumerate(self.side_status(f)):
                    if dr + 1 + i < rows - HUD_BOT:
                        fr.text(cols - len(txt) - 2 if right else 2, dr + 1 + i, txt, col, None, True)
        self.draw_narrator(fr)
        self.draw_analyst(fr)
        if self.training and self.drill and self.drill.visible:
            self.drill.draw(fr, self)
        elif self.training:
            self.draw_training_panel(fr)
        self.draw_bottom(fr)
        if self.phase == 'intro' and self.round == 1:
            if getattr(self, 'announce', False):
                self.draw_announcer(fr)
            elif self.pt < 2.6:
                self.draw_intro_panel(fr)
        if self.phase == 'kd' and self.kd:
            self.draw_kd_panel(fr)
        if self.phase == 'over' and self.result:
            if self.show_cards and self.round_hist:
                self.draw_cards_panel(fr)
            else:
                self.draw_over_panel(fr)
        if self.paused:
            self.draw_pause_panel(fr)

    def slowmo_fx(self, cv):
        """Cámara lenta: colores lavados y franjas de cine que entran y salen."""
        from .match import SLOWMO
        left = self.slowmo
        k = clamp(min((SLOWMO - left) / 0.15, left / 0.3), 0.0, 1.0)
        px = cv.px
        a = 0.45 * k
        for i, c in enumerate(px):
            r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
            y = (r * 3 + g * 6 + b) // 10
            px[i] = mix(c, (y << 16) | (y << 8) | max(0, y - 18), a)
        bar = int(cv.h * 0.09 * k)
        if bar > 0:
            cv.rect(0, 0, cv.w, bar, 0x000000)
            cv.rect(0, cv.h - bar, cv.w, cv.h, 0x000000)

    def side_status(self, f):
        """Líneas cortas bajo la silueta: segundo aire, faltas y amarres."""
        out = []
        blink = int(time.monotonic() * 3) % 2 == 0
        if f.sw_t > 0:
            out.append(("¡2º AIRE!", C_GOLD))
        elif self.sw_available(f) and self.is_human(f):
            out.append((f"2º AIRE [{label('wind')}]" if blink else "", C_GOLD))
        if any(f.bleeding):
            out.append(("SANGRA", 0xE0182A))
        if f.fouls:
            ded = f"  -{f.deducted}" if f.deducted else ""
            out.append((f"Faltas {f.fouls}{ded}", C_BAD if f.deducted else C_WARN))
        if f.clinches_round and self.rules_fouls and not self.training:
            out.append((f"Amarres {f.clinches_round}/2", C_WARN if f.clinches_round >= 2 else C_DIM))
        return [o for o in out if o[0]]

    def draw_narrator(self, fr):
        n = self.narr
        if not n.enabled or n.t <= 0 or not n.line:
            return
        maxw = max(20, fr.cols - 48)
        line = n.line if len(n.line) <= maxw else n.line[:maxw - 1] + "…"
        txt = f" “{line}” "
        col = 0xFFE9A8 if n.t > 0.6 else 0xA89A70
        fr.text(fr.cols // 2 - len(txt) // 2, HUD_TOP, txt, col, 0x1A1424, n.prio >= 3)

    def draw_analyst(self, fr):
        a = getattr(self, 'analyst', None)
        if not a or a.line_t <= 0 or not a.line or self.phase not in ('fight', 'kd', 'foul'):
            return
        maxw = max(30, fr.cols - 40)
        txt = f" ANÁLISIS ▸ {a.line} "
        lines = [txt]
        if len(txt) > maxw:
            cut = txt.rfind(' ', 0, maxw)
            lines = [txt[:cut] + " ", "  " + txt[cut + 1:]]
        col = (0x9EF0C0 if a.good else 0x9ED8FF) if a.line_t > 1.0 else 0x6A8A9A
        for i, l in enumerate(lines):
            fr.text(fr.cols // 2 - len(lines[0]) // 2, HUD_TOP + 1 + i, l[:fr.cols], col, 0x0E1A22, i == 0)

    def draw_training_panel(self, fr):
        p, c = self.p, self.c
        rows = fr.rows
        lines = []
        cells = []
        for k in ('jab', 'cross', 'hook', 'upper', 'body', 'bjab', 'bcross', 'bupper'):
            ok = p.in_reach(c, k, 0.0, 0.15 * p.angle())
            cells.append((f"{label(k)}{'✓' if ok else '·'}", C_GOOD if ok else C_DIM))
        lines.append(('ALCANCE ', C_INFO, cells))
        if p.counter_t > 0:
            lines.append((f"¡VENTANA DE CONTRA! {p.counter_t:.1f} s", C_GOLD, None))
        else:
            lines.append((f"Contra: esquiva ({label('slip')}) o hazlo fallar con los pies", C_DIM, None))
        lh = self.last_hit
        if lh:
            tags = f"  ({', '.join(lh['tags'])})" if lh['tags'] else ""
            lines.append((f"Último: {lh['name']} -{lh['dmg']:.1f}{tags}", C_WHITE, None))
        tot = sum(d for _, d in self.train_dmg)
        racha = self.combo[1] if self.combo[0] is p and self.combo[2] > 0 else 0
        lines.append((f"Daño en 10 s: {tot:.0f}   ·   Racha: {racha}   ·   Aire: {int(p.stamina)}", C_WHITE, None))
        name, desc = SPAR_MODES[self.spar_mode]
        lines.append((f"Modo {self.spar_mode + 1}: {name} — 1/2/3 cambia", C_INFO, None))
        w = min(fr.cols - 4, max(len(t) + (sum(len(x) + 1 for x, _ in cl) if cl else 0) for t, _, cl in lines) + 4)
        y0 = rows - HUD_BOT - len(lines) - 2
        for i in range(len(lines) + 2):
            fr.text(2, y0 + i, ' ' * w, C_WHITE, C_PANEL)
        for i, (t, col, cl) in enumerate(lines):
            fr.text(4, y0 + 1 + i, t, col, C_PANEL, cl is not None)
            if cl:
                x = 4 + len(t)
                for txt, cc in cl:
                    fr.text(x, y0 + 1 + i, txt, cc, C_PANEL, True)
                    x += len(txt) + 1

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
        if self.training:
            center = f"ENTRENAMIENTO   {t // 60}:{t % 60:02d}"
        else:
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
        if self.versus:
            dif = "2 JUGADORES"
        if self.training:
            dif = f"Modo {self.spar_mode + 1}: {SPAR_MODES[self.spar_mode][0]}"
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
        L = label
        if self.demo:
            help_ = f"MODO DEMO  ·  {L('pause')} pausa  ·  Q (en pausa) salir al menú"
        elif self.versus:
            page = int(time.monotonic() / 5) % 3
            help_ = f"J1: {vs_help(0)[page]}   ·   J2: {vs_help(1)[page]}"
            if len(help_) > cols - 2:
                who = int(time.monotonic() / 2.5) % 2
                help_ = f"J{who + 1}: {vs_help(who)[page]}   ·   {L('pause')}/ESC pausa"
        else:
            g = f"{L('guard')} guardia ({'mantener' if self.app.inp.kitty else 'on/off'})"
            page = int(time.monotonic() / 5) % 3
            if page == 0:
                help_ = (f"{L('left')}/{L('right')}/{L('up')}/{L('down')} moverse · {L('jab')} jab · "
                         f"{L('cross')} recto · {L('hook')} gancho · {L('upper')} uppercut · {L('slip')} esquiva · "
                         f"{g} · {L('pause')} pausa")
            elif page == 1:
                help_ = (f"AL CUERPO: {L('body')} gancho · {L('bjab')} jab · {L('bcross')} recto · "
                         f"{L('bupper')} uppercut   ·   {L('clinch')} amarre · {L('wind')} segundo aire")
            else:
                help_ = (f"PIES: {L('pivot')} pivote (+dirección) · {L('dpivot')} pivote dinámico · "
                         f"{L('feint')} finta · {L('stepin')} entrada · {L('stepback')} salida  "
                         f"→ pega desde el costado ({L('pause')} = ayuda)")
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
        gap = getattr(self, 'wgap', 0)
        x0, y0, w = self.panel(fr, 80 if gap else 64, 10 if gap else 9, HUD_TOP + 1)
        self.ctext(fr, y0 + 1, (self.title or "¡ESTA NOCHE, PELEA ESTELAR!").upper(), C_GOLD, True)
        self.ctext(fr, y0 + 3, f"En la esquina roja: {p.prof.name}  «{p.prof.nick}»", C_RED, True)
        self.ctext(fr, y0 + 4, f"({p.prof.country} · {weight_name(p.prof).lower()})", C_DIM)
        self.ctext(fr, y0 + 5, f"En la esquina azul: {c.prof.name}  «{c.prof.nick}»", C_BLUE, True)
        self.ctext(fr, y0 + 6, f"({c.prof.country} · {weight_name(c.prof).lower()})  ·  {self.rounds} rounds", C_DIM)
        if gap:
            self.ctext(fr, y0 + 7, self.weight_note()[:w - 4], C_WARN)
        self.ctext(fr, y0 + (8 if gap else 7), "[ENTER] saltar", C_DIM)

    def draw_announcer(self, fr):
        txt = self.ann_text
        if not txt:
            return
        w = min(fr.cols - 4, max(60, len(txt) + 6))
        lines = []
        while txt:
            if len(txt) <= w - 6:
                lines.append(txt)
                break
            cut = txt.rfind(' ', 0, w - 6)
            cut = cut if cut > 0 else w - 6
            lines.append(txt[:cut])
            txt = txt[cut + 1:]
        y0 = fr.rows - HUD_BOT - len(lines) - 4
        x0, y0, w = self.panel(fr, w, len(lines) + 3, y0)
        fr.text(x0 + 2, y0, " EL ANUNCIADOR ", C_GOLD, C_PANEL, True)
        for i, l in enumerate(lines):
            self.ctext(fr, y0 + 1 + i, l, C_WHITE, True)
        self.ctext(fr, y0 + len(lines) + 1, "[ENTER] saltar la presentación", C_DIM)
        if self.ann_stage in (1, 2):
            f = self.p if self.ann_stage == 1 else self.c
            info = f"{f.prof.country} · {weight_name(f.prof).lower()} · {f.prof.height:.2f} m"
            rec = getattr(f.prof, 'record', None)
            if rec:
                info += f" · {rec}"
            fr.text(fr.cols // 2 - len(info) // 2, y0 - 1, info, C_RED if f is self.p else C_BLUE, None, True)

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
            km = self.keymap(f)
            ks = "/".join(label_key(km(a)) for a in ('jab', 'cross', 'hook', 'upper', 'body', 'slip') if km(a))
            who = (f"J{1 if f is self.p else 2}, " if self.versus else "")
            self.ctext_plain(fr, rows - HUD_BOT - 3, f"¡{who}LEVÁNTATE! Machaca {ks}", C_WARN, True)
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
            ("Faltas", str(rs_p['fouls']), str(ts_p['fouls']), str(rs_c['fouls']), str(ts_c['fouls'])),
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
        x0, y0, w = self.panel(fr, 70, 19, max(HUD_TOP + 7, fr.rows // 2 - 7))
        win = res['winner']
        if win is None:
            title = "¡EMPATE!"
            col = C_GOLD
        else:
            youwin = win is p and not self.demo and not self.versus
            title = f"GANADOR: {win.prof.name.upper()}" + ("  —  ¡GANASTE!" if youwin else "")
            if self.versus:
                title += f"  —  ¡GANA EL J{1 if win is p else 2}!"
            col = C_GOOD if youwin else (C_BAD if not (self.demo or self.versus) else C_GOLD)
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
        tc = "   [T] Tarjetas por round" if self.round_hist else ""
        if self.replay_clip():
            rp = "[V] Ver la repetición   " + (f"· {self.replay_note}" if self.replay_note
                                              else "[G] Guardar la repetición")
            self.ctext(fr, y0 + 16, rp, C_INFO)
        if self.career:
            self.ctext(fr, y0 + 17, "[ENTER] Continuar la carrera" + tc, C_GOOD, True)
        elif self.tourney:
            self.ctext(fr, y0 + 17, "[ENTER] Volver al torneo" + tc, C_GOOD, True)
        elif self.back:
            self.ctext(fr, y0 + 17, "[ENTER] Continuar" + tc, C_GOOD, True)
        else:
            self.ctext(fr, y0 + 17, "[R] Revancha   [M/ENTER] Menú   [Q] Salir" + tc, C_GOOD, True)

    def draw_cards_panel(self, fr):
        """Tarjetas de los tres jueces ronda por ronda, con golpes, derribos y descuentos."""
        p, c = self.p, self.c
        hist = self.round_hist
        cell = 7
        lab_w = 14
        fit = max(1, (min(fr.cols - 2, 120) - lab_w - 14) // cell)
        shown = hist[-fit:]
        first = len(hist) - len(shown) + 1
        w = lab_w + cell * len(shown) + 14
        h = 17
        x0, y0, w = self.panel(fr, max(w, 60), h, max(HUD_TOP + 2, fr.rows // 2 - h // 2))
        self.ctext(fr, y0 + 1, "TARJETAS ROUND POR ROUND  (rojo-azul)", C_GOLD, True)
        lx = x0 + 3
        cx0 = lx + lab_w
        tx = cx0 + cell * len(shown) + 2
        y = y0 + 3
        for i in range(len(shown)):
            fr.text(cx0 + i * cell, y, f"R{first + i}".center(cell - 1), C_DIM, C_PANEL, True)
        fr.text(tx, y, "TOTAL", C_DIM, C_PANEL, True)
        for j, name in enumerate(("Juez A", "Juez B", "Juez C")):
            yy = y + 1 + j
            fr.text(lx, yy, name, C_WHITE, C_PANEL)
            for i, rh in enumerate(shown):
                a, b = rh['cards'][j]
                col = C_RED if a > b else (C_BLUE if b > a else C_DIM)
                fr.text(cx0 + i * cell, yy, f"{a}-{b}".center(cell - 1), col, C_PANEL, True)
            ta = sum(r[0] for r in self.cards[j])
            tb = sum(r[1] for r in self.cards[j])
            fr.text(tx, yy, f"{ta}-{tb}", C_RED if ta > tb else (C_BLUE if tb > ta else C_WHITE), C_PANEL, True)
        y += 5
        rows_ = [("Conectes", lambda rh: f"{rh['p']['landed']}/{rh['c']['landed']}"),
                 ("De poder", lambda rh: f"{rh['p']['planded']}/{rh['c']['planded']}"),
                 ("Derribos", lambda rh: f"{rh['kd'][1]}/{rh['kd'][0]}"),
                 ("Descuentos", lambda rh: f"{rh['ded'][0]}/{rh['ded'][1]}")]
        for k, (name, fn) in enumerate(rows_):
            fr.text(lx, y + k, name, C_INFO, C_PANEL)
            for i, rh in enumerate(shown):
                fr.text(cx0 + i * cell, y + k, fn(rh).center(cell - 1), C_WHITE, C_PANEL)
        self.ctext(fr, y + 5, f"{p.short} (rojo) vs {c.short} (azul)  ·  derribos = los que cada uno dio", C_DIM)
        self.ctext(fr, y0 + h - 2, "[T] Volver al resumen", C_GOOD, True)

    def draw_pause_panel(self, fr):
        L = label
        lines = [
            f"{L('left')} / {L('right')} / {L('up')} / {L('down')}   moverse por todo el ring (también en diagonal)",
            "Siempre giras hacia el rival; si te pivotea, tardas en voltear",
            f"{L('jab')} jab   {L('cross')} recto   {L('hook')} gancho   {L('upper')} uppercut",
            f"AL CUERPO: {L('body')} gancho  {L('bjab')} jab  {L('bcross')} recto  {L('bupper')} uppercut",
            f"{L('slip')} esquiva: si esquivas, tu siguiente golpe es CONTRA",
            f"{L('guard')} guardia alta (bloquea golpes a la cabeza)",
            f"{L('clinch')} amarre: respiras hasta que el réferi los separa (más de 2 por round = falta)",
            f"{L('wind')} segundo aire: una vez por pelea, con la salud muy baja",
            "",
            "JUEGO DE PIES (se encadenan y potencian el golpe que sigue)",
            f"{L('pivot')} pivote: gira alrededor del rival (la dirección que mantengas",
            "  elige el lado; sin dirección, hacia el centro). Te zafa y abre ÁNGULO",
            f"{L('dpivot')} pivote dinámico: avanza girando. Ángulo doble",
            f"{L('feint')} finta: amaga el golpe; si muerde, tu golpe entra ABIERTO",
            f"{L('stepin')} entrada · {L('stepback')} salida (si te falla, contragolpe)",
            f"Ej.: {L('feint')} → {L('pivot')} → {L('hook')}   (finta, pivote y gancho por un lado)",
            "",
            "Ojo cerrado o sangre: no ves ese lado. En rojo, el médico para la pelea",
            "Faltas (golpe bajo, pegar en el break): advertencia, -1 punto, descalificación",
            "",
            f"[{L('pause')}/ESC] Continuar     [Q] Abandonar al menú",
        ]
        if self.training:
            lines.insert(-1, "ENTRENAMIENTO: 1 costal · 2 sparring defensivo · 3 sparring activo")
        if self.versus:
            lines = (["JUGADOR 1 (rojo)"] + vs_help(0) + ["", "JUGADOR 2 (azul)"] + vs_help(1) +
                     ["", "En una laptop, el J2 usa los números de arriba en vez del teclado numérico",
                      "Esquivar abre el contragolpe · más de 2 amarres por round es falta", "",
                      f"[{L('pause')}/ESC] Continuar     [Q] Abandonar al menú"])
        x0, y0, w = self.panel(fr, 84, len(lines) + 5)
        self.ctext(fr, y0 + 1, "PAUSA", C_GOLD, True)
        for i, l in enumerate(lines):
            col = C_GOOD if l.startswith('[') else (C_GOLD if l.startswith(('JUEGO', 'Ej.', 'ENTRENA', 'JUGADOR'))
                                                    else C_WHITE)
            self.ctext(fr, y0 + 3 + i, l, col, l.startswith(('[', 'JUEGO')))
