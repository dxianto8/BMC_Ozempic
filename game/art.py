"""Pixel art for Semaglutide Quest.

Every sprite is built in code: string maps for hand-drawn ones,
pixel-tested ovals for round characters. No image files needed.
"""
import pygame

# 16-colour palette
INK = (20, 16, 36)
WHITE = (244, 244, 255)
BLUE = (48, 96, 255)
DKBLUE = (24, 44, 140)
LTBLUE = (140, 176, 255)
PURPLE = (124, 92, 255)
DKPURP = (70, 48, 150)
LTPURP = (178, 160, 255)
GREEN = (31, 191, 117)
DKGREEN = (14, 104, 66)
LTGREEN = (130, 236, 180)
ORANGE = (255, 159, 28)
DKORANGE = (176, 92, 8)
LTORANGE = (255, 206, 128)
RED = (255, 84, 96)
DKRED = (150, 28, 58)
YELLOW = (255, 214, 64)
DKYEL = (196, 140, 16)
GREY = (156, 156, 186)
DKGREY = (78, 78, 110)
CYAN = (130, 236, 255)
PINK = (255, 170, 190)
NIGHT = (14, 12, 40)
PARCH = (240, 226, 190)

PAL = {'k': INK, 'w': WHITE, 'b': BLUE, 'B': DKBLUE, 'l': LTBLUE, 'p': PURPLE,
       'P': DKPURP, 'g': GREEN, 'G': DKGREEN, 'o': ORANGE, 'O': DKORANGE,
       'r': RED, 'R': DKRED, 'y': YELLOW, 'Y': DKYEL, 'n': GREY, 'N': DKGREY,
       'c': CYAN, 's': PINK}

# membrane colours
HEAD = (214, 204, 248)
HEADL = (120, 96, 200)
TAIL = (160, 140, 220)
MEMB = (92, 66, 160)
MEMB2 = (66, 46, 124)


def surf(w, h):
    return pygame.Surface((w, h), pygame.SRCALPHA)


def sprite(rows, extra=None):
    pal = dict(PAL)
    if extra:
        pal.update(extra)
    w = max(len(r) for r in rows)
    s = surf(w, len(rows))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in pal:
                s.set_at((x, y), pal[ch])
    return s


_OVALS = {}


def oval(w, h, fill, line=INK, hl=None):
    """Pixel ellipse with outline and highlight. Cached: safe to call every frame."""
    key = (w, h, fill, line, hl)
    if key in _OVALS:
        return _OVALS[key]
    s = _OVALS[key] = surf(w, h)

    def inside(x, y):
        return 0 <= x < w and 0 <= y < h and \
            ((x + .5 - w / 2) / (w / 2)) ** 2 + ((y + .5 - h / 2) / (h / 2)) ** 2 <= 1.0

    for y in range(h):
        for x in range(w):
            if not inside(x, y):
                continue
            edge = not (inside(x - 1, y) and inside(x + 1, y) and inside(x, y - 1) and inside(x, y + 1))
            c = line if (edge and line) else fill
            if hl and not edge and ((x + .5 - w * .34) / (w * .2)) ** 2 + ((y + .5 - h * .3) / (h * .16)) ** 2 <= 1:
                c = hl
            s.set_at((x, y), c)
    return s


def big(s, k):
    return pygame.transform.scale(s, (s.get_width() * k, s.get_height() * k))


def flip(s):
    return pygame.transform.flip(s, True, False)


def px(s, pts, c):
    for p in pts:
        s.set_at(p, c)


# ---------- characters ----------

def make_head(mood='ok'):
    s = oval(11, 11, BLUE, INK, LTBLUE).copy()
    if mood == 'cut':
        px(s, [(4, 3), (5, 4), (5, 3), (4, 4), (7, 3), (8, 4), (8, 3), (7, 4)], INK)
        px(s, [(5, 8), (6, 8)], INK)
    else:
        px(s, [(4, 3), (5, 3), (4, 4), (5, 4), (7, 3), (8, 3), (7, 4), (8, 4)], WHITE)
        px(s, [(5, 4), (8, 4)], INK)
        px(s, [(4, 7), (5, 8), (6, 8), (7, 7)], INK)
    px(s, [(3, 6)], PINK)
    return s


def make_glip(frame=0, mood='ok'):
    """Glip, a GLP-1 hormone: a bead chain with a face (head = N end)."""
    s = surf(18, 13)
    w = 1 if frame else 0
    s.blit(oval(5, 5, BLUE, INK, LTBLUE), (0, 7 - w))
    s.blit(oval(6, 6, BLUE, INK, LTBLUE), (3, 5 + w))
    s.blit(make_head(mood), (7, 1))
    return s


SNIP_A = [
    ".RRR.......RRR.",
    "R...R.....R...R",
    "R...R.....R...R",
    ".RRRr.....rRRR.",
    "....rr...rr....",
    ".....krrrk.....",
    "....rwkrkwr....",
    "....rrrrrrr....",
    ".....rrrrr.....",
    "....nw...wn....",
    "...nn.....nn...",
    "..nn.......nn..",
    ".nn.........nn.",
    "nn...........nn"]
SNIP_B = SNIP_A[:9] + [
    ".....nw.wn.....",
    ".....nn.nn.....",
    "......n.n......",
    "......n.n......",
    "......nnn......"]
CROWN = [
    "....y..y..y....",
    "....yy.y.yy....",
    "....yyyyyyy....",
    "....yryyyby....",
    "..............."]

HEART = [
    ".rr.rr.",
    "rwrrrrr",
    "rrrrrrr",
    ".rrrrr.",
    "..rrr..",
    "...r..."]
STAR_A = [
    "...y...",
    "..yyy..",
    ".yywyy.",
    "yywyyyY",
    ".yyyyY.",
    "..yyY..",
    "...Y..."]
STAR_B = [
    "...y...",
    "...y...",
    "..ywy..",
    "..yyY..",
    "..yyY..",
    "...Y...",
    "...Y..."]
GUIDE = [
    "...kkkkkk...",
    "..kxxxxxxk..",
    ".kxxxxxxxxk.",
    ".kxkkkkkkxk.",
    ".kxkccBBkxk.",
    ".kxkBBBBkxk.",
    ".kxxkkkkxxk.",
    "..kxxxxxxk..",
    ".kwwwwwwwwk.",
    "kwwwxwwxwwwk",
    "kwkwwwwwwkwk",
    "kwkwwwwwwkwk",
    "kkkwwwwwwkkk",
    "..kwwkkwwk..",
    "..kxxk.kxxk.",
    "..kkkk.kkkk."]
FLAG = ["kyyyyy..", "kyyyyyy.", "kyyyyy..", "kyyy....", "k......."] + ["k......."] * 11
FLAG0 = ["knnnnn..", "knnnnnn.", "knnnnn..", "knnn....", "k......."] + ["k......."] * 11

GUIDE_COLS = {'derrick': PURPLE, 'nelson': GREEN, 'avaneesh': ORANGE, 'yatharth': BLUE}


def make_king(sn):
    s = surf(15, 19)
    s.blit(sprite(CROWN), (0, 0))
    s.blit(sn, (0, 5))
    return s


def make_al():
    s = oval(20, 13, ORANGE, INK, LTORANGE).copy()
    px(s, [(7, 5), (7, 6), (12, 5), (12, 6)], INK)
    px(s, [(8, 8), (9, 9), (10, 9), (11, 8)], INK)
    px(s, [(5, 7), (14, 7)], PINK)
    return s


def make_gus():
    s = surf(20, 13)
    s.blit(oval(8, 7, GREEN, INK, LTGREEN), (12, 0))
    s.blit(oval(15, 11, GREEN, INK, LTGREEN), (0, 2))
    px(s, [(5, 5), (5, 6), (9, 5), (9, 6)], INK)
    px(s, [(5, 9), (6, 10), (7, 10), (8, 10), (9, 9)], INK)
    return s


def make_pip(frame):
    s = oval(12, 12, PURPLE, INK, LTPURP).copy()
    if frame == 0:
        pygame.draw.polygon(s, INK, [(6, 6), (12, 2), (12, 10)])
        px(s, [(9, 4), (9, 8)], WHITE)
    else:
        pygame.draw.line(s, INK, (6, 6), (11, 6))
    px(s, [(4, 3), (5, 3), (4, 4), (5, 4)], WHITE)
    px(s, [(5, 4)], INK)
    return s


def make_atp():
    s = surf(11, 8)
    s.blit(oval(8, 8, ORANGE, INK, LTORANGE), (3, 0))
    px(s, [(0, 3), (0, 4), (2, 2), (2, 5)], YELLOW)
    return s


def make_camp():
    s = oval(9, 9, GREEN, INK, LTGREEN).copy()
    s.fill((0, 0, 0, 0), (3, 3, 3, 3))
    px(s, [(3, 3), (5, 3), (3, 5), (5, 5)], INK)
    return s


# ---------- tiles ----------

def tile_top():
    s = surf(16, 16)
    s.fill(MEMB, (0, 3, 16, 13))
    for x in (0, 4, 8, 12):
        pygame.draw.line(s, TAIL, (x + 1, 3), (x + 1, 12))
        pygame.draw.line(s, TAIL, (x + 2, 3), (x + 2, 10))
        s.blit(oval(4, 4, HEAD, HEADL), (x, 0))
    s.fill(MEMB2, (0, 13, 16, 3))
    return s


def tile_in():
    s = surf(16, 16)
    s.fill(MEMB2)
    for p in ((3, 4), (11, 9), (6, 13), (13, 2)):
        s.set_at(p, MEMB)
    return s


def tile_plat():
    s = surf(16, 7)
    s.fill(MEMB, (0, 3, 16, 4))
    for x in (0, 4, 8, 12):
        pygame.draw.line(s, TAIL, (x + 1, 3), (x + 1, 6))
        s.blit(oval(4, 4, HEAD, HEADL), (x, 0))
    return s


class Art:
    def __init__(self):
        self.glip = [make_glip(0), make_glip(1)]
        self.glip_l = [flip(g) for g in self.glip]
        self.glip_cut = make_glip(0, 'cut')
        self.head = make_head()
        self.head_cut = make_head('cut')
        self.snip = [sprite(SNIP_A), sprite(SNIP_B)]
        self.king = [big(make_king(sn), 3) for sn in self.snip]
        self.al = make_al()
        self.gus = make_gus()
        self.pip = [make_pip(0), make_pip(1)]
        self.pip_stun = self._grey(make_pip(1))
        self.atp = make_atp()
        self.camp = make_camp()
        self.star = [sprite(STAR_A), sprite(STAR_B)]
        self.heart = sprite(HEART)
        self.heart0 = sprite(HEART, {'r': DKGREY, 'w': GREY})
        self.guides = {k: sprite(GUIDE, {'x': c}) for k, c in GUIDE_COLS.items()}
        self.tile = tile_top()
        self.tile_in = tile_in()
        self.plat = tile_plat()
        self.flag = sprite(FLAG)
        self.flag0 = sprite(FLAG0)
        self.bead = oval(7, 7, BLUE, INK, LTBLUE)
        self.bead_w = oval(7, 7, WHITE, BLUE)
        self.small_bead = oval(5, 5, BLUE, INK)

    @staticmethod
    def _grey(s):
        g = s.copy()
        w, h = g.get_size()
        for y in range(h):
            for x in range(w):
                r, gg, b, a = g.get_at((x, y))
                if a:
                    v = (r + gg + b) // 3
                    g.set_at((x, y), (v, v, min(255, v + 20), a))
        return g
