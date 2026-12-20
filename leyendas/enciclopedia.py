"""Enciclopedia de leyendas: la ficha de cada una, con datos reales que se desbloquean al vencerla.

Las victorias contra cada leyenda se guardan en estadisticas.json ('vencidos': {id: veces}).
"""

import random
import textwrap

from .config import C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_RED, C_WARN, C_WHITE
from .surface import Surface
from .data import BOXERS, BUILTIN_COUNT, STYLES, weight_name
from .fighter_gfx import draw_fighter
from .arena import menu_bg
from .fighter import DummyMatch, Fighter
from . import records

# años de carrera profesional y datos reales
LEGEND_INFO = {
    'ali': ("1960-1981", [
        "Campeón de peso completo tres veces (1964, 1974 y 1978).",
        "Oro olímpico en Roma 1960, cuando todavía se llamaba Cassius Clay.",
        "Se negó a ir a la guerra de Vietnam y perdió más de tres años de carrera."]),
    'tyson': ("1985-2005", [
        "El campeón de peso completo más joven de la historia: 20 años (1986).",
        "Unificó los cinturones del CMB, la AMB y la FIB.",
        "Ganó sus primeras 19 peleas por nocaut."]),
    'chavez': ("1980-2005", [
        "Llegó a 87-0 antes de su empate con Pernell Whitaker (1993).",
        "Campeón mundial en tres divisiones: superpluma, ligero y superligero.",
        "Más de 130,000 personas lo vieron contra Greg Haugen en el Estadio Azteca (1993)."]),
    'canelo': ("2005-hoy", [
        "Debutó como profesional a los 15 años.",
        "Primer campeón indiscutido de peso supermediano (2021).",
        "Campeón mundial en cuatro divisiones, de superwelter a semicompleto."]),
    'mayweather': ("1996-2017", [
        "Se retiró invicto: 50 peleas, 50 victorias.",
        "Medalla de bronce en los Juegos Olímpicos de Atlanta 1996.",
        "Campeón mundial en cinco divisiones."]),
    'pacquiao': ("1995-hoy", [
        "El único campeón mundial en ocho divisiones distintas.",
        "Empezó como peso mosca y llegó a ser campeón welter.",
        "Fue senador de Filipinas."]),
    'fury': ("2008-2024", [
        "Destronó a Klitschko en 2015 y se fue invicto a pelear contra la depresión.",
        "Regresó tras subir a más de 170 kg y recuperó el título.",
        "Se levantó del derribo de Wilder en el último round (2018)."]),
    'usyk': ("2013-hoy", [
        "Oro olímpico en Londres 2012.",
        "Campeón indiscutido de peso crucero y de peso completo.",
        "Venció dos veces a Tyson Fury (2024)."]),
    'marquez': ("1993-2014", [
        "Peleó cuatro veces contra Pacquiao: un empate, dos derrotas cerradas y un nocaut.",
        "Su nocaut a Pacquiao (2012) fue la pelea del año.",
        "Campeón mundial en cuatro divisiones."]),
    'leonard': ("1977-1997", [
        "Oro olímpico en Montreal 1976.",
        "Campeón mundial en cinco divisiones.",
        "Parte de «Los Cuatro Fantásticos» con Durán, Hagler y Hearns."]),
    'duran': ("1968-2001", [
        "Peleó profesionalmente en cinco décadas distintas.",
        "Le quitó el invicto a Leonard en Montreal (1980) y perdió la revancha del «No más».",
        "Campeón mundial en cuatro divisiones."]),
    'hagler': ("1973-1987", [
        "Campeón indiscutido de peso mediano de 1980 a 1987.",
        "Cambió legalmente su nombre a «Marvelous Marvin Hagler».",
        "Su guerra de tres rounds contra Thomas Hearns (1985) es leyenda."]),
    'frazier': ("1965-1981", [
        "Oro olímpico en Tokio 1964.",
        "Le dio a Muhammad Ali su primera derrota profesional (1971).",
        "Su gancho de izquierda es uno de los más temidos de la historia."]),
    'foreman': ("1969-1997", [
        "Oro olímpico en México 1968.",
        "Recuperó el título a los 45 años (1994): el campeón de peso completo más viejo.",
        "Se retiró diez años y volvió para hacer historia."]),
    'holyfield': ("1984-2011", [
        "El único campeón de peso completo cuatro veces.",
        "Antes fue campeón indiscutido de peso crucero.",
        "Le ganó dos veces a Mike Tyson."]),
    'lewis': ("1989-2003", [
        "Oro olímpico en Seúl 1988, peleando por Canadá.",
        "Vengó sus dos únicas derrotas en las revanchas.",
        "Se retiró siendo campeón de peso completo."]),
    'de_la_hoya': ("1992-2008", [
        "Oro olímpico en Barcelona 1992.",
        "Campeón mundial en seis divisiones.",
        "Fundó la promotora Golden Boy Promotions."]),
    'morales': ("1993-2012", [
        "Primer mexicano campeón mundial en cuatro divisiones.",
        "Su trilogía con Marco Antonio Barrera es de las más grandes rivalidades.",
        "Le ganó a Manny Pacquiao por decisión en 2005."]),
    'ggg': ("2006-2023", [
        "Medalla de plata en los Juegos Olímpicos de Atenas 2004.",
        "Encadenó 23 victorias seguidas por nocaut.",
        "Reinó durante años como campeón de peso mediano."]),
    'inoue': ("2012-hoy", [
        "Campeón indiscutido en peso gallo y en supergallo.",
        "Campeón mundial en cuatro divisiones.",
        "Lo llaman «El Monstruo» por su poder en las dos manos."]),
    'sanchez': ("1975-1982", [
        "Ganó el título pluma del CMB a los 21 años.",
        "Venció a Danny López, Wilfredo Gómez y Azumah Nelson.",
        "Murió a los 23 años, en 1982, siendo campeón del mundo."]),
}


def beaten():
    return records.load_stats().get('vencidos', {})


class EncyclopediaScene:
    def __init__(self, app):
        self.app = app
        self.sel = 0
        self.t = 0.0
        self.bg = None
        self.wins = beaten()
        self.make_preview()

    def make_preview(self):
        b = BOXERS[self.sel]
        self.f = Fighter(b, 'red', 0, 1.5)
        self.f.lock_ang = 0.55
        self.f.guard_on = True
        self.dummy = Fighter(BOXERS[0], 'blue', 99, 1.5)
        self.show_t = 1.0

    def update(self, dt, inp):
        self.t += dt
        if inp.pressed('ctrl-c'):
            return 'quit'
        n = BUILTIN_COUNT
        if inp.pressed('w', 'up', 'a', 'left'):
            self.sel = (self.sel - 1) % n
            self.make_preview()
        if inp.pressed('s', 'down', 'd', 'right'):
            self.sel = (self.sel + 1) % n
            self.make_preview()
        if inp.pressed('esc', 'q', 'backspace', 'enter'):
            return 'menu'
        f = self.f
        f.stamina = 100.0
        f.update(dt, self.dummy, DummyMatch())
        self.show_t -= dt
        if self.show_t <= 0 and f.state == 'idle':
            self.show_t = random.uniform(1.5, 3.0)
            f.guard_on = False
            f.request_punch(random.choice(['jab', 'cross', 'hook', 'upper', 'body']))
            f.queued = random.choice(['cross', 'hook', None])
            f.queued_t = 1.0
        elif f.state == 'idle' and not f.queued:
            f.guard_on = True
        return None

    def render(self, fr):
        cols, rows = fr.cols, fr.rows
        W, H = cols, rows * 2
        if self.bg is None or self.bg.w != W or self.bg.h != H:
            self.bg = menu_bg(W, H)
        cv = Surface(W, H, 0)
        cv.px = self.bg.px[:]
        lw = 30
        fx = lw + 2 + int((cols - lw - 2) * 0.18)
        feet = H - 6
        ppm = max(6.0, (feet - 10) / 2.4)
        cv.tint_ellipse(fx, feet, 1.0 * ppm, 0.2 * ppm, toward=0xFFF2C0, t=0.18)
        draw_fighter(cv, self.f, fx, feet, ppm)
        fr.blit(cv, 0, 0)
        # lista
        n_beaten = sum(1 for b in BOXERS[:BUILTIN_COUNT] if b.id in self.wins)
        fr.text(2, 1, " LEYENDAS ", C_GOLD, 0x000000, True)
        fr.text(13, 1, f"{n_beaten}/{BUILTIN_COUNT} vencidas", C_DIM, 0x000000)
        vis = rows - 5
        top = max(0, self.sel - vis + 1)
        for i, b in enumerate(BOXERS[top:min(BUILTIN_COUNT, top + vis)]):
            k = top + i
            sel = k == self.sel
            mark = "★" if b.id in self.wins else "·"
            line = f"{'»' if sel else ' '} {mark} {b.name}"
            col = C_GOLD if sel else (C_GOOD if b.id in self.wins else C_WHITE)
            fr.text(2, 3 + i, line[:lw].ljust(lw), col, C_PANEL, sel)
        # ficha
        b = BOXERS[self.sel]
        years, facts = LEGEND_INFO.get(b.id, ("", []))
        x0 = lw + 2 + int((cols - lw - 2) * 0.36)
        w = cols - x0 - 2
        y = 2
        fr.text(x0, y, b.name.upper(), C_RED, None, True)
        fr.text(x0, y + 1, f"«{b.nick}» · {b.country} · {years}"[:w], C_WHITE, None)
        fr.text(x0, y + 2, f"{weight_name(b)} · {STYLES[b.style]['label']} · {b.height:.2f} m"[:w], C_DIM, None)
        fr.text(x0, y + 3, f"Récord: {b.record or '—'}"[:w], C_GOLD, None, True)
        y += 5
        stats = [("Velocidad", b.speed), ("Potencia", b.power), ("Mentón", b.chin), ("Resistencia", b.stamina),
                 ("Defensa", b.defense)]
        for i, (lab, v) in enumerate(stats):
            fr.text(x0, y + i, f"{lab:<12}", C_DIM, None)
            c = 0x4CD964 if v >= 9 else (0xF5C542 if v >= 7 else 0xFF8C42)
            fr.text(x0 + 12, y + i, '█' * v, c, None)
            fr.text(x0 + 12 + v, y + i, '░' * (10 - v), 0x3A3A4A, None)
        y += 6
        for l in textwrap.wrap(b.desc, max(10, w)):
            fr.text(x0, y, l, 0xC8C8D8, None)
            y += 1
        y += 1
        wins = self.wins.get(b.id, 0)
        if wins:
            fr.text(x0, y, f"HISTORIA  (lo venciste {wins} {'vez' if wins == 1 else 'veces'})", C_GOLD, None, True)
            y += 1
            for fact in facts:
                for j, l in enumerate(textwrap.wrap(fact, max(10, w - 2))):
                    fr.text(x0, y, ("• " if j == 0 else "  ") + l, C_INFO, None)
                    y += 1
        else:
            fr.text(x0, y, "HISTORIA BLOQUEADA", C_DIM, None, True)
            for j, l in enumerate(textwrap.wrap(f"Vence a {b.short} en cualquier modo para conocer su historia.",
                                                max(10, w))):
                fr.text(x0, y + 1 + j, l, C_WARN, None)
        hint = "W/S elegir · ESC menú"
        fr.text(cols // 2 - len(hint) // 2, rows - 1, hint, C_DIM, 0x000000)

