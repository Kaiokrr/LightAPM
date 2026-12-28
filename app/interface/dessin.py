"""Barres et courbes, tracées à la façon du thème en cours (C.barres, C.courbe)."""
from functools import lru_cache

from PIL import Image, ImageDraw

from interface.themes import C, police_canvas

PAS_GRILLE = (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000)


def rectangle_rond(cv, x0, y0, x1, y1, r, **kw):
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    if r < 1:
        return cv.create_rectangle(x0, y0, x1, y1, **kw)
    pts = (x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
           x0, y0 + r, x0, y0)
    doubles = []  # chaque sommet doublé garde les côtés droits, seuls les coins s'arrondissent
    for i in range(0, len(pts), 2):
        coin = (pts[i] in (x0, x1)) and (pts[i + 1] in (y0, y1))
        doubles += pts[i:i + 2] * (1 if coin else 2)
    return cv.create_polygon(doubles, smooth=True, **kw)


def barre(cv, x0, x1, y, part, repere=None, s=1.0, couleur=None):
    """Barre horizontale remplie à `part` (0 à 1), avec un repère facultatif (peak)."""
    acc, w = couleur or C.ACC, x1 - x0
    part = max(0.0, min(1.0, part))
    xa, xr = x0 + w * part, None if repere is None else x0 + w * max(0.0, min(1.0, repere))
    if C.barres == "rondes":
        e = 10 * s
        cv.create_line(x0 + e / 2, y, x1 - e / 2, y, width=e, fill=C.TRACK, capstyle="round")
        if part:
            cv.create_line(x0 + e / 2, y, max(xa - e / 2, x0 + e / 2 + 1), y, width=e, fill=acc, capstyle="round")
    elif C.barres == "fines":
        cv.create_line(x0, y, x1, y, width=max(1, s), fill=C.BORDER)
        cv.create_line(x0, y, xa, y, width=4 * s, fill=acc)
    elif C.barres == "penchees":
        h, d = 8 * s, 6 * s
        for a, b, coul in ((x0, x1, C.TRACK), (x0, max(xa, x0 + 2 * d), acc if part else C.TRACK)):
            cv.create_polygon(a + d, y - h, b, y - h, b - d, y + h, a, y + h, fill=coul)
    else:  # segments (voyants) ou caracteres (blocs de texte)
        pas, trou = (9 * s, 3 * s) if C.barres == "segments" else (8 * s, 1.5 * s)
        n, h = max(1, int(w // pas)), (6 if C.barres == "segments" else 7) * s
        for i in range(n):
            allume = part and i < max(1, round(n * part))
            xa_ = x0 + i * pas
            coul = (C.ACC2 if C.barres == "segments" and i >= n * .8 else acc) if allume else C.TRACK
            if C.barres == "caracteres" and not allume:
                cv.create_rectangle(xa_ + pas * .3, y - s, xa_ + pas * .3 + 2 * s, y + s, fill=C.DIM, outline="")
            else:
                cv.create_rectangle(xa_, y - h, xa_ + pas - trou, y + h, fill=coul, outline="")
    if xr is not None:
        cv.create_line(xr, y - 9 * s, xr, y + 9 * s, width=max(1, 2 * s), fill=C.ACC2 if C.ACC2 != acc else C.TXT)


def echelle(bas, haut, lignes=3):
    """(min, max, pas) d'un axe avec des nombres ronds."""
    haut = max(haut, bas + 5)
    pas = next((p for p in PAS_GRILLE if (haut - bas) / p <= lignes), 2000)
    return max(0, int(bas // pas) * pas), (int(haut // pas) + 1) * pas, pas


def _aplatir(points):
    return [v for p in points for v in p]


def _marches(points):
    out = [points[0]]
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        milieu = (xa + xb) / 2
        out += [(milieu, ya), (milieu, yb)]
    return out + [points[-1]]


def courbe(cv, points, bas, s=1.0, bande=None, fond=None, dernier=True):
    """Trace `points` [(x, y)…]. `bande` : [(x, y_peak, y_low)…] dessinée derrière. `bas` : y de l'axe."""
    if not points:
        return
    style, n, ep = C.courbe, len(points), 2.4 * s
    if bande and n > 1:
        haut_, bas_ = [(x, a) for x, a, _ in bande], [(x, b) for x, _, b in bande]
        if style == "escalier":
            haut_, bas_ = _marches(haut_), _marches(bas_)
        if style in ("ligne", "points"):  # simples moustaches low → peak
            for x, a, b in bande:
                cv.create_line(x, a, x, b, fill=C.BORDER2 if style == "points" else C.TRACK, width=max(1, 1.5 * s))
        elif style != "batons":
            cv.create_polygon(_aplatir(haut_ + bas_[::-1]), fill=C.BANDE, outline="", smooth=style == "douce")
    elif bande:
        x, a, b = bande[0]
        cv.create_rectangle(x - 5 * s, a, x + 5 * s, b, fill=C.BANDE, outline="")
    if style == "batons":
        largeur = max(2 * s, min(16 * s, (points[-1][0] - points[0][0]) / max(1, n - 1) * .72)) if n > 1 else 14 * s
        h = 5 * s
        for i, (x, y) in enumerate(points):  # colonnes de petits blocs, comme un vumètre en mode texte
            yy = bas
            while yy - h >= y - h * .5 or yy == bas:
                cv.create_rectangle(x - largeur / 2, yy - h + s, x + largeur / 2, yy - s * .2,
                                    fill=C.ACC_T if i == n - 1 else C.ACC, outline="")
                yy -= h
                if yy < 0:
                    break
        if bande:
            for x, a, _ in bande:
                cv.create_line(x - largeur / 2, a, x + largeur / 2, a, fill=C.ACC2, width=max(1, 1.5 * s))
        return
    if n > 1:
        trace = _marches(points) if style == "escalier" else points
        if style in ("aire", "douce", "escalier") and not bande:
            cv.create_polygon(_aplatir([(trace[0][0], bas)] + trace + [(trace[-1][0], bas)]), fill=C.BANDE, outline="")
        cv.create_line(_aplatir(trace), fill=C.TXT if C.filet else C.ACC_T, width=ep * (1.4 if style == "escalier" else 1),
                       smooth=style == "douce", joinstyle="miter" if style in ("escalier", "ligne") else "round",
                       capstyle="round" if style in ("aire", "douce") else "butt")
    if style == "points" and n <= 40:
        for x, y in points:
            r = 2.6 * s
            cv.create_rectangle(x - r, y - r, x + r, y + r, fill=fond or C.PANEL, outline=C.ACC_T, width=max(1, 1.4 * s))
    if dernier:
        x, y = points[-1]
        r = 4.5 * s
        forme = cv.create_oval if C.rayon else cv.create_rectangle
        forme(x - r, y - r, x + r, y + r, fill=C.ACC2 if C.filet else C.ACC_T, outline=fond or C.PANEL, width=2 * s)


@lru_cache(maxsize=8)
def _tete(s, cle, clair):
    """Le point qui marque « maintenant » au bout de la courbe."""
    k, r = 4, 4.5 * s
    n = int(2 * r + 2 * s) + 2
    im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    forme = d.ellipse if C.rayon else d.rectangle
    for q, coul in ((r + s, C.PANEL), (r - s, C.ACC2 if C.filet else C.ACC_T)):
        forme([(n / 2 - q) * k, (n / 2 - q) * k, (n / 2 + q) * k, (n / 2 + q) * k], fill=coul)
    return im.resize((n, n), Image.LANCZOS)


def tete(im, x, y, s):
    t = _tete(s, C.cle, C.clair)
    im.paste(t, (round(x - t.width / 2), round(y - t.height / 2)), t)


def jusqu_a(points, part):
    """Le début d'une ligne, coupé à `part` (0 à 1) : sert à la tracer progressivement."""
    if part >= 1 or len(points) < 2:
        return points
    x = max(.05, part * (len(points) - 1))
    i = int(x)
    if x - i < .01:  # jamais deux points confondus : Tk trace alors n'importe quoi
        return points[:i + 1]
    bout = tuple(a + (b - a) * (x - i) for a, b in zip(points[i], points[min(i + 1, len(points) - 1)]))
    return points[:i + 1] + [bout]


def grille(cv, x0, x1, haut, bas, vmin, vmax, pas, s=1.0, textes=True):
    """Lignes horizontales et graduations. Renvoie la fonction valeur -> y."""
    def y(v):
        return bas - (v - vmin) / (vmax - vmin) * (bas - haut)

    f = police_canvas(10, "ui", s)
    for v in range(vmin, vmax + 1, pas):
        pointille = {"dash": (2, 4)} if C.courbe in ("batons", "points") else {}
        yy = round(y(v))
        cv.create_line(x0, yy + .5, x1, yy + .5, fill=C.TRACK, **pointille)
        if textes:
            cv.create_text(x0 - 8 * s, yy, anchor="e", fill=C.DIM, font=f, text=str(v))
    return y
