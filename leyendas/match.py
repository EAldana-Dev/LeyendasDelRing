"""La pelea: reglas, resolución de golpes, derribos, réferi, rounds y jueces.

También el amarre, los cortes y choques de cabeza, las faltas (advertencia,
punto menos y descalificación), el segundo aire y el modo entrenamiento.
El dibujo de la pelea (HUD y paneles) está en match_view.py.
"""

import collections
import math
import random

from .config import (
    C_BAD, C_BLUE, C_DIM, C_GOLD, C_GOOD, C_INFO, C_RED, C_WARN, C_WHITE, CUT_DOCTOR, DMG_SCALE, EYE_DOCTOR, LIVER_FULL,
    RING_D, RING_MIN, RING_W,
)
from .util import angdiff, clamp
from .data import DIFFICULTIES, FOOTWORK, PUNCHES, SPAR_MODES, STYLES, weight_class, weight_name
from .damage import blind, eye_swell
from .fighter_gfx import fighter_pose, fighter_xf
from .people import person_pose
from .fighter import Fighter
from .ai import AI
from .corner import apply_corner, Corner
from .planes import attack_mult, block_mult, defend_mult
from .controls import FOOT_ACTIONS, PUNCH_ACTIONS, VS_KEYS, key, label
from .narrator import Narrator
from .settings import opt
from .match_view import MatchView
from .analista import Analyst


SNAP_KEYS = ('x', 'z', 'ang', 'state', 'st', 'sdur', 'cur', 'phase', 'pt', 'durs', 'vis_R', 'guard_amt',
             'guard_on', 'stamina', 'anim', 'vx', 'vz', 'walk', 'hit_kind', 'fw', 'fw_th', 'face_dmg',
             'slip_side', 'reach', 'lost_t', 'clinch_role')


def snap_fighter(f):
    d = {k: getattr(f, k) for k in SNAP_KEYS}
    d['eye'] = list(f.eye)
    d['cut'] = list(f.cut)
    d['bleeding'] = list(f.bleeding)
    return d


INTRO_FULL = 12.6          # duración de la presentación del anunciador
SLOWMO = 1.6               # segundos reales de cámara lenta cuando alguien cae
SLOWMO_RATE = 0.28         # velocidad del juego durante la cámara lenta


FOUL_NAME = {'low': "golpe bajo", 'break': "pegar en el break", 'hold': "amarrar demasiado"}
PENALTY_BANNER = {'warning': ("ADVERTENCIA", C_WARN), 'deduct': ("-1 PUNTO", C_BAD),
                  'dq': ("DESCALIFICADO", C_RED)}


class Match(MatchView):
    def __init__(self, app, p_prof, c_prof, rounds, round_len, diff_idx, demo=False, career=False,
                 training=False, title=None, tourney=False, drill=None, back=None, versus=False):
        self.app = app
        self.versus = versus           # dos jugadores en el mismo teclado
        self.drill = drill             # sesión de gimnasio o registro de golpes (modo promesa)
        self.back = back               # escena a la que se vuelve al terminar (modo promesa)
        self.locked_t = 0.0
        self.announce = not training         # presentación del anunciador antes del primer round
        self.ann_stage = -1
        self.ann_text = ''
        self.demo = demo
        self.career = career
        self.tourney = tourney
        self.replay_note = ''          # "Repetición guardada", etc.
        self.training = training
        self.title = title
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
        self.c.dmg_mult = 1.0 if versus else dset['dmg']
        if versus:
            self.c.cpu = False
        # diferencia de peso: el más pesado pega más fuerte y aguanta más (hasta 3 categorías)
        self.wgap = 0 if training else max(-3, min(3, weight_class(p_prof) - weight_class(c_prof)))
        for f, g in ((self.p, self.wgap), (self.c, -self.wgap)):
            f.power_mult *= 1 + 0.06 * g
            f.chin_mult *= 1 - 0.04 * g
        self.ai_c = AI(self.c, self.p, dset)
        self.ai_p = AI(self.p, self.c, DIFFICULTIES[1][1]) if demo else None
        self.rounds = rounds
        self.round_len = round_len
        self.round = 1
        self.clock = float(round_len)
        self.phase = 'intro'
        self.pt = 0.0
        self.cards = [[], [], []]
        self.round_hist = []           # por round: tarjetas, estadísticas, descuentos y derribos
        self.deduct = {'p': 0, 'c': 0}  # puntos descontados en el round en curso
        self.kd = None
        self.foul = None               # falta o cabezazo en curso (la acción está detenida)
        self.clinch = None             # amarre en curso
        self.particles = []
        self.floats = []
        self.flashes = []
        self.msg_text = ''
        self.msg_col = C_WHITE
        self.msg_t = 0.0
        self.hitstop = 0.0
        self.slowmo = 0.0              # cámara lenta (segundos reales que le quedan)
        self.analyst = (Analyst(self) if opt('analista') and not (demo or training or versus) else None)
        self.shake = 0.0
        self.paused = False
        self.result = None
        self.banner = None
        self.arena = None
        self.advice = ''
        self.last_rs = None
        self.show_cards = False
        self.recorded = False
        self.narr = Narrator(enabled=bool(opt('narrador')))
        self.crowd = 0.0               # emoción del público (0..1)
        self.combo = [None, 0, 0.0]    # quién conecta seguido, cuántos y ventana restante
        self.said = set()              # avisos del narrador ya dichos en el round
        self.rules_fouls = bool(opt('faltas'))
        self.rules_blood = bool(opt('sangre'))
        # entrenamiento
        self.spar_mode = 0
        self.last_hit = None
        self.train_dmg = collections.deque()      # (tiempo, daño) para el daño de los últimos 10 s
        if training:
            self.c.dmg_mult = 0.5
            self.rounds = 1
            self.clock = 0.0
            self.phase = 'fight'
            self.set_spar_mode(drill.spar_mode if drill else 0)
            self.set_banner(drill.title if drill else "ENTRENAMIENTO", C_GOLD, 1.6)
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

    def other(self, f):
        return self.c if f is self.p else self.p

    def side_key(self, f):
        return 'p' if f is self.p else 'c'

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
        return f is self.p and not self.demo and not self.versus

    # ── presentación del anunciador (antes del primer round) ─────────────
    def announcer(self, dt):
        t = self.pt
        p, c = self.p, self.c
        stage = 0 if t < 2.0 else (1 if t < 5.5 else (2 if t < 9.0 else (3 if t < 11.0 else 4)))
        if stage != self.ann_stage:
            self.ann_stage = stage
            if stage == 0:
                what = (self.title or "la pelea estelar de la noche").upper()
                self.ann_text = (f"¡Señoras y señores! Bienvenidos a {what}: {self.rounds} rounds en "
                                 f"{weight_name(p.prof).lower()}")
                self.set_banner("¡SEÑORAS Y SEÑORES!", C_GOLD, 2.0)
                self.cheer(0.4)
            elif stage in (1, 2):
                f = p if stage == 1 else c
                self.ann_text = self.intro_line(f, stage == 1)
                self.set_banner(f.short, C_RED if stage == 1 else C_BLUE, 3.4)
                f.state = 'win'
                f.st = 0.0
                self.cheer(0.9)
            elif stage == 3:
                for f in (p, c):
                    f.state = 'idle'
                self.ann_text = "El réferi da las instrucciones: pelea limpia y protéjanse en todo momento"
                self.set_banner("CARA A CARA", C_WHITE, 1.8)
            else:
                self.ann_text = "¡Tóquense los guantes... y a sus esquinas!"
        if stage in (1, 2):
            f = p if stage == 1 else c
            if f.state != 'win' and t % 3.5 < 3.0:
                f.state = 'win'
        mid = RING_W / 2
        if stage == 3:                    # caminan al centro
            p.mx = 1 if p.x < mid - 0.42 else 0
            c.mx = -1 if c.x > mid + 0.42 else 0
        elif stage == 4:                  # y de regreso a su esquina
            p.mx = -1 if p.x > 1.55 else 0
            c.mx = 1 if c.x < RING_W - 1.55 else 0

    def intro_line(self, f, red):
        b = f.prof
        corner = "En la esquina roja" if red else "Y en la esquina azul"
        parts = [corner]
        if b.country:
            parts.append(f"desde {b.country}")
        rec = getattr(b, 'record', None)
        parts.append(f"con un récord de {rec}" if rec else "en su debut")
        nick = f"«{b.nick.upper()}» " if b.nick else ""
        return "... ".join(x.rstrip('.') for x in parts) + f"... ¡{b.name.upper()} {nick}!".replace(" !", "!")

    def weight_note(self):
        heavy, light = (self.p, self.c) if self.wgap > 0 else (self.c, self.p)
        n = abs(self.wgap)
        return (f"Diferencia de peso: {heavy.short} ({weight_name(heavy.prof).lower()}) le saca {n} categoría"
                f"{'s' if n > 1 else ''} a {light.short}: pega más fuerte y aguanta más")

    def keymap(self, f):
        """Función acción → tecla de quien controla a f."""
        if self.versus:
            return VS_KEYS[0 if f is self.p else 1].get
        return key

    def cheer(self, amount):
        """El público se emociona (derribos, rachas, golpes grandes)."""
        before = self.crowd
        self.crowd = clamp(self.crowd + amount, 0.0, 1.0)
        if amount >= 0.25 and self.crowd > 0.55 and before < 0.85:
            self.sfx('ovacion' if amount >= 0.9 else 'publico', 2.5)

    def sfx(self, name, min_gap=0.06):
        hook = getattr(self.app, 'sfx', None)
        if hook:
            hook(name, min_gap)

    def say(self, event, a=None, d=None, **kw):
        self.narr.say(event, a=a.short if a is not None else '', d=d.short if d is not None else '', **kw)

    def on_foot(self, f):
        """Empieza un movimiento de pies: polvo en los pies y el nombre flotando."""
        if self.drill and f is self.p:
            self.drill.event('foot', self, kind=f.fw)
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
        if self.narr.chance(0.6):
            self.say('feint', f, o)
        if self.is_human(f):
            self.msg(f"¡{o.short} mordió la finta! Golpea YA: va abierto", C_GOOD, 1.6)
        elif self.is_human(o):
            self.msg(f"Caíste en la finta de {f.short}... ¡cuidado!", C_BAD, 1.6)

    # ── combate ───────────────────────────────────────────────────────────
    def low_blow_chance(self, att, dfn):
        """Probabilidad de que un golpe al cuerpo caiga debajo del cinturón."""
        ch = 0.003
        if att.stamina < 25:
            ch += 0.012                # cansado, el golpe se cae
        if att.weak:
            ch += 0.008
        if att.cur == 'bupper':
            ch += 0.006
        if dfn.state == 'slip':
            ch += 0.010                # el rival se agachó encima del golpe
        if self.ai_controls(att):
            ch += STYLES[att.prof.style]['dirty'] * 0.06
            if att.fouls >= 2:
                ch *= 0.3              # ya le quitaron un punto: la CPU se cuida
        return ch

    def resolve(self, att, dfn):
        p = PUNCHES[att.cur]
        if dfn.state in ('down', 'rise', 'ko') or self.phase == 'foul':
            return
        player_att = att is self.p and not self.demo
        dist = math.hypot(dfn.x - att.x, dfn.z - att.z)
        head = p['target'] == 'head'
        cost = p['cost'] * att.cost_mult
        bonus = att.pbonus if (att.pbonus and att.bonus_t > 0) else None
        angle = bonus['angle'] if bonus else 0
        on_break = self.break_t > 0
        # flanco: qué tan de lado (o de espaldas) quedó el defensor respecto al atacante
        flank = dfn.aim_off(att)
        if dist > att.max_range(att.cur) or att.aim_off(dfn) > p['cone'] + 0.15 * angle:
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            if dfn.state == 'foot' and dfn.fw in ('stepback', 'pivot', 'dpivot') and dist < 1.8:
                # lo hiciste fallar con los pies: ventana de contragolpe
                dfn.counter_t = 0.75
                hx, hy = self.point(dfn, 'head')
                self.float_text("¡FALLÓ!", hx, hy - 10, C_INFO)
                self.note('whiff', att, dfn)
                if self.drill and dfn is self.p:
                    self.drill.event('whiff', self)
                if self.is_human(dfn):
                    self.msg("¡Lo hiciste fallar con los pies! Contragolpea YA", C_GOOD, 1.6)
                return
            self.note('miss', att, dfn)
            if player_att and p['power']:
                self.msg(f"{p['name']} al aire... fallar cansa", C_DIM, 1.2)
            return
        if head and dfn.state == 'slip' and 0.03 <= dfn.st <= dfn.sdur * 0.85:
            dfn.counter_t = 0.75
            att.stamina = max(0.0, att.stamina - cost * 0.5)
            hx, hy = self.point(dfn, 'head')
            self.float_text("ESQUIVA", hx, hy - 6, C_INFO)
            if self.narr.chance(0.35):
                self.say('slip', dfn, att)
            self.note('slip', att, dfn)
            if self.drill and dfn is self.p:
                self.drill.event('slip', self)
            if dfn is self.p and not self.demo:
                self.msg("¡ESQUIVA! Contragolpea YA (bonus de daño)", C_GOOD, 1.6)
            else:
                self.msg(f"{dfn.short} esquiva el {p['name'].lower()}", C_INFO, 1.4)
            return
        if dfn.state == 'clinch':
            return                      # amarrados no hay golpe limpio
        # golpe bajo: cuenta como falta, no como golpe
        if not head and self.rules_fouls and random.random() < self.low_blow_chance(att, dfn):
            hx, hy = self.point(dfn, 'body')
            self.float_text("¡BAJO!", hx, hy - 4, C_WARN)
            self.commit_foul(att, dfn, 'low')
            return
        dmg = p['dmg'] * DMG_SCALE * att.power_mult * att.dmg_mult * dfn.chin_mult * att.fatigue()
        skill = getattr(att.prof, 'skill', None)
        if skill is not None:
            dmg *= 0.80 + 0.065 * skill.get(att.cur, 0.0)     # técnica del golpe (modo promesa)
        if att.weak:
            dmg *= 0.6
        counter = dfn.state == 'punch' and dfn.phase in ('startup', 'active')
        if att.counter_t > 0:
            counter = True
            att.counter_t = 0.0
        if counter:
            dmg *= 1.75 if 'counter' in att.mods else 1.45
        dmg *= attack_mult(self, att, dfn, att.cur, head, bonus) * defend_mult(dfn, head)
        if att.sw_t > 0:
            dmg *= 1.12                               # segundo aire: pega con todo
        if dfn.sw_t > 0:
            dmg *= 0.90                               # ... y la adrenalina aguanta
        dmg *= (1.0, 1.10, 1.20)[dfn.ropes]          # contra las cuerdas no hay a dónde ceder
        hs = dfn.hit_side(att, att.cur)
        sw = blind(dfn, hs)
        if head and sw > 0:
            dmg *= 1 + 0.35 * sw                      # golpe que no ve venir
            if 'eye' in att.mods:
                dmg *= 1.15
        if dfn.state in ('stagger', 'hurt'):
            dmg *= 1.15
        if bonus:
            dmg *= bonus['mult']
        side = flank > 0.55          # le pegas por el costado: no te ve venir
        if side:
            dmg *= 1 + 0.45 * clamp((flank - 0.55) / 0.9, 0, 1) + 0.10
        guarding = dfn.is_guarding()
        through = False
        blind_hit = head and sw > 0.5 and random.random() < sw * 0.6
        if head and guarding and (side or blind_hit or (bonus and (bonus['open'] or angle >= 2 or (angle == 1 and random.random() < 0.5)))):
            through = True          # entra por un lado de la guardia
            dmg *= 0.85
        if head and guarding and not through:
            def_k = (1.25 - 0.05 * dfn.prof.defense) * block_mult(dfn)
            dfn.health = max(0.5, dfn.health - dmg * 0.10 * def_k)
            dfn.stamina = max(0.0, dfn.stamina - dmg * 0.55 * def_k)
            dfn.state = 'block'
            dfn.st = 0.0
            dfn.sdur = 0.14
            dfn.kb = 0.5
            att.add('blocked')
            self.note('block', att, dfn)
            hx, hy = self.point(dfn, 'head')
            self.sparks(hx, hy, 4, [0xBFD7FF, 0xFFFFFF], 30)
            self.hitstop = 0.02
            self.sfx('bloqueo')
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
        ei = 0 if hs < 0 else 1
        if head:
            dfn.health -= dmg
            dfn.cap -= dmg * 0.28
            dfn.face_dmg += dmg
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
        self.sfx('golpe_fuerte' if dmg > 9 else ('golpe' if head else 'cuerpo'))
        if dmg > 9:
            self.shake = 0.16
        hx, hy = self.point(dfn, 'head' if head else 'body')
        self.sparks(hx, hy, int(5 + dmg * 0.8), [0xFFFFFF, 0xFFF1A8, 0xFFC94A], 45 + dmg * 3)
        if head and dmg > 8:
            self.sparks(hx, hy, 5, [0xCFE8FF, 0xA8D4FF], 35)
        if head and dfn.bleeding[ei]:
            self.sparks(hx, hy, int(3 + dmg * 0.4), [0xC8102E, 0x8A0A14, 0xE0182A], 30)
        good = att is self.p
        col = C_GOOD if good else C_BAD
        self.float_text(f"-{int(round(dmg))}", hx, hy - 4, col)
        self.cheer(dmg / 30)
        # rachas de golpes
        cb = self.combo
        if cb[0] is att and cb[2] > 0:
            cb[1] += 1
        else:
            cb[0], cb[1] = att, 1
        cb[2] = 1.3
        if cb[1] in (3, 5, 8):
            self.say('combo', att, dfn, n=cb[1])
            self.cheer(0.25)
        if (self.training or self.drill) and att is self.p:
            tags = []
            if counter:
                tags.append("CONTRA")
            if side:
                tags.append("DE LADO")
            if bonus:
                tags += bonus['tags']
            if through:
                tags.append("ATRAVESÓ LA GUARDIA")
            self.last_hit = dict(name=p['name'], dmg=dmg, tags=tags)
            self.train_dmg.append((self.clock, dmg))
            if self.drill:
                self.drill.event('land', self, kind=att.cur, dmg=dmg, tags=tags)
        if self.drill and dfn is self.p:
            self.drill.event('hit_taken', self, dmg=dmg)
        self.note('land', att, dfn, head=head, counter=counter, guard=guarding)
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
            if angle and self.narr.chance(0.5):
                self.say('angle', att, dfn)
        elif counter and p['power']:
            self.msg(f"¡CONTRAGOLPE! {att.short} conecta un {p['name'].lower()} tremendo", col)
            self.say('counter', att, dfn)
        elif side and self.is_human(att):
            self.msg(f"¡Lo agarraste de costado! {p['name']} sin que lo viera venir", col, 1.8)
        elif side and self.is_human(dfn):
            self.msg("¡Te sacó de ángulo! Gira hacia él antes de soltar las manos", col, 1.8)
        elif p['power'] and dmg >= 9:
            self.msg(f"¡{att.short} conecta un {p['name'].lower()} limpio!", col)
            if self.narr.chance(0.6):
                self.say('big', att, dfn, p=p['name'].lower())
        elif doubled:
            self.float_text("¡AL HÍGADO!", hx, hy - 10, C_GOLD)
            self.msg(f"¡Gancho al hígado! {dfn.short} se dobla de dolor", col, 2.0)
            self.say('liver', att, dfn)
            self.cheer(0.3)
        elif not head:
            self.msg(f"{att.short} trabaja al cuerpo — le roba el aire", col, 1.6)
            if self.narr.chance(0.12):
                self.say('body', att, dfn)
        if dfn.health < 30 and not dfn.hurt_flag and dfn.health > 0:
            dfn.hurt_flag = True
            self.say('hurt', att, dfn)
            self.cheer(0.4)
        if head:
            if self.rules_blood:
                self.check_cut(att, dfn, hs, dmg, hx, hy)
                if self.phase == 'over':
                    return
            self.check_eye(att, dfn, hs, hx, hy)
            if self.phase == 'over':
                return
        if dfn.health <= 0:
            if self.training:
                self.training_recover(dfn)
            else:
                self.start_kd(dfn, att)
        elif counter and p['power'] and dmg >= 11 and dfn.health < 35 and random.random() < 0.3 and not self.training:
            self.start_kd(dfn, att)
        if on_break and self.rules_fouls and self.phase == 'fight':
            self.commit_foul(att, dfn, 'break')

    def check_cut(self, att, dfn, hs, dmg, hx, hy):
        """Los golpes fuertes abren cortes en la ceja; un corte abierto sangra y empeora."""
        i = 0 if hs < 0 else 1
        # un corte abierto empeora con cualquier golpe a la cabeza, caiga del lado que caiga
        for k in (i, 1 - i):
            if dfn.cut[k] <= 0 or dmg < 4:
                continue
            if not dfn.bleeding[k] and (k == i or dmg >= 8):
                dfn.bleeding[k] = True
                self.float_text("¡SE REABRE!", hx, hy - 16, C_BAD)
                if self.is_human(dfn):
                    lado = "izquierda" if k == 0 else "derecha"
                    self.msg(f"¡Se te reabrió el corte de la ceja {lado}!", C_BAD, 2.2)
            dfn.cut[k] += dmg * 0.55 * (1.0 if dfn.bleeding[k] else 0.5)
        free = [k for k in (0, 1) if dfn.cut[k] <= 0]
        if free and dmg >= (7 if PUNCHES[att.cur]['power'] else 4.5):
            # el jab corta menos que los golpes de poder, pero se tira mucho
            if PUNCHES[att.cur]['power']:
                chance = 0.012 + 0.004 * (dmg - 7)
            else:
                chance = 0.007 + 0.003 * (dmg - 4.5)
            chance += 0.08 * eye_swell(dfn, hs)
            if random.random() < chance:
                k = random.choice(free)            # dónde se abre la piel es azar: cualquiera de las dos cejas
                lado = "izquierda" if k == 0 else "derecha"
                dfn.cut[k] = 18 + dmg * 1.5
                dfn.bleeding[k] = True
                dfn.cut_src[k] = 'punch'
                self.float_text("¡CORTE!", hx, hy - 16, C_RED)
                self.say('cut', att, dfn)
                self.cheer(0.5)
                if self.is_human(att):
                    self.msg(f"¡Le abriste la ceja {lado}! Por ese lado la sangre no lo deja ver", C_GOOD, 2.6)
                elif self.is_human(dfn):
                    self.msg(f"¡Te abrió la ceja {lado}! Cuida ese lado o el médico para la pelea", C_BAD, 2.6)
        for k in (0, 1):
            if dfn.cut[k] >= CUT_DOCTOR:
                self.doctor_cut(dfn, att, k)
                return

    def doctor_cut(self, f, o, i):
        """El médico para la pelea por un corte."""
        if self.training:
            f.cut[i] = 30.0
            return
        lado = "izquierda" if i == 0 else "derecha"
        if f.cut_src[i] == 'headbutt':
            if self.round < 4:
                self.say('tech_draw')
                self.finish('Empate técnico (corte por cabezazo)', None, None)
            else:
                self.say('tech')
                self.score_round()
                self.decision(technical=True)
            return
        self.say('doctor', o, f)
        self.finish(f'TKO (el médico detiene: corte en la ceja {lado})', o, f)

    def headbutt(self):
        """Choque de cabezas accidental: corta a uno (o a los dos) y el réferi detiene la acción."""
        p, c = self.p, self.c
        victims = [p, c] if random.random() < 0.2 else [random.choice((p, c))]
        for f in (p, c):
            f.health = max(1.0, f.health - 3.0)
        for f in victims:
            i = random.randrange(2)
            if f.cut[i] <= 0:
                f.cut_src[i] = 'headbutt'
            f.cut[i] = max(f.cut[i], 0) + random.uniform(25, 40)
            f.bleeding[i] = True
            hx, hy = self.point(f, 'head')
            self.sparks(hx, hy, 8, [0xC8102E, 0x8A0A14, 0xFFFFFF], 30)
        self.say('headbutt')
        self.cheer(0.3)
        self.shake = 0.2
        names = " y ".join(f.short for f in victims)
        self.msg(f"¡Choque de cabezas accidental! Corte para {names}", C_WARN, 2.6)
        self.start_foul(None, None, 'headbutt', None, 2.4)

    def check_eye(self, att, dfn, hs, hx, hy):
        ei = 0 if hs < 0 else 1
        lado = "izquierdo" if hs < 0 else "derecho"
        if dfn.eye[ei] >= EYE_DOCTOR:
            if self.training:
                dfn.eye[ei] = EYE_DOCTOR * 0.5
                return
            self.float_text("¡MÉDICO!", hx, hy - 16, C_WARN)
            self.say('doctor', att, dfn)
            self.finish(f'TKO (el médico detiene: ojo {lado} cerrado)', att, dfn)
            return
        if eye_swell(dfn, hs) > 0.5 and not dfn.eye_warned[ei]:
            dfn.eye_warned[ei] = True
            self.float_text("¡OJO CERRÁNDOSE!", hx, hy - 16, C_WARN)
            self.say('eye', att, dfn)
            if self.is_human(att):
                self.msg(f"¡Se le está cerrando el ojo {lado}! Pivotea hacia ese lado: no te ve venir", C_GOOD, 3.0)
            elif self.is_human(dfn):
                self.msg(f"¡Tu ojo {lado} se está cerrando! Cuida ese lado o te van a parar la pelea", C_BAD, 3.0)
            else:
                self.msg(f"¡El ojo {lado} de {dfn.short} se está cerrando!", C_WARN, 2.5)

    def training_recover(self, f):
        """En el entrenamiento nadie cae: se recupera y sigue."""
        f.health = f.cap = 100.0
        f.stamina = f.max_stamina = 100.0
        f.eye = [0.0, 0.0]
        f.cut = [0.0, 0.0]
        f.bleeding = [False, False]
        f.face_dmg = f.body_dmg = f.liver = f.ribs = 0.0
        f.state = 'stagger'
        f.st = 0.0
        f.sdur = 0.8
        hx, hy = self.point(f, 'head')
        self.float_text("¡SE RECUPERA!", hx, hy - 12, C_INFO)
        if f is self.c:
            self.msg("¡Lo habrías tumbado! En el entrenamiento se recupera y sigue", C_GOOD, 2.2)

    # ── derribos ──────────────────────────────────────────────────────────
    def start_kd(self, f, o):
        if opt('camara_lenta') and not self.training:
            self.slowmo = SLOWMO
        self.end_clinch(silent=True)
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
        self.sfx('lona', 0.3)
        self.hitstop = 0.12
        self.cheer(1.0)
        self.say('kd2' if f.kd_total >= 2 else 'kd', o, f)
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
                km = self.keymap(f)
                for kk in [km(a) for a in PUNCH_ACTIONS + ('slip', 'guard')]:
                    if kk and inp.pressed(kk):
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
        self.say('rise', d=f)
        self.cheer(0.6)
        self.msg(f"¡{f.short} SE LEVANTA!", C_WARN, 2.0)

    # ── amarre ────────────────────────────────────────────────────────────
    def try_clinch(self, f):
        """f intenta amarrar: si lo logra, respira mientras el réferi no los separe."""
        o = self.other(f)
        if self.phase != 'fight' or self.clinch or f.clinch_cd > 0:
            return False
        if f.state not in ('idle', 'block') or o.state in ('down', 'ko', 'rise', 'hurt', 'clinch'):
            return False
        d = math.hypot(o.x - f.x, o.z - f.z)
        if d > 1.0:
            if self.is_human(f):
                self.msg("Muy lejos para amarrar: acércate primero", C_DIM, 1.2)
            return False
        if f.stamina < 4:
            f.no_air = 0.9
            return False
        chance = 0.9 if d < 0.75 else 0.65
        if o.state == 'foot' and o.fw in ('stepback', 'pivot', 'dpivot'):
            chance *= 0.3
        if o.state == 'slip':
            chance *= 0.5
        if f.lost_t > 0:
            chance *= 0.5
        f.clinch_cd = 1.5
        f.stamina -= 2
        if random.random() > chance:
            f.state = 'clinch_miss'
            f.st = 0.0
            f.sdur = 0.40
            o.counter_t = max(o.counter_t, 0.5)
            self.say('clinch_miss', f, o)
            if self.is_human(f):
                self.msg("¡Se te escapó! Quedaste abierto", C_BAD, 1.4)
            elif self.is_human(o):
                self.msg(f"¡{f.short} quiso amarrar y lo esquivaste! Castígalo", C_GOOD, 1.4)
            return False
        if o.state == 'punch':
            o.state = 'idle'             # el amarre ahoga el golpe
        for g, role in ((f, 'holder'), (o, 'held')):
            g.state = 'clinch'
            g.st = 0.0
            g.clinch_role = role
            g.queued = None
            g.chain = []
            g.chain_t = 0.0
        f.clinches_round += 1
        hold = self.rules_fouls and f.clinches_round >= 3 and not self.training
        self.clinch = dict(holder=f, held=o, t=0.0, dur=random.uniform(1.2, 1.9), hold_foul=hold)
        hx, hy = self.point(f, 'head')
        self.float_text("AMARRE", hx, hy - 8, C_INFO)
        self.say('clinch', f, o)
        if self.is_human(f):
            extra = "  (¡ojo! amarras demasiado: falta)" if hold else (
                "  (uno más este round y es falta)" if f.clinches_round == 2 and self.rules_fouls else "")
            self.msg("Amarras y respiras..." + extra, C_INFO, 1.8)
        return True

    def update_clinch(self, dt):
        cl = self.clinch
        f, o = cl['holder'], cl['held']
        cl['t'] += dt
        # se mantienen pegados, frente a frente
        dx, dz = o.x - f.x, o.z - f.z
        d = math.hypot(dx, dz) or 1e-6
        mx_, mz_ = (f.x + o.x) / 2, (f.z + o.z) / 2
        ux, uz = dx / d, dz / d
        k = min(1.0, dt * 8)
        for g, sg in ((f, -1), (o, 1)):
            tx, tz = mx_ + ux * 0.26 * sg, mz_ + uz * 0.26 * sg
            g.x += (tx - g.x) * k
            g.z += (tz - g.z) * k
            g.x = clamp(g.x, RING_MIN, RING_W - RING_MIN)
            g.z = clamp(g.z, RING_MIN, RING_D - RING_MIN)
        if cl['t'] >= cl['dur']:
            self.end_clinch()

    def end_clinch(self, silent=False):
        cl = self.clinch
        if cl is None:
            return
        self.clinch = None
        for g in (cl['holder'], cl['held']):
            if g.state == 'clinch':
                g.state = 'idle'
                g.st = 0.0
            g.clinch_role = None
            g.kb = 2.4
            g.queued = None
        if silent:
            return
        self.break_t = 0.7
        self.clinch_t = 0.0
        if self.arena:
            sx, sy, ppm = self.arena.proj(self.ref['x'], self.ref['z'])
            self.float_text("¡BREAK!", sx, sy - 2.0 * ppm, C_WHITE)
        if cl['hold_foul']:
            self.commit_foul(cl['holder'], cl['held'], 'hold')
        else:
            self.msg("¡BREAK! El réferi los separa" + ("  (no pegues en el break: es falta)" if self.rules_fouls else ""),
                     C_WHITE, 1.5)

    # ── faltas ────────────────────────────────────────────────────────────
    def commit_foul(self, f, o, kind):
        """f comete una falta contra o: advertencia, punto menos o descalificación."""
        self.end_clinch(silent=True)
        if self.training:
            if kind == 'low':
                o.state = 'hurt'
                o.st = 0.0
                o.sdur = 0.8
            if self.is_human(f):
                self.msg(f"¡Falta: {FOUL_NAME[kind]}! En una pelea te costaría una advertencia o un punto",
                         C_WARN, 2.6)
            return
        f.fouls += 1
        f.add('fouls')
        n = f.fouls
        penalty = 'dq' if n >= 4 else ('deduct' if n >= 2 else 'warning')
        if penalty == 'deduct':
            self.deduct[self.side_key(f)] += 1
            f.deducted += 1
        say = {'low': 'low', 'break': 'break_foul', 'hold': 'hold'}[kind]
        self.say(say, f, o)
        self.cheer(0.3)
        txt = {'warning': "advertencia", 'deduct': "¡le quitan un punto!", 'dq': "¡DESCALIFICADO!"}[penalty]
        if self.is_human(f):
            nxt = {'warning': "La próxima te cuesta un punto.", 'deduct': f"Llevas {f.deducted} punto(s) menos.",
                   'dq': ""}[penalty]
            self.msg(f"¡Falta: {FOUL_NAME[kind]}! {txt.capitalize()} {nxt}".strip(), C_BAD, 3.2)
        else:
            self.msg(f"¡Falta de {f.short}: {FOUL_NAME[kind]}! {txt.capitalize()}", C_GOOD if self.is_human(o) else C_WARN, 3.0)
        dur = 3.0 if kind == 'low' else 2.4
        if kind == 'low':
            o.state = 'hurt'
            o.st = 0.0
            o.sdur = dur
            o.stamina = min(o.max_stamina, o.stamina + 15)     # tiempo para recuperarse
        self.start_foul(f, o, kind, penalty, dur)

    def start_foul(self, f, o, kind, penalty, dur):
        self.foul = dict(f=f, o=o, kind=kind, penalty=penalty, t=0.0, dur=dur, said=False)
        self.phase = 'foul'
        for g in (self.p, self.c):
            g.mx = g.mz = 0
            g.queued = None
            if g.state == 'punch':
                g.state = 'idle'
        if penalty:
            text, col = PENALTY_BANNER[penalty]
            self.set_banner(text, col, dur * 0.8, 2)
        else:
            self.set_banner("¡ALTO!", C_WARN, dur * 0.7, 2)

    def update_foul(self, dt):
        fo = self.foul
        fo['t'] += dt
        for g in (self.p, self.c):
            g.mx = g.mz = 0
            g.update(dt, self.other(g), self)
        if fo['penalty'] and not fo['said'] and fo['t'] >= 1.3:
            fo['said'] = True
            self.say(fo['penalty'], fo['f'], fo['o'])
        if fo['t'] >= fo['dur']:
            self.foul = None
            if fo['penalty'] == 'dq':
                self.finish('Descalificación (faltas)', fo['o'], fo['f'])
                return
            self.phase = 'fight'
            self.banner = None
            for g in (self.p, self.c):
                if g.state == 'hurt':
                    g.state = 'idle'
                g.kb = 1.2
            self.msg("¡Box! Sigue la pelea", C_WHITE, 1.4)

    # ── segundo aire ──────────────────────────────────────────────────────
    def sw_available(self, f):
        return (not f.sw_used and f.health < 25 and self.phase == 'fight'
                and f.state not in ('down', 'ko', 'rise'))

    def second_wind(self, f):
        if not self.sw_available(f):
            if self.is_human(f):
                if f.sw_used:
                    self.msg("Ya usaste tu segundo aire en esta pelea", C_DIM, 1.4)
                else:
                    self.msg("El segundo aire llega cuando estás muy lastimado (salud menor a 25)", C_DIM, 1.8)
            return False
        f.sw_used = True
        f.cap = min(100.0, f.cap + 10)
        f.health = min(f.cap, f.health + 28)
        f.max_stamina = min(100.0, f.max_stamina + 15)
        f.stamina = f.max_stamina
        f.sw_t = 8.0
        hx, hy = self.point(f, 'head')
        self.sparks(hx, hy, 24, [C_GOLD, 0xFFF1A8, 0xFFFFFF], 60)
        self.float_text("¡SEGUNDO AIRE!", hx, hy - 12, C_GOLD)
        self.set_banner("¡SEGUNDO AIRE!", C_GOLD, 1.4, 2 if not self.arena or self.arena.W < 150 else None)
        self.say('wind', f)
        self.cheer(0.9)
        if self.is_human(f):
            self.msg("¡SEGUNDO AIRE! Unos segundos pegas más fuerte y aguantas más", C_GOLD, 2.6)
        else:
            self.msg(f"¡{f.short} saca su segundo aire! Aguanta la tormenta", C_BAD, 2.4)
        return True

    # ── entrenamiento ─────────────────────────────────────────────────────
    def set_spar_mode(self, i):
        self.spar_mode = i
        ai = self.ai_c
        ai.plan = []
        ai.frozen = i == 0
        if i == 1:
            ai.allowed = set()
            ai.d = dict(DIFFICULTIES[1][1])
        elif i == 2:
            ai.allowed = {'jab', 'cross', 'bjab'}
            ai.d = dict(DIFFICULTIES[0][1], aggr=0.8)
        self.c.guard_on = False
        name, desc = SPAR_MODES[i]
        self.msg(f"Modo {i + 1}: {name} — {desc}", C_INFO, 3.0)

    # ── movimiento ────────────────────────────────────────────────────────
    def collide(self):
        p, c = self.p, self.c
        MIN = 0.55 if self.clinch is None else 0.45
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

    def player_input(self, inp, f=None):
        f = f or self.p
        km = self.keymap(f)
        arrows = not self.versus           # en 2 jugadores las flechas son del J2

        def held(a):
            k = km(a)
            return bool((k and inp.held(k)) or (arrows and inp.held(a)))

        def pressed(a):
            k = km(a)
            return bool(k and inp.pressed(k))

        if f.state in ('down', 'ko', 'rise', 'clinch', 'hurt'):
            f.mx = f.mz = 0
            return
        mx = (1 if held('right') else 0) - (1 if held('left') else 0)
        mz = (1 if held('down') else 0) - (1 if held('up') else 0)
        f.mx, f.mz = mx, mz
        if f.state == 'foot':
            f.mx = f.mz = 0
        if inp.kitty:
            f.guard_on = held('guard')
        elif pressed('guard'):
            f.guard_on = not f.guard_on
        locked = getattr(f.prof, 'locked', None) or ()
        for a in FOOT_ACTIONS:
            if pressed(a):
                if a in locked:
                    self.locked_msg(a)
                else:
                    f.request(a, (mx, mz))
        for a in PUNCH_ACTIONS:
            if pressed(a):
                if a in locked:
                    self.locked_msg(a)
                else:
                    f.request(a)
        if pressed('slip'):
            if 'slip' in locked:
                self.locked_msg('slip')
            else:
                f.try_slip()
        if pressed('clinch'):
            self.try_clinch(f)
        if pressed('wind'):
            self.second_wind(f)
        if f.no_air > 0.85 and not self.versus:
            self.msg("¡SIN AIRE! Respira: aléjate y guarda energía", C_WARN, 1.2)

    def note(self, name, att, dfn, **kw):
        """Le cuenta al analista lo que pasó con un golpe."""
        if self.analyst:
            self.analyst.event(name, att, dfn, kind=att.cur, **kw)

    def locked_msg(self, a):
        name = PUNCHES[a]['name'] if a in PUNCHES else (FOOTWORK[a]['name'] if a in FOOTWORK else "la esquiva")
        self.msg(f"Todavía no sabes {name.lower()}: apréndelo en el gimnasio", C_DIM, 1.4)

    def step(self, dt, inp):
        if self.ai_p:
            self.ai_p.update(dt)
        else:
            self.player_input(inp)
        if self.versus:
            self.player_input(inp, self.c)
        else:
            self.ai_c.update(dt)
        if self.phase != 'fight':          # la CPU pudo amarrar o hacer falta
            return
        self.p.update(dt, self.c, self)
        if self.phase == 'fight':
            self.c.update(dt, self.p, self)
        else:
            return
        if self.phase != 'fight':
            return
        if self.clinch:
            self.update_clinch(dt)
        self.collide()
        if not self.clinch:
            self.check_clinch(dt)
        self.check_ropes()
        self.check_headbutt(dt)
        self.narrate_state()

    def check_headbutt(self, dt):
        if not self.rules_blood or self.training or self.clinch:
            return
        p, c = self.p, self.c
        d = math.hypot(p.x - c.x, p.z - c.z)
        if d < 0.64:
            lunge = any(f.state == 'punch' or (f.state == 'foot' and f.fw == 'stepin') for f in (p, c))
            if lunge and random.random() < 0.008 * dt:
                self.headbutt()

    def narrate_state(self):
        """Avisos del narrador que dependen del estado (una vez por round)."""
        for f in (self.p, self.c):
            o = self.other(f)
            if f.stamina < 15 and ('tired', f.corner) not in self.said:
                self.said.add(('tired', f.corner))
                self.say('tired', f)
            if f.ropes_t > 3.0 and ('ropes', f.corner) not in self.said:
                self.said.add(('ropes', f.corner))
                self.say('ropes', o, f)
            if any(f.bleeding) and max(f.cut) > 55 and ('blood', f.corner) not in self.said:
                self.said.add(('blood', f.corner))
                self.say('blood', d=f)
        if (not self.training and self.clock < 10 and self.round_len > 20 and 'last10' not in self.said):
            self.said.add('last10')
            self.say('last10')
            self.cheer(0.3)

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
        elif self.phase == 'foul' and self.foul:
            f = self.foul['f']
            if f is None:
                tx, tz = mx, mz - 0.35
            else:
                tx = f.x * 0.6 + self.other(f).x * 0.4
                tz = f.z * 0.6 + self.other(f).z * 0.4 - 0.45
                look = (f.x, f.z)
        elif self.break_t > 0 or self.clinch:
            tx, tz = mx, mz - 0.25
        else:
            d, ux, uz = p.to(c)
            px_, pz_ = -uz, ux
            best = None
            for sg in (1, -1):
                cx_, cz_ = mx + px_ * sg * 1.25, mz + pz_ * sg * 1.25
                inside = 0.45 <= cx_ <= RING_W - 0.45 and 0.45 <= cz_ <= RING_D - 0.45
                key_ = (not inside, cz_)          # dentro del ring y del lado del fondo
                if best is None or key_ < best[0]:
                    best = (key_, cx_, cz_)
            tx, tz = best[1], best[2]
        tx = clamp(tx, 0.4, RING_W - 0.4)
        tz = clamp(tz, 0.4, RING_D - 0.4)
        dx, dz = tx - r['x'], tz - r['z']
        dist = math.hypot(dx, dz)
        spd = 2.6 if self.break_t > 0 or self.phase in ('kd', 'foul') or self.clinch else 1.9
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
        elif self.phase == 'foul' and self.foul and self.foul['f'] is not None:
            # señala al infractor
            over = {'rh': (0.58, 1.45, 0.14), 're': (0.30, 1.42, 0.20)}
        elif self.break_t > 0 or self.clinch or (self.phase == 'foul' and self.foul):
            over = {'rh': (0.45, 1.30, 0.12), 'lh': (0.45, 1.30, -0.12), 're': (0.25, 1.30, 0.22),
                    'le': (0.25, 1.30, -0.22)}
        elif self.phase == 'over' and self.result and self.result['winner']:
            over = {'lh': (0.05, 2.05, -0.30), 'le': (0.0, 1.75, -0.28)}
        return person_pose(r['t'], r['walk'], r['moving'], over)

    def check_clinch(self, dt):
        """Si se quedan enredados (sin amarre pedido), el réferi también los separa."""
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
        if self.demo or self.versus:
            return
        if f.ropes and not self.ropes_warned and math.hypot(f.x - self.c.x, f.z - self.c.z) < 1.6:
            self.ropes_warned = True
            where = "¡En la esquina!" if f.ropes == 2 else "¡Contra las cuerdas!"
            self.msg(f"{where} Aquí no recuperas aire y los golpes duelen más: sal pivoteando ({label('pivot')})",
                     C_WARN, 2.2)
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

    def replay_clip(self):
        """(clip, impacto) de la repetición del KO, o None si esta pelea no tiene."""
        src = self.ko_src
        if not src or not self.result or not (self.result['method'] == 'KO'
                                              or self.result['method'].startswith('TKO (3')):
            return None
        pre = src['pre'][-75:]
        clip = pre + src['post']
        if len(clip) < 20:
            return None
        return clip, min(len(clip) - 1, len(pre))

    def start_replay(self):
        rc = self.replay_clip()
        if rc is None:
            return False
        clip, imp = rc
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
        before = rp['t'] * 30
        rp['t'] += dt * speed
        if before < rp['impact'] <= rp['t'] * 30:
            self.sfx('golpe_fuerte')
            self.sfx('ovacion', 1.0)
        if inp.pressed('enter', ' ', 'esc') or rp['t'] * 30 >= len(rp['clip']) - 1:
            self.phase = 'over'
            self.replay = None

    # ── rounds y puntuación ──────────────────────────────────────────────
    def end_round(self):
        self.end_clinch(silent=True)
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
        self.say('round_end', r=self.round)
        self.cheer(0.4)
        self.msg("¡DING DING! Termina el round", C_GOLD, 2.0)

    def score_round(self):
        p, c = self.p, self.c
        pk, ck = p.kd_round, c.kd_round
        dp, dc = self.deduct['p'], self.deduct['c']
        round_cards = []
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
            a, b = a - dp, b - dc               # puntos descontados por faltas
            self.cards[j].append((a, b))
            round_cards.append((a, b))
        self.round_hist.append(dict(cards=round_cards, p=dict(p.rs), c=dict(c.rs), ded=(dp, dc), kd=(pk, ck)))
        self.deduct = {'p': 0, 'c': 0}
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
            tips.append(f"¡Te están conectando! Sube la guardia ({label('guard')}) y esquiva con {label('slip')}.")
        if c.rs['blocked'] > 6:
            tips.append(f"Se cubre arriba: ¡ve al cuerpo con {label('body')}, {label('bjab')} o {label('bcross')}!")
        if c.max_stamina < 80:
            tips.append("El trabajo al cuerpo está funcionando, se está cansando. ¡Sigue!")
        if p.health < 40:
            tips.append(f"Estás lastimado. Amarra ({label('clinch')}), muévete y sobrevive este round.")
        if rs['dmg'] > c.rs['dmg'] + 8:
            tips.append("¡Vas ganando, campeón! Mantén el jab y no te confíes.")
        if c.tired():
            tips.append("¡Está fundido! Es el momento de apretar.")
        if rs['fw'] == 0:
            tips.append(f"Usa los pies: pivotea con {label('pivot')} y suelta el gancho desde el ángulo.")
            tips.append(f"Fíntale con {label('feint')}: si muerde, entra con {label('stepin')} y castiga.")
        if c.rs['fw'] >= 3:
            tips.append("Te está sacando de ángulo con los pies. Gira con él y pivotea tú también.")
        if p.fouls:
            tips.append("Cuidado con las faltas: cansado, tus golpes al cuerpo se caen bajos.")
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
        self.said = set()
        self.reset_positions()
        self.phase = 'intro'
        self.pt = 0.0
        self.banner = None

    def decision(self, technical=False):
        tp = [sum(r[0] for r in card) for card in self.cards]
        tc = [sum(r[1] for r in card) for card in self.cards]
        wp = sum(1 for j in range(3) if tp[j] > tc[j])
        wc = sum(1 for j in range(3) if tc[j] > tp[j])
        word = 'Decisión técnica' if technical else 'Decisión'
        self.say('decision')
        if wp >= 2:
            kind = 'unánime' if wp == 3 else ('dividida' if wc == 1 else 'mayoritaria')
            self.finish(f'{word} {kind}', self.p, self.c)
        elif wc >= 2:
            kind = 'unánime' if wc == 3 else ('dividida' if wp == 1 else 'mayoritaria')
            self.finish(f'{word} {kind}', self.c, self.p)
        else:
            self.finish('Empate técnico' if technical else 'Empate', None, None)

    def finish(self, method, winner, loser):
        self.end_clinch(silent=True)
        self.phase = 'over'
        self.kd = None
        self.foul = None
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
        self.cheer(1.0)
        if method == 'KO':
            self.say('ko', winner, loser)
        elif method.startswith('TKO (3'):
            self.say('tko', winner, loser)
        elif method.startswith('Decisión') and winner:
            self.say('win_dec', winner, n=method.lower())
        elif winner is None and not method.startswith('Empate técnico'):
            self.say('draw')
        if method.startswith('KO') or method.startswith('TKO'):
            self.set_banner('KO!' if method == 'KO' else 'TKO', C_RED, 99.0)
            if (method == 'KO' or method.startswith('TKO (3')) and self.ko_src:
                self.start_replay()
        elif method.startswith('Descalificación'):
            self.set_banner('DQ', C_RED, 99.0)
        elif winner is None:
            self.set_banner('EMPATE', C_GOLD, 99.0)
        else:
            self.set_banner('DECISION', C_GOLD, 99.0)
        if not self.demo and not self.training and not self.versus and not self.recorded:
            self.recorded = True
            hook = getattr(self.app, 'on_match_end', None)
            if hook:
                hook(self)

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
        self.crowd = max(0.0, self.crowd - dt * 0.3)
        self.combo[2] = max(0.0, self.combo[2] - dt)
        self.narr.update(dt)
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        if self.arena is None:
            return
        for f in (self.p, self.c):
            if f.state in ('down', 'ko'):
                continue
            if f.stamina < 22:
                f.sweat_t -= dt
                if f.sweat_t <= 0:
                    f.sweat_t = random.uniform(0.15, 0.45)
                    hx, hy = self.point(f, 'head')
                    self.particles.append([hx + random.uniform(-2, 2), hy - 2, random.uniform(-12, 12),
                                           -random.uniform(10, 25), 0.6, 0xA8D8FF])
            if any(f.bleeding) and random.random() < dt * (2.0 + max(f.cut) / 25):
                # gotas de sangre
                hx, hy = self.point(f, 'head')
                self.particles.append([hx + random.uniform(-1.5, 1.5), hy + 1, random.uniform(-6, 6),
                                       random.uniform(0, 8), 0.5, random.choice((0xC8102E, 0x8A0A14))])
            if f.sw_t > 0 and random.random() < dt * 14:
                # brillo dorado del segundo aire
                sx, sy, ppm = self.arena.proj(f.x, f.z)
                self.particles.append([sx + random.uniform(-0.35, 0.35) * ppm, sy - random.uniform(0.2, 1.7) * ppm,
                                       random.uniform(-4, 4), -random.uniform(15, 30), 0.5,
                                       random.choice((C_GOLD, 0xFFF1A8))])

    def update(self, dt, inp):
        if inp.pressed('ctrl-c'):
            return 'quit'
        if self.phase == 'replay':
            self.update_replay(dt, inp)
            self.tick_fx(dt)
            return None
        if self.slowmo > 0:
            self.slowmo = max(0.0, self.slowmo - dt)
            if self.slowmo > 0.3 and inp.pressed('enter', ' '):
                self.slowmo = 0.3                     # ENTER corta la cámara lenta
            # lenta y, en los últimos 0.3 s, vuelve poco a poco a la velocidad normal
            ramp = 0.0 if self.slowmo > 0.3 else 1 - self.slowmo / 0.3
            dt *= SLOWMO_RATE + (1 - SLOWMO_RATE) * ramp
        if self.phase == 'over':
            for f in (self.p, self.c):
                f.update(dt, self.c if f is self.p else self.p, self)
            self.update_ref(dt)
            self.tick_fx(dt)
            if inp.pressed('t') and self.round_hist:
                self.show_cards = not self.show_cards
                return None
            if inp.pressed('v') and self.start_replay():
                self.show_cards = False
                return None
            if inp.pressed('g') and self.replay_clip() and not self.replay_note:
                from .replays import save_replay
                self.replay_note = "Repetición guardada" if save_replay(self) else "No se pudo guardar"
                return None
            if self.back:
                if inp.pressed('enter', ' ', 'esc', 'm'):
                    return self.back
                return None
            if self.career or self.tourney:
                if inp.pressed('enter', ' ', 'esc', 'm'):
                    return 'career' if self.career else 'tourney'
                return None
            if inp.pressed('r'):
                return 'rematch'
            if inp.pressed('m', 'esc', 'enter'):
                return 'menu'
            if inp.pressed('q'):
                return 'quit'
            return None
        if self.paused:
            if inp.pressed(key('pause'), 'esc'):
                self.paused = False
            elif inp.pressed('q'):
                return 'menu'
            return None
        if inp.pressed(key('pause'), 'esc') and self.phase in ('fight', 'intro', 'kd', 'round_end', 'foul'):
            self.paused = True
            return None
        if self.phase == 'corner':
            if self.corner.update(dt, inp) == 'done':
                self.next_round()
            return None
        if self.training and self.drill:
            self.drill.update(dt)
            if self.drill.done:
                for f in (self.p, self.c):
                    f.mx = f.mz = 0
                    f.update(dt, self.c if f is self.p else self.p, self)
                self.tick_fx(dt)
                if inp.pressed('enter', ' '):
                    return self.back
                return None
        elif self.training:
            for i, k in enumerate(('1', '2', '3')):
                if inp.pressed(k):
                    self.set_spar_mode(i)
            while self.train_dmg and self.train_dmg[0][0] < self.clock - 10:
                self.train_dmg.popleft()
        if self.hitstop > 0:
            self.hitstop -= dt
            self.tick_fx(dt)
            return None
        self.pt += dt
        if self.phase == 'intro':
            first = self.round == 1
            dur = (INTRO_FULL if self.announce else 4.2) if first else 1.8
            for f in (self.p, self.c):
                f.mx = f.mz = 0
            if first and self.announce:
                self.announcer(dt)
            for f in (self.p, self.c):
                f.update(dt, self.c if f is self.p else self.p, self)
            if self.pt >= dur - 1.6 and (self.banner is None or not self.banner[0].startswith('ROUND')):
                self.set_banner(f"ROUND {self.round}", C_GOLD, 1.6)
                if self.pt < dur - 1.5:
                    self.app.bell()
            if self.pt >= dur or (inp.pressed('enter') and self.pt > 0.3):
                if first and self.announce and self.pt < dur:
                    self.reset_positions()       # se saltó la presentación
                for f in (self.p, self.c):
                    if f.state == 'win':
                        f.state = 'idle'
                self.ann_text = ''
                self.phase = 'fight'
                self.pt = 0.0
                self.set_banner("¡PELEA!", C_RED, 0.9)
                self.msg("¡A pelear!", C_GOLD, 1.5)
                if first and self.wgap:
                    self.msg(self.weight_note(), C_WARN, 3.0)
                if first:
                    self.say('round_first', self.p, self.c)
                else:
                    self.say('round_start', r=self.round)
                self.cheer(0.5)
        elif self.phase == 'fight':
            if self.training:
                self.clock += dt
            else:
                self.clock -= dt
            self.step(dt, inp)
            if self.analyst:
                self.analyst.update(dt)
            if self.phase == 'fight' and self.clock <= 0 and not self.training:
                self.clock = 0.0
                self.end_round()
        elif self.phase == 'foul':
            self.update_foul(dt)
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
        if self.phase in ('intro', 'fight', 'kd', 'round_end', 'foul'):
            self.update_ref(dt)
        if self.phase in ('fight', 'kd'):
            self.record()
        self.tick_fx(dt)
        return None
