"""Petites icônes au trait, dessinées en grand puis réduites (nettes à toutes les échelles)."""
from functools import lru_cache

from PIL import Image, ImageDraw

K = 6  # suréchantillonnage


def _dessiner(cle, couleur, taille):
    n = taille * K
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u, w = n / 24, max(1, round(1.8 * n / 24))  # repère 24 x 24

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def ligne(*pts):
        d.line(P(*pts), fill=couleur, width=w, joint="curve")

    def rond(x0, y0, x1, y1, plein=False):
        d.ellipse(P((x0, y0), (x1, y1)), **({"fill": couleur} if plein else {"outline": couleur, "width": w}))

    def cadre(x0, y0, x1, y1, r=2, plein=False):
        d.rounded_rectangle(P((x0, y0), (x1, y1)), radius=r * u,
                            **({"fill": couleur} if plein else {"outline": couleur, "width": w}))

    if cle == "direct":
        ligne((2, 13), (7, 13), (10, 5), (14, 19), (17, 11), (22, 11))
    elif cle == "jeux":
        cadre(2, 7, 22, 18, 5)
        ligne((7, 10), (7, 15))
        ligne((4.6, 12.5), (9.4, 12.5))
        rond(14, 12.6, 16.2, 14.8, True)
        rond(17, 10, 19.2, 12.2, True)
    elif cle == "reglages":
        for y, x in ((6, 15), (12, 8), (18, 13)):
            ligne((3, y), (21, y))
            rond(x - 2.6, y - 2.6, x + 2.6, y + 2.6, True)
    elif cle == "apparence":
        rond(3, 3, 21, 21)
        d.pieslice(P((3, 3), (21, 21)), 90, 270, fill=couleur)
    elif cle == "overlay":
        cadre(2, 4, 22, 20)
        cadre(13, 7.5, 19, 12, 1, True)
    elif cle == "comptage":
        cadre(6, 2, 18, 22, 6)
        ligne((12, 6), (12, 10))
    elif cle == "detection":
        rond(3, 3, 16, 16)
        ligne((14.4, 14.4), (21, 21))
        rond(8, 8, 11, 11, True)
    elif cle == "sessions":
        rond(3, 3, 21, 21)
        ligne((12, 7), (12, 12), (16, 14))
    elif cle == "raccourcis":
        cadre(2, 6, 22, 18)
        for x in (5.5, 9.5, 13.5, 17.2):
            d.rectangle(P((x, 9), (x + 1.6, 10.6)), fill=couleur)
        ligne((8, 14.5), (16, 14.5))
    elif cle == "donnees":
        d.ellipse(P((4, 2.5), (20, 8.5)), outline=couleur, width=w)
        for y in (6, 12):
            ligne((4, y - .5), (4, y + 6))
            ligne((20, y - .5), (20, y + 6))
            d.arc(P((4, y + 3), (20, y + 9)), 0, 180, fill=couleur, width=w)
    elif cle == "application":
        cadre(3, 3, 21, 21, 3)
        ligne((3, 8.5), (21, 8.5))
        rond(5.4, 5, 7, 6.6, True)
    elif cle == "maj":
        ligne((12, 3), (12, 15))
        ligne((7, 10), (12, 15), (17, 10))
        ligne((4, 20.5), (20, 20.5))
    elif cle.startswith("vers_"):  # flèches des coins de l'écran : vers_hg, vers_bc…
        y, x = {"h": -1, "b": 1}[cle[5]], {"g": -1, "c": 0, "d": 1}[cle[6]]
        q = 6.5 if x else 8
        bout, dos = (12 + x * q, 12 + y * q), (12 - x * q, 12 - y * q)
        ligne(dos, bout)
        for aile in (((bout[0] - x * 8, bout[1]), (bout[0], bout[1] - y * 8)) if x else ((6.5, bout[1] - y * 5.5), (17.5, bout[1] - y * 5.5))):
            ligne(aile, bout)
    elif cle == "deplier":
        ligne((5, 9), (12, 16), (19, 9))
    elif cle == "retour":
        ligne((15, 5), (8, 12), (15, 19))
    elif cle == "cadenas":
        cadre(4.5, 10.5, 19.5, 21, 2, True)
        d.arc(P((7.5, 3), (16.5, 15)), 180, 360, fill=couleur, width=w)
    elif cle == "ouvert":
        cadre(4.5, 10.5, 19.5, 21, 2)
        d.arc(P((7.5, 2), (16.5, 14)), 180, 330, fill=couleur, width=w)
        ligne((7.6, 8), (7.6, 11))
    elif cle in ("oeil", "oeil_barre"):
        d.arc(P((1, 5), (23, 25)), 212, 328, fill=couleur, width=w)
        d.arc(P((1, -1), (23, 19)), 32, 148, fill=couleur, width=w)
        rond(9, 9, 15, 15, True)
        if cle == "oeil_barre":
            ligne((4, 21), (20, 3))
    return im.resize((taille * 2, taille * 2), Image.LANCZOS)


@lru_cache(maxsize=256)
def image(cle, couleur, pixels):
    """Image Pillow à la taille exacte."""
    return _dessiner(cle, couleur, pixels).resize((pixels, pixels), Image.LANCZOS)

