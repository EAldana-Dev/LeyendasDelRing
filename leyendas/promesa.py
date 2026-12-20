"""Carrera de PROMESA: empiezas de cero en el gimnasio del barrio y subes hasta el título mundial.

Se guarda en ~/.local/share/leyendas_del_ring/promesa.json (aparte de la carrera de leyenda).

Cada acción es una semana: costal, sparring, aprender un golpe, correr, pesas,
descansar, prensa o trabajar. El promotor ofrece peleas; antes de cada una hay
conferencia de prensa. Hay eventos con decisiones, dinero, fama, ánimo, fatiga,
lesiones, un ranking vivo de la división, títulos, edad y retiro.

Golpes: empiezas sabiendo jab, recto y jab al cuerpo. Lo demás (ganchos,
uppercuts, esquiva y juego de pies) se aprende en el gimnasio. Cada golpe tiene
su nivel de técnica (0-5): más técnica = más daño y menos aire gastado.
"""

import json
import os
import random

from .config import DATA_DIR
from .controls import label
from .data import BOXERS, BUILTIN_COUNT, FOOTWORK, PUNCHES, STYLES, WEIGHT_CLASSES, Boxer, est_weight, weight_class
from .roster import HAIR_STYLES, SAVED_KEYS, STAT_KEYS
from .util import clamp
from . import records
from .achievements import unlock

PROMESA_PATH = os.path.join(DATA_DIR, 'promesa.json')

STAT_NAMES = {'speed': "Velocidad", 'power': "Potencia", 'chin': "Mentón", 'stamina': "Resistencia",
              'defense': "Defensa"}
STAT_MAX = 11.0                  # las leyendas tienen 7-10: la cima está un poco arriba
START_STAT = 3.5
START_AGE = 19

TALENTS = {
    'pegador': ("Pegador nato", 'power', "Pega más duro que los de su edad"),
    'rapido': ("Manos rápidas", 'speed', "Manos y pies que no se ven"),
    'duro': ("Mentón de hierro", 'chin', "Aguanta golpes que tumbarían a otros"),
    'pulmon': ("Pulmón de acero", 'stamina', "No se cansa nunca"),
    'escurridizo': ("Escurridizo", 'defense', "Difícil de tocar desde el primer día"),
}

# ── golpes y movimientos ─────────────────────────────────────────────────────
PUNCH_KEYS = ('jab', 'cross', 'hook', 'upper', 'body', 'bjab', 'bcross', 'bupper')
FOOT_KEYS = ('pivot', 'dpivot', 'feint', 'stepin', 'stepback')
ALL_MOVES = PUNCH_KEYS + FOOT_KEYS + ('slip',)
START_KNOWN = ('jab', 'cross', 'bjab')
START_SKILL = {'jab': 1.0, 'cross': 0.8, 'bjab': 0.6}
SKILL_MAX = 5.0

# lo que se aprende en el gimnasio: requisitos y repeticiones limpias (la lección está en costal.py)
LESSONS = {
    'hook':     dict(req=(), reps=16, mode='bag', tip="Gira la cadera y el pie de adelante: el golpe sale del cuerpo"),
    'bcross':   dict(req=(), reps=14, mode='bag', tip="Dobla las rodillas, no la cintura: baja con las piernas"),
    'stepin':   dict(req=(), reps=12, mode='bag', tip="Entra y pega en el mismo tiempo: la entrada da más daño"),
    'slip':     dict(req=(), reps=12, mode='spar', tip="Esquiva el jab del sparring justo cuando lo suelta"),
    'stepback': dict(req=(), reps=12, mode='spar', tip="Sal de su alcance cuando tire: si falla, contragolpea"),
    'body':     dict(req=('hook',), reps=16, mode='bag', tip="El gancho al hígado: baja el hombro y clávalo"),
    'upper':    dict(req=('hook',), reps=16, mode='bag', tip="De abajo hacia arriba, empujando con las piernas"),
    'bupper':   dict(req=('upper',), reps=14, mode='bag', tip="Uppercut al plexo: corto y con todo el cuerpo"),
    'feint':    dict(req=('stepin',), reps=12, mode='bag', tip="Amaga y pega enseguida: la finta abre la guardia"),
    'pivot':    dict(req=('stepin',), reps=12, mode='bag', tip="Gira sobre el pie de adelante y pega desde el ángulo"),
    'dpivot':   dict(req=('pivot',), reps=14, mode='bag', tip="Avanza girando: el ángulo doble atraviesa guardias"),
}


def move_name(k):
    if k in PUNCHES:
        return PUNCHES[k]['name']
    if k in FOOTWORK:
        return FOOTWORK[k]['name']
    return "Esquiva" if k == 'slip' else k


def move_key(k):
    return label(k)


def skill_dmg(lvl):
    """Multiplicador de daño por la técnica del golpe (0 → 0.80, 5 → 1.125)."""
    return 0.80 + 0.065 * lvl


def skill_cost(lvl):
    """Multiplicador del aire que gasta el golpe (0 → 1.15, 5 → 0.90)."""
    return 1.15 - 0.05 * lvl


# ── nombres y apariencia de los rivales ─────────────────────────────────────
FIRST = ["Juan", "Luis", "Carlos", "Jorge", "Miguel", "Héctor", "Raúl", "Iván", "Diego", "Omar", "Kevin", "Brandon",
         "Andre", "Marcus", "Jamal", "Tony", "Danny", "Ricky", "Viktor", "Dmitri", "Sergio", "Edgar", "Abner",
         "Teófimo", "Jaime", "Rey", "Kenji", "Takumi", "Joshua", "Liam", "Emanuel", "Rigo", "Óscar", "Félix", "Mauricio",
         "Isaac", "Leo", "Nico", "Bruno", "Cristian", "Javier", "Ramón", "Alexis", "Gilberto", "Yuri", "Callum"]
LAST = ["Ramírez", "Torres", "Mendoza", "Castillo", "Herrera", "Rojas", "Navarro", "Vargas", "Salazar", "Cruz",
        "Ortiz", "Reyes", "Johnson", "Williams", "Brooks", "Harris", "Walker", "Carter", "Petrov", "Volkov", "Kovacs",
        "Moreno", "Fuentes", "Aguilar", "Rivas", "Santana", "Tanaka", "Sato", "Okafor", "Mensah", "Kelly", "O'Brien",
        "Benítez", "Espinoza", "Zamora", "Lozano", "Cortés", "Ibarra", "Valdez", "Montiel", "Duarte", "Quiroga"]
NICKS = ["El Tren", "La Roca", "El Matador", "Dinamita", "El Rayo", "Martillo", "El Toro", "Kid Veneno", "El Zurdo",
         "La Cobra", "Pantera", "El Halcón", "Huracán", "Chispa", "El Muro", "Terremoto", "El Lobo", "Cañonero",
         "El Tigre", "Relámpago", "Bombardero", "El Brujo", "Tormenta", "Acero", "El Gallo", "Volcán", "Sniper",
         "The Hammer", "Iceman", "Bulldog", "Dragón", "El Diablo", "Mano de Hierro", "Escorpión", "Cuervo"]
COUNTRIES = ["México", "México", "México", "EE.UU.", "EE.UU.", "Argentina", "Puerto Rico", "Colombia", "Venezuela",
             "Cuba", "Panamá", "Rep. Dominicana", "Nicaragua", "Reino Unido", "Irlanda", "Ucrania", "Rusia",
             "Japón", "Filipinas", "Ghana", "Nigeria", "Kazajistán", "España", "Chile"]
SKIN_TONES = [0xF2D3B8, 0xE8C2A0, 0xD9A77E, 0xC9946A, 0xB27A50, 0x9A6440, 0x6A4028, 0x4A2E1E]
HAIR_TONES = [0x120C09, 0x2E1C10, 0x5A3A20, 0x8A3A1A, 0xC8A050]
CLOTHES = [0xC41E1E, 0x6E1420, 0x1D3F9C, 0x4A90E2, 0x1B8A3C, 0x0F5A2A, 0xD4A72C, 0xE8C547, 0xE07020, 0x4B2A86,
           0xE05A9A, 0xF0F0F0, 0x707070, 0x151515]

def class_of(height, bulk):
    kg = est_weight(height, bulk)
    return next(i for i, (_, lim) in enumerate(WEIGHT_CLASSES) if kg <= lim)


def _split_stats(rng, rating):
    """Reparte 'rating' puntos entre los cinco atributos (entre 2 y 11 cada uno)."""
    w = [rng.uniform(0.7, 1.3) for _ in STAT_KEYS]
    tot = sum(w)
    st = {k: clamp(rating * x / tot, 2.0, 11.0) for k, x in zip(STAT_KEYS, w)}
    return {k: round(v, 1) for k, v in st.items()}


def make_rival(rng, rating, uid, bulk):
    first, last = rng.choice(FIRST), rng.choice(LAST)
    a, b = rng.sample(CLOTHES, 2)
    style = rng.choice(list(STYLES))
    d = dict(id=f"r{uid}", name=f"{first} {last}"[:24], short=last.upper()[:10], nick=rng.choice(NICKS),
             country=rng.choice(COUNTRIES), style=style, height=round(clamp(1.60 + (bulk - 0.85) * 1.1
                                                                                  + rng.uniform(-0.04, 0.06), 1.60, 2.08), 2),
             reach=round(rng.uniform(0.94, 1.08), 2), bulk=round(clamp(bulk + rng.uniform(-0.03, 0.03), 0.85, 1.22), 2),
             skin=rng.choice(SKIN_TONES), hair=rng.choice(HAIR_STYLES), hair_c=rng.choice(HAIR_TONES),
             beard=rng.choice([None, None, None, rng.choice(HAIR_TONES)]), mustache=rng.random() < 0.2,
             trunks=a, stripe=b, gloves=rng.choice([a, 0xC41E1E, 0x151515, 0xF0F0F0]),
             shoes=rng.choice([0x151515, 0xF0F0F0, a]), socks=rng.choice([None, None, 0xF0F0F0, 0x151515]),
             desc=f"{STYLES[style]['label']} de {rng.randint(19, 31)} años. Viene por tu lugar en el ranking.",
             w=0, l=0, ko=0)
    d.update(_split_stats(rng, rating))
    d['pts'] = round(max(0.0, (rating - 14) * 4 + rng.uniform(-6, 6)), 1)
    return d


def rival_rating(r):
    return sum(r[k] for k in STAT_KEYS)


def rival_boxer(r):
    kw = {k: r.get(k) for k in SAVED_KEYS}
    return Boxer(**kw)


# ── estado ───────────────────────────────────────────────────────────────────
STAFF = {
    'coach': ("Entrenador", [0, 2500, 7000], "Aprendes más rápido (x1.0 → x1.25 → x1.5)"),
    'fisico': ("Preparador físico", [0, 2000, 6000], "Te recuperas antes de la fatiga"),
    'medico': ("Médico y cutman", [0, 1500, 5000], "Menos lesiones y sanas más rápido"),
}

DEFAULTS = dict(v=1, week=0, money=600, fame=0.0, morale=65.0, fatigue=0.0, injury=0, w=0, l=0, d=0, ko=0,
                pts=0.0, best_rank=None, log=[], news=[], fight=None, offers=[], event=None, titles=[],
                defenses=0, champion=False, regional=False, retired=False, uid=0, big_promoter=False,
                learn={}, staff={'coach': 1, 'fisico': 1, 'medico': 1}, legends_beaten=[], last_result=None,
                since_fight=0, peak=0.0, lessons=0)

LESSONS_PER_FIGHT = 3            # lecciones entre una pelea y la siguiente (el entrenador dosifica)


def _fresh(v):
    return type(v)(v) if isinstance(v, (list, dict)) else v


def new_promesa(look, talent, rng=None):
    rng = rng or random.Random()
    c = {k: _fresh(v) for k, v in DEFAULTS.items()}
    c['staff'] = {'coach': 1, 'fisico': 1, 'medico': 1}
    c['me'] = {k: look.get(k) for k in SAVED_KEYS if k not in STAT_KEYS}
    c['talent'] = talent if talent in TALENTS else 'pegador'
    c['stats'] = {k: START_STAT for k in STAT_KEYS}
    c['stats'][TALENTS[c['talent']][1]] += 2.0
    c['skill'] = dict(START_SKILL)
    c['known'] = list(START_KNOWN)
    bulk = float(look.get('bulk') or 1.0)
    wc = class_of(float(look.get('height') or 1.78), bulk)
    c['wclass'] = wc
    c['division'] = WEIGHT_CLASSES[wc][0]
    # la división: 24 rivales de todos los niveles
    rivals = []
    for i in range(24):
        rating = 15 + i * 1.25 + rng.uniform(-1.5, 1.5)
        c['uid'] += 1
        rivals.append(make_rival(rng, rating, c['uid'], bulk))
    c['rivals'] = rivals
    # el campeón: la mejor leyenda de tu categoría (o de la más cercana)
    def lrating(i):
        b = BOXERS[i]
        return b.speed + b.power + b.chin + b.stamina + b.defense
    legends = sorted(range(BUILTIN_COUNT), key=lambda i: (abs(weight_class(BOXERS[i]) - wc), -lrating(i), i))
    c['champ'] = {'kind': 'legend', 'id': BOXERS[legends[0]].id}
    c['div_legends'] = [BOXERS[i].id for i in legends[:6]]
    add_news(c, f"¡Firmaste tu primer contrato profesional! División: {c['division']}.")
    add_news(c, f"El campeón mundial es {champ_name(c)}. Algún día...")
    refresh_offers(c, rng)
    return c


def load_promesa():
    try:
        with open(PROMESA_PATH, encoding='utf-8') as fh:
            c = json.load(fh)
        if not isinstance(c, dict) or 'me' not in c or 'stats' not in c or 'rivals' not in c:
            return None
        for k, v in DEFAULTS.items():
            c.setdefault(k, _fresh(v))
        for k, v in c['stats'].items():          # partidas de antes del tope de 11
            c['stats'][k] = min(STAT_MAX, v)
        return c
    except (OSError, ValueError, TypeError):
        return None


def save_promesa(c):
    try:
        os.makedirs(os.path.dirname(PROMESA_PATH), exist_ok=True)
        tmp = PROMESA_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(c, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, PROMESA_PATH)
        return True
    except OSError:
        return False


def add_news(c, txt):
    c['news'].append(f"Sem {c['week'] + 1}: {txt}")
    c['news'] = c['news'][-30:]


def age(c):
    return START_AGE + c['week'] // 52


def record(c):
    return f"{c['w']}-{c['l']}-{c['d']} ({c['ko']} KO)"


def rating(c):
    return sum(c['stats'].values())


def rival(c, rid):
    for r in c['rivals']:
        if r['id'] == rid:
            return r
    return None


def legend_index(bid):
    for i, b in enumerate(BOXERS):
        if b.id == bid:
            return i
    return None


def opp_boxer(c, ref):
    """Boxer de un rival {'kind': 'rival'|'legend', 'id': ...}."""
    if ref['kind'] == 'legend':
        i = legend_index(ref['id'])
        return BOXERS[i if i is not None else 0]
    r = rival(c, ref['id'])
    if not r:
        return BOXERS[0]
    b = rival_boxer(r)
    b.wclass = c.get('wclass')          # los rivales de la división pelean en tu peso
    b.record = f"{r['w']}-{r['l']} ({r['ko']} KO)"
    return b


def opp_pts(c, ref):
    if ref['kind'] == 'legend':
        return 150.0
    r = rival(c, ref['id'])
    return r['pts'] if r else 50.0


def champ_name(c):
    if c['champion']:
        return c['me']['name']
    return opp_boxer(c, c['champ']).name


def standings(c):
    """Lista ordenada (id, pts) de toda la división; 'me' es el jugador. El campeón no entra."""
    out = [(r['id'], r['pts']) for r in c['rivals']
           if not (c['champ']['kind'] == 'rival' and c['champ']['id'] == r['id'])]
    if not c['champion']:
        out.append(('me', c['pts']))
    return sorted(out, key=lambda e: -e[1])


def rank_of(c, who='me'):
    """Lugar en el ranking (1-15) o None si no está rankeado."""
    for i, (rid, _) in enumerate(standings(c)[:15]):
        if rid == who:
            return i + 1
    return None


def rank_text(c):
    if c['champion']:
        return "CAMPEÓN MUNDIAL"
    r = rank_of(c)
    return f"Nº {r} del ranking" if r else "Sin ranking"


def profile(c, fight=False):
    """El boxeador del jugador como Boxer (con técnica y golpes bloqueados). En pelea, con su forma del día."""
    st = dict(c['stats'])
    if fight:
        for k, v in form_mods(c)[1].items():
            st[k] = st[k] + v
    kw = dict(c['me'])
    kw.update({k: round(clamp(v, 1.0, STAT_MAX), 2) for k, v in st.items()})
    kw['custom'] = True
    kw['desc'] = kw.get('desc') or "Una promesa del boxeo."
    b = Boxer(**kw)
    b.wclass = c.get('wclass')
    b.record = f"{c['w']}-{c['l']}-{c['d']} ({c['ko']} KO)" if fights_done(c) else None
    b.skill = dict(c['skill'])
    b.locked = set(ALL_MOVES) - set(c['known'])
    return b


def form_mods(c):
    """(texto, {atributo: ajuste}) según fatiga y ánimo para el día de la pelea."""
    mods = {k: 0.0 for k in STAT_KEYS}
    notes = []
    f, m = c['fatigue'], c['morale']
    if f >= 80:
        mods['stamina'] -= 3.0
        mods['speed'] -= 1.0
        notes.append("agotado")
    elif f >= 55:
        mods['stamina'] -= 1.5
        mods['speed'] -= 0.5
        notes.append("cansado")
    if m >= 80:
        mods['power'] += 0.5
        mods['chin'] += 0.5
        notes.append("motivadísimo")
    elif m < 30:
        mods['stamina'] -= 1.0
        mods['power'] -= 0.5
        notes.append("desanimado")
    if not notes:
        txt = "En buena forma"
    else:
        txt = ", ".join(notes).capitalize()
    return txt, mods


def form_color_good(c):
    return c['fatigue'] < 55 and c['morale'] >= 30


# ── ganancias de entrenamiento ───────────────────────────────────────────────
def coach_mult(c):
    return (1.0, 1.25, 1.5)[c['staff']['coach'] - 1]


def gain(c, stat, base):
    """Sube un atributo con rendimientos decrecientes. Devuelve lo que subió."""
    cur = c['stats'][stat]
    # cuesta cada vez más: rápido al principio, lentísimo cerca de la cima
    # (jugando bien llegas a nivel de leyenda hacia los 25 años; simulando, hacia los 29)
    k = 0.8 * max(0.0, (STAT_MAX - cur) / (STAT_MAX - START_STAT + 0.5)) ** 2.5
    k *= coach_mult(c) * (0.8 + 0.4 * c['morale'] / 100.0)
    if c['fatigue'] > 70:
        k *= 0.6
    if TALENTS[c['talent']][1] == stat:
        k *= 1.25
    if age(c) >= 33:
        k *= 0.7
    new = min(STAT_MAX, cur + base * k)
    c['stats'][stat] = round(new, 3)
    return new - cur


def skill_gain(c, kind, base):
    if kind not in c['skill'] and kind not in c['known']:
        return 0.0
    cur = c['skill'].get(kind, 0.0)
    k = max(0.1, (SKILL_MAX - cur) / 4.0) * coach_mult(c)
    new = min(SKILL_MAX, cur + base * k)
    c['skill'][kind] = round(new, 3)
    return new - cur


def learnable(c):
    """Movimientos que tu entrenador ya te puede enseñar."""
    return [k for k, L in LESSONS.items() if k not in c['known'] and all(r in c['known'] for r in L['req'])]


def learn_progress(c, move, reps):
    """Suma repeticiones a una lección. Devuelve True si ya lo aprendiste."""
    need = LESSONS[move]['reps']
    cur = c['learn'].get(move, 0.0) + reps
    if cur >= need:
        c['learn'].pop(move, None)
        if move not in c['known']:
            c['known'].append(move)
        if move in PUNCHES:
            c['skill'][move] = max(c['skill'].get(move, 0.0), 0.5)
        if all(k in c['known'] for k in ALL_MOVES):
            _unlock(['maestro'])
        return True
    c['learn'][move] = round(cur, 2)
    return False


def _unlock(ids):
    st = records.load_stats()
    if unlock(st, ids):
        records.save_stats(st)


def fmt_gains(before, c):
    parts = []
    for k in STAT_KEYS:
        d = c['stats'][k] - before[k]
        if d >= 0.005:
            parts.append(f"{STAT_NAMES[k]} +{d:.2f}")
        elif d <= -0.005:
            parts.append(f"{STAT_NAMES[k]} {d:.2f}")
    return ", ".join(parts)


# ── actividades de la semana ─────────────────────────────────────────────────
# (id, nombre, descripción, fatiga, interactiva)
ACTIVITIES = [
    ('bag', "Costal", "Tu entrenador te canta combinaciones: sube la técnica de cada golpe, potencia y velocidad",
     12, True),
    ('spar', "Sparring", "Esquivas, defensa y contragolpe: sube defensa y mentón", 18, True),
    ('learn', "Aprender un golpe nuevo", "En el costal con tu entrenador: te enseña los pasos (teclas, dos juntas, "
     "al ritmo, reflejos) y luego lo haces de memoria. Máximo 3 lecciones entre pelea y pelea", 10, True),
    ('run', "Correr y acondicionamiento", "Sube la resistencia (y un poco la velocidad)", 14, False),
    ('weights', "Pesas", "Sube la potencia (y un poco el mentón)", 14, False),
    ('rest', "Descansar", "Baja mucho la fatiga, sube el ánimo y sanas más rápido", -30, False),
    ('press', "Prensa y redes sociales", "Más fama y algo de dinero de patrocinadores", 2, False),
    ('work', "Trabajar medio tiempo", "Dinero seguro, pero no entrenas y baja el ánimo", 6, False),
]
ACT = {a[0]: a for a in ACTIVITIES}
TRAINING_ACTS = ('bag', 'spar', 'learn', 'run', 'weights')


def can_do(c, act):
    """(se puede, motivo)"""
    if c['retired']:
        return False, "Ya te retiraste"
    if c['fight'] and c['fight']['weeks'] <= 0:
        return False, "Es semana de pelea: ve a la pelea"
    if act in TRAINING_ACTS and c['injury'] > 0:
        return False, f"Estás lesionado ({c['injury']} semana{'s' if c['injury'] > 1 else ''}): descansa"
    if act == 'learn' and not learnable(c):
        return False, "Ya sabes todo lo que tu entrenador te puede enseñar"
    if act == 'learn' and lessons_left(c) <= 0:
        return False, ("Tu entrenador: «Ya te enseñé suficiente. Primero pon en práctica lo que sabes en una "
                       "pelea y luego seguimos.» (máximo {} lecciones entre pelea y pelea)".format(LESSONS_PER_FIGHT))
    return True, ""


def lessons_left(c):
    return max(0, LESSONS_PER_FIGHT - c.get('lessons', 0))


def sim_activity(c, act, rng, perf=None, drill=None):
    """Aplica una semana de actividad. perf: rendimiento de la sesión interactiva (None = simulada).
    Devuelve el texto del resultado (sin avanzar la semana)."""
    before = dict(c['stats'])
    mult = 0.6 if perf is None else 0.6 + 0.6 * perf
    msgs = []
    fat = ACT[act][3]
    if act == 'bag':
        gain(c, 'power', 0.35 * mult)
        gain(c, 'speed', 0.35 * mult)
        if drill:
            for k, n in drill.landed.items():
                skill_gain(c, k, 0.012 * min(n, 30))     # tope por golpe: la técnica sube de a poco
        else:
            for k in c['known']:
                if k in PUNCHES:
                    skill_gain(c, k, 0.05)
        msgs.append("Semana de costal.")
    elif act == 'spar':
        gain(c, 'defense', 0.55 * mult)
        gain(c, 'chin', 0.25 * mult)
        gain(c, 'speed', 0.10 * mult)
        if drill:
            for k, n in drill.landed.items():
                skill_gain(c, k, 0.008 * n)
        msgs.append("Semana de sparring.")
        if rng.random() < 0.05 * (1.3 - 0.3 * c['staff']['medico']):
            c['injury'] = max(c['injury'], rng.randint(1, 2))
            msgs.append("Te abrieron la ceja en el sparring: 1-2 semanas sin entrenar.")
    elif act == 'learn':
        c['lessons'] = c.get('lessons', 0) + 1
        move = drill.move if drill else c.get('learning') or learnable(c)[0]
        reps = drill.reps if drill else 1.0      # sin el entrenador viéndote se aprende poquito
        if learn_progress(c, move, reps):
            msgs.append(f"¡APRENDISTE {move_name(move).upper()}! Ya lo puedes usar en las peleas.")
            add_news(c, f"Aprendiste {move_name(move).lower()}.")
        else:
            left = LESSONS[move]['reps'] - c['learn'][move]
            msgs.append(f"{move_name(move)}: {c['learn'][move]:g}/{LESSONS[move]['reps']} "
                        f"(te faltan {left:g} repeticiones limpias).")
        gain(c, 'speed', 0.1 * mult)
        if lessons_left(c) <= 0 and learnable(c):
            msgs.append("Tu entrenador: «Suficiente por ahora. Pelea y luego te enseño más.»")
    elif act == 'run':
        gain(c, 'stamina', 0.7)
        gain(c, 'speed', 0.15)
        msgs.append("Kilómetros y kilómetros al amanecer.")
    elif act == 'weights':
        gain(c, 'power', 0.65)
        gain(c, 'chin', 0.25)
        msgs.append("Hierro y más hierro.")
    elif act == 'rest':
        c['morale'] = min(100.0, c['morale'] + 10)
        if c['injury'] > 0:
            c['injury'] = max(0, c['injury'] - 1)
        msgs.append("Descansaste: el cuerpo lo agradece.")
    elif act == 'press':
        f = rng.uniform(2.0, 4.0) * (1.0 if c['fame'] < 60 else 0.6)
        c['fame'] = min(100.0, c['fame'] + f)
        money = int((40 + c['fame'] * 6) * (0.7 if c['big_promoter'] else 1.0))
        c['money'] += money
        msgs.append(f"Entrevistas, fotos y videos: fama +{f:.0f}, ${money} de patrocinios.")
    elif act == 'work':
        c['money'] += 250
        c['morale'] = max(0.0, c['morale'] - 6)
        msgs.append("Trabajaste toda la semana: +$250. Pero extrañas el gimnasio.")
    if act in TRAINING_ACTS:
        fat = fat * (1.0 - 0.12 * (c['staff']['fisico'] - 1))
        if c['fatigue'] > 75 and rng.random() < 0.15 * (1.3 - 0.3 * c['staff']['medico']):
            c['injury'] = max(c['injury'], rng.randint(2, 4))
            msgs.append(f"¡Te lesionaste por sobreentrenar! {c['injury']} semanas fuera.")
            add_news(c, "Lesión por sobreentrenamiento.")
    c['fatigue'] = clamp(c['fatigue'] + fat, 0.0, 100.0)
    g = fmt_gains(before, c)
    if g:
        msgs.append(g)
    return "  ".join(msgs)


def weekly_cost(c):
    return 60 + 40 * sum(v - 1 for v in c['staff'].values())


def advance_week(c, rng):
    """Pasa una semana: edad, gastos, recuperación, lesiones, el resto de la división, ofertas y eventos.
    Devuelve una lista de avisos."""
    out = []
    c['week'] += 1
    c['since_fight'] += 1
    if c['week'] % 52 == 0:
        a = age(c)
        out.append(f"¡Cumpliste {a} años!")
        if a >= 32:
            k = 1.0 if a < 35 else 1.8
            for s, v in (('speed', 0.30), ('stamina', 0.25), ('chin', 0.20)):
                c['stats'][s] = max(1.0, c['stats'][s] - v * k)
            out.append("Los años pesan: bajan velocidad, resistencia y mentón.")
            add_news(c, f"Cumpliste {a}. Los reflejos ya no son los de antes.")
        if a >= 38:
            out.append("Tu familia y tu entrenador te piden que pienses en el retiro.")
    cost = weekly_cost(c)
    c['money'] -= cost
    if c['money'] < 0:
        c['morale'] = max(0.0, c['morale'] - 3)
        out.append("¡Estás endeudado! Trabaja, ve a la prensa o pelea para pagar.")
    c['fatigue'] = max(0.0, c['fatigue'] - (6 + 3 * c['staff']['fisico']))
    c['morale'] += (60 - c['morale']) * 0.05
    if c['injury'] > 0:
        c['injury'] -= 1 if rng.random() > 0.25 * (c['staff']['medico'] - 1) else 2
        c['injury'] = max(0, c['injury'])
        if c['injury'] == 0:
            out.append("Ya estás sano: de vuelta al gimnasio.")
    simulate_division(c, rng)
    f = c['fight']
    if f:
        f['weeks'] -= 1
        if f['weeks'] <= 0 and c['injury'] > 0:
            o = opp_boxer(c, f['opp'])
            out.append(f"Pelea cancelada por tu lesión. {o.short} no está contento. Fama -4")
            add_news(c, f"Se canceló tu pelea contra {o.name} por lesión.")
            c['fame'] = max(0.0, c['fame'] - 4)
            c['fight'] = None
        elif f['weeks'] <= 0:
            out.append("¡ES SEMANA DE PELEA!")
    if not c['fight']:
        if not c['offers'] or c['week'] % 2 == 0:
            refresh_offers(c, rng)
    if not c['event'] and c['week'] >= 2 and rng.random() < 0.24:
        pick_event(c, rng)
    r = rank_of(c)
    if r and (c['best_rank'] is None or r < c['best_rank']):
        c['best_rank'] = r
    return out


def simulate_division(c, rng):
    """El resto de la división también pelea: el ranking se mueve solo."""
    rv = c['rivals']
    if len(rv) < 4:
        return
    order = sorted(rv, key=lambda r: -r['pts'])
    for _ in range(3):
        i = rng.randrange(len(order) - 1)
        a, b = order[i], order[min(len(order) - 1, i + rng.randint(1, 3))]
        if c['fight'] and c['fight']['opp']['kind'] == 'rival' and c['fight']['opp']['id'] in (a['id'], b['id']):
            continue
        if c['champ']['kind'] == 'rival' and c['champ']['id'] in (a['id'], b['id']):
            continue
        ra, rb = rival_rating(a), rival_rating(b)
        pa = 1 / (1 + 10 ** ((rb - ra) / 9))
        win, lose = (a, b) if rng.random() < pa else (b, a)
        ko = rng.random() < 0.45
        win['w'] += 1
        lose['l'] += 1
        if ko:
            win['ko'] += 1
        delta = min(lose['pts'], 4 + 0.05 * lose['pts'])     # lo que gana uno lo pierde el otro
        win['pts'] = round(win['pts'] + delta, 1)
        lose['pts'] = round(lose['pts'] - delta, 1)
        ranks = [rank_of(c, x['id']) for x in (win, lose)]
        if any(r and r <= 5 for r in ranks) and rng.random() < 0.6:
            add_news(c, f"{win['name']} venció a {lose['name']} por {'KO' if ko else 'decisión'}.")
    for r in rv:
        # los puntos tienden al nivel real de cada uno (nadie se escapa solo por racha)
        r['pts'] = round(r['pts'] + ((rival_rating(r) - 14) * 4 - r['pts']) * 0.03, 1)
        if rng.random() < 0.05:                 # los rivales también se ponen en forma
            k = rng.choice(STAT_KEYS)
            r[k] = round(min(11.0, r[k] + 0.3), 1)
    if c['week'] % 26 == 0:                     # se retira un veterano y llega una promesa
        cand = [r for r in rv if r['l'] >= 3 and not (c['champ']['kind'] == 'rival' and c['champ']['id'] == r['id'])
                and not (c['fight'] and c['fight']['opp']['id'] == r['id'])]
        if cand:
            old = max(cand, key=lambda r: r['l'] - r['w'])
            rv.remove(old)
            c['uid'] += 1
            new = make_rival(rng, rng.uniform(17, 26), c['uid'], c['me'].get('bulk') or 1.0)
            rv.append(new)
            add_news(c, f"Se retiró {old['name']} ({old['w']}-{old['l']}). Debuta {new['name']} «{new['nick']}».")


# ── ofertas de pelea ─────────────────────────────────────────────────────────
def fights_done(c):
    return c['w'] + c['l'] + c['d']


def rounds_for(c):
    n = fights_done(c)
    return 4 if n < 3 else (6 if n < 7 else (8 if n < 12 else 10))


def diff_for(pts):
    return 0 if pts < 40 else (1 if pts < 75 else (2 if pts < 110 else 3))


def purse_for(c, pts, mult=1.0):
    p = (250 + 9 * pts + 12 * c['fame']) * mult
    if c['big_promoter']:
        p *= 1.3
    return int(round(p / 10) * 10)


def _offer(c, ref, rng, label_, title=None, rounds=None, mult=1.0, weeks=None, diff=None):
    pts = opp_pts(c, ref)
    return dict(opp=ref, rounds=rounds or rounds_for(c), weeks=weeks if weeks is not None else rng.randint(3, 6),
                purse=purse_for(c, pts, mult), label=label_, title=title,
                diff=diff if diff is not None else diff_for(pts))


def refresh_offers(c, rng):
    """Dos o tres ofertas del promotor según tu nivel."""
    if c['retired'] or c['fight']:
        c['offers'] = []
        return
    me = c['pts']
    st = standings(c)
    pool = [r for r in c['rivals'] if not (c['champ']['kind'] == 'rival' and c['champ']['id'] == r['id'])]
    offers = []
    if c['champion']:
        top = [rid for rid, _ in st[:3]]
        if top:
            offers.append(_offer(c, {'kind': 'rival', 'id': top[0]}, rng, "Defensa obligatoria", "TÍTULO MUNDIAL",
                                 12, 2.5, diff=3))
        if len(st) > 6:
            rid = rng.choice([x for x, _ in st[3:10]])
            offers.append(_offer(c, {'kind': 'rival', 'id': rid}, rng, "Defensa voluntaria", "TÍTULO MUNDIAL",
                                 12, 2.0))
        legs = [b for b in c.get('div_legends', []) if b not in c['legends_beaten'] and
                not (c['champ']['kind'] == 'legend' and c['champ']['id'] == b)]
        if not legs:
            legs = list(c.get('div_legends', []))
        if legs:
            offers.append(_offer(c, {'kind': 'legend', 'id': rng.choice(legs)}, rng, "SUPERPELEA contra una leyenda",
                                 "TÍTULO MUNDIAL", 12, 4.0, diff=3))
        c['offers'] = offers
        return
    r = rank_of(c)
    if r is not None and r <= 3 and (c['regional'] or r == 1) and fights_done(c) >= 8:
        offers.append(_offer(c, c['champ'], rng, "¡PELEA POR EL TÍTULO MUNDIAL!", "TÍTULO MUNDIAL", 12, 4.0,
                             weeks=rng.randint(5, 8), diff=3))
    if r is not None and r <= 10 and not c['regional'] and c['w'] >= 4:
        ranked = [rid for rid, _ in st[:12] if rid != 'me']
        if ranked:
            near = sorted(ranked, key=lambda x: abs(rival(c, x)['pts'] - me))[:3]
            offers.append(_offer(c, {'kind': 'rival', 'id': rng.choice(near)}, rng, "Pelea por el título regional",
                                 "TÍTULO REGIONAL", 10, 2.0))
    if fights_done(c) == 0:
        low = sorted(pool, key=lambda x: x['pts'])[:6]
        for x in rng.sample(low, min(3, len(low))):
            offers.append(_offer(c, {'kind': 'rival', 'id': x['id']}, rng, "Debut profesional"))
        c['offers'] = offers[:3]
        return
    lo = [x for x in pool if me - 45 <= x['pts'] < me - 5]
    mid = [x for x in pool if me - 5 <= x['pts'] <= me + 15]
    hi = [x for x in pool if me + 15 < x['pts'] <= me + 55]
    for lst, lab in ((lo, "Pelea cómoda"), (mid, "Pelea pareja"), (hi, "Pelea de riesgo (sube mucho)")):
        if len(offers) >= 3:
            break
        if not lst:
            continue
        x = rng.choice(lst)
        if any(o['opp']['id'] == x['id'] for o in offers):
            continue
        offers.append(_offer(c, {'kind': 'rival', 'id': x['id']}, rng, lab))
    if not offers:
        x = min(pool, key=lambda y: abs(y['pts'] - me))
        offers.append(_offer(c, {'kind': 'rival', 'id': x['id']}, rng, "Pelea pareja"))
    c['offers'] = offers[:3]


def accept_offer(c, i):
    o = c['offers'][i]
    c['fight'] = dict(o)
    c['offers'] = []
    b = opp_boxer(c, o['opp'])
    add_news(c, f"Firmaste contra {b.name} «{b.nick}» en {o['weeks']} semanas ({o['rounds']} rounds).")
    return f"¡Pelea firmada contra {b.name}! Faltan {o['weeks']} semanas: prepárate."


# ── conferencia de prensa ────────────────────────────────────────────────────
TAUNTS = [
    "«{me} es un niño. Lo voy a mandar de regreso a la escuela.»",
    "«No sé ni quién es {me}. Después de la pelea tampoco se va a acordar él.»",
    "«Que {me} disfrute la bolsa: es lo único que se va a llevar.»",
    "«Respeto a {me}, pero el sábado no hay amigos arriba del ring.»",
    "«He visto sus videos. Deja la barbilla al aire. Lo voy a encontrar.»",
    "«Este es mi ring. {me} viene de visita.»",
    "«{me} habla mucho en redes. El sábado va a hablar con la lona.»",
]
PRESS_OPTIONS = [
    ('respeto', "Respetuoso", "«Vengo a hacer mi trabajo. Que gane el mejor.»",
     "Ánimo +6, fama +1. El rival pelea como siempre."),
    ('confianza', "Confiado", "«Estoy listo. Esta noche empieza mi historia.»",
     "Fama +3 y bolsa +10%."),
    ('provoca', "Provocador", "«Te voy a dormir antes del tercer round, ¡anótalo!»",
     "Fama +7, bolsa +25%. El rival sube un nivel y si pierdes, la burla dura."),
]


def press_taunt(c, rng):
    return rng.choice(TAUNTS).format(me=c['me']['short'].title())


def apply_press(c, choice):
    f = c['fight']
    f['press'] = choice
    if choice == 'respeto':
        c['morale'] = min(100.0, c['morale'] + 6)
        c['fame'] = min(100.0, c['fame'] + 1)
    elif choice == 'confianza':
        c['fame'] = min(100.0, c['fame'] + 3)
        f['purse'] = int(f['purse'] * 1.10)
    else:
        c['fame'] = min(100.0, c['fame'] + 7)
        c['morale'] = min(100.0, c['morale'] + 4)
        f['purse'] = int(f['purse'] * 1.25)
        f['diff'] = min(3, f['diff'] + 1)


def fight_title(c):
    f = c['fight']
    t = f.get('title') or f['label']
    return t if f.get('title') else f"{t} · {f['rounds']} rounds"


# ── resultado de la pelea ────────────────────────────────────────────────────
def promesa_register(c, m, rng=None):
    """Anota la pelea m. Devuelve las líneas del resumen (o None si no terminó)."""
    rng = rng or random.Random()
    res = m.result
    f = c['fight']
    if not res or not f:
        return None
    ref = f['opp']
    ob = opp_boxer(c, ref)
    opts = opp_pts(c, ref)
    win = res['winner']
    method = res['method']
    stop = method.startswith(('KO', 'TKO'))
    lines = []
    before = dict(c['stats'])
    title = f.get('title')
    was_champ = c['champion']
    r_opp = rival(c, ref['id']) if ref['kind'] == 'rival' else None
    if win is m.p:
        out = 'G'
        c['w'] += 1
        purse = f['purse']
        if stop:
            c['ko'] += 1
        gain_pts = 6 + 0.18 * opts + max(0.0, opts - c['pts']) * 0.25 + (4 if stop else 0)
        c['pts'] = round(c['pts'] + gain_pts, 1)
        fame = 3 + opts / 25 + (2 if stop else 0) + (8 if title else 0)
        c['morale'] = min(100.0, c['morale'] + 12)
        if r_opp:
            r_opp['l'] += 1
            r_opp['pts'] = round(max(0.0, r_opp['pts'] - 8), 1)
        lines.append(f"¡GANASTE! {ob.name} cae por {method}.")
        if title == "TÍTULO MUNDIAL":
            if was_champ:
                c['defenses'] += 1
                lines.append(f"¡Retienes el título mundial! Defensa número {c['defenses']}.")
                add_news(c, f"Defendiste el título ante {ob.name} ({method}).")
                records.add_title(defense=True)
                if ref['kind'] == 'legend' and ref['id'] not in c['legends_beaten']:
                    c['legends_beaten'].append(ref['id'])
                    lines.append(f"¡Venciste a la leyenda {ob.name}! Tu nombre ya está entre los grandes.")
            else:
                c['champion'] = True
                if ref['kind'] == 'legend' and ref['id'] not in c['legends_beaten']:
                    c['legends_beaten'].append(ref['id'])
                c['champ'] = {'kind': 'me', 'id': 'me'}
                c['titles'].append(f"Mundial ({c['division']})")
                lines.append("¡¡CAMPEÓN DEL MUNDO!! De promesa a la cima.")
                add_news(c, f"¡{c['me']['name']} es el nuevo campeón mundial! Venció a {ob.name}.")
                records.add_title()
                _unlock(['campeon', 'promesa_campeon'])
            if c['defenses'] >= 3:
                _unlock(['reinado'])
        elif title == "TÍTULO REGIONAL":
            c['regional'] = True
            c['titles'].append("Regional")
            lines.append("¡CAMPEÓN REGIONAL! El mundo empieza a mirar.")
            add_news(c, f"{c['me']['name']} gana el título regional ante {ob.name}.")
        else:
            add_news(c, f"Venciste a {ob.name} por {method}.")
    elif win is None:
        out = 'E'
        c['d'] += 1
        purse = int(f['purse'] * 0.8)
        c['pts'] = round(c['pts'] + 3, 1)
        fame = 1
        lines.append(f"Empate con {ob.name} ({method}).")
        if was_champ:
            lines.append("El campeón retiene el título en caso de empate.")
        add_news(c, f"Empataste con {ob.name}.")
    else:
        out = 'P'
        c['l'] += 1
        purse = int(f['purse'] * 0.6)
        c['pts'] = round(max(0.0, c['pts'] - (10 + 0.12 * c['pts'])), 1)
        fame = -3 - (6 if f.get('press') == 'provoca' else 0)
        c['morale'] = max(0.0, c['morale'] - 15)
        if r_opp:
            r_opp['w'] += 1
            r_opp['ko'] += 1 if stop else 0
            r_opp['pts'] = round(r_opp['pts'] + 10, 1)
        lines.append(f"Perdiste con {ob.name} por {method}.")
        if f.get('press') == 'provoca':
            lines.append("Después de lo que dijiste en la conferencia, las redes no perdonan.")
        if was_champ and title == "TÍTULO MUNDIAL":
            c['champion'] = False
            c['champ'] = dict(ref)
            c['pts'] = max(c['pts'], 100.0)
            lines.append(f"Perdiste el título. {ob.name} es el nuevo campeón.")
            add_news(c, f"{ob.name} te quitó el título mundial.")
        else:
            add_news(c, f"Derrota ante {ob.name} por {method}.")
        if stop:
            wk = rng.randint(3, 6) - (c['staff']['medico'] - 1)
            c['injury'] = max(c['injury'], wk)
            c['stats']['chin'] = max(1.0, c['stats']['chin'] - 0.15)
            lines.append(f"El médico te manda {c['injury']} semanas de reposo. El mentón resiente el nocaut.")
    if out != 'P' and any(m.p.cut) and max(m.p.cut) > 30:
        c['injury'] = max(c['injury'], 2)
        lines.append("El corte necesita 2 semanas para cerrar.")
    c['money'] += purse
    c['fame'] = clamp(c['fame'] + fame, 0.0, 100.0)
    lines.append(f"Bolsa: ${purse}   ·   Fama {'+' if fame >= 0 else ''}{fame:.0f}")
    # experiencia: lo que usaste en la pelea mejora
    tr = getattr(m, 'drill', None)
    if tr:
        for k, n in tr.landed.items():
            skill_gain(c, k, 0.006 * n)
    for k in STAT_KEYS:
        gain(c, k, 0.06 + (0.04 if out == 'G' else 0.0))
    if m.p.kd_total:
        gain(c, 'chin', 0.1)
    g = fmt_gains(before, c)
    if g:
        lines.append("Experiencia: " + g)
    c['fatigue'] = max(c['fatigue'], 55.0)
    c['since_fight'] = 0
    c['lessons'] = 0
    c['peak'] = max(c['peak'], rating(c))
    c['log'].append(dict(opp=ob.short, name=ob.name, res=out, method=method, round=res['round'],
                         title=title or f['label'], week=c['week'], age=age(c), purse=purse))
    c['log'] = c['log'][-60:]
    c['fight'] = None
    c['last_result'] = out
    ids = []
    if c['w'] == 1 and out == 'G':
        ids.append('debut')
    if c['w'] >= 10 and c['l'] == 0:
        ids.append('invicto')
    if ids:
        _unlock(ids)
    lines += advance_week(c, rng)
    r = rank_of(c)
    if not c['champion']:
        lines.append(f"Ranking: {'Nº ' + str(r) if r else 'sin ranking'}  ·  Récord {record(c)}")
    save_promesa(c)
    return lines


# ── retiro ───────────────────────────────────────────────────────────────────
def legacy(c):
    score = c['w'] * 2 + c['ko'] - c['l'] + c['defenses'] * 12 + len(c['legends_beaten']) * 15 + c['fame'] / 2
    if c['regional']:
        score += 10
    if any(t.startswith('Mundial') for t in c['titles']):
        score += 40
    return int(score)


def retire(c):
    c['retired'] = True
    c['fight'] = None
    c['offers'] = []
    sc = legacy(c)
    hof = sc >= 110
    c['hof'] = hof
    add_news(c, f"Se retira {c['me']['name']} a los {age(c)} años: {record(c)}.")
    if hof:
        _unlock(['salon_fama'])
    save_promesa(c)
    return sc, hof


def buy_staff(c, key):
    name, costs, _ = STAFF[key]
    lvl = c['staff'][key]
    if lvl >= len(costs):
        return f"{name}: ya tienes el mejor"
    cost = costs[lvl]
    if c['money'] < cost:
        return f"Te faltan ${cost - c['money']} para contratar un mejor {name.lower()}"
    c['money'] -= cost
    c['staff'][key] = lvl + 1
    add_news(c, f"Contrataste un mejor {name.lower()} (nivel {lvl + 1}).")
    save_promesa(c)
    return f"¡{name} nivel {lvl + 1}! (${cost})"


# ── eventos con decisiones ───────────────────────────────────────────────────
def _fight_soon(c, n=2):
    return c['fight'] is not None and c['fight']['weeks'] <= n


def _ev_party(c, rng):
    return dict(id='fiesta', title="La fiesta del barrio",
                text="Tus amigos de toda la vida organizan una fiesta el fin de semana. Insisten en que vayas.",
                opts=[("Ir a la fiesta", "Ánimo ++, pero llegas cansado y gastas"),
                      ("Quedarte en casa", "Ánimo -, descansas")])


def _ev_sponsor(c, rng):
    money = int(200 + 25 * c['fame'])
    return dict(id='patrocinio', title="Patrocinador", money=money,
                text=f"Una marca de bebidas energéticas quiere tu cara en sus anuncios. Ofrecen ${money}.",
                opts=[("Aceptar el contrato", f"+${money}, fama +, pero te quita tiempo de entrenar"),
                      ("Rechazar y enfocarte", "Ánimo +")])


def _ev_hand(c, rng):
    return dict(id='mano', title="Dolor en la mano",
                text="Después de pegarle al costal sientes un pinchazo en los nudillos de la mano derecha.",
                opts=[("Ir al médico ($100)", "2 semanas sin entrenar, pero sin riesgo"),
                      ("Aguantar y seguir", "Puede que no sea nada... o que se ponga peor")])


def _ev_camp(c, rng):
    legs = [BOXERS[i] for i in range(BUILTIN_COUNT)]
    b = rng.choice(legs)
    return dict(id='campamento', title="Invitación de una leyenda", who=b.name,
                text=f"{b.name} «{b.nick}» te invita a su campamento como compañero de sparring.",
                opts=[("Ir al campamento", "Defensa, mentón y velocidad +, fama +, mucha fatiga"),
                      ("Agradecer y no ir", "Nada cambia")])


def _ev_radio(c, rng):
    return dict(id='radio', title="Entrevista en la radio",
                text="El programa de boxeo más escuchado del país te quiere en vivo esta noche.",
                opts=[("Hablar con humildad", "Fama +2, ánimo +"),
                      ("Armar polémica", "Fama +6... y a alguien no le va a gustar"),
                      ("No ir", "Nada cambia")])


def _ev_family(c, rng):
    return dict(id='familia', title="La familia",
                text="Tu familia está pasando por un mal momento y necesita ayuda con unos gastos.",
                opts=[("Ayudarlos ($300)", "Ánimo +12"), ("Ahora no puedo", "Ánimo -10")])


def _ev_charity(c, rng):
    return dict(id='benefico', title="Evento benéfico",
                text="Un gimnasio de barrio te invita a dar una clase a los niños.",
                opts=[("Ir con gusto", "Fama +3, ánimo +8"), ("No tengo tiempo", "Nada cambia")])


def _ev_viral(c, rng):
    return dict(id='viral', title="¡Video viral!",
                text="Alguien grabó tu entrenamiento en el costal y el video tiene millones de vistas.",
                opts=[("¡A seguir así!", "Fama +5, ánimo +5")])


def _ev_replacement(c, rng):
    me = c['pts']
    pool = [r for r in c['rivals'] if me + 5 < r['pts'] <= me + 50
            and not (c['champ']['kind'] == 'rival' and c['champ']['id'] == r['id'])]
    if not pool:
        return None
    r = rng.choice(pool)
    return dict(id='reemplazo', title="Pelea de reemplazo", rid=r['id'],
                text=f"Un boxeador se lesionó y te ofrecen reemplazarlo contra {r['name']} «{r['nick']}» "
                     f"(Nº {rank_of(c, r['id']) or '-'}) con solo 1 semana de aviso. Bolsa x1.5.",
                opts=[("Aceptar el reto", "Pelea la semana que viene, sin campamento"),
                      ("Rechazar", "Nada cambia")])


def _ev_promoter(c, rng):
    return dict(id='promotor', title="Un promotor grande",
                text="Un promotor famoso quiere firmarte: bolsas 30% más grandes, pero se queda con parte "
                     "de tus patrocinios.",
                opts=[("Firmar con él", "Bolsas +30%, patrocinios -30%"), ("Seguir independiente", "Nada cambia")])


def _ev_weight(c, rng):
    return dict(id='peso', title="Dar el peso",
                text="Faltan días para la pelea y estás dos kilos arriba del peso pactado.",
                opts=[("Dieta estricta", "Fatiga +12, ánimo -5"), ("Pagar un nutriólogo ($250)", "Sin problema"),
                      ("No dar el peso", "Multa: pierdes el 20% de la bolsa")])


def _ev_trash(c, rng):
    o = opp_boxer(c, c['fight']['opp'])
    return dict(id='redes', title="Pleito en redes", who=o.short,
                text=f"{o.name} publicó un video burlándose de ti. Tus seguidores esperan tu respuesta.",
                opts=[("Responder con todo", "Fama +4, el rival llega más motivado"),
                      ("Ignorarlo", "Ánimo +3: tu respuesta será en el ring")])


EVENTS = [
    (_ev_party, lambda c: True, 3),
    (_ev_sponsor, lambda c: c['fame'] >= 8, 2),
    (_ev_hand, lambda c: c['injury'] == 0, 1),
    (_ev_camp, lambda c: c['fame'] >= 15 and c['injury'] == 0 and not _fight_soon(c, 1), 1),
    (_ev_radio, lambda c: c['fame'] >= 5, 2),
    (_ev_family, lambda c: True, 1),
    (_ev_charity, lambda c: c['fame'] >= 10, 1),
    (_ev_viral, lambda c: c['fame'] < 60, 1),
    (_ev_replacement, lambda c: c['fight'] is None and c['injury'] == 0 and fights_done(c) >= 2 and not c['champion'], 2),
    (_ev_promoter, lambda c: c['fame'] >= 25 and not c['big_promoter'], 1),
    (_ev_weight, lambda c: _fight_soon(c, 2), 2),
    (_ev_trash, lambda c: c['fight'] is not None and c['fight']['weeks'] >= 1, 2),
]


def pick_event(c, rng):
    ok = [(fn, w) for fn, cond, w in EVENTS if cond(c)]
    if not ok:
        return
    tot = sum(w for _, w in ok)
    x = rng.uniform(0, tot)
    for fn, w in ok:
        x -= w
        if x <= 0:
            ev = fn(c, rng)
            if ev:
                c['event'] = ev
            return


def resolve_event(c, i, rng):
    """Aplica la opción i del evento pendiente. Devuelve el texto del resultado."""
    ev = c['event']
    if not ev:
        return ""
    c['event'] = None
    eid = ev['id']
    mor = lambda d: c.__setitem__('morale', clamp(c['morale'] + d, 0.0, 100.0))   # noqa: E731
    fam = lambda d: c.__setitem__('fame', clamp(c['fame'] + d, 0.0, 100.0))       # noqa: E731
    fat = lambda d: c.__setitem__('fatigue', clamp(c['fatigue'] + d, 0.0, 100.0))  # noqa: E731
    if eid == 'fiesta':
        if i == 0:
            mor(15)
            fat(12)
            c['money'] -= 80
            if _fight_soon(c, 2):
                fat(10)
                return "Bailaste hasta el amanecer. Tu entrenador se enteró... a días de la pelea."
            return "¡Qué noche! Ánimo arriba, pero el lunes cuesta."
        mor(-4)
        fat(-5)
        return "Te quedaste en casa. Disciplina."
    if eid == 'patrocinio':
        if i == 0:
            c['money'] += ev['money']
            fam(3)
            fat(6)
            return f"+${ev['money']}. Tu cara ya sale en las tiendas."
        mor(3)
        return "Nada de distracciones: primero el boxeo."
    if eid == 'mano':
        if i == 0:
            c['money'] -= 100
            c['injury'] = max(c['injury'], 2)
            return "El médico te inmoviliza la mano: 2 semanas sin entrenar."
        if rng.random() < 0.5:
            return "Fue un susto: la mano está bien."
        c['injury'] = max(c['injury'], 5)
        mor(-8)
        return "¡Mala idea! Fisura en el metacarpo: 5 semanas fuera."
    if eid == 'campamento':
        if i == 0:
            before = dict(c['stats'])
            gain(c, 'defense', 0.5)
            gain(c, 'chin', 0.3)
            gain(c, 'speed', 0.25)
            fam(4)
            fat(22)
            return f"Una semana con {ev['who']}: aprendiste muchísimo. {fmt_gains(before, c)}"
        return "Quizá la próxima vez."
    if eid == 'radio':
        if i == 0:
            fam(2)
            mor(3)
            return "La gente aprecia tu humildad."
        if i == 1:
            fam(6)
            if c['fight']:
                c['fight']['diff'] = min(3, c['fight']['diff'] + 1)
                return "¡Polémica! Fama +6. Tu próximo rival lo escuchó y viene con todo."
            mor(-3)
            return "¡Polémica! Fama +6, aunque no todos te quieren."
        return "Mejor en silencio."
    if eid == 'familia':
        if i == 0:
            c['money'] -= 300
            mor(12)
            return "Tu familia te lo agradece. Peleas por ellos."
        mor(-10)
        return "Te duele no poder ayudar."
    if eid == 'benefico':
        if i == 0:
            fam(3)
            mor(8)
            return "Los niños no te dejaban ir. Te sientes como un campeón."
        return "Quizá la próxima vez."
    if eid == 'viral':
        fam(5)
        mor(5)
        return "¡Te reconocen en la calle!"
    if eid == 'reemplazo':
        if i == 0 and c['fight'] is None:
            r = rival(c, ev['rid'])
            if r:
                c['fight'] = _offer(c, {'kind': 'rival', 'id': r['id']}, rng, "Pelea de reemplazo", None,
                                    rounds_for(c), 1.5, weeks=1)
                c['offers'] = []
                add_news(c, f"Aceptaste pelear contra {r['name']} con una semana de aviso.")
                return f"¡Aceptado! Peleas contra {r['name']} la semana que viene."
        return "Rechazaste el reemplazo."
    if eid == 'promotor':
        if i == 0:
            c['big_promoter'] = True
            add_news(c, "Firmaste con un gran promotor.")
            return "Firmaste. Las bolsas van a crecer."
        return "Sigues por tu cuenta."
    if eid == 'peso':
        if i == 0:
            fat(12)
            mor(-5)
            return "Hambre y sauna, pero diste el peso."
        if i == 1:
            if c['money'] >= 250:
                c['money'] -= 250
                return "El nutriólogo lo resolvió sin sufrir."
            fat(12)
            return "No te alcanzó para el nutriólogo: dieta estricta."
        if c['fight']:
            c['fight']['purse'] = int(c['fight']['purse'] * 0.8)
        mor(-3)
        return "No diste el peso: multa del 20% de la bolsa."
    if eid == 'redes':
        if i == 0:
            fam(4)
            if c['fight']:
                c['fight']['diff'] = min(3, c['fight']['diff'] + 1)
            return f"Le contestaste a {ev['who']}. Ahora la pelea es personal."
        mor(3)
        return "Silencio. Hablarás en el ring."
    return ""


# ── sesiones de gimnasio (y registro de golpes en la pelea) ─────────────────
BAG_COMBOS = [
    ['jab', 'cross'], ['jab', 'jab', 'cross'], ['jab', 'cross', 'hook'], ['jab', 'bjab', 'cross'],
    ['hook', 'cross'], ['jab', 'cross', 'hook', 'cross'], ['bjab', 'cross'], ['jab', 'upper'],
    ['body', 'hook'], ['jab', 'cross', 'body'], ['upper', 'hook'], ['bcross', 'hook'], ['jab', 'bcross', 'upper'],
    ['body', 'body', 'hook'], ['jab', 'body', 'cross'], ['bupper', 'upper'], ['cross', 'hook', 'cross'],
    ['stepin', 'jab', 'cross'], ['pivot', 'hook'], ['feint', 'cross'], ['dpivot', 'hook', 'cross'],
    ['stepin', 'body', 'hook'], ['feint', 'jab', 'cross'], ['pivot', 'cross', 'hook'],
]


class GymDrill:
    """Una sesión de gimnasio (o el registro de una pelea, kind='fight').

    Match le avisa de lo que pasa con event(); la sesión dibuja su panel y
    termina sola al acabarse el tiempo."""

    def __init__(self, c, kind, move=None, rng=None):
        self.rng = rng or random.Random()
        self.kind = kind
        self.move = move
        self.known = set(c['known']) | ({move} if move else set())
        self.mode = 'spar' if kind == 'spar' or (kind == 'learn' and LESSONS[move]['mode'] == 'spar') else 'bag'
        self.spar_mode = 2 if self.mode == 'spar' else 0
        self.duration = 0 if kind == 'fight' else (60.0 if self.mode == 'spar' else 45.0)
        self.visible = kind != 'fight'
        self.t = 0.0
        self.done = False
        self.target = None
        self.prog = 0
        self.last_t = -9.0
        self.combos = 0
        self.landed = {}
        self.dmg = 0.0
        self.slips = 0
        self.counters = 0
        self.whiffs = 0
        self.hits_taken = 0
        self.reps = 0.0
        self.prev_reps = c['learn'].get(move, 0.0) if move else 0.0
        self.need = LESSONS[move]['reps'] if move else 0
        self.foot_t = -9.0
        self.foot_kind = None
        self.flash = ("", 0.0)
        if kind == 'learn':
            self.title = f"LECCIÓN: {move_name(move).upper()}"
            self.tip = LESSONS[move]['tip']
        elif kind == 'spar':
            self.title = "SPARRING"
            self.tip = f"Esquiva ({label('slip') if 'slip' in self.known else '—'}), bloquea y contragolpea"
        else:
            self.title = "COSTAL"
            self.tip = "Conecta las combinaciones que pide tu entrenador"
        if self.mode == 'bag':
            self.new_target()

    # combos posibles con lo que sabes
    def new_target(self):
        if self.kind == 'learn' and self.move:
            mv = self.move
            if mv in PUNCHES:
                opts = [[mv], ['jab', mv], [mv, 'cross'], ['jab', 'cross', mv], [mv, mv]]
            else:
                opts = [[mv, 'jab'], [mv, 'cross'], [mv, 'jab', 'cross'], [mv, 'hook']]
        else:
            opts = BAG_COMBOS + [['jab'], ['jab', 'jab']]
        opts = [o for o in opts if all(k in self.known for k in o)]
        if not opts:
            opts = [['jab', 'cross']]
        new = self.rng.choice(opts)
        if new == self.target and len(opts) > 1:
            new = self.rng.choice([o for o in opts if o != self.target])
        self.target = list(new)
        self.prog = 0

    def step(self, k):
        if not self.target:
            return
        if self.t - self.last_t > 1.8:
            self.prog = 0
        if self.prog < len(self.target) and k == self.target[self.prog]:
            self.prog += 1
            self.last_t = self.t
            if self.prog >= len(self.target):
                self.combos += 1
                self.flash = ("¡COMBO!", 1.0)
                self.new_target()
        elif k == self.target[0]:
            self.prog = 1
            self.last_t = self.t
        else:
            self.prog = 0

    def event(self, name, m=None, kind=None, dmg=0.0, tags=()):
        if self.done:
            return
        lesson = self.kind == 'learn' and self.move
        if name == 'land':
            self.landed[kind] = self.landed.get(kind, 0) + 1
            self.dmg += dmg
            if 'CONTRA' in tags:
                self.counters += 1
            if lesson and kind == self.move:
                self.rep(1.0)
            if lesson and self.move in FOOTWORK and self.foot_kind == self.move and self.t - self.foot_t < 1.2:
                self.foot_kind = None
                self.rep(1.0)
            self.step(kind)
        elif name == 'foot':
            self.foot_t = self.t
            self.foot_kind = kind
            self.step(kind)
            if lesson and kind == self.move == 'stepback' and m is not None:
                if ((m.p.x - m.c.x) ** 2 + (m.p.z - m.c.z) ** 2) ** 0.5 < 1.6:
                    self.rep(0.5)
        elif name == 'slip':
            self.slips += 1
            if lesson and self.move == 'slip':
                self.rep(1.0)
        elif name == 'whiff':
            self.whiffs += 1
            if lesson and self.move in ('stepback', 'pivot', 'dpivot'):
                self.rep(1.0)
        elif name == 'hit_taken':
            self.hits_taken += 1

    def rep(self, n):
        self.reps += n
        tot = self.prev_reps + self.reps
        if tot >= self.need and tot - n < self.need:
            self.flash = ("¡LO APRENDISTE!", 2.0)
        else:
            self.flash = ("¡BIEN!", 0.6)

    def update(self, dt):
        if self.kind == 'fight' or self.done:
            return
        self.t += dt
        self.flash = (self.flash[0], max(0.0, self.flash[1] - dt))
        if self.t >= self.duration:
            self.done = True

    def perf(self):
        """Rendimiento de la sesión, de 0.3 a 1.6 (1 = buena sesión)."""
        if self.kind == 'spar' or (self.kind == 'learn' and self.mode == 'spar'):
            raw = (self.slips * 2 + self.counters * 3 + self.whiffs * 2 + sum(self.landed.values()) * 0.4
                   - self.hits_taken * 0.5) / 22
        elif self.kind == 'learn':
            raw = self.reps / max(1, self.need * 0.6)
        else:
            raw = (self.combos * 1.0 + sum(self.landed.values()) * 0.05) / 9
        return clamp(raw, 0.3, 1.6)

    def grade(self):
        p = self.perf()
        return "S" if p >= 1.4 else ("A" if p >= 1.05 else ("B" if p >= 0.7 else "C"))

    def summary(self):
        n = sum(self.landed.values())
        if self.kind == 'learn':
            s = f"{move_name(self.move)}: {self.reps:.0f} repeticiones buenas"
        elif self.mode == 'spar':
            s = f"{self.slips} esquivas, {self.counters} contras, {self.whiffs} fallos provocados, {self.hits_taken} recibidos"
        else:
            s = f"{self.combos} combinaciones, {n} golpes conectados"
        return f"Calificación {self.grade()}  ·  {s}"

    # ── panel ──
    def draw(self, fr, m):
        from .config import C_DIM, C_GOLD, C_GOOD, C_INFO, C_PANEL, C_WHITE
        rows = fr.rows
        lines = []
        left = max(0.0, self.duration - self.t)
        lines.append((f"{self.title}   ·   {int(left) // 60}:{int(left) % 60:02d}", C_GOLD, True))
        lines.append((self.tip, C_INFO, False))
        if self.kind == 'learn':
            have = min(self.need, self.prev_reps + self.reps)
            bw = 24
            n = int(bw * have / max(1, self.need))
            lines.append((f"Progreso [{'█' * n}{'░' * (bw - n)}] {have:.0f}/{self.need}", C_GOOD, True))
        if self.target:
            parts = []
            for i, k in enumerate(self.target):
                mark = "✓" if i < self.prog else ""
                parts.append(f"{move_name(k)} [{move_key(k)}]{mark}")
            lines.append(("PIDE: " + "  →  ".join(parts), C_WHITE, True))
        if self.mode == 'spar':
            lines.append((f"Esquivas {self.slips}  ·  Contras {self.counters}  ·  Lo hiciste fallar {self.whiffs}"
                          f"  ·  Te conectó {self.hits_taken}", C_WHITE, False))
        else:
            lines.append((f"Combinaciones {self.combos}  ·  Golpes {sum(self.landed.values())}"
                          f"  ·  Daño {self.dmg:.0f}", C_WHITE, False))
        if self.flash[1] > 0:
            lines.append((self.flash[0], C_GOLD, True))
        if self.done:
            lines.append((f"¡SESIÓN TERMINADA!  {self.summary()}", C_GOOD, True))
            lines.append(("[ENTER] Volver al gimnasio", C_GOOD, True))
        else:
            lines.append((f"[{label('pause')}] pausa (Q en la pausa termina la sesión antes)", C_DIM, False))
        w = min(fr.cols - 4, max(len(t) for t, _, _ in lines) + 4)
        y0 = rows - 2 - len(lines) - 2
        for i in range(len(lines) + 2):
            fr.text(2, y0 + i, ' ' * w, C_WHITE, C_PANEL)
        for i, (t, col, b) in enumerate(lines):
            fr.text(4, y0 + 1 + i, t[:w - 4], col, C_PANEL, b)


def apply_drill(c, drill, rng=None):
    """Aplica una sesión (interactiva) del gimnasio y pasa la semana. Devuelve el texto."""
    rng = rng or random.Random()
    txt = sim_activity(c, drill.kind, rng, perf=drill.perf(), drill=drill)
    txt = drill.summary() + ".  " + txt
    notes = advance_week(c, rng)
    save_promesa(c)
    return "  ".join([txt] + notes)


def do_week(c, act, rng=None):
    """Semana simulada de la actividad act. Devuelve el texto."""
    rng = rng or random.Random()
    txt = sim_activity(c, act, rng)
    notes = advance_week(c, rng)
    save_promesa(c)
    return "  ".join([txt] + notes)
