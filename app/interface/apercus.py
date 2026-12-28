"""Aperçus cliquables des réglages : thèmes, formats d'overlay, et la petite scène de jeu derrière."""
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from interface import decors, overlay_rendu, themes
from interface.elements import Dessin, pol, px
from interface.themes import C, melange
from noyau.chemins import POLICES
from noyau.config import cfg
from noyau.langue import T

HAUTEUR_THEME = 86
COURBE = (168, 176, 171, 188, 203, 197, 214, 226, 219, 238, 251, 244, 232, 246, 259, 241, 228, 236, 222, 209, 217, 214)


def police_image(nom, taille):
    try:
        return ImageFont.truetype(os.path.join(POLICES, nom + ".ttf"), int(taille))
    except OSError:
        return ImageFont.load_default()


# ---------- Thèmes ----------
@decors.illustration
def image_theme(w, h, cle, clair, nom, s):
    """Le décor d'un thème avec son nom dans sa propre police (`nom` dépend de la langue)."""
    th = themes.construire(cle, "clair" if clair else "sombre")
    im = decors.dessiner(th, w, h, .62 * s)
    d = ImageDraw.Draw(im)
    d.text((15 * s, 15 * s), th.nom.upper() if th.capitales else th.nom, fill=th.TXT,
           font=police_image(themes.THEMES[cle]["images"][0], 23 * s * min(1.3, th.kt)))
    d.text((15 * s, 52 * s), th.desc, fill=th.TXT2, font=police_image("Barlow-Regular", 14 * s))
    return im


def tailles_vignettes(w):
    """Le premier thème sur toute la largeur, les autres deux par deux : [(clé, x, y, largeur)…] et la hauteur totale."""
    e, h, l = px(10), px(HAUTEUR_THEME), (w - px(10)) // 2
    return [(cle, 0 if i % 2 or not i else w - l, (i + 1) // 2 * (h + e), w if i == 0 else l) for i, cle in enumerate(themes.CLES)], 4 * h + 3 * e


def vignettes_themes(w, fond, choisir):
    """Tous les thèmes, en vrai : décor, couleurs, police."""
    return [(vignette_theme(l, cle, fond, choisir), x, y) for cle, x, y, l in tailles_vignettes(w)[0]]


def vignette_theme(w, cle, fond, choisir):
    th, choisi = themes.construire(cle, cfg["mode"]), cle == cfg["theme"]

    def peindre(p, w, h, s):
        bord = C.ACC if choisi else melange(th.BORDER, th.ACC, p.survol)
        return decors.arrondir(image_theme(w, h, cle, th.clair, th.nom, s), int(max(th.rayon, 2) * s), fond, bord,
                               round((3 if choisi else 1 + p.survol) * s))

    return Dessin(w, px(HAUTEUR_THEME), peindre, fond, 1, lambda: choisir(cle) if cle != cfg["theme"] else None)


# ---------- Une scène de jeu, inventée ----------
@decors.illustration
def scene(w, h, nuit):
    """Un couloir vu à la première personne : de quoi juger l'overlay sur du clair comme sur du sombre."""
    ciel, sol, mur, lumiere = (("#1a2238", "#11151f", "#2a3350", "#6d7fb8") if nuit else ("#cfe3ee", "#b89a6b", "#e4d3b0", "#ffffff"))
    k = 2
    im = Image.new("RGB", (w * k, h * k), ciel)
    d = ImageDraw.Draw(im)
    W, H = w * k, h * k
    fx, r = W * .5, random.Random(4)
    for y in range(int(H * .54), H):
        d.line([(0, y), (W, y)], fill=melange(melange(sol, ciel, .45), sol, (y - H * .54) / (H * .46)))
    for i in range(-9, 10):  # dalles qui filent vers l'horizon
        d.line([(fx + i * W * .02, H * .55), (fx + i * W * .24, H)], fill=melange(sol, "#000000", .14), width=k)
    for i in range(5):
        y = H * (.56 + .44 * (i / 5) ** 2)
        d.line([(0, y), (W, y)], fill=melange(sol, "#000000", .12), width=k)
    for cote in (-1, 1):  # murs et caisses
        x0, x1 = (0, W * .20) if cote < 0 else (W, W * .80)
        d.polygon([(x0, 0), (x1, H * .22), (x1, H * .62), (x0, H * .92)], fill=mur)
        d.polygon([(x0, H * .10), (x1, H * .27), (x1, H * .31), (x0, H * .17)], fill=melange(mur, "#000000", .16))
        for q in (.32, .62):
            a, b = x0 + (x1 - x0) * q, x0 + (x1 - x0) * (q + .16)
            d.polygon([(a, H * .34), (b, H * .37), (b, H * .52), (a, H * .56)], fill=melange(mur, lumiere, .5 if not nuit else .75))
    for x, l, t in ((.30, .09, .15), (.385, .055, .10), (.63, .08, .17)):
        d.rectangle([W * x, H * (.66 - t), W * (x + l), H * .66], fill=melange(sol, "#000000", .30 if not nuit else .1))
        d.rectangle([W * x, H * (.66 - t), W * (x + l), H * (.66 - t) + 3 * k], fill=melange(sol, "#ffffff", .22))
    for _ in range(16):
        x, y = r.uniform(.22, .78) * W, r.uniform(.05, .42) * H
        d.ellipse([x, y, x + k * 1.6, y + k * 1.6], fill=melange(ciel, lumiere, .7))
    return im.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.5))


def poser(image, dessus, cx, cy):
    """Pose une image transparente centrée, même si elle dépasse."""
    x, y = round(cx - dessus.width / 2), round(cy - dessus.height / 2)
    image.paste(dessus, (x, y), dessus)
    return image


def etat_exemple(apm=214):
    return overlay_rendu.Etat(tuple((c, c, 1.0) for c in str(apm)), .72, 186, 262, COURBE)


# ---------- Formats d'overlay ----------
NOMS = {"chiffre": lambda: T("Number", "Chiffre"), "pastille": lambda: T("Badge", "Pastille"), "anneau": lambda: T("Ring", "Anneau"),
        "courbe": lambda: T("Trace", "Tracé"), "detail": lambda: T("Panel", "Tableau")}


@decors.illustration
def _image_format(w, h, format_, st):
    return poser(scene(w, h, format_ in ("pastille", "courbe")).copy(), overlay_rendu.dessiner(etat_exemple(), st), w / 2, h / 2)


def vignette_format(w, format_, style, choisir):
    """Un format d'overlay, dessiné pour de vrai dans la scène de jeu."""
    def peindre(p, w, h, s):
        choisi = format_ == cfg["overlay_style"]
        st = style(format_, round({"anneau": 21, "detail": 21}.get(format_, 25) * s))
        bord = C.ACC if choisi else melange(C.BORDER, C.ACC, p.survol)
        p.im.paste(decors.arrondir(_image_format(w, h - round(24 * s), format_, st), int(min(C.rayon, 12) * s), C.PANEL, bord,
                                   round((3 if choisi else 1) * s)), (0, 0))
        p.create_text(w / 2, h - 10 * s, text=NOMS[format_](), font=pol(12, "ui", choisi), fill=C.ACC_T if choisi else C.TXT2)

    return Dessin(w, px(112), peindre, C.PANEL, 1, lambda: choisir(format_))
