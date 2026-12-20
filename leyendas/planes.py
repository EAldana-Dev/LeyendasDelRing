"""Planes de la esquina entre rounds: tipos (con su logo), catálogo y sus efectos en la pelea.

Cada round la esquina ofrece la mejor recuperación y dos planes estratégicos de
tipos distintos, elegidos según cómo va la pelea (con algo de azar y sin repetir
el plan del round anterior, para que no sea siempre lo mismo).

Los efectos se leen en la pelea con attack_mult(), defend_mult() y cost_mult().
"""

import random

from .config import CUT_DOCTOR, EYE_FULL, LIVER_FULL
from .damage import eye_swell

# ── tipos y logos ────────────────────────────────────────────────────────────
# logo de 8x6 píxeles: '#' color del tipo, '+' brillo, '.' transparente
TIPOS = {
    'recup': dict(name="RECUPERACIÓN", color=0x4CD964, light=0xD8FFE0, logo=(
        "...##...",
        "..#++#..",
        "###++###",
        "#++++++#",
        "###++###",
        "..####..")),
    'ataque': dict(name="ATAQUE", color=0xFF4A3D, light=0xFFD27A, logo=(
        "....###.",
        "...##+..",
        "..##+...",
        ".#####+.",
        "...+##..",
        "..##....")),
    'cuerpo': dict(name="AL CUERPO", color=0xFF9A2E, light=0xFFF0D0, logo=(
        "..####..",
        ".#++++#.",
        "#+.##.+#",
        "#+.##.+#",
        ".#++++#.",
        "..####..")),
    'defensa': dict(name="DEFENSA", color=0x4A90FF, light=0xD8E8FF, logo=(
        "########",
        "#++##++#",
        "#++##++#",
        ".#+##+#.",
        "..####..",
        "...##...")),
    'pies': dict(name="JUEGO DE PIES", color=0x2ED3C6, light=0xD0FFF8, logo=(
        "..##....",
        "..#+#...",
        "..#+#...",
        "..#++##.",
        "#++++++#",
        "########")),
    'tactica': dict(name="TÁCTICA", color=0xB070FF, light=0xF0E0FF, logo=(
        "..####..",
        ".#++++#.",
        "#++##++#",
        "#++##++#",
        ".#++++#.",
        "..####..")),
}


def logo_rows(tipo, bg):
    """El logo como 3 filas de texto [(carácter, fg, bg)] con medios bloques ▀."""
    T = TIPOS[tipo]
    pal = {'#': T['color'], '+': T['light'], '.': bg}
    rows = []
    lg = T['logo']
    for r in range(0, len(lg), 2):
        row = []
        for a, b in zip(lg[r], lg[r + 1]):
            top, bot = pal[a], pal[b]
            row.append((' ', bot, bot) if top == bot else ('▀', top, bot))
        rows.append(row)
    return rows


# ── catálogo ─────────────────────────────────────────────────────────────────
# id: (tipo, título, descripción, lo que dice el entrenador, golpes que necesitas saber (alguno))
PLANES = {
    # recuperación (una por round, la que más necesites)
    'cut': ('recup', "Cutman: bájame la hinchazón", "los ojos se desinflan mucho",
            "Quieto, no te muevas... vaselina, presión y el hierro frío. Ya, con eso aguanta.", ()),
    'air': ('recup', "Respira: recupera el aire", "+10 de aire máximo y aire lleno",
            "Respira por la nariz... lento... eso. Saca todo el aire. Así vas a llegar entero.", ()),
    'ice': ('recup', "Hielo y agua: recupérate", "+salud y +aguante",
            "Hielo en la nuca y agua. Ya estás mejor, se te nota en los ojos.", ()),
    # ataque
    'press': ('ataque', "Presiónalo", "+8% de daño, pero gastas más aire",
              "Encima de él, que no respire. Pero no te quedes plantado sin soltar las manos.", ()),
    'power': ('ataque', "Suelta la derecha", "la mano de atrás (recto, uppercut) pega +15%",
              "Está esperando el jab. Cuando lo tires, mete la derecha detrás con todo.", ()),
    'jab': ('ataque', "Gana con el jab", "el jab pega +35% y gasta -30% de aire",
            "El jab es tu regla: mídelo, molesta, que no se acomode. Todo empieza por el jab.", ()),
    'combo': ('ataque', "Combinaciones de tres", "del 3er golpe seguido en adelante, +25%",
              "Uno no basta, dos tampoco. Tres golpes, cuatro, y sales. ¡Que no sepa cuál viene!", ()),
    'ko': ('ataque', "Ve por el nocaut", "golpes de poder +20%, pero te pegan +10%",
           "Ya no hay tarjetas que valgan. Está tocado: suelta todo y ve por él.", ()),
    'start': ('ataque', "Arranca con todo", "los primeros 20 s del round pegas +15%",
              "Sal como toro de la esquina. Que el round sea tuyo desde la campana.", ()),
    'finish': ('ataque', "Cierra fuerte el round", "los últimos 20 s del round pegas +15%",
               "Los jueces se acuerdan del final. Guarda aire y en los últimos veinte segundos, ¡explota!", ()),
    # al cuerpo
    'body': ('cuerpo', "Trabájalo al cuerpo", "+15% de daño al cuerpo",
             "Abajo, abajo, abajo. Cuando baje los codos, sube al rostro.", ()),
    'liver': ('cuerpo', "Busca el hígado", "el gancho al cuerpo pega +30%",
              "Gancho de zurda al hígado. Uno bien puesto y se dobla solito.", ('body',)),
    'upper_in': ('cuerpo', "Uppercuts en corto", "uppercuts (arriba y abajo) +25%",
                 "Cuando se meta, no lo amarres: uppercut por en medio de la guardia.", ('upper', 'bupper')),
    # defensa
    'counter': ('defensa', "Espéralo y contragolpea", "los contragolpes pegan x1.75",
                "Déjalo venir. Cuando falle, ahí lo castigas. Paciencia.", ()),
    'guard': ('defensa', "Guardia de hierro", "lo que bloqueas te quita 40% menos",
              "Codos pegados, guantes en la frente. Que se canse pegándole a tus guantes.", ()),
    'slip': ('defensa', "Cintura: esquiva y sal", "esquivar gasta -60% de aire",
             "Mueve la cintura. Que no encuentre la cabeza y que se le vaya el aire en los fallos.", ('slip',)),
    'chin': ('defensa', "Mentón abajo", "los golpes a la cabeza te quitan -10%",
             "Mentón pegado al pecho, siempre. Si te conecta, que sea en la frente.", ()),
    # juego de pies
    'move': ('pies', "Muévete y pivotea", "pies gastan -35% de aire; giras más rápido",
             "Piernas, campeón. Pivotea, sal de las cuerdas y pégale desde el ángulo.", ()),
    'angles': ('pies', "Pégale desde el ángulo", "golpes tras pivote o ángulo +15%",
               "No le pegues de frente, ahí te ve. Sal de lado y pégale donde no tiene guardia.",
               ('pivot', 'dpivot')),
    'stepin': ('pies', "Entra y sal", "entrada y salida gastan -40%; la entrada pega +15%",
               "Entra, pega y sal. Que nunca te encuentre quieto en su distancia.", ('stepin',)),
    'ring': ('pies', "Córtale el ring", "contra las cuerdas pegas mucho más",
             "No lo persigas: córtale el paso. Llévalo a las cuerdas y ahí se acaba el baile.", ()),
    # táctica
    'eye': ('tactica', "Atácale el ojo {lado}", "+15% de daño por su lado ciego",
            "Pivotea hacia su ojo malo y suelta el gancho: por ese lado no te ve venir.", ()),
    'feint': ('tactica', "Fíntalo", "las fintas gastan la mitad y muerde más",
              "Amaga con el hombro, que se asuste. Cuando levante la guardia, ahí va el golpe.", ('feint',)),
    'tempo': ('tactica', "Cambia el ritmo", "le cuesta el doble leerte",
              "Te está leyendo. Cambia el ritmo: lento, lento... ¡y de golpe! Que no te agarre el patrón.", ()),
    'calm': ('tactica', "Pelea con cabeza", "tus golpes gastan -15% de aire (y pegan -5%)",
             "Sin desesperarte. Golpes limpios, ritmo tuyo. La pelea es larga.", ()),
}
RECUP = ('cut', 'air', 'ice')
REAR = ('cross', 'upper', 'bcross', 'bupper')
POWER = ('cross', 'hook', 'upper', 'body', 'bcross', 'bupper')
STYLE_INSIDE = ('presionador', 'fajador')
STYLE_OUTSIDE = ('estilista', 'defensivo', 'contragolpeador')


def eye_word(side):
    return "izquierdo" if side < 0 else "derecho"


def knows(f, req):
    locked = getattr(f.prof, 'locked', None) or ()
    return not req or any(k not in locked for k in req)


def scores(f, o, reads, m=None):
    """Qué tanto conviene cada plan ahora (más alto = más recomendable)."""
    rs, ors = f.rs, o.rs
    acc = rs['landed'] / rs['thrown'] if rs['thrown'] >= 6 else 0.4
    behind = ors['dmg'] > rs['dmg'] + 6
    even = abs(ors['dmg'] - rs['dmg']) <= 6
    late = m is not None and m.round >= m.rounds - 1
    ost, fst = o.prof.style, f.prof.style
    cut = max(f.cut)
    sw_o = max(eye_swell(o, -1), eye_swell(o, 1))
    sc = {
        'cut': max(f.eye) / EYE_FULL * 1.3 + cut / CUT_DOCTOR * 2.2 + (0.5 if any(f.bleeding) else 0),
        'air': (100 - f.max_stamina) / 25 + 0.15,
        'ice': (100 - f.health) / 70 + (100 - f.cap) / 60,
        'press': 0.25 + (100 - o.stamina) / 100 + (0.3 if o.health < 50 else 0),
        'power': 0.3 + (0.35 if o.health < 60 else 0) + (0.2 if fst in STYLE_INSIDE else 0),
        'jab': 0.3 + (0.4 if f.prof.reach > o.prof.reach + 0.02 else 0) + (0.2 if acc < 0.3 else 0),
        'combo': 0.3 + (0.3 if rs['landed'] >= 8 else 0) + (0.15 if fst == 'presionador' else 0),
        'ko': 0.15 + (0.7 if o.health < 35 else 0) + (0.4 if late and behind else 0),
        'start': 0.3 + (0.3 if behind else 0),
        'finish': 0.3 + (0.35 if even else 0),
        'body': 0.3 + rs['blocked'] / 8 + max(0.0, o.max_stamina - 70) / 60,
        'liver': 0.25 + o.liver / LIVER_FULL,
        'upper_in': 0.25 + (0.35 if ost in STYLE_INSIDE else 0),
        'counter': 0.25 + ors['thrown'] / 40 + (0.15 if fst == 'contragolpeador' else 0),
        'guard': 0.25 + 0.4 * ors['landed'] / (rs['landed'] + 5) + (0.3 if f.health < 50 else 0),
        'slip': 0.25 + (0.3 if ors['thrown'] > 20 else 0) + (0.15 if fst == 'defensivo' else 0),
        'chin': 0.2 + (100 - f.cap) / 80,
        'move': 0.3 + f.ropes_t / 15 + reads / 5 + 0.2 * ors['landed'] / (rs['landed'] + 5),
        'angles': 0.25 + (0.3 if o.prof.defense >= 8 else 0) + (0.15 if rs['fw'] >= 2 else 0),
        'stepin': 0.25 + (0.3 if f.prof.reach < o.prof.reach - 0.02 else 0),
        'ring': 0.25 + (0.3 if ost in STYLE_OUTSIDE else 0) + o.ropes_t / 20,
        'feint': 0.3 + (0.3 if ost in STYLE_OUTSIDE else 0),
        'tempo': 0.3 + reads / 3,
        'calm': 0.3 + (100 - f.max_stamina) / 40,
    }
    if sw_o > 0.15:
        sc['eye'] = 0.6 + sw_o
    return sc


def make_opt(oid, f, o, sc):
    tipo, title, desc, _, _ = PLANES[oid]
    o_side = 1 if eye_swell(o, 1) > eye_swell(o, -1) else -1
    d = dict(id=oid, tipo=tipo, title=title.format(lado=eye_word(o_side)), desc=desc, score=sc)
    if oid == 'cut' and max(f.cut) > 0:
        d['title'] = "Cutman: ciérrame el corte"
        d['desc'] = "para la sangre y baja la hinchazón de los ojos"
    return d


def corner_options(f, o, reads=0, m=None, rng=None):
    """La mejor recuperación y dos planes de tipos distintos (según la pelea, con algo de azar)."""
    rng = rng or random
    sc = scores(f, o, reads, m)
    best_rec = max(RECUP, key=lambda k: sc[k])
    last = getattr(f, 'last_plan', None)
    size = {}
    for k in sc:
        size[PLANES[k][0]] = size.get(PLANES[k][0], 0) + 1
    pool = []
    for k, v in sc.items():
        if k in RECUP or not knows(f, PLANES[k][4]):
            continue
        # los tipos con muchos planes no deben salir siempre; repetir el plan pasado, casi nunca
        w = max(0.05, v) ** 2 / size[PLANES[k][0]] ** 0.5 * (0.25 if k == last else 1.0)
        pool.append((k, w))
    chosen = []
    for _ in range(2):
        cand = [(k, w) for k, w in pool if all(PLANES[k][0] != PLANES[c][0] for c in chosen)] or pool
        tot = sum(w for _, w in cand)
        r = rng.uniform(0, tot)
        for k, w in cand:
            r -= w
            if r <= 0:
                break
        chosen.append(k)
        pool = [(kk, ww) for kk, ww in pool if kk != k]
    return [make_opt(k, f, o, sc[k]) for k in [best_rec] + chosen]


def reply(oid):
    return PLANES[oid][3]


def apply_plan(f, oid):
    """Lo que se elige en la esquina (la recuperación es inmediata; el plan dura el round)."""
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
    elif oid in PLANES:
        f.mods[oid] = True
        f.last_plan = oid


# ── efectos en la pelea ──────────────────────────────────────────────────────
def attack_mult(m, att, dfn, kind, head, bonus):
    """Multiplicador de daño por el plan del que pega (salvo el contragolpe, que va aparte)."""
    md = att.mods
    if not md:
        return 1.0
    k = 1.0
    if 'press' in md:
        k *= 1.08
    if 'power' in md and kind in REAR:
        k *= 1.15
    if 'jab' in md and kind in ('jab', 'bjab'):
        k *= 1.35
    if 'combo' in md and getattr(att, 'combo_n', 0) >= 3:
        k *= 1.25
    if 'ko' in md and kind in POWER:
        k *= 1.20
    if 'start' in md and m.clock > m.round_len - 20:
        k *= 1.15
    if 'finish' in md and m.clock < 20:
        k *= 1.15
    if 'body' in md and not head:
        k *= 1.15
    if 'liver' in md and kind == 'body':
        k *= 1.30
    if 'upper_in' in md and kind in ('upper', 'bupper'):
        k *= 1.25
    if 'angles' in md and bonus and bonus['angle']:
        k *= 1.15
    if 'stepin' in md and bonus and 'ENTRADA' in bonus['tags']:
        k *= 1.15
    if 'ring' in md and dfn.ropes:
        k *= 1.12 if dfn.ropes == 1 else 1.18
    if 'feint' in md and bonus and bonus['open']:
        k *= 1.10
    if 'calm' in md:
        k *= 0.95
    return k


def defend_mult(dfn, head):
    md = dfn.mods
    if not md:
        return 1.0
    k = 1.0
    if 'ko' in md:
        k *= 1.10
    if 'chin' in md and head:
        k *= 0.90
    return k


def block_mult(dfn):
    return 0.6 if 'guard' in dfn.mods else 1.0


def cost_mult(f, kind):
    """Multiplicador del aire que gasta un golpe o movimiento."""
    md = f.mods
    if not md:
        return 1.0
    k = 1.0
    if 'press' in md and kind not in ('slip',):
        k *= 1.10 if kind not in ('pivot', 'dpivot', 'feint', 'stepin', 'stepback') else 1.0
    if 'jab' in md and kind in ('jab', 'bjab'):
        k *= 0.70
    if 'calm' in md and kind not in ('slip', 'pivot', 'dpivot', 'feint', 'stepin', 'stepback'):
        k *= 0.85
    if 'move' in md and kind in ('pivot', 'dpivot', 'feint', 'stepin', 'stepback'):
        k *= 0.65
    if 'stepin' in md and kind in ('stepin', 'stepback'):
        k *= 0.60
    if 'feint' in md and kind == 'feint':
        k *= 0.50
    if 'slip' in md and kind == 'slip':
        k *= 0.40
    return k
