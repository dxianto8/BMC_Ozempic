"""Semaglutide Quest: an 8/16-bit biology adventure.

Run on desktop:   python main.py
Build for web:    python -m pygbag --build game   (see README)
"""
import asyncio
import array
import math
import random
import sys

import pygame

from art import *  # noqa: F401,F403  palette + Art

W, H = 320, 180
WIN = (1280, 720)
WEB = sys.platform == 'emscripten'


def clamp(v, a, b):
    return max(a, min(b, v))


def lerp(a, b, t):
    return a + (b - a) * t


def bands(c, top, bot, rect=None, n=10):
    r = rect or c.get_rect()
    for i in range(n):
        t = i / (n - 1)
        col = [int(lerp(top[j], bot[j], t)) for j in range(3)]
        y0 = r.y + r.h * i // n
        y1 = r.y + r.h * (i + 1) // n
        c.fill(col, (r.x, y0, r.w, y1 - y0))


def wrap(font, text, width):
    out, line = [], ''
    for word in text.split():
        t = (line + ' ' + word).strip()
        if font.size(t)[0] <= width:
            line = t
        else:
            if line:
                out.append(line)
            line = word
    if line:
        out.append(line)
    return out


def blit_c(c, img, x, y):
    c.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2)))


# ------------------------------------------------------------------ sound

class Sfx:
    NOTES = {
        'blip': ([(900, .02)], .05, 'sq'),
        'select': ([(660, .04), (990, .05)], .12, 'sq'),
        'jump': ([(320, .03), (480, .03), (640, .04)], .12, 'sq'),
        'coin': ([(988, .05), (1319, .12)], .12, 'sq'),
        'hit': ([(160, .06), (100, .12)], .2, 'sq'),
        'stomp': ([(240, .04), (130, .07)], .2, 'tri'),
        'zap': ([(1300, .025), (900, .025), (600, .03)], .08, 'sq'),
        'good': ([(660, .07), (880, .07), (1320, .14)], .12, 'sq'),
        'bad': ([(220, .1), (160, .18)], .14, 'sq'),
        'bounce': ([(1400, .03), (1900, .05)], .15, 'tri'),
        'chomp': ([(300, .04), (200, .05)], .14, 'sq'),
        'boom': ([(90, .25)], .3, 'noise'),
        'boss': ([(110, .15), (98, .15), (87, .3)], .2, 'sq'),
        'clear': ([(523, .1), (659, .1), (784, .1), (1047, .25), (0, .05), (784, .1), (1047, .4)], .12, 'sq'),
    }

    def __init__(self):
        self.on = True
        self.ok = False
        self.snd = {}
        self.music = None
        self.music_ch = None
        try:
            pygame.mixer.init(22050, -16, 2, 512)
            self.rate, _, self.ch = pygame.mixer.get_init()
            for k, (notes, vol, wave) in self.NOTES.items():
                self.snd[k] = self.make(self.render(notes, vol, wave))
            self.ok = True
        except Exception as e:  # no audio device: play silently
            print('audio off:', e)

    def tone(self, f, d, vol, wave, decay=True):
        """One note, built from a repeated single cycle so it is fast even in the browser."""
        n = int(self.rate * d)
        if f <= 0:
            return array.array('h', [0]) * n
        out = array.array('h')
        segs = (1, .8, .55, .3) if decay else (1,)
        per = max(2, int(self.rate / f))
        for k, lvl in enumerate(segs):
            m = n // len(segs) if k < len(segs) - 1 else n - (n // len(segs)) * (len(segs) - 1)
            amp = int(32767 * vol * lvl)
            if wave == 'noise':
                out.extend(int(amp * random.uniform(-1, 1)) for _ in range(m))
                continue
            if wave == 'sq':
                cyc = array.array('h', [amp]) * (per // 2) + array.array('h', [-amp]) * (per - per // 2)
            else:
                cyc = array.array('h', [int(amp * (4 * abs(i / per - .5) - 1)) for i in range(per)])
            out.extend(cyc * (m // per + 1))
            del out[len(out) - (len(cyc) * (m // per + 1) - m):]
        return out

    def render(self, notes, vol, wave):
        buf = array.array('h')
        for f, d in notes:
            buf.extend(self.tone(f, d, vol, wave))
        return buf

    def make(self, mono):
        if self.ch == 2:
            st = array.array('h', [0]) * (len(mono) * 2)
            st[0::2] = mono
            st[1::2] = mono
            mono = st
        return pygame.mixer.Sound(buffer=mono.tobytes())

    def play(self, k):
        if self.on and self.ok and k in self.snd:
            self.snd[k].play()

    async def build_music(self):
        """A tiny chiptune loop: square-wave melody plus triangle bass on two synced channels."""
        if not self.ok or self.music:
            return
        m2f = lambda m: 440 * 2 ** ((m - 69) / 12)
        mel = [72, 76, 79, 76, 74, 76, 72, 0, 69, 72, 76, 72, 74, 72, 69, 0,
               72, 76, 79, 81, 79, 76, 74, 76, 72, 74, 76, 74, 72, 0, 67, 0]
        roots = [48, 45, 41, 43]
        lead, bass = array.array('h'), array.array('h')
        for k, m in enumerate(mel):
            lead.extend(self.tone(m2f(m) if m else 0, .2, .055, 'sq'))
            bass.extend(self.tone(m2f(roots[k // 8] - 12 + (12 if k % 2 else 0)), .2, .1, 'tri', decay=False))
            await asyncio.sleep(0)
        n = min(len(lead), len(bass))
        self.music = (self.make(lead[:n]), self.make(bass[:n]))
        if self.on:
            self.play_music()

    def play_music(self):
        pygame.mixer.set_reserved(2)
        pygame.mixer.Channel(0).play(self.music[0], -1)
        pygame.mixer.Channel(1).play(self.music[1], -1)

    def toggle(self):
        self.on = not self.on
        if not self.ok:
            return
        if self.on and self.music:
            self.play_music()
        elif not self.on:
            pygame.mixer.stop()


# ------------------------------------------------------------------ dialog

class Dialog:
    BOX = pygame.Rect(6, 118, 308, 58)

    def __init__(self, g, script, done=None, left=False):
        self.g = g
        self.q = list(script)
        self.done = done
        self.left = left
        self.active = True
        self.i = -1
        self.blip = 0
        self.rects = []
        self.fb = []
        self.next()

    def next(self):
        g = self.g
        while True:
            self.i += 1
            if self.i >= len(self.q):
                self.active = False
                if self.done:
                    self.done()
                return
            it = self.q[self.i]
            k = it[0]
            if k == 'do':
                it[1]()
                continue
            if k == 'wait':
                self.mode = 'wait'
                self.wait = it[1]
                return
            self.who = it[1]
            self.mode = k
            lines = wrap(g.fs, it[2], 246)
            if k == 'say':
                self.cite = it[3] if len(it) > 3 else None
                if len(lines) > 3:
                    rest = ' '.join(lines[3:])
                    self.q.insert(self.i + 1, ('say', self.who, rest) + ((self.cite,) if self.cite else ()))
                    self.cite = None
                    lines = lines[:3]
            else:
                self.opts = it[3]
                self.cite = it[4] if len(it) > 4 else None
                self.onok = it[5] if len(it) > 5 else None
                self.sel = 0
                self.dead = set()
                self.tries = 0
                self.fb = []
                self.rects = []
                lines = lines[:3]
            self.lines = lines
            self.n = sum(len(l) for l in lines)
            self.shown = 0
            return

    def update(self, dt):
        g = self.g
        if self.mode == 'wait':
            self.wait -= dt
            if self.wait <= 0:
                self.next()
            return
        if self.shown < self.n:
            self.shown = min(self.n, self.shown + dt * 80)
            self.blip += dt
            if self.blip > .06:
                self.blip = 0
                g.sfx.play('blip')
        ok = g.pressed('ok') or g.pressed('click')
        if self.mode == 'say':
            if ok:
                g.eat()
                if self.shown < self.n:
                    self.shown = self.n
                else:
                    self.next()
            return
        if self.shown < self.n:
            if ok:
                g.eat()
                self.shown = self.n
            return
        live = [i for i in range(len(self.opts)) if i not in self.dead]
        if g.pressed('up') or g.pressed('down'):
            d = -1 if g.pressed('up') else 1
            j = live.index(self.sel) if self.sel in live else 0
            self.sel = live[(j + d) % len(live)]
            g.sfx.play('blip')
        for i, r in enumerate(self.rects):
            if i in self.dead:
                continue
            if g.moved and r.collidepoint(g.mouse):
                self.sel = i
            if g.click and r.collidepoint(g.click):
                g.eat()
                self.choose(i)
                return
        if g.pressed('ok'):
            g.eat()
            self.choose(self.sel)

    def choose(self, i):
        if i in self.dead:
            return
        text, ok, why = self.opts[i]
        g = self.g
        if ok:
            g.sfx.play('good')
            pts = 100 if self.tries == 0 else 50
            r = self.rects[i] if i < len(self.rects) else self.BOX
            g.add(pts, r.centerx, r.y)
            if self.onok:
                self.onok()
            if why:
                self.q.insert(self.i + 1, ('say', self.who, why) + ((self.cite,) if self.cite else ()))
            self.next()
        else:
            self.tries += 1
            self.dead.add(i)
            g.sfx.play('bad')
            g.shake = .25
            self.fb = wrap(g.fs, why or 'NOT QUITE. TRY AGAIN!', 196)[:2]
            live = [j for j in range(len(self.opts)) if j not in self.dead]
            self.sel = live[0]

    def draw(self, c):
        g = self.g
        if self.mode == 'wait':
            return
        b = self.BOX
        name, col, por = g.speaker(self.who)
        pygame.draw.rect(c, INK, b)
        pygame.draw.rect(c, WHITE, b, 2)
        pygame.draw.rect(c, DKBLUE, b.inflate(-6, -6), 1)
        fr = pygame.Rect(b.x + 5, b.y + 5, 40, b.h - 10)
        pygame.draw.rect(c, col, fr)
        pygame.draw.rect(c, WHITE, fr, 1)
        prev = c.get_clip()
        c.set_clip(fr)
        c.blit(por, por.get_rect(midbottom=(fr.centerx, fr.bottom + (0 if por.get_height() < 40 else 4))))
        c.set_clip(prev)
        tw = g.fs.size(name)[0] + 10
        tag = pygame.Rect(b.x + 4, b.y - 12, tw, 13)
        pygame.draw.rect(c, col, tag)
        pygame.draw.rect(c, WHITE, tag, 1)
        g.text(c, name, (tag.x + 5, tag.y + 2), 's', WHITE)
        left = int(self.shown)
        y = b.y + 6
        for ln in self.lines:
            g.text(c, ln[:max(0, left)], (b.x + 52, y), 's', WHITE)
            left -= len(ln)
            y += 12
        done = self.shown >= self.n
        if self.cite and done:
            g.text(c, self.cite, (b.right - 16, b.bottom - 13), 's', GREY, right=True)
        if done and self.mode == 'say' and int(g.t * 3) % 2:
            x, y = b.right - 10, b.bottom - 10
            pygame.draw.polygon(c, YELLOW, [(x - 3, y), (x + 3, y), (x, y + 4)])
        if self.mode == 'ask' and done:
            self.draw_opts(c)

    def draw_opts(self, c):
        g = self.g
        n = len(self.opts)
        pw = 214
        ph = 6 + len(self.fb) * 11 + n * 13
        x = 6 if self.left else W - 6 - pw
        y = self.BOX.y - 16 - ph
        p = pygame.Rect(x, y, pw, ph)
        pygame.draw.rect(c, INK, p)
        pygame.draw.rect(c, YELLOW, p, 2)
        yy = y + 4
        for ln in self.fb:
            g.text(c, ln, (x + 8, yy), 's', RED)
            yy += 11
        self.rects = []
        for i, (t, _, _) in enumerate(self.opts):
            r = pygame.Rect(x + 3, yy - 1, pw - 6, 13)
            self.rects.append(r)
            dead = i in self.dead
            if i == self.sel and not dead:
                pygame.draw.rect(c, DKBLUE, r)
                g.text(c, '>', (x + 6, yy), 's', YELLOW)
            g.text(c, t, (x + 16, yy), 's', DKGREY if dead else WHITE)
            if dead:
                w = g.fs.size(t)[0]
                pygame.draw.line(c, RED, (x + 16, yy + 5), (x + 16 + w, yy + 5))
            yy += 13


# ------------------------------------------------------------------ scene base

class Scene:
    def __init__(self, g):
        self.g = g
        self.dlg = None
        self.t = 0

    def talk(self, script, done=None, left=False):
        self.dlg = Dialog(self.g, script, done, left)

    def talking(self):
        return self.dlg is not None and self.dlg.active

    def tick(self, dt):
        self.t += dt
        if self.talking():
            self.dlg.update(dt)
            self.idle(dt)
        else:
            self.update(dt)

    def idle(self, dt):
        pass

    def update(self, dt):
        pass

    def render(self, c):
        self.draw(c)
        if self.talking():
            self.dlg.draw(c)

    def draw(self, c):
        pass

    def hud(self, c, hp=None, extra=None):
        g = self.g
        if hp is not None:
            for i in range(3):
                c.blit(g.art.heart if i < hp else g.art.heart0, (6 + i * 9, 5))
        g.text(c, f'SCORE {g.score:05d}', (W - 6, 4), 's', WHITE, right=True)
        if extra:
            g.text(c, extra, (W // 2, 4), 's', YELLOW, center=True)


# ------------------------------------------------------------------ data

WORLDS = [
    dict(name='MEMBRANE MESA', topic='RECEPTOR BINDING', guide='derrick', col=PURPLE, pos=(52, 128)),
    dict(name='CELL CITY', topic='CELL SIGNALING', guide='nelson', col=GREEN, pos=(118, 84)),
    dict(name='BLOOD RIVER', topic='MOLECULAR ENGINEERING', guide='avaneesh', col=ORANGE, pos=(196, 124)),
    dict(name='TRIAL TOWER', topic='CLINICAL OUTCOMES', guide='yatharth', col=BLUE, pos=(256, 76)),
    dict(name='THE END', topic='SCORE AND SOURCES', guide=None, col=YELLOW, pos=(292, 140)),
]

SOURCES = [
    ('ZHANG ET AL., 2017', 'WORLD 1', 'Zhang, Y., Sun, B., Feng, D., Hu, H., Chu, M., Qu, Q., Tarrasch, J. T., Li, S., Sun Kobilka, T., Kobilka, B. K., & Skiniotis, G. (2017). Cryo-EM structure of the activated GLP-1 receptor in complex with a G protein. Nature, 546(7657), 248-253. https://doi.org/10.1038/nature22394', ''),
    ('SECHER ET AL., 2014', 'WORLD 2', 'Secher, A., Jelsing, J., Baquero, A. F., Hecksher-Sorensen, J., Cowley, M. A., Dalboge, L. S., Hansen, G., Grove, K. L., Pyke, C., Raun, K., Schaffer, L., Tang-Christensen, M., Verma, S., Witgen, B. M., Vrang, N., & Knudsen, L. B. (2014). The arcuate nucleus mediates GLP-1 receptor agonist liraglutide-dependent weight loss. Journal of Clinical Investigation, 124(10), 4473-4488. https://doi.org/10.1172/JCI75276', 'Animal study of liraglutide, a related GLP-1 drug. Several authors work for Novo Nordisk.'),
    ('LAU ET AL., 2015', 'WORLD 3', 'Lau, J., Bloch, P., Schaffer, L., Pettersson, I., Spetzler, J., Kofoed, J., Madsen, K., Knudsen, L. B., McGuire, J., Steensgaard, D. B., Strauss, H. M., Gram, D. X., Knudsen, S. M., Nielsen, F. S., Thygesen, P., Reedtz-Runge, S., & Kruse, T. (2015). Discovery of the once-weekly glucagon-like peptide-1 (GLP-1) analogue semaglutide. Journal of Medicinal Chemistry, 58(18), 7370-7380. https://doi.org/10.1021/acs.jmedchem.5b00726', 'Written by scientists at Novo Nordisk, the company that sells semaglutide.'),
    ('WILDING ET AL., 2021', 'WORLD 4', 'Wilding, J. P. H., Batterham, R. L., Calanna, S., Davies, M., Van Gaal, L. F., Lingvay, I., McGowan, B. M., Rosenstock, J., Tran, M. T. D., Wadden, T. A., Wharton, S., Yokote, K., Zeuthen, N., & Kushner, R. F. (2021). Once-weekly semaglutide in adults with overweight or obesity. New England Journal of Medicine, 384(11), 989-1002. https://doi.org/10.1056/NEJMoa2032183', 'Funded by Novo Nordisk.'),
]


# ------------------------------------------------------------------ title + map

class Title(Scene):
    def __init__(self, g):
        super().__init__(g)
        rnd = random.Random(3)
        self.stars = [(rnd.randrange(W), rnd.randrange(110), rnd.random()) for _ in range(60)]

    def update(self, dt):
        g = self.g
        if g.pressed('ok') or g.pressed('click'):
            g.sfx.play('select')
            g.start_music()
            g.go(Map(g))

    def draw(self, c):
        g = self.g
        bands(c, NIGHT, (44, 52, 150), n=12)
        for x, y, p in self.stars:
            if math.sin(self.t * 3 + p * 9) > -.3:
                c.set_at((x, y), WHITE if p > .5 else LTBLUE)
        # drifting bead chains
        for k in range(3):
            base = 30 + k * 34
            for i in range(14):
                x = (i * 26 - self.t * (12 + k * 6) + k * 40) % (W + 40) - 20
                y = base + math.sin(i * .6 + self.t + k) * 6
                pygame.draw.circle(c, (40 + k * 10, 64 + k * 10, 160), (int(x), int(y)), 3)
        g.title_text(c, 'SEMAGLUTIDE', (W // 2, 34), 'b', YELLOW)
        g.title_text(c, 'QUEST', (W // 2, 66), 'x', WHITE)
        g.text(c, 'HOW THE DRUG IN OZEMPIC AND WEGOVY WORKS', (W // 2, 92), 's', LTBLUE, center=True)
        if int(self.t * 2) % 2 == 0:
            g.text(c, 'PRESS ENTER OR CLICK', (W // 2, 108), 'm', YELLOW, center=True)
        g.text(c, 'DERRICK  NELSON  AVANEESH  YATHARTH', (W // 2, 126), 's', GREY, center=True)
        for x in range(0, W, 16):
            c.blit(g.art.tile, (x, 152))
            c.blit(g.art.tile_in, (x, 168))
        # parade: Glip and Al run, Snip chases
        x = (self.t * 40) % (W + 120) - 60
        f = int(self.t * 6) % 2
        c.blit(g.art.glip[f], (int(x), 139))
        c.blit(g.art.al, (int(x - 26), 139 - abs(int(math.sin(self.t * 8) * 4))))
        c.blit(g.art.snip[f], (int(x - 70), 138))
        if g.best:
            g.text(c, f'BEST {g.best}', (W - 6, 4), 's', GREY, right=True)
        g.text(c, 'M: MUTE', (6, 4), 's', GREY)


class Map(Scene):
    def __init__(self, g, cur=None):
        super().__init__(g)
        if cur is None:
            cur = next((i for i in range(4) if i not in g.cleared), 4)
        self.cur = cur
        self.gx, self.gy = WORLDS[cur]['pos']
        self.islands = [oval(60, 26, tuple(int(v * .55) for v in w['col']), INK, tuple(int(v * .75) for v in w['col'])) for w in WORLDS]
        if not g.seen_intro:
            g.seen_intro = True
            self.talk([
                ('say', 'glip', "HI! I'M GLIP, A GLP-1 HORMONE. YOUR GUT RELEASES ME AFTER YOU EAT A MEAL."),
                ('say', 'glip', "SCIENTISTS REBUILT ME INTO SEMAGLUTIDE, THE DRUG IN OZEMPIC AND WEGOVY. LET'S FIND OUT HOW IT WORKS!"),
                ('say', 'snip', "SNIP SNIP! NOT IF I CUT YOU UP FIRST, LITTLE HORMONE..."),
                ('say', 'glip', "EEK. FOUR WORLDS, FOUR GUIDES. ARROW KEYS TO PICK A WORLD, ENTER TO PLAY!"),
            ])

    def update(self, dt):
        g = self.g
        tx, ty = WORLDS[self.cur]['pos']
        self.gx = lerp(self.gx, tx, min(1, dt * 8))
        self.gy = lerp(self.gy, ty, min(1, dt * 8))
        if g.pressed('right') or g.pressed('down'):
            self.cur = min(4, self.cur + 1)
            g.sfx.play('blip')
        if g.pressed('left') or g.pressed('up'):
            self.cur = max(0, self.cur - 1)
            g.sfx.play('blip')
        if g.click:
            for i, w in enumerate(WORLDS):
                x, y = w['pos']
                if abs(g.click[0] - x) < 22 and abs(g.click[1] - y) < 16:
                    if i == self.cur:
                        return self.enter()
                    self.cur = i
                    g.sfx.play('blip')
        if g.pressed('ok'):
            self.enter()

    def enter(self):
        g = self.g
        g.sfx.play('select')
        g.go([W1Level, W2City, W3River, W4Trial, Finale][self.cur](g))

    def draw(self, c):
        g = self.g
        bands(c, (18, 28, 88), (40, 74, 168), n=12)
        for i in range(0, W, 24):
            for j in range(48, H, 24):
                c.set_at((i + int(math.sin(self.t + j) * 3), j), (70, 100, 200))
        pts = [w['pos'] for w in WORLDS]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d = math.hypot(x2 - x1, y2 - y1)
            for k in range(0, int(d), 6):
                t = k / d
                c.fill(PARCH, (int(lerp(x1, x2, t)), int(lerp(y1, y2, t)) + 6, 2, 2))
        for i, w in enumerate(WORLDS):
            x, y = w['pos']
            c.blit(self.islands[i], (x - 30, y - 6))
            pygame.draw.circle(c, w['col'], (x, y + 6), 6)
            pygame.draw.circle(c, INK, (x, y + 6), 6, 1)
            if w['guide']:
                c.blit(g.art.guides[w['guide']], (x + 12, y - 10))
            if i in g.cleared:
                c.blit(g.art.flag, (x - 20, y - 12))
            g.text(c, str(i + 1) if i < 4 else '!', (x, y + 2), 's', INK, center=True, shadow=None)
        bob = abs(math.sin(self.t * 5)) * 3
        c.blit(g.art.glip[int(self.t * 4) % 2], (int(self.gx - 9), int(self.gy - 12 - bob)))
        w = WORLDS[self.cur]
        p = pygame.Rect(6, 6, W - 12, 34)
        pygame.draw.rect(c, INK, p)
        pygame.draw.rect(c, w['col'], p, 2)
        label = f"WORLD {self.cur + 1}  {w['name']}" if self.cur < 4 else 'THE END'
        g.text(c, label, (14, 10), 'm', w['col'])
        sub = f"GUIDE: {w['guide'].upper()}  /  {w['topic']}" if w['guide'] else w['topic']
        g.text(c, sub, (14, 26), 's', WHITE)
        if self.cur in g.cleared:
            g.text(c, f"CLEARED  {g.cleared[self.cur]} PTS", (W - 14, 12), 's', YELLOW, right=True)
        g.text(c, f'SCORE {g.score:05d}', (6, H - 12), 's', WHITE)
        g.text(c, 'ARROWS MOVE  ENTER PLAY  M MUTE', (W - 6, H - 12), 's', GREY, right=True)


class Clear(Scene):
    def __init__(self, g, i, pts):
        super().__init__(g)
        self.i, self.pts = i, pts
        g.sfx.play('clear')
        self.parts = [[W / 2, 70, random.uniform(-90, 90), random.uniform(-120, -20), random.choice([YELLOW, WHITE, WORLDS[i]['col'], CYAN])] for _ in range(70)]

    def update(self, dt):
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 120 * dt
        if self.t > .8 and (self.g.pressed('ok') or self.g.pressed('click')):
            self.g.go(Map(self.g, min(4, self.i + 1)))

    def draw(self, c):
        g = self.g
        bands(c, NIGHT, tuple(int(v * .5) for v in WORLDS[self.i]['col']), n=10)
        for p in self.parts:
            c.fill(p[4], (int(p[0]), int(p[1]), 2, 2))
        g.title_text(c, f'WORLD {self.i + 1} CLEAR!', (W // 2, 56), 'b', YELLOW)
        g.text(c, f'+{self.pts} POINTS', (W // 2, 84), 'm', WHITE, center=True)
        y = 112 + abs(math.sin(self.t * 6)) * -4
        c.blit(big(g.art.glip[int(self.t * 6) % 2], 2), (W // 2 - 18, int(y)))
        if self.t > .8 and int(self.t * 2) % 2 == 0:
            g.text(c, 'PRESS ENTER', (W // 2, 160), 's', YELLOW, center=True)


# ------------------------------------------------------------------ world 1: platformer

def build_level1():
    TW = 100
    m = [['.'] * TW for _ in range(11)]

    def ground(a, b, top=9):
        for x in range(a, b):
            for y in range(top, 11):
                m[y][x] = '#'

    def plat(x, y, n):
        for i in range(n):
            m[y][x + i] = '='

    def put(x, y, ch):
        m[y][x] = ch

    ground(0, 16)
    for x in (6, 8, 10):
        put(x, 7, '*')
    for x in (16, 17, 18):
        put(x, 6, '*')
    ground(19, 30)
    plat(22, 5, 3)
    for x in (22, 23, 24):
        put(x, 4, '*')
    put(26, 8, 'e')
    ground(30, 34, 7)
    put(32, 5, '*')
    ground(34, 44)
    put(38, 8, 'e')
    put(42, 8, 'e')
    plat(45, 7, 2)
    put(45, 5, '*')
    put(46, 5, '*')
    ground(48, 61)
    put(49, 8, 'F')
    put(52, 8, 'e')
    ground(54, 55, 8)
    ground(55, 56, 7)
    ground(56, 58, 6)
    put(56, 4, '*')
    put(57, 4, '*')
    put(60, 8, 'e')
    for x in (61, 62, 63):
        put(x, 6, '*')
    ground(64, 81)
    plat(66, 6, 3)
    put(67, 5, '*')
    plat(71, 4, 3)
    for x in (71, 72, 73):
        put(x, 3, '*')
    put(69, 8, 'e')
    put(75, 8, 'e')
    put(78, 8, 'e')
    put(81, 7, '*')
    put(82, 7, '*')
    ground(83, TW)
    put(85, 8, 'e')
    for x in (86, 87, 88):
        put(x, 7, '*')
    put(92, 8, 'R')
    return [''.join(r) for r in m]


class W1Level(Scene):
    G = 760

    def __init__(self, g):
        super().__init__(g)
        g.begin_world(0)
        self.map = build_level1()
        self.tw = len(self.map[0])
        self.solid, self.plats = set(), set()
        for y, row in enumerate(self.map):
            for x, ch in enumerate(row):
                if ch == '#':
                    self.solid.add((x, y))
                elif ch == '=':
                    self.plats.add((x, y))
                elif ch == 'R':
                    self.goal = pygame.Rect(x * 16 - 6, 0, 60, 200)
                    self.rx, self.ry = x * 16, (y + 1) * 16
                elif ch == 'F':
                    self.flagpos = (x * 16, y * 16)
        self.full_reset()
        self.cam = 0
        self.blobs = [(random.randrange(self.tw * 16), random.randrange(20, 130), random.randint(8, 26)) for _ in range(40)]
        self.talk([
            ('say', 'derrick', "WELCOME TO MEMBRANE MESA, THE OUTSIDE OF A CELL. THE GLP-1 RECEPTOR IS WAITING AT THE FAR END."),
            ('say', 'derrick', "ARROWS TO MOVE, SPACE TO JUMP. STOMP THE SNIPLINGS AND GRAB AMINO ACID GEMS FOR POINTS!"),
        ])

    def full_reset(self):
        self.gems, self.enemies = [], []
        for y, row in enumerate(self.map):
            for x, ch in enumerate(row):
                if ch == '*':
                    self.gems.append(pygame.Rect(x * 16 + 4, y * 16 + 4, 8, 8))
                elif ch == 'e':
                    self.enemies.append({'x': x * 16 + 1.0, 'y': y * 16 + 3, 'd': -1, 'dead': 0})
        self.check = (16, 100)
        self.got = 0
        self.flag_on = False
        self.hp = 3
        self.respawn()

    def respawn(self):
        self.px, self.py = self.check
        self.vx = self.vy = 0
        self.face = 1
        self.inv = 1.0
        self.coy = self.jbuf = 0
        self.ground = False

    def solid_at(self, tx, ty):
        if tx < 0 or tx >= self.tw:
            return True
        return (tx, ty) in self.solid

    def hurt(self, pit=False):
        g = self.g
        if self.inv > 0 and not pit:
            return
        self.hp -= 1
        g.sfx.play('hit')
        g.shake = .3
        if self.hp <= 0:
            self.talk([('say', 'derrick', 'OUCH! THE SNIPLINGS GOT YOU. BACK TO THE START, YOU CAN DO THIS!')], self.full_reset)
            return
        if pit:
            self.respawn()
        else:
            self.inv = 1.3
            self.vx = -self.face * 140
            self.vy = -170

    def update(self, dt):
        g = self.g
        ax = (1 if g.held('right') else 0) - (1 if g.held('left') else 0)
        self.vx += (ax * 108 - self.vx) * min(1, dt * (12 if self.ground else 6))
        if ax:
            self.face = ax
        if g.pressed('jump'):
            self.jbuf = .12
        self.jbuf -= dt
        self.coy -= dt
        self.inv -= dt
        if self.jbuf > 0 and self.coy > 0:
            self.vy = -292
            self.jbuf = self.coy = 0
            g.sfx.play('jump')
        mult = 2.2 if (self.vy < 0 and not g.held('jump')) else 1
        self.vy = min(330, self.vy + self.G * mult * dt)
        # horizontal
        self.px += self.vx * dt
        self.px = clamp(self.px, 0, self.tw * 16 - 12)
        for tx in range(int(self.px // 16), int((self.px + 11.99) // 16) + 1):
            for ty in range(int(self.py // 16), int((self.py + 11.99) // 16) + 1):
                if self.solid_at(tx, ty) and ty >= 0:
                    if self.vx > 0:
                        self.px = tx * 16 - 12
                    elif self.vx < 0:
                        self.px = (tx + 1) * 16
                    self.vx = 0
        # vertical
        prev_bottom = self.py + 12
        self.py += self.vy * dt
        self.ground = False
        for tx in range(int(self.px // 16), int((self.px + 11.99) // 16) + 1):
            for ty in range(int(self.py // 16), int((self.py + 11.99) // 16) + 1):
                if ty < 0:
                    continue
                top = ty * 16
                if (tx, ty) in self.solid:
                    if self.vy > 0:
                        self.py = top - 12
                        self.ground = True
                    elif self.vy < 0:
                        self.py = top + 16
                    self.vy = 0
                elif (tx, ty) in self.plats and self.vy >= 0 and prev_bottom <= top + 1 and self.py + 12 >= top:
                    self.py = top - 12
                    self.vy = 0
                    self.ground = True
        if self.ground:
            self.coy = .1
        if self.py > 200:
            return self.hurt(pit=True)
        me = pygame.Rect(int(self.px), int(self.py), 12, 12)
        # gems
        for gm in self.gems[:]:
            if me.colliderect(gm):
                self.gems.remove(gm)
                self.got += 1
                g.sfx.play('coin')
                g.add(10, gm.x - self.cam, gm.y)
        # checkpoint
        if not self.flag_on and self.px > self.flagpos[0]:
            self.flag_on = True
            self.check = (self.flagpos[0], self.flagpos[1])
            g.sfx.play('coin')
            g.pop('CHECKPOINT!', self.flagpos[0] - self.cam, self.flagpos[1] - 10, YELLOW)
        # enemies
        for e in self.enemies:
            if e['dead']:
                e['dead'] -= dt
                continue
            nx = e['x'] + e['d'] * 32 * dt
            front = nx if e['d'] < 0 else nx + 13
            tx, ty = int(front // 16), int((e['y'] + 6) // 16)
            if self.solid_at(tx, ty) or not self.solid_at(tx, ty + 1):
                e['d'] *= -1
            else:
                e['x'] = nx
            er = pygame.Rect(int(e['x']), int(e['y']), 13, 13)
            if me.colliderect(er):
                if self.vy > 0 and me.bottom - er.top < 9:
                    e['dead'] = -1  # gone for good
                    self.vy = -220
                    g.sfx.play('stomp')
                    g.add(50, er.centerx - self.cam, er.y)
                    g.burst(er.centerx - self.cam, er.centery, RED, 12)
                else:
                    self.hurt()
        self.enemies = [e for e in self.enemies if e['dead'] >= 0]
        if me.colliderect(self.goal):
            g.sfx.play('good')
            g.go(W1Dock(g))
        self.cam = clamp(self.px - 140, 0, self.tw * 16 - W)

    def draw(self, c):
        g = self.g
        cam = int(self.cam)
        bands(c, (34, 56, 150), (96, 146, 224), n=12)
        for bx, by, r in self.blobs:
            x = (bx - cam * .3) % (self.tw * 16 * .4 + W) - 30
            pygame.draw.circle(c, (110, 160, 235), (int(x), by), r, 2)
        oy = 4
        for ty, row in enumerate(self.map):
            for tx in range(cam // 16, min(self.tw, cam // 16 + 22)):
                ch = row[tx]
                x, y = tx * 16 - cam, ty * 16 + oy
                if ch == '#':
                    c.blit(g.art.tile if (tx, ty - 1) not in self.solid else g.art.tile_in, (x, y))
                elif ch == '=':
                    c.blit(g.art.plat, (x, y))
        # receptor (goal)
        x, gy = self.rx - cam, self.ry + oy
        if -80 < x < W + 20:
            for i in range(7):
                pygame.draw.rect(c, PURPLE if i % 2 else DKPURP, (x + i * 7, gy - 26, 6, 40))
                pygame.draw.rect(c, INK, (x + i * 7, gy - 26, 6, 40), 1)
            pygame.draw.line(c, PURPLE, (x + 4, gy - 26), (x + 8, gy - 34), 3)
            c.blit(oval(40, 22, PURPLE, INK, LTPURP), (x + 2, gy - 56))
            g.text(c, 'ECD', (x + 22, gy - 49), 's', WHITE, center=True)
            g.text(c, 'GLP-1 RECEPTOR', (x + 22, gy - 74 + int(math.sin(self.t * 4) * 2)), 's', YELLOW, center=True)
        fx, fy = self.flagpos
        c.blit(g.art.flag if self.flag_on else g.art.flag0, (fx - cam + 4, fy + oy))
        c.blit(g.art.guides['derrick'], (24 - cam, 9 * 16 + oy - 16))
        for gm in self.gems:
            c.blit(g.art.star[int(self.t * 5 + gm.x) % 2], (gm.x - cam, gm.y + oy))
        for e in self.enemies:
            c.blit(flip(g.art.snip[int(self.t * 5) % 2]) if e['d'] > 0 else g.art.snip[int(self.t * 5) % 2], (int(e['x']) - cam - 1, int(e['y']) + oy - 1))
        if self.inv <= 0 or int(self.t * 16) % 2:
            f = int(self.t * 8) % 2 if abs(self.vx) > 15 and self.ground else 0
            spr = g.art.glip[f] if self.face > 0 else g.art.glip_l[f]
            c.blit(spr, (int(self.px) - cam - (5 if self.face > 0 else 1), int(self.py) + oy - 1))
        self.hud(c, self.hp, 'WORLD 1  MEMBRANE MESA')
        g.text(c, f'GEMS x{self.got}', (6, 14), 's', YELLOW)


class W1Dock(Scene):
    POSES = [((40, 30), (92, 22)), ((250, 62), (232, 32)), ((230, 80), (232, 32)), ((230, 80), (232, 32))]

    def __init__(self, g):
        super().__init__(g)
        self.pose = 0
        self.n, self.cpos = [list(p) for p in self.POSES[0]]
        self.gus_y = 200
        self.kink = 0
        D = 'ZHANG ET AL., 2017'
        self.talk([
            ('say', 'derrick', "YOU MADE IT! THIS IS THE GLP-1 RECEPTOR. IT CROSSES THE MEMBRANE 7 TIMES AND HAS A BIG OUTER DOMAIN, THE ECD.", D),
            ('ask', 'derrick', "GLIP, WHICH END OF YOU GRABS THE ECD FIRST?",
             [('N END (MY HEAD)', False, 'THE HEAD COMES SECOND. THINK TAIL!'),
              ('C END (MY TAIL)', True, 'YES! THE C-TERMINAL TAIL GRIPS THE OUTER DOMAIN FIRST.')], D, lambda: self.set_pose(1)),
            ('wait', 1.2),
            ('ask', 'derrick', "NOW SWING YOUR HEAD DOWN. WHERE DOES THE N END GO?",
             [('BACK INTO THE BLOOD', False, 'NOPE, YOU STAY BOUND TO THE RECEPTOR.'),
              ('DEEP INTO THE RECEPTOR CORE', True, 'RIGHT! YOUR HEAD SLIDES INTO THE CORE AND FLIPS THE RECEPTOR ON.'),
              ('INTO THE NUCLEUS', False, 'GLP-1 NEVER ENTERS THE CELL. IT WORKS FROM OUTSIDE.')], D, lambda: self.set_pose(2)),
            ('wait', 1.2),
            ('ask', 'derrick', "INSIDE THE CELL, HELIX 6 KINKS OUTWARD AND OPENS A POCKET. WHO DOCKS THERE?",
             [('INSULIN', False, 'INSULIN SHOWS UP LATER, IN CELL CITY.'),
              ('ALBUMIN', False, 'ALBUMIN LIVES IN THE BLOOD. YOU WILL MEET AL IN BLOOD RIVER.'),
              ('THE Gs PROTEIN', True, 'THE Gs PROTEIN DOCKS. THE SIGNAL IS NOW INSIDE THE CELL!')], D, lambda: self.set_pose(3)),
            ('wait', 1.6),
            ('say', 'gus', "HEY GLIP! I'M GUS, THE Gs PROTEIN. I'LL CARRY THE SIGNAL FROM HERE!"),
        ], lambda: g.world_clear(0), left=True)

    def set_pose(self, p):
        self.pose = p

    def idle(self, dt):
        (nx, ny), (cx, cy) = self.POSES[self.pose]
        k = min(1, dt * 3)
        self.n[0] = lerp(self.n[0], nx, k)
        self.n[1] = lerp(self.n[1], ny, k)
        self.cpos[0] = lerp(self.cpos[0], cx, k)
        self.cpos[1] = lerp(self.cpos[1], cy, k)
        if self.pose == 3:
            self.gus_y = lerp(self.gus_y, 112, k)
            self.kink = lerp(self.kink, 7, k)

    def draw(self, c):
        g = self.g
        bands(c, (40, 64, 160), (100, 150, 228), pygame.Rect(0, 0, W, 72), 8)
        bands(c, (60, 40, 110), (30, 20, 64), pygame.Rect(0, 90, W, 90), 8)
        c.fill(MEMB, (0, 72, W, 18))
        for x in range(0, W, 4):
            pygame.draw.line(c, TAIL, (x + 1, 74), (x + 1, 88))
        for x in range(0, W, 4):
            c.blit(oval(4, 4, HEAD, HEADL), (x, 70))
            c.blit(oval(4, 4, HEAD, HEADL), (x, 87))
        g.text(c, 'OUTSIDE THE CELL', (6, 4), 's', WHITE)
        g.text(c, 'INSIDE THE CELL', (6, 94), 's', GREY)
        for i in range(7):
            x = 200 + i * 9
            if i == 5:
                pygame.draw.polygon(c, PURPLE, [(x, 58), (x + 7, 58), (x + 7 + self.kink, 104), (x + self.kink, 104)])
                pygame.draw.polygon(c, INK, [(x, 58), (x + 7, 58), (x + 7 + self.kink, 104), (x + self.kink, 104)], 1)
            else:
                pygame.draw.rect(c, PURPLE if i % 2 else DKPURP, (x, 58, 7, 46))
                pygame.draw.rect(c, INK, (x, 58, 7, 46), 1)
        pygame.draw.line(c, PURPLE, (204, 52), (204, 58), 3)
        c.blit(oval(48, 26, PURPLE, INK, LTPURP), (186, 26))
        g.text(c, 'ECD', (210, 35), 's', WHITE, center=True)
        g.text(c, 'GLP-1 RECEPTOR', (W - 6, 6), 's', LTPURP, right=True)
        # Glip as a chain from head (N) to tail (C)
        (nx, ny), (cx, cy) = self.n, self.cpos
        for i in range(7, 0, -1):
            t = i / 7
            x = lerp(nx, cx, t) + math.sin(t * 6 + self.t * 3) * 2
            y = lerp(ny, cy, t)
            c.blit(g.art.small_bead, (int(x - 2), int(y - 2)))
        blit_c(c, g.art.head, nx, ny)
        g.text(c, 'N', (int(nx) - 12, int(ny) - 4), 's', YELLOW)
        g.text(c, 'C', (int(cx) + 6, int(cy) - 6), 's', YELLOW)
        if self.gus_y < 190:
            blit_c(c, big(g.art.gus, 2), 232, self.gus_y)


# ------------------------------------------------------------------ world 2: cell city

STEPS = ['GLUCOSE MAKES ATP', 'ATP CLOSES K+ CHANNELS', 'CALCIUM FLOWS IN', 'INSULIN IS RELEASED']


class W2City(Scene):
    GOAL, TIME = 20, 45

    def __init__(self, g):
        super().__init__(g)
        g.begin_world(1)
        self.mode = 'shoot'
        self.reset()
        self.running = False
        self.talk([
            ('say', 'nelson', "WELCOME TO CELL CITY, INSIDE THE CELL! GUS JUST SWITCHED ON AN ENZYME CALLED ADENYLYL CYCLASE."),
            ('say', 'nelson', "IT TURNS ATP INTO cAMP, A MESSENGER THAT WAKES UP PKA. ONE ACTIVE RECEPTOR MAKES LOTS OF cAMP.", 'ZHANG ET AL., 2017'),
            ('say', 'gus', "ZAP THE ORANGE ATP TO MAKE cAMP! WATCH OUT FOR THE PURPLE PIPS. THEY'RE PDE ENZYMES AND THEY EAT cAMP!"),
            ('say', 'nelson', "ARROWS TO MOVE, SPACE TO FIRE. DELIVER 20 cAMP TO PKA IN 45 SECONDS!"),
        ], self.start)

    def start(self):
        self.reset()
        self.running = True

    def reset(self):
        self.gx = W / 2
        self.hp = 3
        self.inv = 0
        self.atps, self.zaps, self.camps = [], [], []
        self.pips = [self.new_pip() for _ in range(2)]
        self.count = 0
        self.left = self.TIME
        self.spawn = 0
        self.cool = 0
        self.solved = 0
        self.fire = False
        self.lit = False

    def new_pip(self):
        return {'x': random.uniform(20, 300), 'by': random.uniform(44, 100), 'y': 60, 'vx': random.choice([-45, 45]), 'state': 'roam', 'timer': random.uniform(2, 5), 'stun': 0}

    def update(self, dt):
        if self.mode == 'shoot' and self.running:
            self.update_shoot(dt)

    def update_shoot(self, dt):
        g = self.g
        el = self.TIME - self.left
        self.left -= dt
        self.inv -= dt
        ax = (1 if g.held('right') else 0) - (1 if g.held('left') else 0)
        if ax:
            self.gx += ax * 140 * dt
        elif g.moved_recent > 0:
            self.gx += clamp(g.mouse[0] - self.gx, -140 * dt, 140 * dt)
        self.gx = clamp(self.gx, 12, W - 12)
        self.cool -= dt
        if (g.held('fire') or g.mdown) and self.cool <= 0 and len(self.zaps) < 4:
            self.zaps.append([self.gx, 150.0])
            self.cool = .18
            g.sfx.play('zap')
        for z in self.zaps:
            z[1] -= 240 * dt
        self.zaps = [z for z in self.zaps if z[1] > 18]
        self.spawn -= dt
        if self.spawn <= 0 and len(self.atps) < 9:
            self.spawn = .5
            self.atps.append({'x': random.uniform(16, W - 16), 'y': 14.0, 'ph': random.uniform(0, 6), 'vy': random.uniform(20, 34)})
        for a in self.atps:
            a['y'] += a['vy'] * dt
            a['ph'] += dt * 2
        if len(self.pips) < 3 and el > 15 or len(self.pips) < 4 and el > 30:
            self.pips.append(self.new_pip())
        for p in self.pips:
            if p['stun'] > 0:
                p['stun'] -= dt
                continue
            p['x'] += p['vx'] * dt
            if p['x'] < 10 or p['x'] > W - 10:
                p['vx'] *= -1
                p['x'] = clamp(p['x'], 10, W - 10)
            p['timer'] -= dt
            if p['state'] == 'roam':
                p['y'] = lerp(p['y'], p['by'] + math.sin(self.t * 2 + p['by']) * 10, min(1, dt * 3))
                if p['timer'] <= 0:
                    p['state'] = 'dive'
                    p['vx'] = 60 if self.gx > p['x'] else -60
            elif p['state'] == 'dive':
                p['y'] += 80 * dt
                if p['y'] > 154:
                    p['state'] = 'rise'
            else:
                p['y'] -= 60 * dt
                if p['y'] <= p['by']:
                    p['state'] = 'roam'
                    p['timer'] = random.uniform(3, 6)
                    p['vx'] = random.choice([-45, 45])
        # zaps vs atp / pips
        for z in self.zaps[:]:
            for a in self.atps:
                ax_ = a['x'] + math.sin(a['ph']) * 8
                if abs(z[0] - ax_) < 7 and abs(z[1] - a['y']) < 7:
                    self.atps.remove(a)
                    self.camps.append([ax_, a['y']])
                    if z in self.zaps:
                        self.zaps.remove(z)
                    g.add(5)
                    g.burst(ax_, a['y'], ORANGE, 6)
                    break
            else:
                for p in self.pips:
                    if p['stun'] <= 0 and abs(z[0] - p['x']) < 8 and abs(z[1] - p['y']) < 8:
                        p['stun'] = 2.5
                        if z in self.zaps:
                            self.zaps.remove(z)
                        g.add(25, p['x'], p['y'] - 8)
                        g.sfx.play('stomp')
                        break
        self.atps = [a for a in self.atps if a['y'] < 168]
        # cAMP flies to PKA
        for cm in self.camps[:]:
            dx, dy = 290 - cm[0], 8 - cm[1]
            d = math.hypot(dx, dy) or 1
            cm[0] += dx / d * 110 * dt
            cm[1] += dy / d * 110 * dt
            if d < 6:
                self.camps.remove(cm)
                self.count += 1
                g.sfx.play('coin')
                continue
            for p in self.pips:
                if p['stun'] <= 0 and abs(cm[0] - p['x']) < 8 and abs(cm[1] - p['y']) < 8:
                    self.camps.remove(cm)
                    g.sfx.play('chomp')
                    g.pop('CHOMP!', p['x'], p['y'] - 10, LTPURP)
                    break
        for p in self.pips:
            if p['stun'] <= 0 and self.inv <= 0 and abs(p['x'] - self.gx) < 12 and abs(p['y'] - 158) < 10:
                self.hp -= 1
                self.inv = 1.3
                g.sfx.play('hit')
                g.shake = .3
                if self.hp <= 0:
                    self.running = False
                    self.talk([('say', 'nelson', 'OUCH! THE PIPS GOT GUS. LET\'S TRY THAT AGAIN.')], self.start)
                    return
        if self.count >= self.GOAL or self.left <= 0:
            self.running = False
            win = self.count >= self.GOAL
            if win:
                g.add(200, 290, 20)
                g.sfx.play('clear')
            self.talk([
                ('say', 'nelson', ("PKA IS AWAKE! " if win else f"TIME! YOU DELIVERED {self.count} cAMP, SO PKA IS HALF AWAKE. ") +
                 "PKA ADDS PHOSPHATE TAGS TO OTHER PROTEINS AND CHANGES WHAT THEY DO."),
                ('do', lambda: setattr(self, 'mode', 'beta')),
                ('wait', .6),
                ('say', 'nelson', "NOW LET'S ZOOM OUT TO A BETA CELL IN THE PANCREAS. BETA CELLS MAKE INSULIN."),
            ] + self.order_script() + [
                ('do', lambda: setattr(self, 'fire', True)),
                ('wait', 1.6),
                ('say', 'nelson', "cAMP AND PKA TURBO-CHARGE THAT LAST STEP, THE INSULIN RELEASE."),
                ('ask', 'nelson', "BLOOD SUGAR IS LOW. SHOULD GLP-1 SIGNALING STILL PUMP OUT INSULIN?",
                 [('YES, ALWAYS', False, 'THAT WOULD CRASH BLOOD SUGAR EVEN LOWER!'),
                  ('NO, ONLY WHEN GLUCOSE IS HIGH', True, 'EXACTLY. THE EFFECT IS GLUCOSE DEPENDENT, WHICH MAKES IT SAFER.')]),
                ('do', lambda: setattr(self, 'mode', 'brain')),
                ('wait', .6),
                ('say', 'nelson', "LAST STOP: THE ARCUATE NUCLEUS, A HUNGER CONTROL HUB IN THE BRAIN."),
                ('ask', 'nelson', "WHICH NEURON DO GLP-1 DRUGS SWITCH ON?",
                 [('THE HUNGER NEURON (NPY)', False, 'THAT ONE GETS QUIETED, NOT SWITCHED ON.'),
                  ('THE FULLNESS NEURON (POMC)', True, 'YES! FULLNESS NEURONS FIRE. HUNGER NEURONS ARE QUIETED INDIRECTLY, THROUGH GABA.')],
                 'SECHER ET AL., 2014', lambda: setattr(self, 'lit', True)),
                ('wait', 1.2),
                ('say', 'nelson', "ONE CATCH: THIS WAS SHOWN WITH LIRAGLUTIDE, A RELATED DRUG, IN MICE AND RATS.", 'SECHER ET AL., 2014'),
            ], lambda: g.world_clear(1))

    def order_script(self):
        out = []
        for k in range(3):
            rest = STEPS[k:]
            opts = [(s, s == STEPS[k], '' if s == STEPS[k] else 'NOT YET! THAT COMES LATER.') for s in random.sample(rest, len(rest))]
            out.append(('ask', 'nelson', f"PUT INSULIN RELEASE IN ORDER. STEP {k + 1}: WHAT HAPPENS {'FIRST' if k == 0 else 'NEXT'}?", opts, None,
                        lambda: setattr(self, 'solved', self.solved + 1)))
        out.append(('do', lambda: setattr(self, 'solved', 4)))
        return out

    def draw(self, c):
        {'shoot': self.draw_shoot, 'beta': self.draw_beta, 'brain': self.draw_brain}[self.mode](c)

    def draw_shoot(self, c):
        g = self.g
        bands(c, (52, 30, 90), (24, 16, 52), n=10)
        for i in range(14):
            x = (i * 37 + self.t * 6) % (W + 20) - 10
            pygame.draw.circle(c, (70, 44, 110), (int(x), 40 + (i * 53) % 120), 6 + i % 4, 1)
        c.fill(MEMB, (0, 14, W, 8))
        for x in range(0, W, 4):
            c.blit(oval(4, 4, HEAD, HEADL), (x, 19))
        c.fill(INK, (0, 0, W, 14))
        pygame.draw.rect(c, DKGREY, (210, 3, 80, 8))
        pygame.draw.rect(c, GREEN, (210, 3, int(80 * min(1, self.count / self.GOAL)), 8))
        pygame.draw.rect(c, WHITE, (210, 3, 80, 8), 1)
        g.text(c, 'PKA', (294, 2), 's', WHITE)
        g.text(c, f'cAMP {self.count}/{self.GOAL}', (204, 2), 's', LTGREEN, right=True)
        g.text(c, f'TIME {max(0, int(self.left)):02d}', (40, 2), 's', YELLOW)
        for i in range(3):
            c.blit(g.art.heart if i < self.hp else g.art.heart0, (6 + i * 9, 4))
        for a in self.atps:
            blit_c(c, g.art.atp, a['x'] + math.sin(a['ph']) * 8, a['y'])
        for cm in self.camps:
            blit_c(c, g.art.camp, *cm)
        for z in self.zaps:
            c.fill(YELLOW, (int(z[0]) - 1, int(z[1]), 2, 6))
        for p in self.pips:
            spr = g.art.pip_stun if p['stun'] > 0 else g.art.pip[int(self.t * 6) % 2]
            blit_c(c, spr if p['vx'] > 0 else flip(spr), p['x'], p['y'])
        if self.inv <= 0 or int(self.t * 16) % 2:
            blit_c(c, g.art.gus, self.gx, 158)
        c.fill(MEMB2, (0, 168, W, 12))
        g.text(c, 'SCORE %05d' % g.score, (6, 168), 's', GREY)

    def draw_beta(self, c):
        g = self.g
        bands(c, (40, 30, 80), (90, 50, 110), n=10)
        pygame.draw.circle(c, (120, 80, 150), (170, 62), 58)
        pygame.draw.circle(c, (160, 120, 190), (170, 62), 58, 3)
        g.text(c, 'PANCREATIC BETA CELL', (170, 2), 's', WHITE, center=True)
        for i, (x, y) in enumerate([(24, 40), (40, 60), (20, 80)]):
            pts = [(x + 8 * math.cos(a), y + 8 * math.sin(a)) for a in [k * math.pi / 3 for k in range(6)]]
            pygame.draw.polygon(c, GREY, pts)
            pygame.draw.polygon(c, INK, pts, 1)
        g.text(c, 'GLUCOSE', (8, 92), 's', GREY)
        for k in range(self.solved):
            g.text(c, f'{k + 1}. {STEPS[k]}', (124, 28 + k * 13), 's', YELLOW if k == 3 else WHITE)
        for k in range(8):
            x = 196 + (k % 3) * 10
            y = 92 + (k // 3) * 8
            if self.fire:
                x += ((self.t * 50 + k * 17) % 120)
            pygame.draw.circle(c, INK, (int(x), int(y)), 4)
            pygame.draw.circle(c, LTGREEN, (int(x), int(y)), 4, 1)
        g.text(c, 'INSULIN', (276, 96), 's', LTGREEN)

    def draw_brain(self, c):
        g = self.g
        bands(c, (60, 20, 60), (30, 12, 40), n=10)
        g.text(c, 'ARCUATE NUCLEUS, HYPOTHALAMUS', (W // 2, 4), 's', WHITE, center=True)
        for (x, y, col, name, sub, on) in [(84, 50, GREEN, 'POMC', 'FULLNESS', True), (236, 50, RED, 'NPY', 'HUNGER', False)]:
            if not on and self.lit:
                col = tuple(v // 3 for v in col)
            if on and self.lit:
                r = 26 + (self.t * 30) % 14
                pygame.draw.circle(c, YELLOW, (x, y), int(r), 1)
            for a in (0.4, 2.0, 3.5, 5.0):
                pygame.draw.line(c, col, (x, y), (x + 34 * math.cos(a), y + 34 * math.sin(a)), 3)
            pygame.draw.circle(c, col, (x, y), 22)
            pygame.draw.circle(c, INK, (x, y), 22, 2)
            g.text(c, name, (x, y - 5), 'm', WHITE, center=True)
            g.text(c, sub + ' NEURON', (x, y + 32), 's', WHITE, center=True)
            if not on and self.lit:
                g.text(c, 'Z z', (x + 18, y - 34 - int(self.t * 4) % 4), 's', GREY)
        pygame.draw.line(c, GREY, (104, 64), (146, 96), 2)
        pygame.draw.circle(c, GREY, (160, 100), 12)
        g.text(c, 'GABA', (160, 96), 's', INK, center=True, shadow=None)
        for k in range(0, 50, 6):
            pygame.draw.line(c, RED, (172 + k, 96 - k * .6), (175 + k, 94 - k * .6), 2)


# ------------------------------------------------------------------ world 3: blood river

MODS = [
    ('8: ALA -> AIB', True, 8, 'DPP-4 CAN NO LONGER CUT AT POSITION 8.'),
    ('DOUBLE THE LENGTH', False, 0, "A LONGER CHAIN WON'T STOP DPP-4 AND MIGHT NOT FIT THE RECEPTOR."),
    ('34: LYS -> ARG', True, 34, 'NOW THE FATTY ACID CAN ONLY ATTACH AT LYSINE 26.'),
    ('CUT OFF THE N END', False, 0, 'THE N END SWITCHES THE RECEPTOR ON. REMEMBER WORLD 1?'),
    ('26: + C18 FATTY ACID', True, 26, 'IT GRIPS ALBUMIN, SO THE BODY CLEARS THE DRUG SLOWLY.'),
    ('COAT IT IN SUGAR', False, 0, "NOT ONE OF SEMAGLUTIDE'S CHANGES."),
]


class W3River(Scene):
    def __init__(self, g):
        super().__init__(g)
        g.begin_world(2)
        self.mode = 'run'
        self.sema = False
        self.running = False
        self.rbc = [[random.uniform(0, W), random.uniform(16, 164), random.randint(7, 13), random.uniform(15, 40)] for _ in range(14)]
        self.sel, self.dead, self.cur, self.tries = [], set(), 0, 0
        self.prep_run()
        L = 'LAU ET AL., 2015'
        self.talk([
            ('say', 'avaneesh', "THIS IS BLOOD RIVER. AFTER A MEAL, NATURAL GLP-1 FLOWS THROUGH HERE. BUT SOMEONE LIVES HERE TOO..."),
            ('say', 'snip', "SNIP SNIP! I'M SNIP, THE DPP-4 ENZYME. I CUT GLP-1 RIGHT AFTER POSITION 8!", L),
            ('say', 'avaneesh', "ARROW KEYS OR MOUSE TO SWIM. GRAB GEMS AND DODGE THE SNIPS. HOW LONG CAN NATURAL GLP-1 LAST?"),
        ], self.go_run)

    def prep_run(self):
        self.px, self.py = 60.0, 90.0
        self.snips, self.gems, self.parts = [], [], []
        self.el = 0
        self.spawn = self.gspawn = 0
        self.king = None
        self.cut = 0
        self.bounces = 0

    def go_run(self):
        self.prep_run()
        self.mode = 'run'
        self.running = True

    def update(self, dt):
        if self.mode == 'run' and self.running:
            self.update_run(dt)
        elif self.mode == 'cut':
            self.cut += dt
            if self.cut > 1.4:
                self.mode = 'cutdone'
                L = 'LAU ET AL., 2015'
                self.talk([
                    ('say', 'snip', "GOTCHA! SNIP SNIP!"),
                    ('say', 'avaneesh', "THAT'S WHY THE NATURAL HORMONE ISN'T A DRUG: IT LASTS ONLY ABOUT 2 MINUTES IN THE BLOOD.", L),
                    ('say', 'avaneesh', "TIME TO UPGRADE YOU. WELCOME TO THE MOD LAB: PICK THE 3 REAL CHANGES THAT MADE SEMAGLUTIDE."),
                ], lambda: setattr(self, 'mode', 'lab'))
        elif self.mode == 'lab':
            self.update_lab(dt)
        self.animate(dt)

    def idle(self, dt):
        self.animate(dt)

    def animate(self, dt):
        for r in self.rbc:
            r[0] -= r[3] * dt
            if r[0] < -20:
                r[0] = W + 20
                r[1] = random.uniform(16, 164)
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt

    def update_run(self, dt):
        g = self.g
        self.el += dt
        dur = 34 if self.sema else 14
        ax = (1 if g.held('right') else 0) - (1 if g.held('left') else 0)
        ay = (1 if g.held('down') else 0) - (1 if g.held('up') else 0)
        if ax or ay:
            self.px += ax * 120 * dt
            self.py += ay * 120 * dt
        elif g.moved_recent > 0:
            self.px += clamp(g.mouse[0] - self.px, -120 * dt, 120 * dt)
            self.py += clamp(g.mouse[1] - self.py, -120 * dt, 120 * dt)
        self.px = clamp(self.px, 16, 200)
        self.py = clamp(self.py, 22, 160)
        self.spawn -= dt
        if self.spawn <= 0:
            self.spawn = .62 if self.sema else max(.35, .75 - self.el * .03)
            self.snips.append({'x': W + 10.0, 'by': random.uniform(24, 158), 'y': 0, 'vx': -random.uniform(70, 110), 'vy': 0, 'ph': random.uniform(0, 6), 'amp': random.uniform(0, 18), 'b': False})
        if not self.sema and 11 <= self.el < 11 + dt * 1.5:
            for y in range(20, 168, 11):
                self.snips.append({'x': W + 10.0, 'by': y, 'y': y, 'vx': -95, 'vy': 0, 'ph': 0, 'amp': 0, 'b': False})
            g.pop('SNIP SWARM!', W // 2, 30, RED)
        self.gspawn -= dt
        if self.gspawn <= 0:
            self.gspawn = 1.1
            self.gems.append([W + 6.0, random.uniform(24, 156)])
        for gm in self.gems:
            gm[0] -= 60 * dt
        for gm in self.gems[:]:
            if abs(gm[0] - self.px) < 10 and abs(gm[1] - self.py) < 10:
                self.gems.remove(gm)
                g.sfx.play('coin')
                g.add(10, gm[0], gm[1])
        self.gems = [gm for gm in self.gems if gm[0] > -10]
        # king snip
        if self.sema and self.king is None and self.el > 12:
            self.king = {'x': W + 40.0, 'y': 90.0, 'hp': 10, 'fire': 1.5, 'flash': 0, 'dead': False}
            g.sfx.play('boss')
            g.pop('KING SNIP!', W // 2, 30, RED)
        k = self.king
        if k and not k['dead']:
            k['x'] = lerp(k['x'], 272 if self.el < dur - 1 else W + 60, min(1, dt * 1.5))
            k['y'] = 90 + math.sin(self.el * 1.3) * 52
            k['flash'] -= dt
            k['fire'] -= dt
            if k['fire'] <= 0:
                k['fire'] = 1.2
                dx, dy = self.px - k['x'], self.py - k['y']
                d = math.hypot(dx, dy) or 1
                self.snips.append({'x': k['x'] - 20, 'by': 0, 'y': k['y'], 'vx': dx / d * 120, 'vy': dy / d * 120, 'ph': 0, 'amp': -1, 'b': False})
        for s in self.snips:
            if s['b']:
                s['x'] += s['vx'] * dt
                s['y'] += s['vy'] * dt
                if k and not k['dead'] and abs(s['x'] - k['x']) < 22 and abs(s['y'] - k['y']) < 26:
                    s['x'] = 999
                    k['hp'] -= 1
                    k['flash'] = .12
                    g.sfx.play('hit')
                    g.burst(k['x'], k['y'], RED, 8)
                    if k['hp'] <= 0:
                        k['dead'] = True
                        g.sfx.play('boom')
                        g.shake = .6
                        g.burst(k['x'], k['y'], YELLOW, 40)
                        g.add(500, k['x'], k['y'] - 20)
                        g.pop('KING SNIP DEFEATED!', W // 2, 40, YELLOW)
                continue
            s['x'] += s['vx'] * dt
            if s['amp'] >= 0:
                s['ph'] += dt * 3
                s['y'] = s['by'] + math.sin(s['ph']) * s['amp']
            else:
                s['y'] += s['vy'] * dt
            d = math.hypot(s['x'] - self.px, s['y'] - self.py)
            if self.sema and d < 20:
                s['b'] = True
                s['vx'] = 240
                s['vy'] = (s['y'] - self.py) * 6
                self.bounces += 1
                g.sfx.play('bounce')
                g.add(10)
            elif not self.sema and d < 12:
                self.running = False
                self.mode = 'cut'
                self.cut = 0
                g.sfx.play('hit')
                g.shake = .5
                self.parts = [[self.px, self.py, -40, -30], [self.px - 8, self.py, -70, 40]]
                g.burst(self.px, self.py, WHITE, 16)
                return
        self.snips = [s for s in self.snips if -30 < s['x'] < W + 40 and -30 < s['y'] < H + 30]
        if self.el >= dur:
            self.running = False
            if not self.sema:
                self.mode = 'cut'
                self.cut = 0
                self.parts = [[self.px, self.py, -40, -30], [self.px - 8, self.py, -70, 40]]
                return
            g.add(300, W // 2, 60)
            g.sfx.play('clear')
            L = 'LAU ET AL., 2015'
            self.talk([
                ('say', 'glip', f"DAY 7! I BOUNCED {self.bounces} SNIP ATTACKS AND I'M STILL IN ONE PIECE!"),
                ('say', 'avaneesh', "SEMAGLUTIDE LASTS ABOUT 1 WEEK IN THE BODY, SO PATIENTS NEED JUST ONE SHOT A WEEK.", L),
                ('say', 'al', "BEST ROAD TRIP EVER. SEE YOU AROUND, GLIP!"),
            ], lambda: g.world_clear(2))

    # ---- mod lab
    def card_rect(self, i):
        if i == 6:
            return pygame.Rect(104, 158, 112, 16)
        return pygame.Rect(10 + (i % 2) * 154, 94 + (i // 2) * 20, 146, 16)

    def update_lab(self, dt):
        g = self.g
        i = self.cur
        if g.pressed('left') or g.pressed('right'):
            if i < 6:
                self.cur = i ^ 1
            g.sfx.play('blip')
        if g.pressed('up'):
            self.cur = 4 if i == 6 else max(0, i - 2) if i >= 2 else i
            g.sfx.play('blip')
        if g.pressed('down'):
            self.cur = 6 if i >= 4 else i + 2
            g.sfx.play('blip')
        for k in range(7):
            r = self.card_rect(k)
            if g.moved and r.collidepoint(g.mouse):
                self.cur = k
            if g.click and r.collidepoint(g.click):
                self.cur = k
                g.eat()
                return self.act()
        if g.pressed('ok'):
            g.eat()
            self.act()

    def act(self):
        g = self.g
        i = self.cur
        if i < 6:
            if i in self.dead:
                return
            if i in self.sel:
                self.sel.remove(i)
            elif len(self.sel) < 3:
                self.sel.append(i)
            g.sfx.play('select')
            return
        if len(self.sel) < 3:
            g.sfx.play('bad')
            return
        bads = [k for k in self.sel if not MODS[k][1]]
        if bads:
            self.tries += 1
            g.sfx.play('bad')
            g.shake = .25
            for k in bads:
                self.dead.add(k)
                self.sel.remove(k)
            self.talk([('say', 'avaneesh', f"{MODS[k][0]}? {MODS[k][3]}") for k in bads])
            return
        g.sfx.play('good')
        g.add(300 if self.tries == 0 else 150, 160, 150)
        L = 'LAU ET AL., 2015'
        self.mode = 'built'
        self.talk([('say', 'avaneesh', 'SEMAGLUTIDE BUILT! ' + ' '.join(f'{MODS[k][0]}: {MODS[k][3]}' for k in sorted(self.sel)), L),
                   ('say', 'al', "HI GLIP, I'M AL, AN ALBUMIN PROTEIN. THAT FATTY ACID LETS YOU HITCH A RIDE ON ME. HOP ON!"),
                   ('say', 'avaneesh', "RUN 2: SURVIVE A FULL WEEK. YOUR AIB SHIELD BOUNCES SNIPS. BOUNCE THEM INTO KING SNIP!")],
                  self.go_run2)

    def go_run2(self):
        self.sema = True
        self.go_run()

    # ---- drawing
    def draw(self, c):
        if self.mode in ('lab', 'built'):
            return self.draw_lab(c)
        g = self.g
        bands(c, (70, 14, 40), (128, 30, 60), n=10)
        for x, y, r, v in self.rbc:
            pygame.draw.ellipse(c, (190, 50, 70), (int(x - r), int(y - r * .6), r * 2, int(r * 1.2)))
            pygame.draw.ellipse(c, (150, 34, 56), (int(x - r * .45), int(y - r * .25), int(r * .9), int(r * .5)))
        for x in range(0, W, 8):
            off = int(math.sin((x + self.t * 60) * .05) * 2)
            c.fill((230, 120, 140), (x, 0, 8, 12 + off))
            c.fill((230, 120, 140), (x, 170 + off, 8, 12))
        for gm in self.gems:
            c.blit(g.art.star[int(self.t * 6) % 2], (int(gm[0]) - 3, int(gm[1]) - 3))
        k = self.king
        if k and not k['dead']:
            spr = g.art.king[int(self.t * 4) % 2]
            if k['flash'] > 0:
                spr = spr.copy()
                spr.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            blit_c(c, spr, k['x'], k['y'])
            pygame.draw.rect(c, INK, (100, 16, 120, 6))
            pygame.draw.rect(c, RED, (100, 16, 12 * k['hp'], 6))
            g.text(c, 'KING SNIP', (W // 2, 23), 's', WHITE, center=True)
        for s in self.snips:
            spr = g.art.snip[int(self.t * 6) % 2]
            if s['b']:
                spr = pygame.transform.rotate(spr, (self.t * 720) % 360)
            blit_c(c, spr, s['x'], s['y'])
        if self.mode in ('cut', 'cutdone') and not self.sema:
            (hx, hy, _, _), (tx, ty, _, _) = self.parts
            blit_c(c, g.art.head_cut, hx, hy)
            c.blit(g.art.small_bead, (int(tx), int(ty)))
            c.blit(g.art.small_bead, (int(tx) - 5, int(ty) + 3))
        elif self.mode == 'run':
            if self.sema:
                ax, ay = self.px - 22, self.py + 16
                pygame.draw.lines(c, ORANGE, False, [(self.px - 4, self.py + 4), (self.px - 8, self.py + 8), (self.px - 6, self.py + 11), (ax + 6, ay - 4)], 2)
                blit_c(c, g.art.al, ax, ay + math.sin(self.t * 6))
                for a in range(0, 360, 30):
                    r = math.radians(a + self.t * 90)
                    c.fill(CYAN, (int(self.px + math.cos(r) * 16), int(self.py + math.sin(r) * 16), 2, 2))
            if self.mode == 'run':
                blit_c(c, g.art.glip[int(self.t * 6) % 2], self.px, self.py)
        if self.sema:
            clock = f'DAY {min(7, self.el / 34 * 7):.1f} OF 7'
        else:
            s = min(120, self.el / 14 * 120)
            clock = f'{int(s // 60)}:{int(s % 60):02d} MIN'
        g.text(c, clock, (6, 2), 'm', WHITE)
        g.text(c, ('SEMAGLUTIDE' if self.sema else 'NATURAL GLP-1'), (W // 2, 2), 's', YELLOW, center=True)
        g.text(c, f'SCORE {g.score:05d}', (W - 6, 2), 's', WHITE, right=True)

    def draw_lab(self, c):
        g = self.g
        bands(c, (22, 26, 60), (40, 50, 100), n=10)
        for x in range(0, W, 16):
            pygame.draw.line(c, (36, 44, 90), (x, 0), (x, H))
        for y in range(0, H, 16):
            pygame.draw.line(c, (36, 44, 90), (0, y), (W, y))
        g.text(c, 'MOD LAB', (W // 2, 2), 'm', YELLOW, center=True)
        g.text(c, 'GLP-1 CHAIN, POSITIONS 7 TO 37', (6, 18), 's', GREY)
        has = {MODS[k][2] for k in self.sel if MODS[k][1]}
        P = {i + 7: (14 + i * 9.6, 40 + math.sin(i * .5) * 5) for i in range(31)}
        if 26 in has:
            x, y = P[26]
            pts = [(x + (3 if j % 2 else -3), y + 4 + j * 3) for j in range(6)]
            pygame.draw.lines(c, ORANGE, False, pts, 2)
            blit_c(c, g.art.al, x + 14, y + 26)
        pygame.draw.lines(c, BLUE, False, list(P.values()), 1)
        for k, (x, y) in P.items():
            spr = g.art.bead_w if (k in has and k != 26) else g.art.bead
            blit_c(c, spr, x, y)
        for k, name in ((8, 'AIB'), (26, 'LYS26+'), (34, 'ARG')):
            x, y = P[k]
            g.text(c, name if k in has else str(k), (int(x), int(y) - 16), 's', YELLOW if k in has else GREY, center=True)
        if 8 not in has:
            blit_c(c, g.art.snip[int(self.t * 4) % 2], P[8][0] + 10, P[8][1] + 20)
        g.text(c, 'PICK THE 3 REAL CHANGES', (8, 78), 's', WHITE)
        for i in range(7):
            r = self.card_rect(i)
            if i == 6:
                ok = len(self.sel) == 3
                pygame.draw.rect(c, YELLOW if ok else DKGREY, r)
                g.text(c, f'BUILD IT ({len(self.sel)}/3)', r.center, 's', INK, center=True, shadow=None, mid=True)
            else:
                dead, on = i in self.dead, i in self.sel
                pygame.draw.rect(c, DKRED if dead else (DKBLUE if on else INK), r)
                pygame.draw.rect(c, YELLOW if on else GREY, r, 1)
                g.text(c, MODS[i][0], (r.x + 6, r.y + 3), 's', DKGREY if dead else WHITE)
                if dead:
                    pygame.draw.line(c, RED, (r.x + 4, r.centery), (r.right - 4, r.centery))
            if i == self.cur and not self.talking():
                pygame.draw.rect(c, WHITE, r.inflate(4, 4), 1)


# ------------------------------------------------------------------ world 4: trial tower

FACTS = [
    ('THE MOST COMMON SIDE EFFECTS WERE IN THE GUT.', True, 'FACT. STOMACH PROBLEMS LED THE LIST, AND THEY WERE USUALLY MILD TO MODERATE.'),
    ('PATIENTS STARTED ON THE FULL 2.4 MG DOSE RIGHT AWAY.', False, 'FIB! THE DOSE CLIMBED EVERY 4 WEEKS, FROM 0.25 MG UP TO 2.4 MG BY WEEK 17.'),
    ('ONLY THE SEMAGLUTIDE GROUP GOT DIET AND EXERCISE COUNSELING.', False, 'FIB! BOTH GROUPS GOT COUNSELING. THE DRUG IS NOT A SOLO FIX.'),
    ("NOVO NORDISK, THE DRUG'S MAKER, FUNDED THE TRIAL.", True, 'FACT. WORTH KEEPING IN MIND WHEN YOU READ THE RESULTS.'),
]
GUESSES = [
    dict(q='AFTER 68 WEEKS, HOW MUCH BODY WEIGHT DID THE SEMAGLUTIDE GROUP LOSE ON AVERAGE?', max=30, step=.5, start=5, s=14.9, p=2.4, k=10,
         u='AVERAGE BODY WEIGHT LOST'),
    dict(q='HARDER: WHAT SHARE OF PEOPLE ON SEMAGLUTIDE LOST 15% OR MORE OF THEIR BODY WEIGHT?', max=100, step=1, start=20, s=50.5, p=4.9, k=3,
         u='OF PEOPLE LOSING AT LEAST 15% OF THEIR WEIGHT'),
]


class W4Trial(Scene):
    def __init__(self, g):
        super().__init__(g)
        g.begin_world(3)
        self.mode = 'guess'
        self.phase = 'guess'
        self.gi = 0
        self.locked = False
        self.reveal = 0
        self.hold = 0
        self.fi = 0
        self.setup_guess()
        self.talk([
            ('say', 'yatharth', "WELCOME TO TRIAL TOWER! THE STEP 1 TRIAL GAVE 1,961 ADULTS A WEEKLY SHOT OF SEMAGLUTIDE OR A PLACEBO FOR 68 WEEKS.", 'WILDING ET AL., 2021'),
            ('say', 'yatharth', "LET'S TEST YOUR INSTINCTS. LEFT AND RIGHT (OR THE MOUSE) TO SET YOUR GUESS, ENTER TO LOCK IT IN."),
        ])

    def setup_guess(self):
        q = GUESSES[self.gi]
        self.v = q['start']
        self.locked = False
        self.reveal = 0

    def update(self, dt):
        g = self.g
        if self.mode == 'guess':
            q = GUESSES[self.gi]
            if not self.locked:
                d = (1 if g.held('right') or g.held('up') else 0) - (1 if g.held('left') or g.held('down') else 0)
                if d:
                    self.hold += dt
                    if g.pressed('right') or g.pressed('left') or g.pressed('up') or g.pressed('down') or self.hold > .3:
                        self.v = clamp(self.v + d * q['step'], 0, q['max'])
                        g.sfx.play('blip')
                else:
                    self.hold = 0
                if g.mdown and 50 < g.mouse[0] < 270 and 30 < g.mouse[1] < 116:
                    self.v = clamp(round((100 - g.mouse[1]) / 62 * q['max'] / q['step']) * q['step'], 0, q['max'])
                if g.pressed('ok'):
                    self.locked = True
                    g.sfx.play('select')
            else:
                self.reveal = min(1, self.reveal + dt / 1.2)
                if self.reveal >= 1 and not self.talking():
                    off = abs(self.v - q['s'])
                    pts = max(0, round(150 - off * q['k']))
                    g.add(pts, 108, 50)
                    g.sfx.play('good' if pts > 90 else 'select')
                    verdict = 'BULLSEYE!' if pts > 130 else 'CLOSE!' if pts > 90 else 'SURPRISED?'
                    self.mode = 'wait'
                    self.talk([('say', 'yatharth', f"{verdict} YOU GUESSED {self.v:g}%. THE REAL ANSWER: {q['s']}% ON SEMAGLUTIDE VS {q['p']}% ON PLACEBO, {q['u']}.", 'WILDING ET AL., 2021')],
                              self.after_guess)
        elif self.mode == 'sort':
            self.update_sort(dt)

    def after_guess(self):
        if self.gi == 0:
            self.gi = 1
            self.setup_guess()
            self.mode = 'guess'
        else:
            self.talk([('say', 'yatharth', "NOW THE FINE PRINT. READ EACH CLAIM, THEN RUN INTO THE FACT DOOR OR THE FIB DOOR BEFORE TIME RUNS OUT!")], self.start_sort)

    def start_sort(self):
        self.mode = 'sort'
        self.phase = 'sort'
        self.gx = W / 2
        self.timer = 12
        self.face = 1

    def update_sort(self, dt):
        g = self.g
        self.timer -= dt
        ax = (1 if g.held('right') else 0) - (1 if g.held('left') else 0)
        if not ax and g.mdown:
            ax = 1 if g.mouse[0] > self.gx + 4 else -1 if g.mouse[0] < self.gx - 4 else 0
        if ax:
            self.face = ax
        self.gx += ax * 130 * dt
        pick = None
        if self.gx < 52:
            pick = False
        elif self.gx > W - 52:
            pick = True
        if pick is not None or self.timer <= 0:
            text, truth, why = FACTS[self.fi]
            right = pick is not None and pick == truth
            if right:
                g.add(100, self.gx, 120)
                g.sfx.play('good')
                g.burst(self.gx, 130, GREEN, 20)
            else:
                g.sfx.play('bad')
                g.shake = .3
            lead = '' if right else ("TIME'S UP! " if pick is None else 'NOPE! ')
            self.mode = 'wait'
            self.talk([('say', 'yatharth', lead + why, 'WILDING ET AL., 2021')], self.next_fact)

    def next_fact(self):
        self.fi += 1
        if self.fi >= len(FACTS):
            self.talk([('say', 'yatharth', "TRIAL TOWER CLEARED! BIG RESULTS, REAL SIDE EFFECTS, AND A FUNDER WORTH NAMING. THAT'S HOW TO READ A TRIAL.")],
                      lambda: self.g.world_clear(3))
        else:
            self.start_sort()

    def draw(self, c):
        g = self.g
        bands(c, (24, 36, 96), (54, 84, 176), n=10)
        for y in range(0, H, 12):
            for x in range((y // 12) % 2 * 12, W, 24):
                pygame.draw.rect(c, (44, 64, 140), (x, y, 24, 12), 1)
        if self.phase == 'sort':
            return self.draw_sort(c)
        q = GUESSES[self.gi]
        for i, ln in enumerate(wrap(g.fs, q['q'], 300)):
            g.text(c, ln, (10, 4 + i * 12), 's', WHITE)
        base, sc = 100, 62
        pygame.draw.rect(c, INK, (40, 30, 240, 86))
        for k in range(5):
            y = base - k * sc // 4
            pygame.draw.line(c, DKBLUE, (44, y), (276, y))
            g.text(c, f"{q['max'] * k / 4:g}%", (38, y - 5), 's', GREY, right=True)
        e = 1 - (1 - self.reveal) ** 3
        for x, val, col, name in ((80, q['s'], BLUE, 'SEMAGLUTIDE'), (180, q['p'], GREY, 'PLACEBO')):
            h = int(val / q['max'] * sc * e)
            pygame.draw.rect(c, col, (x, base - h, 56, h))
            pygame.draw.rect(c, WHITE, (x, base - h, 56, h), 1)
            g.text(c, name, (x + 28, base + 3), 's', WHITE, center=True)
            g.text(c, f'{val}%' if self.reveal > 0 else '?', (x + 28, base - h - 14), 'm', YELLOW if self.reveal > 0 else GREY, center=True)
        gy = base - int(self.v / q['max'] * sc)
        for x in range(46, 276, 6):
            c.fill(YELLOW, (x, gy, 3, 1))
        g.text(c, f'YOU: {self.v:g}%', (276, gy - 12), 's', YELLOW, right=True)
        if not self.locked and not self.talking():
            g.text(c, 'ARROWS OR MOUSE TO GUESS, ENTER TO LOCK IN', (W // 2, 130), 'm', YELLOW, center=True)

    def draw_sort(self, c):
        g = self.g
        c.fill((30, 26, 60), (0, 150, W, 30))
        for x, col, lab in ((12, RED, 'FIB'), (W - 52, GREEN, 'FACT')):
            pygame.draw.rect(c, INK, (x - 2, 98, 44, 54))
            pygame.draw.rect(c, col, (x, 100, 40, 50))
            pygame.draw.rect(c, tuple(v // 2 for v in col), (x + 4, 104, 32, 42), 2)
            c.fill(YELLOW, (x + 30 if col == RED else x + 6, 124, 3, 3))
            g.text(c, lab, (x + 20, 86), 'm', col, center=True)
        if self.fi < len(FACTS):
            p = pygame.Rect(60, 10, 200, 56)
            pygame.draw.rect(c, PARCH, p)
            pygame.draw.rect(c, DKYEL, p, 2)
            for i, ln in enumerate(wrap(g.fs, FACTS[self.fi][0], 186)):
                g.text(c, ln, (p.x + 7, p.y + 6 + i * 12), 's', INK, shadow=None)
            g.text(c, f'CLAIM {self.fi + 1} OF {len(FACTS)}', (p.centerx, p.bottom - 12), 's', DKORANGE, center=True, shadow=None)
            if self.mode == 'sort':
                pygame.draw.rect(c, DKGREY, (60, 70, 200, 4))
                pygame.draw.rect(c, YELLOW, (60, 70, int(200 * max(0, self.timer) / 12), 4))
        c.blit(g.art.guides['yatharth'], (276, 30))
        gx = getattr(self, 'gx', W / 2)
        f = int(self.t * 8) % 2
        spr = g.art.glip[f] if getattr(self, 'face', 1) > 0 else g.art.glip_l[f]
        c.blit(spr, (int(gx) - 9, 137))
        if self.mode == 'sort':
            g.text(c, '<- FIB        FACT ->', (W // 2, 166), 's', GREY, center=True)
        g.text(c, f'SCORE {g.score:05d}', (W - 6, H - 12), 's', WHITE, right=True)


# ------------------------------------------------------------------ finale

class Finale(Scene):
    def __init__(self, g):
        super().__init__(g)
        g.save_best()
        s = g.score
        self.rank = ('CHIEF SCIENTIST' if s >= 4000 else 'PRINCIPAL INVESTIGATOR' if s >= 2800 else
                     'POSTDOC' if s >= 1600 else 'LAB TECH' if s >= 700 else 'LAB INTERN')
        self.lines = []
        for short, world, full, note in SOURCES:
            self.lines.append((short + '  /  ' + world, YELLOW))
            for ln in wrap(g.fs, full, 296):
                self.lines.append((ln, WHITE))
            if note:
                for ln in wrap(g.fs, note, 296):
                    self.lines.append((ln, GREY))
            self.lines.append(('', WHITE))
        self.lines += [('BIOLOGY FINAL PROJECT BY', GREY), ('DERRICK  NELSON  AVANEESH  YATHARTH', WHITE), ('', WHITE), ('THANKS FOR PLAYING!', YELLOW)]
        self.scroll = 0
        g.sfx.play('clear')

    def update(self, dt):
        g = self.g
        sp = 60 if (g.held('down') or g.held('ok')) else 14
        if g.held('up'):
            sp = -60
        self.scroll = clamp(self.scroll + sp * dt, 0, len(self.lines) * 12 + 10)
        if self.t > 1.2 and (g.pressed('back') or g.pressed('click')):
            g.reset()
            g.go(Title(g))

    def draw(self, c):
        g = self.g
        bands(c, NIGHT, (40, 30, 90), n=10)
        g.title_text(c, 'THE END', (W // 2, 14), 'b', YELLOW)
        g.text(c, f'SCORE {g.score}   RANK: {self.rank}', (W // 2, 32), 's', WHITE, center=True)
        g.text(c, f'WORLDS CLEARED {len(g.cleared)}/4   BEST {g.best}', (W // 2, 44), 's', GREY, center=True)
        row = [g.art.guides['derrick'], g.art.guides['nelson'], g.art.glip[int(self.t * 4) % 2], g.art.al, g.art.gus,
               g.art.guides['avaneesh'], g.art.guides['yatharth']]
        x = 52
        for i, s in enumerate(row):
            c.blit(s, (x, 76 - s.get_height() - abs(int(math.sin(self.t * 4 + i) * 3))))
            x += s.get_width() + 14
        c.blit(g.art.snip[int(self.t * 3) % 2], (x + 6, 62))
        pygame.draw.rect(c, GREY, (x + 2, 58, 24, 20), 1)
        for k in range(4):
            pygame.draw.line(c, GREY, (x + 6 + k * 5, 58), (x + 6 + k * 5, 78))
        clip = pygame.Rect(0, 84, W, 82)
        pygame.draw.rect(c, INK, clip)
        prev = c.get_clip()
        c.set_clip(clip)
        g.text(c, 'WORKS CITED', (W // 2, 88 - int(self.scroll)), 'm', YELLOW, center=True)
        for i, (ln, col) in enumerate(self.lines):
            y = 104 + i * 12 - int(self.scroll)
            if 76 < y < 170:
                g.text(c, ln, (12, y), 's', col)
        c.set_clip(prev)
        g.text(c, 'UP/DOWN SCROLL   ESC OR CLICK: PLAY AGAIN', (W // 2, 168), 's', GREY, center=True)


# ------------------------------------------------------------------ game

KEYS = {
    'left': (pygame.K_LEFT, pygame.K_a), 'right': (pygame.K_RIGHT, pygame.K_d),
    'up': (pygame.K_UP, pygame.K_w), 'down': (pygame.K_DOWN, pygame.K_s),
    'ok': (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_KP_ENTER),
    'jump': (pygame.K_SPACE, pygame.K_z, pygame.K_UP, pygame.K_w, pygame.K_x),
    'fire': (pygame.K_SPACE, pygame.K_z, pygame.K_x),
    'back': (pygame.K_ESCAPE, pygame.K_BACKSPACE), 'mute': (pygame.K_m,),
}


class Game:
    def __init__(self):
        pygame.init()
        self.win = pygame.display.set_mode(WIN)
        pygame.display.set_caption('Semaglutide Quest')
        self.c = pygame.Surface((W, H))
        self.clock = pygame.time.Clock()
        self.fonts = {'s': pygame.font.Font(None, 15), 'm': pygame.font.Font(None, 20),
                      'b': pygame.font.Font(None, 36), 'x': pygame.font.Font(None, 58)}
        self.fs = self.fonts['s']
        self.cache = {}
        self.sfx = Sfx()
        self.art = Art()
        A = self.art
        self.speakers = {
            'derrick': ('DERRICK', DKPURP, big(A.guides['derrick'], 2)),
            'nelson': ('NELSON', DKGREEN, big(A.guides['nelson'], 2)),
            'avaneesh': ('AVANEESH', DKORANGE, big(A.guides['avaneesh'], 2)),
            'yatharth': ('YATHARTH', DKBLUE, big(A.guides['yatharth'], 2)),
            'glip': ('GLIP', BLUE, big(A.glip[0], 2)),
            'snip': ('SNIP', DKRED, big(A.snip[0], 2)),
            'al': ('AL', DKORANGE, big(A.al, 2)),
            'gus': ('GUS', DKGREEN, big(A.gus, 2)),
        }
        self.best = self.load_best()
        self.reset()
        self.just = set()
        self.click = None
        self.mouse = (0, 0)
        self.moved = False
        self.moved_recent = 0
        self.mdown = False
        self.pops, self.parts = [], []
        self.shake = 0
        self.t = 0
        self.fade = 0
        self.fading = 0
        self.next = None
        self.music_started = False
        self.scene = Title(self)

    def reset(self):
        self.score = 0
        self.cleared = {}
        self.seen_intro = False
        self.wstart = 0

    # --- persistence
    def load_best(self):
        try:
            if WEB:
                import platform
                return int(platform.window.localStorage.getItem('sq-best') or 0)
            with open('.best') as f:
                return int(f.read())
        except Exception:
            return 0

    def save_best(self):
        self.best = max(self.best, self.score)
        try:
            if WEB:
                import platform
                platform.window.localStorage.setItem('sq-best', str(self.best))
            else:
                with open('.best', 'w') as f:
                    f.write(str(self.best))
        except Exception:
            pass

    # --- input
    def pressed(self, a):
        return a in self.just

    def held(self, a):
        k = pygame.key.get_pressed()
        return any(k[x] for x in KEYS[a])

    def eat(self):
        self.just = set()
        self.click = None

    # --- helpers
    def speaker(self, who):
        return self.speakers[who]

    def text(self, c, s, pos, font='s', col=WHITE, center=False, right=False, shadow=INK, mid=False):
        if not s:
            return
        key = (s, font, col)
        img = self.cache.get(key)
        if img is None:
            img = self.fonts[font].render(s, False, col)
            if len(self.cache) > 2000:
                self.cache.clear()
            self.cache[key] = img
        x, y = pos
        if center:
            x -= img.get_width() // 2
        elif right:
            x -= img.get_width()
        if mid:
            y -= img.get_height() // 2
        if shadow:
            sk = (s, font, shadow)
            sh = self.cache.get(sk)
            if sh is None:
                sh = self.cache[sk] = self.fonts[font].render(s, False, shadow)
            c.blit(sh, (x + 1, y + 1))
        c.blit(img, (x, y))

    def title_text(self, c, s, pos, font, col):
        f = self.fonts[font]
        img = f.render(s, False, col)
        ol = f.render(s, False, INK)
        x = pos[0] - img.get_width() // 2
        y = pos[1] - img.get_height() // 2
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2), (-2, 2), (2, -2), (3, 3)):
            c.blit(ol, (x + dx, y + dy))
        c.blit(img, (x, y))

    def add(self, n, x=None, y=None):
        self.score += n
        if x is not None:
            self.pop(f'+{n}', x, y, YELLOW)

    def pop(self, text, x, y, col=YELLOW):
        self.pops.append([x, y, text, col, 1.0])

    def burst(self, x, y, col, n=10):
        for _ in range(n):
            a = random.uniform(0, 6.28)
            v = random.uniform(30, 110)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(.3, .7), col])

    def go(self, scene):
        self.next = scene
        self.fading = 1

    def begin_world(self, i):
        self.wstart = self.score

    def world_clear(self, i):
        pts = self.score - self.wstart
        self.cleared[i] = max(self.cleared.get(i, 0), pts)
        self.save_best()
        self.go(Clear(self, i, pts))

    def start_music(self):
        if not self.music_started:
            self.music_started = True
            self.music_task = asyncio.ensure_future(self.sfx.build_music())

    # --- loop
    async def run(self):
        while True:
            dt = min(self.clock.tick(60) / 1000, 1 / 30)
            self.just = set()
            self.click = None
            self.moved = False
            ww, wh = self.win.get_size()
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    return
                if e.type == pygame.KEYDOWN:
                    for a, ks in KEYS.items():
                        if e.key in ks:
                            self.just.add(a)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.click = (e.pos[0] * W / ww, e.pos[1] * H / wh)
                    self.mouse = self.click
                    self.just.add('click')
                    self.mdown = True
                    self.moved_recent = 2
                elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                    self.mdown = False
                elif e.type == pygame.MOUSEMOTION:
                    self.mouse = (e.pos[0] * W / ww, e.pos[1] * H / wh)
                    self.moved = True
                    self.moved_recent = 2
            self.step(dt)
            pygame.display.flip()
            await asyncio.sleep(0)

    def step(self, dt):
        ww, wh = self.win.get_size()
        if any(self.held(a) for a in ('left', 'right', 'up', 'down')):
            self.moved_recent = 0
        self.moved_recent -= dt
        if 'mute' in self.just:
            self.sfx.toggle()
        self.t += dt
        if self.fading == 1:
            self.fade += dt * 5
            if self.fade >= 1:
                self.fade = 1
                self.scene = self.next
                self.fading = -1
        elif self.fading == -1:
            self.fade -= dt * 5
            if self.fade <= 0:
                self.fade = 0
                self.fading = 0
        else:
            self.scene.tick(dt)
        self.scene.render(self.c)
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 90 * dt
            p[4] -= dt
            self.c.fill(p[5], (int(p[0]), int(p[1]), 2, 2))
        self.parts = [p for p in self.parts if p[4] > 0]
        for p in self.pops:
            p[1] -= 22 * dt
            p[4] -= dt
            self.text(self.c, p[2], (int(p[0]), int(p[1])), 's', p[3], center=True)
        self.pops = [p for p in self.pops if p[4] > 0]
        if self.fade > 0:
            ov = pygame.Surface((W, H))
            ov.set_alpha(int(255 * self.fade))
            self.c.blit(ov, (0, 0))
        ox = oy = 0
        if self.shake > 0:
            self.shake -= dt
            ox, oy = random.randint(-2, 2) * 4, random.randint(-2, 2) * 4
        self.win.fill(INK)
        self.win.blit(pygame.transform.scale(self.c, (ww, wh)), (ox, oy))


async def main():
    game = Game()
    await game.run()


if __name__ == '__main__':
    asyncio.run(main())
