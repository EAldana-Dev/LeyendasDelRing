"""Datos del juego: boxeadores, golpes, juego de pies, estilos de la CPU y dificultades.
"""


class Boxer:
    def __init__(self, **kw):
        self.beard = None
        self.mustache = False
        self.socks = None
        self.custom = False          # creado por el jugador en el editor
        self.id = None
        self.record = None           # récord para la presentación (las leyendas: el real)
        self.__dict__.update(kw)
        if not self.id:
            self.id = slug(self.short)


def slug(text):
    """Identificador estable a partir de un nombre: 'CHÁVEZ' -> 'chavez'."""
    t = text.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))
    return "".join(ch if ch.isalnum() else "_" for ch in t).strip("_") or "boxeador"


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
    # ── más leyendas (siempre al final: las carreras guardadas usan estas posiciones) ──
    Boxer(name="Sugar Ray Leonard", short="LEONARD", nick="Sugar", country="EE.UU.", style="estilista",
          height=1.78, reach=1.04, bulk=0.95, speed=10, power=8, chin=8, stamina=9, defense=9,
          skin=0x5A3822, hair="short", hair_c=0x120C09, mustache=True,
          trunks=0xF0F0F0, stripe=0xC41E1E, gloves=0xC41E1E, shoes=0xF2F2F2, socks=0xF2F2F2,
          desc="Manos rapidísimas, carisma y combinaciones relampagueantes."),
    Boxer(name="Roberto Durán", short="DURÁN", nick="Manos de Piedra", country="Panamá", style="fajador",
          height=1.70, reach=0.97, bulk=1.02, speed=8, power=9, chin=10, stamina=9, defense=8,
          skin=0xA66E48, hair="short", hair_c=0x0F0B08, beard=0x1A120D,
          trunks=0xF2F2F2, stripe=0x1B3FA0, gloves=0xC41E1E, shoes=0x151515,
          desc="Manos de piedra y un fuego que no se apaga. En corto te come vivo."),
    Boxer(name="Marvin Hagler", short="HAGLER", nick="Marvelous", country="EE.UU.", style="presionador",
          height=1.75, reach=1.03, bulk=1.08, speed=8, power=9, chin=10, stamina=9, defense=8,
          skin=0x3E2618, hair="bald", hair_c=0x111111, beard=0x111111, mustache=True,
          trunks=0x6E1420, stripe=0xF0F0F0, gloves=0x6E1420, shoes=0x151515,
          desc="Calvo, zurdo y terrible. Presión incansable y mentón de acero."),
    Boxer(name="Joe Frazier", short="FRAZIER", nick="Smokin' Joe", country="EE.UU.", style="fajador",
          height=1.82, reach=0.96, bulk=1.15, speed=7, power=10, chin=9, stamina=10, defense=7,
          skin=0x4A2E1E, hair="short", hair_c=0x100B08,
          trunks=0x0F5A2A, stripe=0xE8C547, gloves=0xC41E1E, shoes=0x151515,
          desc="Avanza sin parar y suelta el gancho de izquierda más temido."),
    Boxer(name="George Foreman", short="FOREMAN", nick="Big George", country="EE.UU.", style="fajador",
          height=1.92, reach=1.05, bulk=1.22, speed=6, power=10, chin=10, stamina=7, defense=7,
          skin=0x3C2418, hair="bald", hair_c=0x111111, mustache=True,
          trunks=0xC41E1E, stripe=0x1D3F9C, gloves=0xC41E1E, shoes=0xF0F0F0,
          desc="Poder bruto: cada golpe es un mazazo. Lento, pero devastador."),
    Boxer(name="Evander Holyfield", short="HOLYFIELD", nick="The Real Deal", country="EE.UU.", style="presionador",
          height=1.89, reach=1.05, bulk=1.10, speed=8, power=9, chin=10, stamina=10, defense=8,
          skin=0x4E3020, hair="buzz", hair_c=0x120C09,
          trunks=0x4B2A86, stripe=0xF0F0F0, gloves=0xF0F0F0, shoes=0xF0F0F0,
          desc="Corazón de guerrero. Nunca da un paso atrás."),
    Boxer(name="Lennox Lewis", short="LEWIS", nick="The Lion", country="Reino Unido", style="estilista",
          height=1.96, reach=1.10, bulk=1.17, speed=7, power=10, chin=8, stamina=8, defense=9,
          skin=0x4A2E1E, hair="short", hair_c=0x100B08, beard=0x151515,
          trunks=0x111111, stripe=0xD4A72C, gloves=0xC41E1E, shoes=0x151515,
          desc="Jab de martillo y un recto demoledor. Controla la distancia como un rey."),
    Boxer(name="Óscar De La Hoya", short="DE LA HOYA", nick="Golden Boy", country="EE.UU.", style="estilista",
          height=1.79, reach=1.03, bulk=0.98, speed=9, power=8, chin=8, stamina=8, defense=8,
          skin=0xC9946A, hair="short", hair_c=0x14100C,
          trunks=0xF0F0F0, stripe=0xD4A72C, gloves=0xC41E1E, shoes=0xF0F0F0, socks=0xF0F0F0,
          desc="Jab de seda y un gancho de izquierda de oro."),
    Boxer(name="Érik Morales", short="MORALES", nick="El Terrible", country="México", style="fajador",
          height=1.73, reach=1.01, bulk=0.95, speed=8, power=8, chin=9, stamina=9, defense=7,
          skin=0xB27A50, hair="short", hair_c=0x100C0A,
          trunks=0x1B8A3C, stripe=0xF0F0F0, gloves=0xC41E1E, shoes=0x151515,
          desc="Guerrero de Tijuana: combinaciones largas y guerra en cada round."),
    Boxer(name="Gennady Golovkin", short="GGG", nick="Triple G", country="Kazajistán", style="presionador",
          height=1.79, reach=0.99, bulk=1.06, speed=8, power=10, chin=10, stamina=9, defense=8,
          skin=0xE8C2A0, hair="buzz", hair_c=0x3A2A1C,
          trunks=0x111111, stripe=0xE8C547, gloves=0xC41E1E, shoes=0x151515,
          desc="Presión quirúrgica y poder en las dos manos. Corta el ring como nadie."),
    Boxer(name="Naoya Inoue", short="INOUE", nick="The Monster", country="Japón", style="contragolpeador",
          height=1.65, reach=0.95, bulk=0.88, speed=10, power=10, chin=8, stamina=9, defense=9,
          skin=0xF0CFAE, hair="short", hair_c=0x0F0B09,
          trunks=0xF0F0F0, stripe=0xC41E1E, gloves=0xC41E1E, shoes=0xF0F0F0,
          desc="Pequeño gigante: velocidad, precisión y un poder monstruoso."),
    Boxer(name="Salvador Sánchez", short="SÁNCHEZ", nick="Chava", country="México", style="contragolpeador",
          height=1.70, reach=0.98, bulk=0.92, speed=9, power=8, chin=9, stamina=10, defense=9,
          skin=0xA06A44, hair="short", hair_c=0x120D0A,
          trunks=0xC41E1E, stripe=0x1B8A3C, gloves=0xF0F0F0, shoes=0xF0F0F0,
          desc="Elegancia y temple. Lee la pelea y castiga en el momento justo."),
]
# récord profesional de cada leyenda (para la presentación del anunciador)
LEGEND_RECORDS = {
    'ali': "56-5 (37 KO)", 'tyson': "50-6 (44 KO)", 'chavez': "107-6-2 (86 KO)", 'canelo': "62-2-2 (39 KO)",
    'mayweather': "50-0 (27 KO)", 'pacquiao': "62-8-2 (39 KO)", 'fury': "34-2-1 (24 KO)", 'usyk': "22-0 (14 KO)",
    'marquez': "56-7-1 (40 KO)", 'leonard': "36-3-1 (25 KO)", 'duran': "103-16 (70 KO)",
    'hagler': "62-3-2 (52 KO)", 'frazier': "32-4-1 (27 KO)", 'foreman': "76-5 (68 KO)",
    'holyfield': "44-10-2 (29 KO)", 'lewis': "41-2-1 (32 KO)", 'de_la_hoya': "39-6 (30 KO)",
    'morales': "52-9 (36 KO)", 'ggg': "42-2-1 (37 KO)", 'inoue': "28-0 (25 KO)", 'sanchez': "44-1-1 (32 KO)",
}
for _b in BOXERS:
    _b.record = LEGEND_RECORDS.get(_b.id)
BUILTIN_COUNT = len(BOXERS)        # después vienen los boxeadores creados por el jugador


# ── categorías de peso ───────────────────────────────────────────────────────
# (nombre, límite en kg); la última no tiene límite
WEIGHT_CLASSES = [("Peso gallo", 55.3), ("Peso pluma", 57.2), ("Peso ligero", 61.2), ("Peso welter", 66.7),
                  ("Peso mediano", 72.6), ("Peso semicompleto", 79.4), ("Peso completo", 999.0)]
# las leyendas, en la categoría donde hicieron historia
LEGEND_CLASS = {'ali': 6, 'tyson': 6, 'chavez': 2, 'canelo': 4, 'mayweather': 3, 'pacquiao': 3, 'fury': 6,
                'usyk': 6, 'marquez': 2, 'leonard': 3, 'duran': 2, 'hagler': 4, 'frazier': 6, 'foreman': 6,
                'holyfield': 6, 'lewis': 6, 'de_la_hoya': 3, 'morales': 1, 'ggg': 4, 'inoue': 0, 'sanchez': 1}


def est_weight(height, bulk):
    """Peso aproximado (kg) de un boxeador creado, por su estatura y complexión."""
    return 23.0 * height ** 2 * bulk ** 1.5


def weight_class(prof):
    """Índice de la categoría de peso de un boxeador (0 gallo … 6 completo)."""
    wc = getattr(prof, 'wclass', None)
    if wc is None:
        wc = LEGEND_CLASS.get(prof.id) if not getattr(prof, 'custom', False) else None
    if wc is None:
        kg = est_weight(prof.height, prof.bulk)
        wc = next(i for i, (_, lim) in enumerate(WEIGHT_CLASSES) if kg <= lim)
    return wc


def weight_name(prof):
    return WEIGHT_CLASSES[weight_class(prof)][0]


def boxer_index(bid):
    """Posición actual de un boxeador por su id (o None si ya no existe)."""
    for i, b in enumerate(BOXERS):
        if b.id == bid:
            return i
    return None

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
    'bjab':  dict(name='Jab al cuerpo', arm='lead', target='body', cone=0.40, s=0.11, a=0.06, r=0.19, dmg=4.0,
                  cost=2.8, base=0.10, k=0.56, power=False),
    'bcross': dict(name='Recto al cuerpo', arm='rear', target='body', cone=0.42, s=0.18, a=0.07, r=0.26, dmg=8.0,
                   cost=5.8, base=0.10, k=0.60, power=True),
    'bupper': dict(name='Uppercut al cuerpo', arm='rear', target='body', cone=0.50, s=0.22, a=0.08, r=0.30, dmg=9.4,
                   cost=7.4, base=0.10, k=0.38, power=True),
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

STYLES = {
    'estilista': dict(dirty=0.03, clinch=0.8, label='Estilista', fwp=0.35, feet={'pivot': 3, 'feint': 2, 'dpivot': 1, 'stepin': 1.5, 'stepback': 2}, dist=0.88, aggr=0.50, combo=(1, 3), guard=0.45, slip=0.55,
                      counter=0.45, circle=0.55,
                      mix={'jab': 5.0, 'cross': 3.0, 'hook': 1.4, 'upper': 0.7, 'body': 1.2,
                          'bjab': 1.2, 'bcross': 0.8, 'bupper': 0.2}),
    'fajador': dict(dirty=0.1, clinch=1.0, label='Fajador / pegador', fwp=0.4, feet={'feint': 3, 'stepin': 2.5, 'dpivot': 2, 'pivot': 1, 'stepback': 0.5}, dist=0.66, aggr=0.70, combo=(1, 3), guard=0.65, slip=0.60,
                    counter=0.50, circle=0.2,
                    mix={'jab': 1.8, 'cross': 2.5, 'hook': 3.5, 'upper': 3.0, 'body': 2.2,
                          'bjab': 0.6, 'bcross': 1.2, 'bupper': 1.6}),
    'presionador': dict(dirty=0.08, clinch=1.2, label='Presionador', fwp=0.3, feet={'stepin': 3, 'feint': 1.5, 'pivot': 1, 'stepback': 0.3}, dist=0.64, aggr=0.78, combo=(2, 4), guard=0.55, slip=0.30,
                        counter=0.30, circle=0.12,
                        mix={'jab': 2.4, 'cross': 2.4, 'hook': 3.0, 'upper': 1.4, 'body': 3.6,
                          'bjab': 1.0, 'bcross': 1.6, 'bupper': 1.2}),
    'contragolpeador': dict(dirty=0.04, clinch=0.9, label='Contragolpeador', fwp=0.3, feet={'feint': 2, 'pivot': 2.5, 'dpivot': 1, 'stepback': 2.5}, dist=0.80, aggr=0.42, combo=(1, 3), guard=0.65,
                            slip=0.65, counter=0.75, circle=0.35,
                            mix={'jab': 3.0, 'cross': 3.4, 'hook': 2.6, 'upper': 1.6, 'body': 1.8,
                          'bjab': 0.8, 'bcross': 1.4, 'bupper': 0.8}),
    'defensivo': dict(dirty=0.02, clinch=1.4, label='Defensivo', fwp=0.3, feet={'pivot': 3, 'feint': 1.5, 'stepback': 3}, dist=0.90, aggr=0.36, combo=(1, 2), guard=0.80, slip=0.75,
                      counter=0.70, circle=0.5,
                      mix={'jab': 4.5, 'cross': 3.4, 'hook': 1.2, 'upper': 0.8, 'body': 1.0,
                          'bjab': 1.6, 'bcross': 1.0, 'bupper': 0.3}),
}

DIFFICULTIES = [
    ('Fácil', dict(react=0.15, think=0.30, aggr=0.65, dmg=0.85, read=0.25)),
    ('Normal', dict(react=0.35, think=0.20, aggr=0.90, dmg=1.00, read=0.55)),
    ('Difícil', dict(react=0.55, think=0.14, aggr=1.05, dmg=1.10, read=0.80)),
    ('Leyenda', dict(react=0.72, think=0.10, aggr=1.20, dmg=1.20, read=1.00)),
]

# Modos del entrenamiento: (nombre, descripción)
SPAR_MODES = [
    ("Costal", "no se mueve ni pega: practica combinaciones, alcance y ángulos"),
    ("Sparring defensivo", "se mueve y se cubre, pero nunca te pega"),
    ("Sparring activo", "tira jabs y rectos despacio: practica esquivar y contragolpear"),
]
