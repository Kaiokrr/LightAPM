"""Dessin de l'overlay : une image lissée, avec transparence, dans la matière du thème.

`dessiner(etat, reglages)` renvoie une image RGBA. Il ne connaît ni Tk ni Windows : il sert à l'overlay en jeu
comme aux aperçus des réglages. Tout ce qui ne bouge pas (plaques, lueurs, chiffres) est gardé en mémoire, une
image coûte donc bien moins d'une milliseconde.
"""
import math
import random
from dataclasses import dataclass, field
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from interface.themes import melange
from noyau.langue import T

FORMATS = ("chiffre", "pastille", "anneau", "courbe", "detail")
K = 3  # suréchantillonnage des formes
CASES = 3  # place toujours gardée pour trois chiffres : l'overlay ne change pas de taille en route


@dataclass
class Etat:
    """Ce que l'overlay montre à un instant donné."""
    chiffres: tuple = (("0", "0", 1.0),)  # par position : (ancien, nouveau, avancement 0 à 1)
    intensite: float = 0.0  # 0 à 1 : l'APM par rapport au meilleur de la partie
    moyenne: int = 0
    peak: int = 0
    courbe: tuple = ()
    attenue: float = 0.0  # 0 en jeu, 1 en pause ou AFK
    eclat: float = 0.0  # 0 à 1 : nouveau peak
    libre: bool = False  # déverrouillé, prêt à être déplacé
    suffixe: str = ""


@dataclass(frozen=True)
class Style:
    """Réglages d'apparence, une fois résolus (voir overlay.style_actuel)."""
    th: object = field(hash=False, compare=False)  # thème
    format: str
    police: str  # chemin du fichier
    petite: str
    taille: int  # corps des chiffres en pixels (corrigé selon la police)
    base: int  # taille choisie par l'utilisateur, en pixels : règle tout le reste
    couleur: str
    contour: str  # "" : pas de contour
    cle: str  # thème + couleur : ce qui distingue deux styles en mémoire
    faux_gras: bool = False


def rgba(h, a=1.0):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), round(255 * max(0.0, min(1.0, a)))


@lru_cache(maxsize=24)
def _police(chemin, taille):
    try:
        return ImageFont.truetype(chemin, max(6, taille))
    except OSError:
        return ImageFont.load_default(max(6, taille))


# ---------- Chiffres ----------
@lru_cache(maxsize=24)
def _mesures(chemin, taille):
    """(largeur d'une case, haut des chiffres, hauteur des chiffres) : toutes les cases ont la même largeur,
    le nombre ne tremble donc pas quand un 1 remplace un 8."""
    f = _police(chemin, taille)
    boites = [f.getbbox(c) for c in "0123456789"]
    return (math.ceil(max(f.getlength(c) for c in "0123456789")), min(b[1] for b in boites),
            max(b[3] for b in boites) - min(b[1] for b in boites))


@lru_cache(maxsize=160)
def _glyphe(chemin, taille, c, trait):
    """Masque d'un caractère centré dans sa case ; `trait` l'épaissit (contour, faux gras)."""
    f, (lc, haut, hc) = _police(chemin, taille), _mesures(chemin, taille)
    m = trait + 2
    im = Image.new("L", (lc + 2 * m, hc + 2 * m), 0)
    ImageDraw.Draw(im).text((m + (lc - f.getlength(c)) / 2, m - haut), c, font=f, fill=255, stroke_width=trait)
    return im


def _couler(im, masque, x, y, couleur, a=1.0):
    """Pose `couleur` à travers un masque (tronqué aux bords de l'image)."""
    if a < 1:
        masque = masque.point(lambda v: int(v * a))
    calque = Image.new("RGBA", masque.size, couleur[:3] + (0,))
    calque.putalpha(masque if couleur[3] == 255 else masque.point(lambda v: v * couleur[3] // 255))
    im.alpha_composite(calque, (max(0, int(x)), max(0, int(y))), (max(0, -int(x)), max(0, -int(y))))


def _nombre(im, x, y, etat, st, couleur, contour=None, ombre=False):
    """Écrit le nombre. Un chiffre qui change glisse d'un quart de hauteur en se fondant, rien de plus."""
    lc, _, hc = _mesures(st.police, st.taille)
    gras = max(1, st.taille // 28) if st.faux_gras else 0
    epais = max(1, round(st.taille / 18)) + gras
    passes = []
    if ombre:
        passes.append((epais + 1, rgba("#000000", .28)))
    if contour:
        passes.append((epais, rgba(contour, .95)))
    passes.append((gras, rgba(couleur)))
    x += round(max(0, CASES - len(etat.chiffres)) * lc / 2)
    for trait, teinte in passes:
        m = trait + 2
        for i, (vieux, neuf, t) in enumerate(etat.chiffres):
            cx = x + i * lc - m
            if t >= 1 or vieux == neuf:
                if neuf != " ":
                    _couler(im, _glyphe(st.police, st.taille, neuf, trait), cx, y - m, teinte)
                continue
            saut = hc * .26
            if vieux != " ":
                _couler(im, _glyphe(st.police, st.taille, vieux, trait), cx, y - m - saut * t, teinte, (1 - t) ** 1.5)
            if neuf != " ":
                _couler(im, _glyphe(st.police, st.taille, neuf, trait), cx, y - m + saut * (1 - t), teinte, t)


@lru_cache(maxsize=64)
def _etiquette(chemin, taille, contenu):
    """Masque d'un petit texte, et sa hauteur utile."""
    f = _police(chemin, taille)
    b = f.getbbox(contenu)
    im = Image.new("L", (max(1, math.ceil(f.getlength(contenu)) + 2), max(1, b[3] + 2)), 0)
    ImageDraw.Draw(im).text((0, 0), contenu, font=f, fill=255)
    return im, b[1], b[3] - b[1]


def _ecrire(im, x, y, contenu, st, taille, couleur, a=1.0, ancre="g"):
    """Petit texte dont `y` est le bas. ancre : g(auche), c(entre), d(roite)."""
    masque, haut, h = _etiquette(st.petite, taille, contenu)
    x -= {"g": 0, "c": masque.width / 2, "d": masque.width}[ancre]
    _couler(im, masque, round(x), round(y - haut - h), rgba(couleur, a))


# ---------- Formes lissées ----------
def _forme(w, h, dessin):
    im = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
    dessin(ImageDraw.Draw(im), K)
    return im.resize((w, h), Image.LANCZOS)


def _masque(w, h, dessin):
    im = Image.new("L", (w * K, h * K), 0)
    dessin(ImageDraw.Draw(im), K)
    return im.resize((w, h), Image.LANCZOS)


def _degrade(w, h, haut, bas, a_haut=1.0, a_bas=1.0):
    im = Image.linear_gradient("L").resize((w, h))
    a, b = rgba(haut, a_haut), rgba(bas, a_bas)
    return Image.merge("RGBA", [im.point(lambda v, i=i: round(a[i] + (b[i] - a[i]) * v / 255)) for i in range(4)])


def _lueur(masque, couleur, rayon, force):
    halo = masque.filter(ImageFilter.GaussianBlur(rayon)).point(lambda v: min(255, int(v * force)))
    im = Image.new("RGBA", masque.size, rgba(couleur, 0))
    im.putalpha(halo)
    return im


# ---------- Plaques : la matière de chaque thème ----------
FONDS = {  # dégradé de la plaque (haut, bas), puis fond de l'anneau : (sombre, clair)
    "violet": (("#241644", "#0d0719", "#120a24"), ("#fdfaff", "#e2d3fb", "#faf6ff")),
    "glace": (("#1b4359", "#0a1f2c", "#0b2433"), ("#f6fcff", "#c9e2f0", "#eff8fd")),
    "braise": (("#ff4a55", "#e3152c", "#1b0306"), ("#ff4a55", "#e3152c", "#fff4ea")),
    "neon": (("#04170b", "#020a05", "#031108"), ("#f1f8ee", "#d0e4ca", "#ebf4e7")),
    "ambre": (("#0c0e10", "#171b1e", "#101315"), ("#fafbf7", "#e2e5dc", "#f3f4ef")),
    "sakura": (("#fff6fa", "#ffd9e7", "#fff3f8"), ("#fff6fa", "#ffd9e7", "#fff3f8")),
    "mono": (("#050505", "#050505", "#050505"), ("#fcfcfc", "#fcfcfc", "#fcfcfc")),
}
JAUNE = "#ffd23a"  # le liseré de l'autocollant Arcade, le même en clair


def _contour_plaque(cle, w, h, m, u):
    """Contour de la plaque, en points, dans une image avec une marge `m`."""
    x0, y0, x1, y1 = m, m, m + w, m + h
    if cle == "glace":  # cristal : deux coins taillés
        c = min(h * .34, 13 * u)
        return [(x0 + c, y0), (x1, y0), (x1, y1 - c), (x1 - c, y1), (x0, y1), (x0, y0 + c)]
    if cle == "braise":  # penchée
        d = h * .22
        return [(x0 + d, y0), (x1 + d * .4, y0), (x1 - d * .6, y1), (x0, y1)]
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


@lru_cache(maxsize=12)
def _plaque(cle, w, h, m, u, st):
    """Fond complet de l'overlay (lueur comprise), dessiné une seule fois."""
    th, W, H = st.th, w + 2 * m, h + 2 * m
    haut, bas, _ = FONDS[cle][th.clair]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rayon = {"violet": 12 * u, "sakura": h / 2, "ambre": 6 * u, "neon": 1}.get(cle, 0)

    def silhouette(d, k):
        if rayon:
            d.rounded_rectangle([m * k, m * k, (m + w) * k - 1, (m + h) * k - 1], radius=min(rayon, h / 2) * k, fill=255)
        else:
            d.polygon([(x * k, y * k) for x, y in _contour_plaque(cle, w, h, m, u)], fill=255)

    masque = _coup_de_pinceau(W, H, w, h, m) if cle == "mono" else _masque(W, H, silhouette)

    def remplir(calque, force=1.0):
        calque = calque.copy()
        calque.putalpha(ImageChops.multiply(calque.getchannel("A"), masque.point(lambda v: int(v * force))))
        im.alpha_composite(calque)

    def lisere(couleur, a, epais):
        bord = ImageChops.subtract(masque, masque.filter(ImageFilter.MinFilter(3 if epais < 2 else 5)))
        c = Image.new("RGBA", (W, H), rgba(couleur, 0))
        c.putalpha(bord.point(lambda v: int(v * a)))
        im.alpha_composite(c)

    if cle == "violet":  # verre fumé et lueur
        im.alpha_composite(_lueur(masque, th.ACC, 5 * u, .55))
        remplir(_degrade(W, H, haut, bas, .93, .93))
        d = int(h * 2.2)  # une nébuleuse dans le coin
        tache = Image.new("RGBA", (d, d), rgba(th.ACC, 0))
        tache.putalpha(ImageChops.invert(Image.radial_gradient("L")).resize((d, d)).point(lambda v: int(max(0, v - 70) * (.30 if th.clair else .62))))
        halo = Image.new("RGBA", (W, H), rgba(th.ACC, 0))
        halo.paste(tache, (W - m - d // 2, m - d // 2))
        remplir(halo)
        lisere(th.ACC_T, .62, 1)
    elif cle == "glace":  # bloc de glace : facettes et arête brillante
        im.alpha_composite(_lueur(masque, "#02131f", 3 * u, .6))
        remplir(_degrade(W, H, haut, bas, .92, .94))

        def facettes(d, k):
            d.polygon([(m * k, m * k), ((m + w * .42) * k, m * k), ((m + w * .20) * k, (m + h) * k), (m * k, (m + h) * k)],
                      fill=rgba(th.ACC_T, .13))
            d.polygon([((m + w * .42) * k, m * k), ((m + w * .60) * k, m * k), ((m + w * .20) * k, (m + h) * k)],
                      fill=rgba("#ffffff", .55 if th.clair else .10))
            d.polygon([((m + w) * k, m * k), ((m + w) * k, (m + h) * k), ((m + w * .80) * k, (m + h) * k)],
                      fill=rgba(th.ACC2, .14))
        remplir(_forme(W, H, facettes))
        lisere(th.ACC if th.clair else "#dff6ff", .7, 1)
    elif cle == "braise":  # autocollant de borne d'arcade
        ombre = Image.new("L", (W, H), 0)
        ombre.paste(masque, (round(3 * u), round(3 * u)))
        noir = Image.new("RGBA", (W, H), rgba("#120205", 0))
        noir.putalpha(ombre.point(lambda v: int(v * .9)))
        im.alpha_composite(noir)
        remplir(_degrade(W, H, haut, bas))

        def motif(d, k):
            d_ = h * .22
            for a, b, coul in ((0, 5 * u, JAUNE), (5 * u, 7.5 * u, "#1b0306")):
                d.polygon([((m + d_ + a) * k, m * k), ((m + d_ + b) * k, m * k), ((m + b) * k, (m + h) * k), ((m + a) * k, (m + h) * k)],
                          fill=rgba(coul))
            pas = 4.4 * u
            for i in range(int(w / pas) + 2):
                for j in range(int(h / pas) + 2):
                    f = i * pas / w - .62 + j * pas / h * .28
                    if f > 0:
                        q = min(pas * .42, pas * f * .9)
                        x, y = m + i * pas + (pas / 2 if j % 2 else 0), m + j * pas
                        d.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], fill=rgba("#8e0a1c", .55))
        remplir(_forme(W, H, motif))
    elif cle == "neon":  # tube cathodique
        im.alpha_composite(_lueur(masque, th.ACC, 4 * u, .30))
        remplir(_degrade(W, H, haut, bas, .95, .95))
        lignes = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lignes)
        for y in range(m, m + h, 3):
            d.line([(m, y), (m + w, y)], fill=rgba(th.ACC, .09))
        remplir(lignes)
        d, c, e = ImageDraw.Draw(im), round(8 * u), max(1, round(1.5 * u))
        for x, y, sx, sy in ((m, m, 1, 1), (m + w - 1, m, -1, 1), (m, m + h - 1, 1, -1), (m + w - 1, m + h - 1, -1, -1)):
            d.line([(x, y), (x + sx * c, y)], fill=rgba(th.ACC_T), width=e)
            d.line([(x, y), (x, y + sy * c)], fill=rgba(th.ACC_T), width=e)
    elif cle == "ambre":  # instrument de bord : cadre biseauté, vis
        im.alpha_composite(_lueur(masque, "#000000", 3 * u, .7))
        remplir(_degrade(W, H, *(("#d3d6cf", "#8d938c") if th.clair else ("#4a5157", "#1a1d20"))))
        interieur = _masque(W, H, lambda d, k: d.rounded_rectangle(
            [(m + 2.4 * u) * k, (m + 2.4 * u) * k, (m + w - 2.4 * u) * k, (m + h - 2.4 * u) * k], radius=4 * u * k, fill=255))
        c = _degrade(W, H, haut, bas)
        c.putalpha(interieur)
        im.alpha_composite(c)
        c = Image.new("RGBA", (W, H), rgba(th.ACC, 0))
        c.putalpha(ImageChops.multiply(interieur, ImageChops.invert(Image.linear_gradient("L").rotate(180).resize((W, H)))).point(lambda v: v // 9))
        im.alpha_composite(c)
    elif cle == "sakura":  # pastille de papier, une fleur posée au coin
        im.alpha_composite(_lueur(masque, "#7a1f45", 4 * u, .5))
        remplir(_degrade(W, H, haut, bas, .97, .97))
        lisere("#ff9cc4", .8, 1)
        im.alpha_composite(_forme(W, H, lambda d, k: _fleur(d, k, m + w - 11 * u, m + 3 * u, 12.5 * u, .3)))
        im.alpha_composite(_forme(W, H, lambda d, k: _fleur(d, k, m + h * .30, m + h - u, 7 * u, 1.1)))
    else:  # encre : un coup de pinceau, et le sceau rouge
        im.alpha_composite(_lueur(masque, "#000000" if th.clair else "#ffffff", 1.2 * u, .35))
        remplir(Image.new("RGBA", (W, H), rgba(haut, .96)))
    return im


def _fleur(d, k, cx, cy, r, tour):
    for i in range(5):
        a = tour + i * 2 * math.pi / 5
        x, y, q = cx + math.sin(a) * r * .56, cy - math.cos(a) * r * .56, r * .50
        d.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], fill=rgba("#ff8fb8" if i % 2 else "#ffa9c9"))
    q = r * .20
    d.ellipse([(cx - q) * k, (cy - q) * k, (cx + q) * k, (cy + q) * k], fill=rgba("#cf2f6d"))


def _coup_de_pinceau(W, H, w, h, m):
    """Masque d'un trait d'encre horizontal : plein au milieu, poils secs au bout."""
    im = Image.new("L", (W * K, H * K), 0)
    d, r = ImageDraw.Draw(im), random.Random(w * 7 + h)
    n = max(30, int(h / 1.6))
    d.rounded_rectangle([(m + h * .16) * K, (m + h * .10) * K, (m + w - h * .22) * K, (m + h * .90) * K], radius=h * .2 * K, fill=255)
    for i in range(n):
        y = m + h * (.03 + .94 * i / (n - 1))
        bord = abs(i / (n - 1) - .5) * 2
        x0 = m + (bord ** 3) * h * .22 + r.uniform(-.03, .05) * h
        x1 = m + w - (bord ** 2) * h * .20 + r.uniform(-.34, .10) * h
        onde = r.uniform(-.012, .012) * h
        pts = [((x0 + (x1 - x0) * t / 12) * K, (y + math.sin(t / 12 * 5 + 1) * h * .018 + onde) * K) for t in range(13)]
        d.line(pts, fill=255, width=max(2, round(h * K / n * r.uniform(1.0, 1.7))), joint="curve")
    return im.resize((W, H), Image.LANCZOS)


# ---------- Barre, anneau, courbe ----------
def _barre(im, x0, y, x1, ep, part, th, couleur, fond):
    """Petite jauge horizontale, à la façon du thème."""
    w, part = x1 - x0, max(0.0, min(1.0, part))
    W, H = math.ceil(w) + 4, math.ceil(ep) + 4

    def dessin(d, k):
        X, Y = lambda v: (v + 2) * k, lambda v: (v + 2) * k
        if th.barres in ("segments", "caracteres"):
            n = max(6, int(w // (4.2 if th.barres == "segments" else 5)))
            pas = w / n
            for i in range(n):
                on = i < round(n * part)
                coul = (th.ACC2 if i >= n * .8 and th.barres == "segments" else couleur) if on else fond
                d.rectangle([X(i * pas), Y(0), X(i * pas + pas * .64), Y(ep)], fill=rgba(coul, 1 if on else .35))
        elif th.barres == "penchees":
            for a, b, coul, al in ((0, w, fond, .35), (0, max(ep, w * part), couleur, 1)):
                d.polygon([(X(a + ep * .6), Y(0)), (X(b), Y(0)), (X(b - ep * .6), Y(ep)), (X(a), Y(ep))], fill=rgba(coul, al))
        else:
            r = ep / 2 * k if th.barres == "rondes" else 0
            d.rounded_rectangle([X(0), Y(0), X(w), Y(ep)], radius=r, fill=rgba(fond, .32))
            if part > .01:
                d.rounded_rectangle([X(0), Y(0), X(max(ep, w * part)), Y(ep)], radius=r, fill=rgba(couleur))

    im.alpha_composite(_forme(W, H, dessin), (round(x0) - 2, round(y) - 2))


@lru_cache(maxsize=96)
def _anneau(cle, diam, m, pct, couleur, st):
    """Jauge circulaire remplie à `pct` %. Mise en mémoire par pourcentage."""
    th, D = st.th, diam + 2 * m
    part, c, r = pct / 100, D / 2, diam / 2
    a0, tour = (135, 270) if cle in ("ambre", "braise") else (-90, 360)

    def pt(angle, q):
        a = math.radians(angle)
        return c + math.cos(a) * q, c + math.sin(a) * q

    def quartier(d, k, a, b, q1, q2, coul):
        n = max(2, int(abs(b - a) / 6) + 1)
        pts = [pt(a + (b - a) * i / n, q2) for i in range(n + 1)] + [pt(b + (a - b) * i / n, q1) for i in range(n + 1)]
        d.polygon([(x * k, y * k) for x, y in pts], fill=coul)

    fond = FONDS[cle][th.clair][2]

    def dessin(d, k):
        q = r * (.985 if cle != "mono" else .80)
        if cle == "glace":  # douze facettes
            d.polygon([(x * k, y * k) for x, y in (pt(i * 30 + 15, q) for i in range(12))], fill=rgba(fond, .92))
        elif cle != "mono":
            d.ellipse([(c - q) * k, (c - q) * k, (c + q) * k, (c + q) * k], fill=rgba(fond, .92))
        else:
            d.ellipse([(c - r) * k, (c - r) * k, (c + r) * k, (c + r) * k], fill=rgba(fond, .80))
        q1, q2 = r * .80, r * .95
        if cle in ("neon", "ambre", "glace", "braise"):
            n = {"neon": 24, "ambre": 27, "glace": 12, "braise": 18}[cle]
            for i in range(n):
                a, on = a0 + tour * i / n, i < round(n * part)
                coul = th.ACC2 if cle in ("ambre", "braise") and i >= n * .8 else couleur
                jeu = {"neon": .62, "ambre": .55, "glace": .93, "braise": .78}[cle]
                pousse = tour / n * .35 if cle == "braise" else 0
                aa, bb = a, a + tour / n * jeu
                pts = [pt(aa + pousse, q2), pt(bb + pousse, q2), pt(bb, q1), pt(aa, q1)]
                d.polygon([(x * k, y * k) for x, y in pts], fill=rgba(coul if on else melange(fond, th.TXT, .16), 1 if on else .95))
        elif cle == "sakura":  # dix pétales qui s'ouvrent
            for i in range(10):
                x, y = pt(a0 + 36 * i, r * .83)
                on = i < math.ceil(10 * part - .05)
                q = r * (.155 if on else .07)
                d.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], fill=rgba(th.ACC if on else "#f3b7cf"))
        elif cle == "mono":  # l'ensō se trace avec l'APM
            rr = random.Random(5)
            for poil in range(15):
                e = (poil / 14 - .5) * r * .20
                fin = part * rr.uniform(.90, 1.0)
                pts = [pt(-60 + 330 * fin * i / 60, r * .88 + e * (1 - .45 * i / 60)) for i in range(61)]
                if part > .01:
                    d.line([(x * k, y * k) for x, y in pts], fill=rgba(th.TXT, rr.uniform(.8, 1)), width=max(1, round(r * .021 * k)), joint="curve")
        else:
            quartier(d, k, 0, 360, r * .84, r * .93, rgba(melange(fond, th.TXT, .16), .95))
            if part > .005:
                quartier(d, k, a0, a0 + tour * part, r * .84, r * .93, rgba(couleur))
                for a in (a0, a0 + tour * part):
                    x, y = pt(a, r * .885)
                    d.ellipse([(x - r * .045) * k, (y - r * .045) * k, (x + r * .045) * k, (y + r * .045) * k], fill=rgba(couleur))
    forme = _forme(D, D, dessin)
    if cle in ("violet", "neon") and part:
        jauge = Image.new("L", (D, D), 0)

        def arc(d, k):
            quartier(d, k, a0, a0 + tour * part, r * .82, r * .95, 255)
        jauge = _masque(D, D, arc)
        base = _lueur(jauge, couleur, 4, .8)
        base.alpha_composite(forme)
        return base
    return forme


def _courbe(im, x0, y0, x1, y1, vals, th, couleur, remplir=True):
    """Mini-courbe des dernières secondes."""
    if len(vals) < 2:
        return
    W, H = math.ceil(x1 - x0) + 8, math.ceil(y1 - y0) + 8
    bas, haut = min(vals), max(vals)
    marge = max(12, (haut - bas) * .12)
    bas, haut = bas - marge, haut + marge
    n = len(vals)
    pts = [(4 + (x1 - x0) * i / (n - 1), 4 + (y1 - y0) * (1 - (v - bas) / (haut - bas))) for i, v in enumerate(vals)]

    def dessin(d, k):
        p = [(x * k, y * k) for x, y in pts]
        b = (4 + y1 - y0) * k
        if th.courbe == "batons":
            pas = (x1 - x0) / (n - 1)
            for x, y in pts:
                yy = 4 + y1 - y0
                while yy > y:
                    d.rectangle([(x - pas * .36) * k, (yy - 2.2) * k, (x + pas * .36) * k, (yy - .6) * k], fill=rgba(couleur))
                    yy -= 3
            return
        if th.courbe == "escalier":
            q = [p[0]]
            for a, c in zip(p, p[1:]):
                q += [((a[0] + c[0]) / 2, a[1]), ((a[0] + c[0]) / 2, c[1])]
            p = q + [p[-1]]
        if remplir and th.courbe in ("aire", "douce", "escalier"):
            d.polygon([(p[0][0], b)] + p + [(p[-1][0], b)], fill=rgba(couleur, .24))
        d.line(p, fill=rgba(couleur), width=round(1.7 * k), joint="curve")
        x, y = p[-1]
        q = 2.6 * k
        (d.rectangle if not th.rayon else d.ellipse)([x - q, y - q, x + q, y + q], fill=rgba(couleur))
    im.alpha_composite(_forme(W, H, dessin), (round(x0) - 4, round(y0) - 4))


# ---------- Assemblage ----------
def _encres(st, plaque):
    """(chiffres, petits textes, fond des jauges) selon ce qu'il y a derrière."""
    if plaque and st.cle.startswith("sakura"):
        return ("#c22b66" if st.couleur == st.th.ACC_T else st.couleur), "#8c4a66", "#d98cab"
    if plaque and st.cle.startswith("braise"):
        return ("#fff7ef" if st.couleur == st.th.ACC_T else st.couleur), "#ffe3dc", "#5e0512"
    if plaque and st.cle.startswith("mono"):
        return st.couleur, "#4a4a4a" if st.th.clair else "#bdbdbd", st.th.TXT
    return st.couleur, st.th.TXT2, st.th.TXT


def dessiner(e, st):
    """Image RGBA de l'overlay. La marge (lueur, fleur) est comprise : voir `marge`."""
    u = max(.75, st.base / 34)
    m = marge(st)
    cle, th = st.th.cle, st.th
    lc, _, hc = _mesures(st.police, st.taille)
    n = max(CASES, len(e.chiffres))
    ln = lc * n
    petit = max(9, round(st.base * .37 * th.k))
    chiffre, texte, creux = _encres(st, st.format not in ("chiffre", "courbe"))
    if e.attenue:
        chiffre = melange(chiffre, "#8a8a8a" if cle != "sakura" or st.format in ("chiffre", "courbe") else "#c9a5b4", .7 * e.attenue)
    accent = {"braise": JAUNE, "sakura": "#e0437f"}.get(cle, chiffre) if st.format not in ("chiffre", "courbe") else chiffre
    if st.format == "anneau":
        diam = round(max(ln * 1.62, hc * 3.1, 58 * u))
        im = _anneau(cle, diam, m, round(max(0, min(1, e.intensite)) * 100), {"sakura": "#e0437f", "mono": th.TXT, "braise": th.ACC}.get(cle, chiffre), st).copy()
        c = m + diam / 2
        if cle == "braise":
            chiffre = (th.ACC_T if th.clair else "#ffffff") if not e.attenue else chiffre
        _nombre(im, round(c - ln / 2), round(c - hc / 2 - petit * .28), e, st, chiffre)
        _ecrire(im, c, c + hc / 2 + petit * .95, e.suffixe or "APM", st, petit, texte if cle != "braise" else th.ACC_T if th.clair else "#ff9d94", .9, "c")
    elif st.format in ("chiffre", "courbe"):
        ls = _etiquette(st.petite, petit, e.suffixe)[0].width + 4 * u if e.suffixe else 0
        lcourbe = round(92 * u) if st.format == "courbe" else 0
        w, h = round(ln + ls + (lcourbe + 12 * u if lcourbe else 0)), hc
        im = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
        _nombre(im, m, m, e, st, chiffre, st.contour or None, ombre=not st.contour)
        if e.suffixe:
            _ecrire_borde(im, m + ln + 4 * u, m + h, e.suffixe, st, petit, chiffre)
        if lcourbe:
            x0 = m + ln + ls + 12 * u
            trait = Image.new("RGBA", im.size, (0, 0, 0, 0))
            _courbe(trait, x0, m + 1, x0 + lcourbe - 4, m + h - 1, e.courbe, th, chiffre, remplir=False)
            im.alpha_composite(_lueur(trait.getchannel("A"), st.contour or "#000000", 1.3 * u, 1.5))
            im.alpha_composite(trait)
    else:
        px, py = round((13 if cle != "sakura" else 17) * u), round(9 * u)
        gauche = px + (round(8 * u) if cle == "braise" else 0)
        droite = px + (round((9 if st.format == "detail" else 4) * u) if cle in ("mono", "sakura") else 0)  # sceau, fleur
        if st.format == "pastille":
            lib = e.suffixe or "APM"
            lb = max(round(34 * u), _etiquette(st.petite, petit, lib)[0].width)
            w, h = gauche + ln + round(11 * u) + lb + droite, hc + 2 * py
            im = _plaque(cle, w, h, m, u, st).copy()
            _nombre(im, m + gauche, m + py, e, st, chiffre)
            x = m + gauche + ln + round(11 * u)
            _ecrire(im, x, m + py + hc * .47, lib, st, petit, texte)
            _barre(im, x, m + py + hc - 5 * u, x + lb, max(3, 4 * u), e.intensite, th, accent, creux)
        else:
            lignes = ((T("avg", "moy"), e.moyenne), ("peak", e.peak))
            lb = max(_etiquette(st.petite, petit, a)[0].width for a, _ in lignes)
            lv = _etiquette(st.petite, petit, "0000")[0].width
            hcourbe = round(22 * u)
            w = gauche + ln + round(14 * u) + lb + round(8 * u) + lv + droite
            ecart = max(petit * 1.14, hc - petit * .86)  # jamais l'une sur l'autre, même en petit
            bloc = max(hc, round(petit * .86 + ecart))
            h = bloc + 2 * py + hcourbe + round(8 * u)
            im = _plaque(cle, w, h, m, u, st).copy()
            _nombre(im, m + gauche + (round(3 * u) if cle == "braise" else 0), m + py + (bloc - hc) // 2, e, st, chiffre)
            x = m + gauche + ln + round(14 * u)
            for i, (lib, val) in enumerate(lignes):
                y = m + py + petit * .86 + i * ecart
                _ecrire(im, x, y, lib, st, petit, texte, .85)
                _ecrire(im, x + lb + round(8 * u) + lv, y, str(val) if val else "–", st, petit,
                        accent if i and e.eclat > .1 else (chiffre if cle in ("sakura", "braise") else th.TXT), 1, "d")
            y0 = m + py + bloc + round(8 * u)
            _courbe(im, m + gauche - (round(2 * u) if cle == "braise" else 0), y0, m + w - droite, y0 + hcourbe, e.courbe, th, accent)
        if cle == "mono":  # le sceau
            q = max(2, 2.6 * u)
            im.alpha_composite(_forme(im.width, im.height, lambda d, k: d.ellipse(
                [(m + w - 9 * u - q) * k, (m + 8 * u - q) * k, (m + w - 9 * u + q) * k, (m + 8 * u + q) * k], fill=rgba("#ff5a4d"))))
    if e.eclat > 0:  # nouveau peak : l'overlay s'illumine un instant
        aura = im.getchannel("A").point(lambda v: 255 if v > 90 else 0)
        base = _lueur(aura, th.ACC2 if cle != "mono" else th.TXT, 5 * u, 1.3 * e.eclat)
        base.alpha_composite(im)
        im = base
    if e.libre:
        im = _poignees(im, m, th, u)
    return im


def _ecrire_borde(im, x, y, contenu, st, taille, couleur):
    masque, haut, h = _etiquette(st.petite, taille, contenu)
    grand = Image.new("L", (masque.width + 6, masque.height + 6), 0)
    grand.paste(masque, (3, 3))
    noir = grand.filter(ImageFilter.MaxFilter(3))
    _couler(im, noir, round(x) - 3, round(y - haut - h) - 3, rgba(st.contour or "#000000", .9 if st.contour else .4))
    _couler(im, masque, round(x), round(y - haut - h), rgba(couleur))


def _poignees(im, m, th, u):
    """Déverrouillé : un voile à peine visible (pour pouvoir l'attraper partout) et quatre coins."""
    W, H = im.size
    p = max(1, m - round(5 * u))
    fond = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(fond)
    d.rectangle([p, p, W - p - 1, H - p - 1], fill=rgba("#0b0b10", .45))
    fond.alpha_composite(im)
    d, c, e = ImageDraw.Draw(fond), round(9 * u), max(2, round(2 * u))
    for x, y, sx, sy in ((p, p, 1, 1), (W - p - 1, p, -1, 1), (p, H - p - 1, 1, -1), (W - p - 1, H - p - 1, -1, -1)):
        d.line([(x, y), (x + sx * c, y)], fill=rgba("#ffffff"), width=e)
        d.line([(x, y), (x, y + sy * c)], fill=rgba("#ffffff"), width=e)
    return fond


def marge(st):
    """Espace autour du dessin pour les lueurs, en pixels."""
    return round(12 * max(.75, st.base / 34))


def vider_memoire():
    """À appeler quand le thème ou la taille change."""
    for f in (_plaque, _anneau, _glyphe, _mesures, _etiquette):
        f.cache_clear()
