"""Terminal: modo crudo, lectura de teclas (incluido el protocolo kitty) y salida a color.
"""

import os
import re
import select
import sys
import termios
import time
import tty

from .util import rgb, to256


class Frame:
    def __init__(self, cols, rows):
        n = cols * rows
        self.cols = cols
        self.rows = rows
        self.ch = [' '] * n
        self.fg = [0xDDDDDD] * n
        self.bg = [0] * n
        self.bo = [False] * n

    def fill(self, y0, y1, bg):
        a = max(0, y0) * self.cols
        b = min(self.rows, y1) * self.cols
        if b > a:
            self.ch[a:b] = [' '] * (b - a)
            self.bg[a:b] = [bg] * (b - a)
            self.bo[a:b] = [False] * (b - a)

    def text(self, x, y, s, fg, bg=None, bold=False):
        if y < 0 or y >= self.rows:
            return
        cols = self.cols
        base = y * cols
        for k, c in enumerate(s):
            xx = x + k
            if 0 <= xx < cols:
                i = base + xx
                if bg is None and self.ch[i] == '▀':
                    self.bg[i] = self.fg[i]
                self.ch[i] = c
                self.fg[i] = fg
                self.bo[i] = bold
                if bg is not None:
                    self.bg[i] = bg

    def blit(self, cv, row0, xoff=0):
        cols = self.cols
        W = cv.w
        px = cv.px
        ch, fg, bg, bo = self.ch, self.fg, self.bg, self.bo
        for r in range(cv.h // 2):
            y = row0 + r
            if y >= self.rows:
                break
            base = y * cols
            t0 = 2 * r * W
            b0 = t0 + W
            for x in range(cols):
                sx = x - xoff
                if sx < 0 or sx >= W:
                    continue
                t = px[t0 + sx]
                b = px[b0 + sx]
                i = base + x
                if t == b:
                    ch[i] = ' '
                    bg[i] = t
                else:
                    ch[i] = '▀'
                    fg[i] = t
                    bg[i] = b
                bo[i] = False


class Display:
    def __init__(self, write, truecolor):
        self.write = write
        self.tc = truecolor
        self.fgc = {}
        self.bgc = {}
        self.prev = None
        self.bell_pending = False

    def _fg(self, c):
        if self.tc:
            r, g, b = rgb(c)
            v = f"\x1b[38;2;{r};{g};{b}m"
        else:
            v = f"\x1b[38;5;{to256(c)}m"
        self.fgc[c] = v
        return v

    def _bg(self, c):
        if self.tc:
            r, g, b = rgb(c)
            v = f"\x1b[48;2;{r};{g};{b}m"
        else:
            v = f"\x1b[48;5;{to256(c)}m"
        self.bgc[c] = v
        return v

    def present(self, fr):
        cols, rows = fr.cols, fr.rows
        out = []
        prev = self.prev
        if prev is None or prev.cols != cols or prev.rows != rows:
            out.append("\x1b[0m\x1b[2J")
            prev = None
        ch, fg, bg, bo = fr.ch, fr.fg, fr.bg, fr.bo
        fgc, bgc = self.fgc, self.bgc
        for y in range(rows):
            i0 = y * cols
            i1 = i0 + cols
            if (prev is not None and prev.ch[i0:i1] == ch[i0:i1] and prev.bg[i0:i1] == bg[i0:i1]
                    and prev.fg[i0:i1] == fg[i0:i1] and prev.bo[i0:i1] == bo[i0:i1]):
                continue
            parts = [f"\x1b[{y + 1};1H\x1b[0m"]
            cf = cb = -1
            cbo = False
            for i in range(i0, i1):
                c = ch[i]
                b = bg[i]
                if c == ' ':
                    if b != cb:
                        parts.append(bgc.get(b) or self._bg(b))
                        cb = b
                    parts.append(' ')
                    continue
                f = fg[i]
                o = bo[i]
                if o != cbo:
                    parts.append("\x1b[1m" if o else "\x1b[22m")
                    cbo = o
                if f != cf:
                    parts.append(fgc.get(f) or self._fg(f))
                    cf = f
                if b != cb:
                    parts.append(bgc.get(b) or self._bg(b))
                    cb = b
                parts.append(c)
            out.append(''.join(parts))
        if self.bell_pending:
            out.append("\a")
            self.bell_pending = False
        self.prev = fr
        if out:
            self.write(''.join(out))


class Terminal:
    KEYNAMES = {13: 'enter', 10: 'enter', 27: 'esc', 32: ' ', 127: 'backspace', 8: 'backspace', 9: 'tab'}
    ARROWS = {'A': 'up', 'B': 'down', 'C': 'right', 'D': 'left'}
    CSI = re.compile(rb"\x1b\[([0-9;:?<>=]*)([A-Za-z~])")

    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.ofd = sys.stdout.fileno()
        self.kitty = False
        self.buf = b""
        self.old = None
        self.typed = []          # texto tecleado en el último poll (con mayúsculas y acentos)

    def write(self, s):
        data = s.encode('utf-8')
        while data:
            try:
                n = os.write(self.ofd, data)
                data = data[n:]
            except BlockingIOError:
                time.sleep(0.001)
            except InterruptedError:
                continue

    def __enter__(self):
        self.old = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
        cols, rows = self.size()
        if cols < 150 or rows < 44:
            self.write("\x1b[8;48;170t")      # pide agrandar la ventana (si la terminal lo permite)
        self.kitty = self._detect_kitty()
        if self.kitty:
            self.write("\x1b[>11u")
        return self

    def __exit__(self, *exc):
        if self.kitty:
            self.write("\x1b[<u")
        self.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
        return False

    def _read(self, timeout):
        r, _, _ = select.select([self.fd], [], [], timeout)
        if r:
            try:
                return os.read(self.fd, 4096)
            except OSError:
                return b""
        return b""

    def _detect_kitty(self):
        if os.environ.get('BOXEO_NO_KITTY'):
            return False
        self.write("\x1b[?u\x1b[c")
        data = b""
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            data += self._read(0.05)
            if re.search(rb"\x1b\[\?[\d;]*c", data):
                break
        return re.search(rb"\x1b\[\?\d*u", data) is not None

    def size(self):
        try:
            s = os.get_terminal_size(self.ofd)
            return s.columns, s.lines
        except OSError:
            return 80, 24

    def _csi(self, params, final):
        if params[:1] in ('?', '>', '<', '='):
            return []
        parts = params.split(';') if params else []
        ev = 1
        mods = 1
        if len(parts) >= 2:
            mp = parts[1].split(':')
            try:
                mods = int(mp[0]) if mp[0] else 1
            except ValueError:
                mods = 1
            if len(mp) > 1 and mp[1]:
                try:
                    ev = int(mp[1])
                except ValueError:
                    ev = 1
        if final in self.ARROWS:
            return [(self.ARROWS[final], ev)]
        if final == 'u' and parts:
            try:
                cp = int(parts[0].split(':')[0])
            except ValueError:
                return []
            if cp in self.KEYNAMES:
                key = self.KEYNAMES[cp]
            elif 57399 <= cp <= 57408:                 # teclado numérico (kitty): 0-9
                key = str(cp - 57399)
            elif cp in (57409, 57414):                 # punto y enter del teclado numérico
                key = '.' if cp == 57409 else 'enter'
            elif 32 < cp < 0xE000:
                key = chr(cp).lower()
            else:
                return []
            if (mods - 1) & 4 and key == 'c':
                key = 'ctrl-c'
            elif ev in (1, 2) and 32 <= cp < 0xE000 and (cp == 32 or cp not in self.KEYNAMES) and not (mods - 1) & 12:
                self.typed.append(chr(cp).upper() if (mods - 1) & 1 else chr(cp))
            return [(key, ev)]
        return []

    def poll(self):
        self.buf += self._read(0)
        self.typed = []
        events = []
        b = self.buf
        n = len(b)
        i = 0
        while i < n:
            c = b[i]
            if c == 0x1B:
                if i + 1 < n and b[i + 1] == 0x5B:
                    m = self.CSI.match(b, i)
                    if m is None:
                        if n - i < 32:
                            break
                        i += 1
                        continue
                    events.extend(self._csi(m.group(1).decode(), m.group(2).decode()))
                    i = m.end()
                    continue
                if i + 2 < n and b[i + 1] == 0x4F:
                    k = self.ARROWS.get(chr(b[i + 2]))
                    if k:
                        events.append((k, 1))
                    i += 3
                    continue
                events.append(('esc', 1))
                i += 1
                continue
            if c < 0x80:
                if c in self.KEYNAMES:
                    events.append((self.KEYNAMES[c], 1))
                    if c == 32:
                        self.typed.append(' ')
                elif c == 3:
                    events.append(('ctrl-c', 1))
                elif c >= 32:
                    events.append((chr(c).lower(), 1))
                    self.typed.append(chr(c))
                i += 1
            else:
                ln = 2 if c < 0xE0 else (3 if c < 0xF0 else 4)
                if i + ln > n:
                    break
                try:
                    self.typed.append(b[i:i + ln].decode('utf-8'))      # ñ, á, é...
                except UnicodeDecodeError:
                    pass
                i += ln
        self.buf = b[i:]
        return events


class Input:
    """Estado del teclado. Con protocolo kitty hay eventos reales de soltar
    tecla; si no, se simula 'mantener' con la auto-repetición del teclado."""

    def __init__(self, kitty):
        self.kitty = kitty
        self.down = set()
        self.until = {}
        self.presses = []
        self.typed = []
        self.now = 0.0

    def feed(self, events, now, typed=()):
        self.now = now
        self.presses = []
        self.typed = list(typed)
        for key, typ in events:
            if typ == 1:
                self.presses.append(key)
                if self.kitty:
                    self.down.add(key)
                else:
                    self.until[key] = now + 0.16
            elif typ == 2:
                self.down.add(key)
            elif typ == 3:
                self.down.discard(key)

    def held(self, key):
        if self.kitty:
            return key in self.down
        return self.until.get(key, 0.0) > self.now

    def pressed(self, *keys):
        return any(k in self.presses for k in keys)


def detect_truecolor():
    if os.environ.get('BOXEO_COLOR') == '256':
        return False
    ct = os.environ.get('COLORTERM', '').lower()
    if 'truecolor' in ct or '24bit' in ct:
        return True
    term = os.environ.get('TERM', '')
    return any(x in term for x in ('kitty', 'alacritty', 'foot', 'wezterm', 'ghostty', 'direct'))
