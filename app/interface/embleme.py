"""Le logo, habillé par le thème : le même curseur partout, mais une matière, une forme et des couleurs à lui.

Il sert dans la fenêtre, la barre des tâches et la zone de notification.
"""
import math
import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from interface.themes import melange
from noyau.chemins import DATA, FORMES, journaliser

TAILLES_ICO = (16, 20, 24, 32, 40, 48, 64, 128, 256)
PIXELS = """
....o..........
....o..........
.o..o..........
..o............
...............
oo...##........
.....####......
.....######....
......########.
......######...
.......####....
.......#####...
........#.###..
........#..###.
............#..""".split()  # le logo de Terminal, point par point


@lru_cache(maxsize=1)
def _formes():
    """(curseur, éclats) : les deux morceaux du logo."""
    curseur, eclats, _ = Image.open(FORMES).convert("RGB").split()
    return curseur, eclats


def _degrade(n, a, b, angle=45):
    """Dégradé en diagonale."""
    rampe = Image.linear_gradient("L").resize((n * 2, n * 2)).rotate(angle).crop((n // 2, n // 2, n // 2 + n, n // 2 + n))
    return Image.composite(Image.new("RGB", (n, n), b), Image.new("RGB", (n, n), a), rampe)


def _forme(n, cle):
    """Contour de la tuile."""
    m = Image.new("L", (n, n))
    d = ImageDraw.Draw(m)
    if cle == "ambre":
        d.ellipse([0, 0, n - 1, n - 1], fill=255)
    elif cle == "braise":  # penchée, comme les boutons d'Arcade
        q = n * .07
        d.polygon([(q, 0), (n, 0), (n - q, n), (0, n)], fill=255)
    elif cle == "glace":  # deux coins taillés
        q = n * .20
        d.polygon([(q, 0), (n, 0), (n, n - q), (n - q, n), (0, n), (0, q)], fill=255)
    else:
        d.rounded_rectangle([0, 0, n - 1, n - 1], radius=n * {"violet": .22, "sakura": .36}.get(cle, 0), fill=255)
    return m


def _fond(n, th, a, b):
    """La matière de la tuile, au thème."""
    im, d_ = _degrade(n, a, b), n / 256
    d = ImageDraw.Draw(im)
    vif = "#ffffff" if th.clair else th.ACC
    if th.cle == "violet":  # une lueur derrière le curseur
        halo = Image.radial_gradient("L").resize((n, n)).point(lambda v: max(0, 150 - v))
        im.paste(melange(b, vif, .55), (0, 0), halo)
    elif th.cle == "glace":  # facettes
        for pts, t in ((((0, .2), (.2, 0), (.62, 0), (.0, .66)), .16), (((1, .35), (1, .8), (.8, 1), (.42, 1)), .10), (((.62, 0), (1, 0), (1, .35)), .22)):
            d.polygon([(x * n, y * n) for x, y in pts], fill=melange(a, vif, t))
    elif th.cle == "braise":  # rayons de borne
        for i in range(0, 12, 2):
            q = [math.radians(30 * (i + j) + 8) for j in (0, 1)]
            d.polygon([(n / 2, n / 2)] + [(n / 2 + n * math.cos(x), n / 2 + n * math.sin(x)) for x in q], fill=melange(a, vif, .16))
    elif th.cle == "neon":  # lignes de balayage, et le bord du tube
        for y in range(0, n, max(2, round(12 * d_))):
            d.rectangle([0, y, n, y + max(0, round(4 * d_) - 1)], fill=melange(a, vif, .12))
        if d_ > .4:
            d.rectangle([0, 0, n - 1, n - 1], outline=melange(a, vif, .75), width=round(9 * d_))
    elif th.cle == "ambre":  # cadran
        d.ellipse([0, 0, n - 1, n - 1], outline=melange(a, vif, .45), width=max(1, round(9 * d_)))
        for i in range(24):
            x, long = math.radians(15 * i), .10 if i % 6 == 0 else .055
            c = [(n / 2 + n * r * math.cos(x), n / 2 + n * r * math.sin(x)) for r in (.455, .455 - long)]
            d.line(c, fill=vif if i % 6 == 0 else melange(a, vif, .5), width=max(1, round(5 * d_)))
    elif th.cle == "sakura":  # une fleur, à peine visible
        petale = Image.new("L", (n, n))
        ImageDraw.Draw(petale).ellipse([n * .34, -n * .12, n * .66, n * .46], fill=70)
        for i in range(5):
            im.paste(melange(a, vif, .5), (0, 0), petale.rotate(72 * i + 20, Image.BICUBIC, center=(n / 2, n / 2)))
    return im


@lru_cache(maxsize=32)
def _tuile(cle, clair, th, n):
    k = 4 if n <= 64 else 2
    N = n * k
    if clair:  # en clair, la tuile prend la couleur du thème et le curseur est blanc
        a, b = melange(th.ACC, "#ffffff", .10), melange(th.ACC, "#000000", .14)
        corps, eclats = "#ffffff", {"violet": "#ffffff", "mono": "#ff5a4d"}.get(cle, melange("#ffffff", th.ACC, .22))
    else:
        a, b = melange(th.PANEL, th.ACC, .10 if cle != "mono" else 0), melange(th.BG, "#000000", .35)
        corps, eclats = th.ACC, {"violet": th.ACC_T, "neon": th.ACC}.get(cle, th.ACC2)
    im, petit = _fond(N, th, a, b), n < 40
    # dans la barre de titre, le logo prend presque toute la place
    part = {"ambre": .62, "neon": .74}.get(cle, .70) + (.10 if petit else 0)
    m, x0 = round(N * part), round(N * (1 - part) / 2)
    formes = [f.resize((m, m), Image.LANCZOS) for f in _formes()] if cle != "neon" else []
    if cle == "neon":  # gros pixels, comme sur un vieil écran
        c = max(1, round(n * part / 15))
        m, x0 = 15 * c * k, (n - 15 * c) // 2 * k
        formes = []
        for signe in "#o":
            f = Image.new("L", (15, 15))
            f.putdata([255 * (x == signe) for ligne in PIXELS for x in ligne])
            formes.append(f.resize((m, m), Image.NEAREST))
    if not petit:
        tout = Image.new("L", (N, N))
        for f in formes:
            tout.paste(f, (x0, x0), f)
        if cle == "braise":  # ombre franche, décalée
            im.paste(melange(b, "#000000", .55), (round(N * .035), round(N * .035)), tout)
        elif cle in ("violet", "neon", "ambre", "sakura"):
            lueur = tout.resize((N // 4, N // 4)).filter(ImageFilter.GaussianBlur(N / 64)).resize((N, N), Image.BICUBIC)
            im.paste(melange(b, "#000000", .3) if clair else corps, (0, 0), lueur.point(lambda v: v * (90 if clair else 120) // 255))
    encres = [_degrade(m, melange(corps, "#ffffff", .28), corps) if cle in ("violet", "glace", "sakura") else Image.new("RGB", (m, m), corps),
              Image.new("RGB", (m, m), eclats)]
    for f, encre in zip(formes, encres):
        im.paste(encre.crop((0, 0, *f.size)), (x0, x0), f)
    im = im.convert("RGBA")
    im.putalpha(_forme(N, cle))
    return im.reduce(k)


def tuile(th, n):
    """Le logo sur sa tuile, avec transparence, à la taille exacte."""
    return _tuile(th.cle, th.clair, _Figee(th), n)


class _Figee:
    """Couleurs d'un thème qu'on peut mettre en mémoire : deux thèmes de même nom se valent."""

    def __init__(self, th):
        self.__dict__.update({k: getattr(th, k) for k in ("cle", "clair", "ACC", "ACC_T", "ACC2", "BG", "PANEL", "ON_ACC")})

    def __hash__(self):
        return hash((self.cle, self.clair))

    def __eq__(self, autre):
        return (self.cle, self.clair) == (autre.cle, autre.clair)


def fichier_icone(th):
    """Icône Windows (.ico) du thème, fabriquée la première fois puis gardée. None si le dossier n'est pas accessible."""
    chemin = os.path.join(DATA, "icones", f"{th.cle}-{'clair' if th.clair else 'sombre'}-1.ico")
    if not os.path.exists(chemin):
        try:
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            images = [tuile(th, n) for n in TAILLES_ICO]
            images[-1].save(chemin + ".tmp", format="ICO", bitmap_format="bmp", sizes=[(n, n) for n in TAILLES_ICO], append_images=images[:-1])
            os.replace(chemin + ".tmp", chemin)
        except OSError:
            journaliser()
            return None
    return chemin
