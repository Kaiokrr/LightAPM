"""Le bandeau de « En direct » prend vie : une ambiance par thème, posée sur le décor.

Chaque ambiance a une méthode `pas(dt, apm)`. Elles ne tournent que si la fenêtre est au premier plan : en jeu,
elles ne coûtent rien. Plusieurs réagissent à l'APM : vitesse des traits en Arcade, aiguille du Cockpit, pouls
du point rouge d'Encre.
"""
import math
import random

from PIL import Image, ImageDraw, ImageTk

from interface import decors
from interface.themes import C, melange, police_canvas


def _sprite(w, h, dessin, k=4):
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    dessin(ImageDraw.Draw(im), k)
    return im.resize((w, h), Image.LANCZOS)


def _rgba(h, a=1.0):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), round(255 * a)


class Ambiance:
    def __init__(self, cv, w, h, s):
        self.cv, self.w, self.h, self.s, self.t = cv, w, h, s, 0.0
        self.r = random.Random()
        self.preparer()

    def preparer(self):
        pass

    def pas(self, dt, apm):
        self.t += dt
        self.bouger(dt, apm)

    def fixe(self, apm):
        """Sans animation : ce qui doit quand même être affiché."""


class Nebuleuse(Ambiance):
    """Étoiles qui scintillent, et de temps en temps une étoile filante."""

    def preparer(self):
        blanc = C.ACC_T if C.clair else "#ffffff"

        def etoile(q, a):
            n = int(2 * q) + 2

            def d(dd, k):
                c, b = n / 2 * k, q * k
                dd.polygon([(c, c - b), (c + b * .15, c - b * .15), (c + b, c), (c + b * .15, c + b * .15), (c, c + b),
                            (c - b * .15, c + b * .15), (c - b, c), (c - b * .15, c - b * .15)], fill=_rgba(blanc, a))
            return ImageTk.PhotoImage(_sprite(n, n, d))

        s = self.s
        self.eclats = [etoile((3 + 9 * i / 7) * s, .25 + .75 * i / 7) for i in range(8)]
        self.astres = []
        for x, y in ((.86, .26), (.70, .66), (.95, .60), (.62, .22), (.78, .84), (.91, .44), (.54, .52)):
            self.astres.append((self.cv.create_image(x * self.w, y * self.h, image=self.eclats[0]),
                                self.r.uniform(0, 6), self.r.uniform(.5, 1.3), 7 if x in (.86,) else 4))
        self.traine = [self.cv.create_line(0, 0, 0, 0, fill=melange(blanc, C.PANEL, i / 7), width=max(1, (2.2 - i * .25) * s),
                                           state="hidden", capstyle="round") for i in range(7)]
        self.prochaine, self.filante = 2.5, None

    def bouger(self, dt, apm):
        for item, phase, vitesse, maxi in self.astres:
            v = (math.sin(self.t * vitesse * 1.6 + phase) + 1) / 2
            self.cv.itemconfig(item, image=self.eclats[int(v ** 2 * maxi + .3)])
        if self.filante is None and self.t > self.prochaine:
            self.filante = [self.r.uniform(.70, 1.0) * self.w, self.r.uniform(0, .25) * self.h, 0.0]
            for l in self.traine:
                self.cv.itemconfig(l, state="normal")
        if self.filante:
            x, y, age = self.filante
            age += dt / .75
            self.filante[2] = age
            tete = age * self.w * .34
            for i, l in enumerate(self.traine):
                a, b = max(0, tete - i * 9 * self.s), max(0, tete - (i + 1) * 9 * self.s)
                self.cv.coords(l, x - a, y + a * .42, x - b, y + b * .42)
            if age > 1:
                self.filante, self.prochaine = None, self.t + self.r.uniform(5, 10)
                for l in self.traine:
                    self.cv.itemconfig(l, state="hidden")


class Givre(Ambiance):
    """Poussière de diamant, et un reflet qui balaie le cristal."""

    def preparer(self):
        def losange(a):
            n = max(6, round(7 * self.s))
            return ImageTk.PhotoImage(_sprite(n, n, lambda d, k: d.polygon(
                [(n / 2 * k, 0), (n * .78 * k, n / 2 * k), (n / 2 * k, n * k), (n * .22 * k, n / 2 * k)],
                fill=_rgba(C.ACC_T if C.clair else "#ffffff", a))))
        self.images = [losange(a) for a in (0, .15, .3, .5, .7, .9)]
        self.grains = [[self.r.uniform(.42, 1) * self.w, self.r.uniform(0, 1) * self.h, self.r.uniform(0, 6),
                        self.r.uniform(5, 16) * self.s, self.cv.create_image(0, 0, image=self.images[0])] for _ in range(16)]
        lw, h = round(46 * self.s), self.h
        rampe = Image.linear_gradient("L").rotate(90).resize((lw // 2, h))
        bande = Image.new("L", (lw, h))
        bande.paste(rampe, (0, 0))
        bande.paste(rampe.transpose(Image.FLIP_LEFT_RIGHT), (lw - lw // 2, 0))
        forme = _sprite(lw + h // 2, h, lambda d, k: d.polygon([(h // 2 * k, 0), ((lw + h // 2) * k, 0), (lw * k, h * k), (0, h * k)], fill=(255, 255, 255, 255)), 1)
        large = bande.resize((lw + h // 2, h))
        reflet = Image.new("RGBA", large.size, _rgba("#ffffff", 0))
        reflet.putalpha(Image.composite(large.point(lambda v: v // 5), Image.new("L", large.size, 0), forme.getchannel("A")))
        self.reflet_image = ImageTk.PhotoImage(reflet)
        self.reflet = self.cv.create_image(-500, 0, anchor="nw", image=self.reflet_image)

    def bouger(self, dt, apm):
        for g in self.grains:
            g[1] -= g[3] * dt
            g[0] += math.sin(self.t * .8 + g[2]) * 6 * self.s * dt
            if g[1] < 4:
                g[0], g[1] = self.r.uniform(.42, 1) * self.w, self.h - 6
            bord = min(1, g[1] / (self.h * .25), (self.h - g[1]) / (self.h * .2))
            eclat = (math.sin(self.t * 2.2 + g[2] * 3) + 1) / 2
            self.cv.itemconfig(g[4], image=self.images[int(max(0, bord) * eclat * 5.4)])
            self.cv.coords(g[4], g[0], g[1])
        cycle = self.t % 5.5
        x = self.w * (.30 + .85 * cycle / 1.5) if cycle < 1.5 else -9999
        self.cv.coords(self.reflet, x, 0)


class Arcade(Ambiance):
    """Traits de vitesse le long des bandes : plus ton APM monte, plus ils filent."""

    def preparer(self):
        self.pente = .42
        self.traits = []
        for _ in range(13):
            jaune = self.r.random() < .3
            l = self.cv.create_line(0, 0, 0, 0, width=self.r.choice((1.5, 2, 3)) * self.s,
                                    fill=C.ACC2 if jaune else melange(C.ACC, "#ffffff" if not C.clair else "#000000", .45))
            self.traits.append([self.r.uniform(.70, 1.04), self.r.random(), self.r.uniform(.8, 1.5), self.r.uniform(.10, .26), l])

    def bouger(self, dt, apm):
        vitesse = .35 + min(apm, 400) / 400 * 1.5
        for tr in self.traits:
            tr[1] += vitesse * tr[2] * dt
            if tr[1] > 1 + tr[3]:
                tr[0], tr[1] = self.r.uniform(.70, 1.04), 0.0
            y1, y0 = min(1, tr[1]) * self.h, max(0, tr[1] - tr[3]) * self.h
            x = tr[0] * self.w
            self.cv.coords(tr[4], x + (self.h - y0) * self.pente, y0, x + (self.h - y1) * self.pente, y1)


class Terminal(Ambiance):
    """Des bits tombent colonne par colonne, et le faisceau balaie l'écran."""

    def preparer(self):
        s = self.s
        self.f = police_canvas(15, "chiffre", s)
        n = int(11 * self.w / s / 700)
        self.colonnes = [[self.w - (16 + i * 15 - 3) * s, self.r.uniform(-8, 6), self.r.uniform(5, 12),
                          [self.cv.create_text(-99, 0, font=self.f, text=self.r.choice("01"), fill=melange(C.PANEL, C.ACC_T, f), anchor="n")
                           for f in (1, .62, .36, .2)]] for i in range(n)]
        self.faisceau = self.cv.create_line(0, 0, self.w, 0, fill=melange(C.PANEL, C.ACC, .30), width=max(1, 2 * s))

    def bouger(self, dt, apm):
        rang = 15 * self.s
        for c in self.colonnes:
            avant = int(c[1])
            c[1] += c[2] * dt
            if int(c[1]) != avant:
                for i, t in enumerate(c[3]):
                    y = (int(c[1]) - i) * rang + 3 * self.s
                    self.cv.coords(t, c[0], y if 0 < y < self.h - rang else -99)
                self.cv.itemconfig(c[3][0], text=self.r.choice("01"))
                if (c[1] - 4) * rang > self.h:
                    c[1], c[2] = self.r.uniform(-9, -1), self.r.uniform(5, 12)
        y = (self.t * 46 * self.s) % (self.h * 1.6)
        self.cv.coords(self.faisceau, 1, y, self.w - 1, y)


class Cockpit(Ambiance):
    """Une vraie aiguille, avec son inertie. À l'ouverture elle balaie le cadran, comme quand on met le contact."""
    MAXI = 400

    def preparer(self):
        self.angle, self.vitesse = 0.0, 0.0
        self.aiguille = self.cv.create_line(0, 0, 0, 0, fill=C.TXT, width=3 * self.s, capstyle="round")
        cx, cy, _ = decors.centre_cadran(self.w, self.h)
        q = 9 * self.s
        self.cv.create_oval(cx - q, cy - q, cx + q, cy + q, fill=C.ACC, outline="")
        self.fixe(0)

    def _tourner(self, part):
        cx, cy, r = decors.centre_cadran(self.w, self.h)
        a = math.radians(180 + 180 * max(-.02, min(1.03, part)))
        self.cv.coords(self.aiguille, cx - math.cos(a) * 14 * self.s, cy - math.sin(a) * 14 * self.s,
                       cx + math.cos(a) * r * .8, cy + math.sin(a) * r * .8)

    def bouger(self, dt, apm):
        but = 1.0 if self.t < .55 else min(1, apm / self.MAXI)
        for _ in range(3):  # ressort amorti, en petits pas pour rester stable
            d = dt / 3
            self.vitesse += ((but - self.angle) * 70 - self.vitesse * 10.5) * d
            self.angle += self.vitesse * d
        self._tourner(self.angle)

    def fixe(self, apm):
        self.angle, self.vitesse = min(1, apm / self.MAXI), 0.0
        self._tourner(self.angle)


class Sakura(Ambiance):
    """Des pétales se détachent de la branche et tombent en se balançant."""

    def preparer(self):
        def petale(taille, angle, teinte):
            n = round(taille * 1.5)

            def d(dd, k):
                pts = []
                for i in range(25):
                    u = i / 24 * 2 * math.pi
                    px, py = math.sin(u) * .40 * taille, -(1 - math.cos(u)) / 2 * taille + taille / 2
                    if 11 <= i <= 13:
                        py += .13 * taille
                    pts.append(((n / 2 + px * math.cos(angle) - py * math.sin(angle)) * k,
                                (n / 2 + px * math.sin(angle) + py * math.cos(angle)) * k))
                dd.polygon(pts, fill=_rgba(teinte, .92))
            return ImageTk.PhotoImage(_sprite(n, n, d))

        self.images = [[petale(t * self.s, a * math.pi / 8, melange(C.ACC, "#ffffff", clair)) for a in range(16)]
                       for t, clair in ((11, .5), (15, .4), (19, .3))]
        self.petales = [self._naitre(True) for _ in range(14)]

    def _naitre(self, partout=False):
        r = self.r
        return [r.uniform(.60, 1.06) * self.w, r.uniform(-.1, 1) * self.h if partout else r.uniform(-.25, .05) * self.h,
                r.uniform(13, 30) * self.s, r.uniform(0, 6), r.uniform(.6, 1.6) * r.choice((-1, 1)), r.randrange(3), None]

    def bouger(self, dt, apm):
        for i, p in enumerate(self.petales):
            if p[6] is None:
                p[6] = self.cv.create_image(-99, -99)
            p[1] += p[2] * dt
            p[0] -= (9 + 13 * math.sin(self.t * .9 + p[3])) * self.s * dt
            tour = int((self.t * p[4] + p[3]) / (2 * math.pi) * 16 + 2 * math.sin(self.t * 1.3 + p[3])) % 16
            self.cv.itemconfig(p[6], image=self.images[p[5]][tour])
            self.cv.coords(p[6], p[0], p[1])
            if p[1] > self.h + 12 * self.s:
                item, self.petales[i] = p[6], self._naitre()
                self.petales[i][6] = item


class Encre(Ambiance):
    """L'ensō se trace d'un geste à l'ouverture ; ensuite, seul le point rouge bat, au rythme de tes actions."""
    TRACE = .85

    def preparer(self):
        self.image, self.fini, self.phase = self.cv.create_image(0, 0, anchor="nw"), False, 0.0
        self.point = self.cv.create_oval(0, 0, 0, 0, fill=C.ACC2, outline="")
        self.photo = None
        self.cv.tag_lower(self.image)
        self._battre(0)

    def _battre(self, force):
        x, y, q = self.w * .84, self.h * .52, self.h * (.035 + .022 * force)
        self.cv.coords(self.point, x - q, y - q, x + q, y + q)

    def bouger(self, dt, apm):
        if not self.fini:
            part = min(1.0, self.t / self.TRACE)
            self.fini = part >= 1
            self.photo = ImageTk.PhotoImage(decors.encre(self.w, self.h, C, self.s, part * part * (3 - 2 * part), False))
            self.cv.itemconfig(self.image, image=self.photo)
            self.cv.tag_raise(self.image, "fond")
        self.phase += dt * max(.25, min(6, apm / 60))
        self._battre(max(0, 1 - (self.phase % 1) * 2.6) ** 2)

    def fixe(self, apm):
        self.t = self.TRACE
        self.bouger(0, 0)
        self._battre(0)


PAR_THEME = {"violet": Nebuleuse, "glace": Givre, "braise": Arcade, "neon": Terminal, "ambre": Cockpit,
             "sakura": Sakura, "mono": Encre}


def creer(cv, w, h, s):
    return PAR_THEME[C.cle](cv, w, h, s)
