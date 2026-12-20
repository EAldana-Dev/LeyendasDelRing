"""Sonido: efectos generados con Python puro (campana, golpes, lona, público).

Los .wav se crean la primera vez en ~/.cache/leyendas_del_ring/sonidos/ y se
reproducen con paplay, pw-play o aplay si alguno está instalado. Sin
reproductor, la campana vuelve a ser el pitido de la terminal.
"""

import math
import os
import random
import shutil
import struct
import subprocess
import threading
import time
import wave

RATE = 22050
VERSION = 1
CACHE_DIR = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'),
                         'leyendas_del_ring', 'sonidos')
PLAYERS = (('paplay', []), ('pw-play', []), ('aplay', ['-q']))
MAX_ACTIVE = 5


# ── síntesis ─────────────────────────────────────────────────────────────
def _bell():
    n = int(RATE * 1.6)
    parts = ((880, 1.0, 2.2), (1760 * 1.01, 0.45, 3.5), (2640 * 0.99, 0.25, 5.0), (587, 0.35, 1.6))
    out = []
    for i in range(n):
        t = i / RATE
        att = min(1.0, t / 0.004)
        out.append(att * sum(a * math.exp(-d * t) * math.sin(2 * math.pi * f * t) for f, a, d in parts) / 2.05)
    return out


def _thump(base_f, dur, noise_k, decay, rnd):
    """Golpe: un 'bum' grave que baja de tono más un chasquido de ruido."""
    n = int(RATE * dur)
    out, lp, ph = [], 0.0, 0.0
    for i in range(n):
        t = i / RATE
        f = base_f * (1.0 + 1.5 * math.exp(-t * 40))
        ph += 2 * math.pi * f / RATE
        lp += 0.35 * (rnd.uniform(-1, 1) - lp)
        env = math.exp(-t * decay)
        out.append(env * (0.8 * math.sin(ph) + noise_k * lp * math.exp(-t * 60)))
    return out


def _crowd(dur, rnd, swell=0.25):
    """Rugido del público: ruido filtrado con un 'oooh' que sube y baja."""
    n = int(RATE * dur)
    out, a, b, c = [], 0.0, 0.0, 0.0
    voices = [(rnd.uniform(180, 420), rnd.uniform(0, 6.28), rnd.uniform(3, 7)) for _ in range(14)]
    for i in range(n):
        t = i / RATE
        a += 0.10 * (rnd.uniform(-1, 1) - a)
        b += 0.10 * (a - b)
        c = 0.985 * c + 0.015 * b
        hum = sum(math.sin(2 * math.pi * (f + 6 * math.sin(t * v)) * t + p) for f, p, v in voices) / 14
        env = min(1.0, t / swell) * min(1.0, (dur - t) / 0.6)
        out.append(env * (2.6 * (b - c) + 0.35 * hum))
    return out


def _normalize(xs, peak):
    m = max(1e-6, max(abs(x) for x in xs))
    return [x * peak / m for x in xs]


SOUNDS = {
    'campana': lambda r: _normalize(_bell(), 0.75),
    'golpe': lambda r: _normalize(_thump(95, 0.16, 1.3, 26, r), 0.55),
    'golpe_fuerte': lambda r: _normalize(_thump(70, 0.30, 1.7, 13, r), 0.9),
    'cuerpo': lambda r: _normalize(_thump(60, 0.22, 0.7, 18, r), 0.7),
    'bloqueo': lambda r: _normalize(_thump(150, 0.09, 0.9, 45, r), 0.35),
    'lona': lambda r: _normalize(_thump(45, 0.55, 1.0, 7, r), 1.0),
    'publico': lambda r: _normalize(_crowd(2.4, r), 0.55),
    'ovacion': lambda r: _normalize(_crowd(4.5, r, 0.15), 0.8),
}


def _write_wav(path, samples):
    data = struct.pack(f'<{len(samples)}h', *(int(max(-1.0, min(1.0, s)) * 32000) for s in samples))
    tmp = path + '.tmp'
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    os.replace(tmp, path)


# ── reproducción ─────────────────────────────────────────────────────────
class Sound:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.player = None
        for name, args in PLAYERS:
            exe = shutil.which(name)
            if exe:
                self.player = [exe] + args
                break
        self.ready = {}          # nombre -> ruta del .wav
        self.active = []
        self.last = {}

    @property
    def available(self):
        return self.player is not None

    def path(self, name):
        p = self.ready.get(name)
        if p:
            return p
        p = os.path.join(CACHE_DIR, f"{name}_v{VERSION}.wav")
        if not os.path.exists(p):
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                _write_wav(p, SOUNDS[name](random.Random(name)))
            except OSError:
                return None
        self.ready[name] = p
        return p

    def prepare(self):
        """Genera de una vez todos los efectos (tarda un segundo la primera vez)."""
        if self.available:
            for name in SOUNDS:
                self.path(name)

    def prepare_background(self):
        """Lo mismo, en un hilo aparte para no trabar el menú."""
        if self.available:
            threading.Thread(target=self.prepare, daemon=True).start()

    def play(self, name, min_gap=0.06):
        """Reproduce un efecto sin bloquear el juego. Devuelve False si no sonó."""
        if not self.enabled or not self.available or name not in SOUNDS:
            return False
        now = time.monotonic()
        if now - self.last.get(name, -9) < min_gap:
            return False
        self.active = [p for p in self.active if p.poll() is None]
        if len(self.active) >= MAX_ACTIVE:
            return False
        path = self.ready.get(name)          # si todavía se está generando, este no suena
        if not path:
            return False
        try:
            self.active.append(subprocess.Popen(self.player + [path], stdin=subprocess.DEVNULL,
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                start_new_session=True))
        except OSError:
            self.player = None
            return False
        self.last[name] = now
        return True

    def stop_all(self):
        for p in self.active:
            if p.poll() is None:
                p.terminate()
        self.active = []
