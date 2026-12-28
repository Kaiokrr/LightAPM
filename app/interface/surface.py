"""Dessiner : polices, formes et textes lissés, composés en mémoire par Pillow, puis copiés dans la fenêtre.

    Peintre        dessine sur une image avec les mêmes fonctions qu'un Canvas (create_line, create_text…)
    tamponner      pose un texte déjà préparé, pour tout ce qui s'anime
    Ecran          met les images dans la fenêtre
"""
import ctypes
import ctypes.wintypes as wt
import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from noyau.chemins import POLICES, WIN

if WIN:
    _u, _g, _m = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("msimg32")
    _i, _h = ctypes.c_int, ctypes.c_void_p
    for f, retour, args in ((_u.GetDC, _h, [_h]), (_u.ReleaseDC, _i, [_h, _h]), (_g.CreateCompatibleDC, _h, [_h]), (_g.DeleteDC, _i, [_h]),
                            (_g.CreateDIBSection, _h, [_h, _h, wt.UINT, _h, _h, wt.DWORD]), (_g.SelectObject, _h, [_h, _h]), (_g.DeleteObject, _i, [_h]),
                            (_g.SetDIBitsToDevice, _i, [_h, _i, _i, wt.DWORD, wt.DWORD, _i, _i, wt.UINT, wt.UINT, ctypes.c_char_p, _h, wt.UINT]),
                            (_g.BitBlt, _i, [_h, _i, _i, _i, _i, _h, _i, _i, wt.DWORD]),
                            (_m.AlphaBlend, _i, [_h, _i, _i, _i, _i, _h, _i, _i, _i, _i, wt.DWORD])):
        f.restype, f.argtypes = retour, args


# ---------- Polices ----------
_FICHIERS = {  # polices livrées avec l'app : (normal, gras)
    "Barlow": ("Barlow-Regular", "Barlow-Bold"), "Barlow Condensed Medium": ("BarlowCondensed-Medium",) * 2,
    "Chakra Petch": ("ChakraPetch-Bold",) * 2, "Anton": ("Anton-Regular",) * 2, "VT323": ("VT323-Regular",) * 2,
    "IBM Plex Mono": ("IBMPlexMono-Regular", "IBMPlexMono-Bold"), "Share Tech Mono": ("ShareTechMono-Regular",) * 2,
    "Varela Round": ("VarelaRound-Regular",) * 2, "Archivo Black": ("ArchivoBlack-Regular",) * 2}


@lru_cache(maxsize=128)
def police_pil(f):
    """La police Pillow qui correspond à (famille, -pixels, graisse), le format de `police_canvas`."""
    famille, taille, gras = f[0], abs(f[1]), f[2] == "bold"
    if famille in _FICHIERS:
        chemin = os.path.join(POLICES, _FICHIERS[famille][gras] + ".ttf")
    else:
        from interface.overlay import fichier_police
        chemin = fichier_police(famille, gras)[0] or os.path.join(POLICES, "Barlow-Bold.ttf" if gras else "Barlow-Regular.ttf")
    return ImageFont.truetype(chemin, taille, layout_engine=ImageFont.Layout.BASIC)


# Un jeu peut avoir un nom chinois, coréen, avec un symbole… : ces polices de Windows prennent alors le relais
_RELAIS = ("segoeui.ttf", "msyh.ttc", "malgun.ttf", "YuGothM.ttc", "meiryo.ttc", "seguisym.ttf", "arial.ttf")


@lru_cache(maxsize=2048)
def _connait(police, c):
    """La police sait-elle dessiner ce caractère ? (sinon elle affiche un carré vide)"""
    absent, voulu = police.getmask("\uffff"), police.getmask(c)
    return absent.size != voulu.size or bytes(absent) != bytes(voulu)


@lru_cache(maxsize=512)
def police_pour(t, f):
    """La police demandée, ou une police de Windows qui connaît tous les caractères du texte."""
    police = police_pil(f)
    rares = {c for c in t if c > "\u017f"}
    if not rares or all(_connait(police, c) for c in rares):
        return police
    dossier = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
    for nom in _RELAIS:
        try:
            autre = ImageFont.truetype(os.path.join(dossier, nom), abs(f[1]), layout_engine=ImageFont.Layout.BASIC)
        except OSError:
            continue
        if all(_connait(autre, c) for c in rares):
            return autre
    return police


@lru_cache(maxsize=2048)
def largeur_texte(t, f):
    return police_pour(t, f).getlength(t)


def couper(t, f, maxi):
    """Raccourcit un texte trop long, avec « … »."""
    if largeur_texte(t, f) <= maxi:
        return t
    while len(t) > 1 and largeur_texte(t + "…", f) > maxi:
        t = t[:-1].rstrip()
    return t + "…"


# ---------- Une image dans la fenêtre ----------
class Ecran:
    """Le double de la fenêtre, gardé par Windows : on y écrit ce qui change, il le met à l'écran en un seul geste.

    Il sait aussi faire apparaître une page en fondu : à chaque image, il mélange un peu plus la nouvelle page à ce qui est
    affiché. C'est une seule opération, donc aussi fluide en plein écran que dans une petite fenêtre."""

    def __init__(self, fenetre):
        self.hwnd, self.dc, self.image, self.taille = fenetre.winfo_id(), None, None, None

    def dimensionner(self, w, h):
        if (w, h) == self.taille:
            return
        self.fermer()
        entete = ctypes.create_string_buffer(40)
        ctypes.memmove(entete, _entete(w, h), 40)
        self.taille, self.dc = (w, h), _g.CreateCompatibleDC(None)
        self.image = _g.CreateDIBSection(self.dc, entete, 0, ctypes.byref(ctypes.c_void_p()), None, 0)
        self._avant = _g.SelectObject(self.dc, self.image)

    def fermer(self):
        if self.dc:
            _g.SelectObject(self.dc, self._avant)
            _g.DeleteObject(self.image)
            _g.DeleteDC(self.dc)
        self.dc = self.image = self.taille = None

    def ecrire(self, im, x, y):
        """`im` : image RGB, rangée dans le double en (x, y)."""
        w, h = im.size
        entete = ctypes.create_string_buffer(40)
        ctypes.memmove(entete, _entete(w, h), 40)
        _g.SetDIBitsToDevice(self.dc, x, y, w, h, 0, 0, 0, h, im.tobytes("raw", "BGRX"), entete, 0)

    def montrer(self, r, part=1.0):
        """Met le rectangle à l'écran, ou l'y mélange seulement pour `part` (0 à 1)."""
        (x, y, x1, y1), dc = r, _u.GetDC(self.hwnd)
        if part >= 1:
            _g.BitBlt(dc, x, y, x1 - x, y1 - y, self.dc, x, y, 0xCC0020)  # SRCCOPY
        else:
            _m.AlphaBlend(dc, x, y, x1 - x, y1 - y, self.dc, x, y, x1 - x, y1 - y, max(1, round(part * 255)) << 16)
        _u.ReleaseDC(self.hwnd, dc)


@lru_cache(maxsize=64)
def _entete(w, h):
    import struct
    return struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)


# ---------- Dessiner ----------
def _lisser(pts, ferme):
    """Même arrondi que `smooth=True` de Tk : courbes de Bézier entre les milieux des segments."""
    n = len(pts)
    if n < 3:
        return pts
    milieu = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    out = [] if ferme else [pts[0]]
    for i in range(n) if ferme else range(1, n - 1):
        p = pts[i]
        a = milieu(pts[i - 1], p) if ferme or i > 1 else pts[0]
        b = milieu(p, pts[(i + 1) % n]) if ferme or i < n - 2 else pts[-1]
        for k in range(7):
            t = k / 6
            out.append(tuple((1 - t) ** 2 * a[j] + 2 * t * (1 - t) * p[j] + t * t * b[j] for j in (0, 1)))
    return out if ferme else out + [pts[-1]]


class Peintre:
    """Les fonctions de dessin d'un Canvas, en lissé. Les textes sont posés à la fin, à la taille réelle : ils restent nets."""

    def __init__(self, w, h, fond, k=2, image=None):
        self.w, self.h, self.k, self.avance, self.survol = w, h, k, 1.0, 0.0
        self.im = image.resize((w * k, h * k)) if image else Image.new("RGB", (w * k, h * k), fond)
        self.d, self.apres = ImageDraw.Draw(self.im), []

    def _pts(self, xy):
        xy = xy[0] if len(xy) == 1 else xy
        if xy and isinstance(xy[0], (tuple, list)):
            return [(x * self.k, y * self.k) for x, y in xy]
        return [(xy[i] * self.k, xy[i + 1] * self.k) for i in range(0, len(xy), 2)]

    def create_line(self, *xy, fill="#000000", width=1, smooth=False, capstyle="butt", joinstyle="round", dash=None, **_):
        pts, e = self._pts(xy), max(1, round(width * self.k))
        if smooth:
            pts = _lisser(pts, False)
        if dash:
            (xa, y), (xb, _) = pts[0], pts[-1]
            pas, plein = sum(dash) * self.k, dash[0] * self.k
            x = xa
            while x < xb:
                self.d.line([(x, y), (min(x + plein, xb), y)], fill=fill, width=e)
                x += pas
            return
        if len(pts) == 2 and (pts[0][0] == pts[1][0] or pts[0][1] == pts[1][1]):  # trait droit : un rectangle, plus net
            (xa, ya), (xb, yb), r = *sorted(pts), e / 2
            boite = [xa - r, min(ya, yb), xa + r - 1, max(ya, yb) - 1] if xa == xb else [xa, ya - r, xb - 1, ya + r - 1]
            if capstyle == "round":
                boite = [xa - r, min(ya, yb) - r, xb + r - 1, max(ya, yb) + r - 1]
                self.d.rounded_rectangle(boite, radius=r, fill=fill)
            elif boite[2] >= boite[0] and boite[3] >= boite[1]:
                self.d.rectangle(boite, fill=fill)
            return
        self.d.line(pts, fill=fill, width=e, joint="curve" if joinstyle == "round" and e > 2 else None)
        if capstyle == "round" and e > 2:
            for x, y in (pts[0], pts[-1]):
                self.d.ellipse([x - e / 2, y - e / 2, x + e / 2, y + e / 2], fill=fill)

    def create_polygon(self, *xy, fill=None, outline=None, smooth=False, width=1, **_):
        pts = self._pts(xy)
        if len(pts) > 1:
            self.d.polygon(_lisser(pts, True) if smooth else pts, fill=fill or None, outline=outline or None)

    def _boite(self, forme, xy, fill, outline, width):
        (a, b), (c, d) = self._pts(xy)
        x0, y0, x1, y1 = min(a, c), min(b, d), max(a, c) - 1, max(b, d) - 1
        if x1 >= x0 and y1 >= y0:
            forme([x0, y0, x1, y1], fill=fill or None, outline=outline or None, width=max(1, round(width * self.k)) if outline else 0)

    def create_rectangle(self, *xy, fill=None, outline=None, width=1, **_):
        self._boite(self.d.rectangle, xy, fill, outline, width)

    def create_oval(self, *xy, fill=None, outline=None, width=1, **_):
        self._boite(self.d.ellipse, xy, fill, outline, width)

    def rond(self, x0, y0, x1, y1, r, fill=None, outline=None, width=1, coins=None):
        k = self.k
        self.d.rounded_rectangle([x0 * k, y0 * k, x1 * k - 1, y1 * k - 1], radius=max(0, r * k), fill=fill, outline=outline,
                                 width=max(1, round(width * k)) if outline else 0, corners=coins)

    def create_text(self, x, y, text="", font=None, fill="#000000", anchor="center", **_):
        self.apres.append((x, y, text, font, fill, anchor))

    def finir(self):
        im = self.im.reduce(self.k) if self.k > 1 else self.im
        for x, y, t, f, couleur, ancre in self.apres:  # centrés en hauteur sur la ligne, comme le fait Tk
            haut, bas = police_pour(t, f).getmetrics()
            large = largeur_texte(t, f)
            x -= large if ancre in ("e", "ne", "se") else large / 2 if ancre in ("center", "n", "s") else 0
            y -= 0 if ancre in ("n", "nw", "ne") else haut + bas if ancre in ("s", "sw", "se") else (haut + bas) / 2
            tamponner(im, x, round(y) + haut, t, f, couleur)
        return im


@lru_cache(maxsize=1024)
def masque_texte(t, f):
    """Masque d'un texte, prêt à être posé : le dessiner lettre par lettre à chaque image coûterait dix fois plus."""
    p = police_pour(t, f)
    b = p.getbbox(t, anchor="ls")
    im = Image.new("L", (max(1, b[2] - b[0] + 2), max(1, b[3] - b[1] + 2)))
    ImageDraw.Draw(im).text((1 - b[0], 1 - b[1]), t, font=p, fill=255, anchor="ls")
    return im, b[0] - 1, b[1] - 1


def tamponner(im, x, base, t, f, couleur):
    """Texte posé sur sa ligne de base, pour les zones animées."""
    if t:
        masque, dx, dy = masque_texte(t, f)
        im.paste(couleur, (round(x) + dx, round(base) + dy), masque)


def ligne_de_base(f, y, ancre="w"):
    """Ligne de base d'un texte centré sur `y` (ou dont `y` est le haut)."""
    haut, bas = police_pil(f).getmetrics()
    return y + haut if ancre == "nw" else y - (haut + bas) / 2 + haut
