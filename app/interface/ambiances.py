"""Le bandeau de « En direct » prend vie : une ambiance par thème, posée sur le décor.

Chaque ambiance avance avec `bouger(dt, apm)` puis se dessine sur l'image du bandeau avec `peindre(im)`. Tout est
préparé d'avance (petites images transparentes) : une image du décor se compose en une milliseconde ou deux.
Plusieurs réagissent à l'APM : vitesse des traits en Arcade, aiguille du Cockpit, pouls du point rouge d'Encre.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw

from interface import decors
from interface.surface import police_pil
from interface.themes import C, melange, police_canvas


def _sprite(w, h, dessin, k=4):
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    dessin(ImageDraw.Draw(im), k)
    return im.resize((w, h), Image.LANCZOS)


def _rgba(h, a=1.0):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), round(255 * a)


def _poser(im, sprite, x, y):
    im.paste(sprite, (round(x), round(y)), sprite)


def _centrer(im, sprite, x, y):
    _poser(im, sprite, x - sprite.width / 2, y - sprite.height / 2)


class Ambiance:
    def __init__(self, w, h, s):
        self.w, self.h, self.s, self.t, self._decales = w, h, s, 0.0, {}
        self.r = random.Random()
        self.preparer()

    def preparer(self):
        pass

    def pas(self, dt, apm):
        self.t += dt
        self.bouger(dt, apm)

    def _flotter(self, im, sprite, x, y):
        """Pose au quart de pixel près : à petite vitesse, un déplacement pixel par pixel se voit comme une saccade."""
        x, y = x - sprite.width / 2, y - sprite.height / 2
        a, b = int(x * 4 // 1), int(y * 4 // 1)
        cle = id(sprite), a % 4, b % 4
        if cle not in self._decales:
            self._decales[cle] = sprite if cle[1:] == (0, 0) else sprite.transform(
                sprite.size, Image.AFFINE, (1, 0, -cle[1] / 4, 0, 1, -cle[2] / 4), Image.BILINEAR)
        decale = self._decales[cle]
        im.paste(decale, (a // 4, b // 4), decale)

    def fixe(self, apm):
        """Sans animation : l'état dans lequel le décor se pose."""


class Nebuleuse(Ambiance):
    """Étoiles qui scintillent, et de temps en temps une étoile filante."""
    PENTE = .42

    def preparer(self):
        blanc, s = C.ACC_T if C.clair else "#ffffff", self.s

        def etoile(q, a):
            n = int(2 * q) + 2

            def d(dd, k):
                c, b = n / 2 * k, q * k
                dd.polygon([(c, c - b), (c + b * .15, c - b * .15), (c + b, c), (c + b * .15, c + b * .15), (c, c + b),
                            (c - b * .15, c + b * .15), (c - b, c), (c - b * .15, c - b * .15)], fill=_rgba(blanc, a))
            return _sprite(n, n, d)

        self.eclats = [etoile((3 + 9 * i / 24) * s, .25 + .75 * i / 24) for i in range(25)]
        self.astres = [(x * self.w, y * self.h, self.r.uniform(0, 6), self.r.uniform(.5, 1.3), 24 if x == .86 else 13)
                       for x, y in ((.86, .26), (.70, .66), (.95, .60), (.62, .22), (.78, .84), (.91, .44), (.54, .52))]
        long = round(74 * s)
        ht = round(long * self.PENTE + 6 * s)

        def traine(d, k):
            n = 48
            for i in range(n):  # de la queue, invisible, à la tête, brillante
                a, b = (i / n, (i + 1.4) / n)
                pt = lambda u: ((long * (1 - u)) * k, (2 * s + long * self.PENTE * u) * k)
                d.line([pt(a), pt(b)], fill=_rgba(blanc, (i / n) ** 1.8), width=max(1, round((.6 + 1.7 * i / n) * s * k)))
        self.traine = _sprite(long + 2, ht, traine)
        self.long, self.prochaine, self.filante = long, 2.5, None

    def bouger(self, dt, apm):
        if self.filante is None and self.t > self.prochaine:
            self.filante = [self.r.uniform(.70, 1.0) * self.w, self.r.uniform(0, .25) * self.h, 0.0]
        elif self.filante:
            self.filante[2] += dt / .75
            if self.filante[2] > 1.25:
                self.filante, self.prochaine = None, self.t + self.r.uniform(5, 10)

    def peindre(self, im):
        for x, y, phase, vitesse, maxi in self.astres:
            v = (math.sin(self.t * vitesse * 1.6 + phase) + 1) / 2
            _centrer(im, self.eclats[round(v ** 2 * maxi)], x, y)
        if self.filante:
            x, y, age = self.filante
            tete, fin = age * self.w * .34, self.w * .34
            sprite = self.traine
            if age < .2 or age > 1:  # elle s'allume, puis s'éteint
                f = age / .2 if age < .2 else max(0, 1 - (age - 1) / .25)
                sprite = sprite.copy()
                sprite.putalpha(sprite.getchannel("A").point(lambda v: int(v * f)))
            tete = min(tete, fin)
            _poser(im, sprite, x - tete, y + (tete - self.long) * self.PENTE)

    def fixe(self, apm):
        self.filante = None


class Givre(Ambiance):
    """Poussière de diamant, et un reflet qui balaie le cristal."""

    def preparer(self):
        def losange(a):
            n = max(6, round(7 * self.s))
            return _sprite(n, n, lambda d, k: d.polygon(
                [(n / 2 * k, 0), (n * .78 * k, n / 2 * k), (n / 2 * k, n * k), (n * .22 * k, n / 2 * k)],
                fill=_rgba(C.ACC_T if C.clair else "#ffffff", a)))
        self.images = [losange(a / 15 * .9) for a in range(16)]
        self.grains = [[self.r.uniform(.42, 1) * self.w, self.r.uniform(0, 1) * self.h, self.r.uniform(0, 6),
                        self.r.uniform(5, 16) * self.s] for _ in range(16)]
        lw, h = round(46 * self.s), self.h
        rampe = Image.linear_gradient("L").rotate(90).resize((lw // 2, h))
        bande = Image.new("L", (lw, h))
        bande.paste(rampe, (0, 0))
        bande.paste(rampe.transpose(Image.FLIP_LEFT_RIGHT), (lw - lw // 2, 0))
        large = lw + h // 2  # penché : chaque ligne est décalée
        penche = Image.new("L", (large, h))
        penche.paste(bande, (h // 2, 0))
        penche = penche.transform((large, h), Image.AFFINE, (1, .5, 0, 0, 1, 0), Image.BILINEAR)
        self.reflet = Image.new("RGBA", (large, h), _rgba("#ffffff", 0))
        self.reflet.putalpha(penche.point(lambda v: v // 5))

    def bouger(self, dt, apm):
        for g in self.grains:
            g[1] -= g[3] * dt
            g[0] += math.sin(self.t * .8 + g[2]) * 6 * self.s * dt
            if g[1] < 4:
                g[0], g[1] = self.r.uniform(.42, 1) * self.w, self.h - 6

    def peindre(self, im):
        for x, y, phase, _ in self.grains:
            bord = min(1, y / (self.h * .25), (self.h - y) / (self.h * .2))
            eclat = (math.sin(self.t * 2.2 + phase * 3) + 1) / 2
            self._flotter(im, self.images[int(max(0, bord) * eclat * 15)], x, y)
        cycle = self.t % 5.5
        if cycle < 1.5:
            _poser(im, self.reflet, self.w * (.30 + .85 * cycle / 1.5), 0)


class Arcade(Ambiance):
    """Traits de vitesse le long des bandes : plus ton APM monte, plus ils filent."""
    PENTE = .42

    def preparer(self):
        self.sprites = {}
        self.traits = [self._naitre(self.r.random()) for _ in range(13)]

    def _naitre(self, part=0.0):
        r = self.r
        jaune, ep, long = r.random() < .3, r.choice((1.5, 2, 3)), r.choice((.10, .14, .18, .22, .26))
        if (jaune, ep, long) not in self.sprites:
            ht = max(3, round(long * self.h))
            dec, e = ht * self.PENTE, ep * self.s
            coul = C.ACC2 if jaune else melange(C.ACC, "#ffffff" if not C.clair else "#000000", .45)
            self.sprites[jaune, ep, long] = _sprite(int(dec + e) + 2, ht, lambda d, k: d.polygon(
                [(dec * k, 0), ((dec + e) * k, 0), (e * k, ht * k), (0, ht * k)], fill=_rgba(coul)))
        return [r.uniform(.70, 1.04), part, r.uniform(.8, 1.5), self.sprites[jaune, ep, long]]

    def bouger(self, dt, apm):
        vitesse = .35 + min(apm, 400) / 400 * 1.5
        for i, tr in enumerate(self.traits):
            tr[1] += vitesse * tr[2] * dt
            if tr[1] * self.h > self.h + tr[3].height:
                self.traits[i] = self._naitre()

    def peindre(self, im):
        for x, part, _, sprite in self.traits:
            bas = part * self.h
            _poser(im, sprite, x * self.w + (self.h - bas) * self.PENTE, bas - sprite.height)


class Terminal(Ambiance):
    """Des bits tombent colonne par colonne, et le faisceau balaie l'écran."""

    def preparer(self):
        s, f = self.s, police_canvas(15, "chiffre", self.s)
        p = police_pil(f)
        lw, lh = round(p.getlength("0")) + 2, sum(p.getmetrics())

        def signe(t, force):
            im = Image.new("RGBA", (lw, lh), _rgba(C.ACC_T, 0))
            ImageDraw.Draw(im).text((1, 0), t, font=p, fill=_rgba(C.ACC_T, force))
            return im

        self.signes = {t: [signe(t, a) for a in (1, .62, .36, .2)] for t in "01"}
        n = int(11 * self.w / s / 700)
        self.colonnes = [[self.w - (16 + i * 15 - 3) * s - lw / 2, self.r.uniform(-8, 6), self.r.uniform(5, 12),
                          [self.r.choice("01") for _ in range(4)]] for i in range(n)]
        self.ep = max(1, round(2 * s))
        self.faisceau = Image.new("RGBA", (self.w, self.ep), _rgba(C.ACC, .30))

    def bouger(self, dt, apm):
        for c in self.colonnes:
            avant = int(c[1])
            c[1] += c[2] * dt
            if int(c[1]) != avant:
                c[3] = [self.r.choice("01")] + c[3][:3]
            if (c[1] - 4) * 15 * self.s > self.h:
                c[1], c[2] = self.r.uniform(-9, -1), self.r.uniform(5, 12)

    def peindre(self, im):
        rang = 15 * self.s
        for x, tete, _, bits in self.colonnes:
            for i, b in enumerate(bits):
                y = (int(tete) - i) * rang + 3 * self.s
                if 0 < y < self.h - rang:
                    _poser(im, self.signes[b][i], x, y)
        y = (self.t * 46 * self.s) % (self.h * 1.6)
        if y < self.h:
            _poser(im, self.faisceau, 0, y)


class Cockpit(Ambiance):
    """Une vraie aiguille, avec son inertie. À l'ouverture elle balaie le cadran, comme quand on met le contact."""
    MAXI = 400

    def preparer(self):
        self.angle, self.vitesse = 0.0, 0.0
        q = round(9 * self.s)
        self.moyeu = _sprite(2 * q, 2 * q, lambda d, k: d.ellipse([0, 0, 2 * q * k - 1, 2 * q * k - 1], fill=_rgba(C.ACC)))

    def bouger(self, dt, apm):
        but = 1.0 if self.t < .55 else min(1, apm / self.MAXI)
        for _ in range(3):  # ressort amorti, en petits pas pour rester stable
            d = dt / 3
            self.vitesse += ((but - self.angle) * 70 - self.vitesse * 10.5) * d
            self.angle += self.vitesse * d

    def peindre(self, im):
        cx, cy, r = decors.centre_cadran(self.w, self.h)
        a = math.radians(180 + 180 * max(-.02, min(1.03, self.angle)))
        ca, sa, s, k = math.cos(a), math.sin(a), self.s, 4
        xs, ys = (cx - ca * 14 * s, cx + ca * r * .8), (cy - sa * 14 * s, cy + sa * r * .8)
        x0, y0 = int(min(xs) - 4 * s), int(min(ys) - 4 * s)
        w, h = int(max(xs) + 4 * s) - x0, int(max(ys) + 4 * s) - y0
        masque = Image.new("L", (w * k, h * k))
        d, nx, ny = ImageDraw.Draw(masque), -sa * k * s, ca * k * s  # plus fine au bout
        pa, pb = (((x - x0) * k, (y - y0) * k) for x, y in zip(xs, ys))
        d.polygon([(pa[0] + nx * 2, pa[1] + ny * 2), (pb[0] + nx * .8, pb[1] + ny * .8), (pb[0] - nx * .8, pb[1] - ny * .8),
                   (pa[0] - nx * 2, pa[1] - ny * 2)], fill=255)
        im.paste(C.TXT, (x0, y0), masque.reduce(k))
        _centrer(im, self.moyeu, cx, cy)

    def fixe(self, apm):
        self.angle, self.vitesse = min(1, apm / self.MAXI), 0.0


class Sakura(Ambiance):
    """Des pétales se détachent de la branche et tombent en se balançant."""
    TOURS = 32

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
            return _sprite(n, n, d)

        self.images = [[petale(t * self.s, a * 2 * math.pi / self.TOURS, melange(C.ACC, "#ffffff", clair)) for a in range(self.TOURS)]
                       for t, clair in ((11, .5), (15, .4), (19, .3))]
        self.petales = [self._naitre(True) for _ in range(14)]

    def _naitre(self, partout=False):
        r = self.r
        return [r.uniform(.60, 1.06) * self.w, r.uniform(-.1, 1) * self.h if partout else r.uniform(-.25, -.10) * self.h,
                r.uniform(13, 30) * self.s, r.uniform(0, 6), r.uniform(.6, 1.6) * r.choice((-1, 1)), r.randrange(3)]

    def bouger(self, dt, apm):
        for i, p in enumerate(self.petales):
            p[1] += p[2] * dt
            p[0] -= (9 + 13 * math.sin(self.t * .9 + p[3])) * self.s * dt
            if p[1] > self.h + 14 * self.s:
                self.petales[i] = self._naitre()

    def peindre(self, im):
        n = self.TOURS
        for x, y, _, phase, vitesse, taille in self.petales:
            tour = int((self.t * vitesse + phase) / (2 * math.pi) * n + 4 * math.sin(self.t * 1.3 + phase)) % n
            self._flotter(im, self.images[taille][tour], x, y)


class Encre(Ambiance):
    """L'ensō se trace d'un geste à l'ouverture ; ensuite, seul le point rouge bat, au rythme de tes actions."""
    TRACE = .85

    def preparer(self):
        w, h = self.w, self.h
        plein, vide = decors.encre(w, h, C, self.s, 1, False), Image.new("RGB", (w, h), C.PANEL)
        x0, x1 = int(w * .84 - h * .56), min(w, int(w * .84 + h * .56))
        self.x0, self.phase, self.force = x0, 0.0, 0.0
        self.enso = plein.crop((x0, 0, x1, h))
        masque = ImageChops.difference(self.enso, vide.crop((x0, 0, x1, h))).convert("L")
        self.masque = masque.point(lambda v: min(255, v * 2))
        self.points = []
        for i in range(21):
            q = self.h * (.035 + .022 * i / 20)
            n = round(2 * q) + 2
            self.points.append(_sprite(n, n, lambda d, k: d.ellipse(
                [(n / 2 - q) * k, (n / 2 - q) * k, (n / 2 + q) * k, (n / 2 + q) * k], fill=_rgba(C.ACC2))))

    def bouger(self, dt, apm):
        self.phase += dt * max(.25, min(6, apm / 60))
        self.force = max(0, 1 - (self.phase % 1) * 2.6) ** 2

    def peindre(self, im):
        cx, cy, part = self.w * .84, self.h * .52, min(1.0, self.t / self.TRACE)
        if part >= 1:
            im.paste(self.enso, (self.x0, 0), self.masque)
        elif part > 0:  # le geste : un secteur s'ouvre et découvre le trait
            secteur = Image.new("L", (self.masque.width // 2, self.masque.height // 2))
            x, y, r = (cx - self.x0) / 2, cy / 2, self.h
            ImageDraw.Draw(secteur).pieslice([x - r, y - r, x + r, y + r], -61, -61 + 321 * part * part * (3 - 2 * part), fill=255)
            im.paste(self.enso, (self.x0, 0), ImageChops.multiply(self.masque, secteur.resize(self.masque.size, Image.BILINEAR)))
        _centrer(im, self.points[round(self.force * 20)], cx, cy)

    def fixe(self, apm):
        self.t, self.force = self.TRACE, 0.0


PAR_THEME = {"violet": Nebuleuse, "glace": Givre, "braise": Arcade, "neon": Terminal, "ambre": Cockpit,
             "sakura": Sakura, "mono": Encre}


def creer(w, h, s):
    return PAR_THEME[C.cle](w, h, s)
