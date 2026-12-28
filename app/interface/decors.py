"""Les décors des thèmes : une illustration par thème, dessinée à la taille voulue avec Pillow.

Chaque fonction reçoit (largeur, hauteur, thème, échelle) et renvoie une image RGB. Le texte et la courbe sont
posés à gauche : le motif vit surtout à droite. Le hasard est fixé, l'image ne change donc pas d'une fois sur
l'autre.
"""
import math
import random
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from interface.themes import melange


class illustration:
    """Garde les images longues à dessiner : `f(w, h, *reste)`. Pendant qu'on étire la fenêtre (`presse`), la dernière
    image connue est étirée avec elle ; la vraie est dessinée une fois la taille choisie."""
    presse, toutes = False, []

    def __init__(self, f):
        illustration.toutes.append(self)
        self.exacte, self.recentes = lru_cache(maxsize=24)(f), {}
        self.__doc__ = f.__doc__

    def oublier(self):
        self.exacte.cache_clear()
        self.recentes.clear()

    def __call__(self, w, h, *reste):
        ancienne = self.recentes.get(reste)
        if illustration.presse and ancienne and ancienne.size != (w, h):
            return ancienne.resize((w, h), Image.BILINEAR)
        im = self.exacte(w, h, *reste)
        if len(self.recentes) > 24:
            self.recentes.clear()
        self.recentes[reste] = im
        return im


def _lueur(im, cx, cy, rayon, couleur, force):
    """Halo doux centré en (cx, cy)."""
    d = max(2, int(rayon * 2))
    masque = Image.radial_gradient("L").resize((d, d), Image.BILINEAR)
    masque = masque.point(lambda v: int(max(0, 1 - v / 181) ** 1.8 * 255 * force))
    im.paste(Image.new("RGB", (d, d), couleur), (int(cx - rayon), int(cy - rayon)), masque)


def _lisse(w, h, dessiner, k=2):
    """Calque transparent dessiné en k fois plus grand puis réduit : bords nets, sans crénelage."""
    calque = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    dessiner(ImageDraw.Draw(calque), k)
    return calque.resize((w, h), Image.LANCZOS)


def _poser(im, calque):
    im.paste(calque, (0, 0), calque)
    return im


def _rgba(h, a):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (int(a * 255),)


def nebuleuse(w, h, t, s):
    im = Image.new("RGB", (w, h), melange(t.PANEL, t.ACC, .06))
    f = .5 if t.clair else .85
    _lueur(im, w * .80, h * .30, h * 1.25, t.ACC, .62 * f)
    _lueur(im, w * .98, h * .95, h * .95, t.ACC2, .42 * f)
    _lueur(im, w * .55, h * 1.15, h * .8, t.ACC, .30 * f)
    r = random.Random(7)

    def etoiles(d, k):
        for _ in range(int(w * h / 1500)):
            x, y = r.random() ** .6 * w, r.random() * h
            taille = r.choice((.5, .5, .7, 1.1)) * s
            d.ellipse([(x - taille) * k, (y - taille) * k, (x + taille) * k, (y + taille) * k],
                      fill=_rgba(t.ACC if t.clair else "#ffffff", r.uniform(.15, .8)))
        for x, y, b in ((.86, .26, 9), (.70, .66, 5), (.95, .60, 4)):  # étoiles à quatre branches, comme le logo
            x, y, b = x * w * k, y * h * k, b * s * k
            c = _rgba(t.ACC_T if t.clair else "#ffffff", .9)
            d.polygon([(x, y - b), (x + b * .16, y - b * .16), (x + b, y), (x + b * .16, y + b * .16), (x, y + b),
                       (x - b * .16, y + b * .16), (x - b, y), (x - b * .16, y - b * .16)], fill=c)

    return _poser(im, _lisse(w, h, etoiles))


def cristal(w, h, t, s):
    im = Image.new("RGB", (w, h), t.PANEL)
    r = random.Random(11)
    ox, oy = w * 1.0, h * 1.05
    angles = [math.radians(180 + a) for a in (4, 17, 27, 39, 50, 63, 78, 92)]
    longs = [w * .62, w * .40, w * .55, w * .34, w * .42, w * .27, w * .30, w * .16]

    def facettes(d, k):
        for i in range(len(angles) - 1):
            a, b = angles[i], angles[i + 1]
            milieu, longueur = (a + b) / 2, (longs[i] + longs[i + 1]) / 2
            p0 = (ox * k, oy * k)
            pa = ((ox + math.cos(a) * longs[i]) * k, (oy + math.sin(a) * longs[i] * .8) * k)
            pb = ((ox + math.cos(b) * longs[i + 1]) * k, (oy + math.sin(b) * longs[i + 1] * .8) * k)
            pm = ((ox + math.cos(milieu) * longueur * 1.18) * k, (oy + math.sin(milieu) * longueur * .95) * k)
            clair = t.ACC2 if i % 2 else t.ACC
            d.polygon([p0, pa, pm], fill=_rgba(clair, r.uniform(.10, .22)))
            d.polygon([p0, pm, pb], fill=_rgba(clair, r.uniform(.26, .44)))
            d.line([p0, pm], fill=_rgba("#ffffff", .55 if t.clair else .35), width=int(1.2 * s * k))
            d.line([pa, pm, pb], fill=_rgba("#ffffff" if not t.clair else t.ACC, .45), width=int(1 * s * k))

    return _poser(im, _lisse(w, h, facettes))


def arcade(w, h, t, s):
    im = Image.new("RGB", (w, h), t.PANEL)

    def bandes(d, k):
        pente = h * .42
        x = w * .60
        for largeur, couleur in ((.055, t.ACC), (.012, None), (.022, t.ACC2), (.012, None), (.50, t.ACC)):
            if couleur:
                d.polygon([((x + pente) * k, 0), ((x + largeur * w + pente) * k, 0), ((x + largeur * w) * k, h * k),
                           (x * k, h * k)], fill=_rgba(couleur, 1))
            x += largeur * w
        pas = 9 * s  # trame de points, comme une affiche imprimée
        for i in range(int(w / pas) + 1):
            for j in range(int(h / pas) + 1):
                px, py = i * pas + (pas / 2 if j % 2 else 0), j * pas
                force = (px / w - .74) * 1.6 + (py / h - .5) * .5
                if force > .05:
                    q = min(pas * .46, pas * .46 * force * 1.7)
                    d.ellipse([(px - q) * k, (py - q) * k, (px + q) * k, (py + q) * k],
                              fill=_rgba(melange(t.ACC, "#000000", .55), .8))

    return _poser(im, _lisse(w, h, bandes))


def ecran_cathodique(w, h, t, s):
    im = Image.new("RGB", (w, h), t.PANEL)
    _lueur(im, w * .6, h * .5, h * 1.5, t.ACC, .16)
    d = ImageDraw.Draw(im)
    pas = max(2, round(3 * s))
    ombre = melange(t.PANEL, "#000000" if not t.clair else t.TXT, .28 if not t.clair else .05)
    for y in range(0, h, pas):
        d.line([(0, y), (w, y)], fill=ombre)
    r = random.Random(3)  # colonnes de bits qui tombent, à droite
    for i in range(int(11 * w / 700)):
        x = w - (16 + i * 15) * s
        haut, n = r.randint(0, 3), r.randint(3, 9)
        for j in range(n):
            y = (haut + j) * 15 * s + 6 * s
            c = melange(t.PANEL, t.ACC, .16 + .5 * (j + 1) / n * (1 - i / 16))
            if r.random() < .5:  # 0
                d.rectangle([x, y, x + 6 * s, y + 9 * s], outline=c, width=max(1, round(1.6 * s)))
            else:  # 1
                d.rectangle([x + 2.4 * s, y, x + 4 * s, y + 9 * s], fill=c)
    return im


def centre_cadran(w, h):
    """Centre et rayon de l'instrument : l'accueil y pose une vraie aiguille, calée sur l'APM."""
    return w * .80, h * .97, h * .80


def cadran(w, h, t, s):
    im = Image.new("RGB", (w, h), t.PANEL)
    _lueur(im, w * .86, h * 1.0, h * 1.1, t.ACC, .20 if t.clair else .26)
    cx, cy, rayon = centre_cadran(w, h)

    def instrument(d, k):
        def pt(angle, r_):
            a = math.radians(angle)
            return (cx + math.cos(a) * r_) * k, (cy + math.sin(a) * r_) * k

        def arc(r_, a0, a1, couleur, ep):
            d.arc([(cx - r_) * k, (cy - r_) * k, (cx + r_) * k, (cy + r_) * k], a0, a1, fill=couleur,
                  width=max(1, int(ep * s * k)))

        arc(rayon, 180, 360, _rgba(t.TXT, .35), 1.2)
        arc(rayon * .90, 180, 292, _rgba(t.ACC, .95), 6)
        arc(rayon * .90, 296, 360, _rgba(t.ACC2, .85), 6)
        for i in range(0, 61):
            a = 180 + i * 3
            grand = i % 10 == 0
            d.line([pt(a, rayon * (.70 if grand else .77)), pt(a, rayon * .82)],
                   fill=_rgba(t.TXT, .85 if grand else .35), width=max(1, int((2 if grand else 1) * s * k)))
        for x in range(0, int(w * .5), max(1, int(48 * s))):  # quadrillage léger côté courbe
            d.line([(x * k, 0), (x * k, h * k)], fill=_rgba(t.TXT, .05), width=k)

    return _poser(im, _lisse(w, h, instrument))


def petales(w, h, t, s):
    im = Image.new("RGB", (w, h), melange(t.PANEL, t.ACC, .10))
    _lueur(im, w * .92, 0, h * 1.5, t.ACC2, .35)
    r = random.Random(21)

    def petale(d, k, x, y, taille, angle, couleur, a=1.0):
        pts = []
        for i in range(25):  # contour d'un pétale, avec l'encoche au bout
            u = i / 24 * 2 * math.pi
            px = math.sin(u) * .42 * taille
            py = -(1 - math.cos(u)) / 2 * taille
            if 11 <= i <= 13:
                py += .13 * taille
            pts.append(((x + px * math.cos(angle) - py * math.sin(angle)) * k,
                        (y + px * math.sin(angle) + py * math.cos(angle)) * k))
        d.polygon(pts, fill=_rgba(couleur, a))

    def dessin(d, k):
        bois = melange(t.TXT, t.PANEL, .25 if t.clair else .62)
        d.line([(w * 1.02 * k, h * .02 * k), (w * .90 * k, h * .20 * k), (w * .79 * k, h * .24 * k),
                (w * .70 * k, h * .40 * k)], fill=_rgba(bois, 1), width=int(5 * s * k), joint="curve")
        d.line([(w * .90 * k, h * .20 * k), (w * .87 * k, h * .52 * k)], fill=_rgba(bois, 1), width=int(3 * s * k))
        for x, y, taille in ((.93, .16, 25), (.80, .25, 23), (.70, .42, 18), (.87, .54, 21), (.985, .36, 17),
                             (.755, .12, 14)):
            x, y, base = x * w, y * h, r.random() * 6
            for i in range(5):
                petale(d, k, x, y, taille * s, base + i * 2 * math.pi / 5,
                       melange(t.ACC, "#ffffff", .48 if i % 2 else .36))
            for i in range(5):
                a = base + i * 2 * math.pi / 5 + .3
                q = 1.5 * s
                px, py = x + math.sin(a) * taille * .26 * s, y - math.cos(a) * taille * .26 * s
                d.ellipse([(px - q) * k, (py - q) * k, (px + q) * k, (py + q) * k], fill=_rgba(t.ACC, 1))
        for _ in range(12):  # pétales au vent
            petale(d, k, r.uniform(.42, .98) * w, r.uniform(.35, 1) * h, r.uniform(7, 12) * s, r.random() * 6,
                   melange(t.ACC, "#ffffff", .4), r.uniform(.35, .85))

    return _poser(im, _lisse(w, h, dessin))


def encre(w, h, t, s, part=1.0, point=True):
    """Un ensō : le cercle tracé d'un seul coup de pinceau. `part` : où en est le geste (0 à 1)."""
    im = Image.new("RGB", (w, h), t.PANEL)
    cx, cy, rayon = w * .84, h * .52, h * .40
    r = random.Random(5)

    def trait(d, k):
        n = 420
        for poil in range(26):  # le pinceau est fait de poils, qui sèchent vers la fin du trait
            decal = (poil / 25 - .5)
            sec = r.uniform(.55, 1.02)
            pts = []
            for i in range(n):
                u = i / (n - 1)
                if u > sec * part:
                    break
                a = math.radians(-60 + 318 * u)
                epais = h * .15 * (math.sin(min(1, u * 5) * math.pi / 2) * (1 - .55 * u))
                q = rayon * (1 + .05 * math.sin(a * 2)) + decal * epais
                pts.append(((cx + math.cos(a) * q) * k, (cy + math.sin(a) * q) * k))
            teinte = _rgba(t.TXT, r.uniform(.75, 1))
            if len(pts) < 2:
                continue
            d.line(pts, fill=teinte, width=max(1, int(h * .0085 * k)), joint="curve")
        q = h * .035 if point else 0
        d.ellipse([(cx - q) * k, (cy - q) * k, (cx + q) * k, (cy + q) * k], fill=_rgba(t.ACC2, 1))

    return _poser(im, _lisse(w, h, trait))


DECORS = {"violet": nebuleuse, "glace": cristal, "braise": arcade, "neon": ecran_cathodique, "ambre": cadran,
          "sakura": petales, "mono": encre}


@lru_cache(maxsize=32)
def _masques(w, h, rayon, trait):
    """(forme pleine, bordure seule) d'un rectangle arrondi, lissés."""
    k, formes = 4, []
    for t in (0, trait):
        m = Image.new("L", (w * k, h * k), 0)
        ImageDraw.Draw(m).rounded_rectangle((t * k, t * k, (w - t) * k - 1, (h - t) * k - 1), radius=max(0, rayon - t) * k, fill=255)
        formes.append(m.reduce(k))
    return formes[0], ImageChops.subtract(*formes) if trait else None


def arrondir(im, rayon, fond, bord=None, trait=0):
    """Coins arrondis (et bordure) dessinés dans l'image."""
    masque, contour = _masques(*im.size, rayon, trait if bord else 0)
    out = Image.new("RGB", im.size, fond)
    out.paste(im, (0, 0), masque)
    if contour:
        out.paste(bord, (0, 0), contour)
    return out


def cadre(w, h, rayon, fond, bord=None, trait=0):
    """Bandes [(image, masque, position)…] à poser sur une image animée pour lui refaire ses coins et sa bordure."""
    k = 4

    def forme(marge, r):
        m = Image.new("L", (w * k, h * k), 0)
        ImageDraw.Draw(m).rounded_rectangle((marge * k, marge * k, (w - marge) * k - 1, (h - marge) * k - 1), radius=max(0, r) * k, fill=255)
        return m.reduce(k)

    dehors, dedans = forme(0, rayon), forme(trait if bord else 0, rayon - (trait if bord else 0))
    im, masque = Image.composite(Image.new("RGB", (w, h), bord or fond), Image.new("RGB", (w, h), fond), dehors), ImageChops.invert(dedans)
    r, e = max(rayon, trait, 1) + 1, max(trait, 1) + 1
    zones = (0, 0, w, r), (0, h - r, w, h), (0, r, e, h - r), (w - e, r, w, h - r)  # tout le milieu reste intact
    return [(im.crop(z), masque.crop(z), z[:2]) for z in zones]


def dessiner(th, w, h, echelle=1.0):
    return DECORS[th.cle](max(8, int(w)), max(8, int(h)), th, echelle)

