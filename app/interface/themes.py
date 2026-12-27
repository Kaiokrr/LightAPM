"""Les thèmes. Un thème, ce n'est pas qu'une couleur : c'est aussi des polices, des formes, une façon de
dessiner la navigation, les barres et la courbe, et un décor (voir decors.py).

`C` est le thème en cours : C.ACC, C.TXT, C.rayon… Il est mis à jour sur place par `appliquer`, puis la
fenêtre se reconstruit. Chaque thème existe en sombre et en clair.
"""
import os
from types import SimpleNamespace

import customtkinter as ctk

from noyau.chemins import POLICES, WIN
from noyau.langue import T

SYSTEME, MONO = "Segoe UI", "Consolas"

# Palette de base : fond, carte, texte, accent, accent lisible en texte, seconde couleur, texte sur accent
THEMES = {
    "violet": dict(
        images=("ChakraPetch-Bold", "Barlow-Bold"),  # titre et petits textes dessinés dans une image
        nom=("Nebula", "Nébuleuse"), desc=("Deep space, soft glow", "Espace profond, lueur douce"),
        sombre=("#0b0715", "#150e26", "#f4effd", "#a855f7", "#c79bff", "#5fd4ff", "#12081f"),
        clair=("#f1ecfb", "#ffffff", "#24143f", "#8b35e6", "#7424cc", "#0e7fae", "#ffffff"),
        polices=(SYSTEME, "Chakra Petch", "Chakra Petch"), fichiers=("ChakraPetch-Bold",), gras=(True, True),
        rayon=14, bouton=10, trait=1, nav="pilule", barres="rondes", courbe="aire"),
    "glace": dict(
        images=("Barlow-Bold", "Barlow-Bold"),  # titre et petits textes dessinés dans une image
        nom=("Frost", "Givre"), desc=("Cut crystal", "Cristal taillé"),
        sombre=("#07141d", "#0e212d", "#e9f6fb", "#38bdf8", "#7dd3fc", "#a5f3e4", "#04121b"),
        clair=("#e4eef5", "#fbfdff", "#0c2636", "#0a76b4", "#0869a3", "#0f8a7a", "#ffffff"),
        polices=("Barlow", "Barlow", "Barlow"), fichiers=("Barlow-Regular", "Barlow-Bold"), gras=(True, True),
        rayon=4, bouton=3, trait=1, nav="barre", barres="fines", courbe="ligne", taille=1.08),
    "braise": dict(
        images=("Anton-Regular", "BarlowCondensed-Medium"),  # titre et petits textes dessinés dans une image
        nom=("Arcade", "Arcade"), desc=("Straight off the cabinet", "Sortie de la borne"),
        sombre=("#17060a", "#260b11", "#fff3ea", "#ff3347", "#ff6b6b", "#ffd23a", "#1b0306"),
        clair=("#ffe9d6", "#fff8f0", "#2c0a0c", "#e0182d", "#bf1024", "#8a5a00", "#ffffff"),
        polices=("Barlow Condensed Medium", "Anton", "Anton"), fichiers=("BarlowCondensed-Medium", "Anton-Regular"),
        gras=(False, False), rayon=0, bouton=0, trait=2, nav="bloc", barres="penchees", courbe="escalier",
        taille=1.2, capitales=True),
    "neon": dict(
        images=("VT323-Regular", "IBMPlexMono-Bold"),  # titre et petits textes dessinés dans une image
        nom=("Terminal", "Terminal"), desc=("Phosphor on glass", "Du phosphore sur du verre"),
        sombre=("#030a05", "#06130a", "#b9f5c6", "#3ee06a", "#5cf286", "#e6ff8a", "#021004"),
        clair=("#e3ecdf", "#f0f6ec", "#12311b", "#1d7a38", "#17652d", "#6a5c00", "#ffffff"),
        polices=("IBM Plex Mono", "VT323", "VT323"), fichiers=("IBMPlexMono-Regular", "IBMPlexMono-Bold",
                                                               "VT323-Regular"),
        gras=(False, False), rayon=0, bouton=0, trait=1, nav="invite", barres="caracteres", courbe="batons",
        taille=.94, taille_titre=1.36),
    "ambre": dict(
        images=("ShareTechMono-Regular", "Barlow-Bold"),  # titre et petits textes dessinés dans une image
        nom=("Cockpit", "Cockpit"), desc=("Instruments at night", "Instruments de nuit"),
        sombre=("#14171a", "#1d2226", "#f3ead7", "#ffab1a", "#ffc04d", "#5fc6d6", "#1c1200"),
        clair=("#dfe2de", "#f3f4f0", "#23282b", "#a46100", "#8f5500", "#0f6f80", "#ffffff"),
        polices=("Barlow", "Share Tech Mono", "Share Tech Mono"), fichiers=("Barlow-Regular", "Barlow-Bold",
                                                                          "ShareTechMono-Regular"),
        gras=(False, False), rayon=6, bouton=4, trait=1, nav="voyant", barres="segments", courbe="points",
        taille=1.08),
    "sakura": dict(
        images=("VarelaRound-Regular", "VarelaRound-Regular"),  # titre et petits textes dessinés dans une image
        nom=("Sakura", "Sakura"), desc=("Round and gentle", "Tout en rondeur"),
        sombre=("#21101a", "#2f1925", "#ffeaf2", "#f472a8", "#ff9cc4", "#ffd3a8", "#2a0a18"),
        clair=("#ffeef4", "#ffffff", "#4c1c33", "#cf2f6d", "#c22b66", "#a0651c", "#ffffff"),
        polices=("Varela Round", "Varela Round", "Varela Round"), fichiers=("VarelaRound-Regular",),
        gras=(False, False), rayon=22, bouton=16, trait=0, nav="pilule", barres="rondes", courbe="douce"),
    "mono": dict(
        images=("ArchivoBlack-Regular", "Barlow-Bold"),  # titre et petits textes dessinés dans une image
        nom=("Ink", "Encre"), desc=("One brush stroke", "Un coup de pinceau"),
        sombre=("#000000", "#000000", "#ffffff", "#ffffff", "#ffffff", "#ff5a4d", "#000000"),
        clair=("#ffffff", "#ffffff", "#000000", "#000000", "#000000", "#d3261a", "#ffffff"),
        polices=(SYSTEME, "Archivo Black", "Archivo Black"), fichiers=("ArchivoBlack-Regular",), gras=(False, False),
        rayon=0, bouton=0, trait=1, nav="souligne", barres="fines", courbe="ligne", cartes="filet"),
}
CLES = tuple(THEMES)

C = SimpleNamespace()
_chargees = set()


def melange(a, b, t):
    """Mélange deux couleurs : t = part de b."""
    ca, cb = ([int(x[i:i + 2], 16) for i in (1, 3, 5)] for x in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def contraste(h):
    """Noir ou blanc, selon ce qui se lit le mieux sur `h`."""
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return "#000000" if (r * 299 + g * 587 + b * 114) / 1000 > 140 else "#ffffff"


def _windows_clair():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "AppsUseLightTheme")[0])
    except (ImportError, OSError):
        return False


def est_clair(mode):
    return _windows_clair() if mode == "windows" else mode == "clair"


def charger_polices(cle):
    """Rend les polices du thème utilisables par lightAPM seulement (rien n'est installé dans Windows)."""
    for nom in THEMES[cle]["fichiers"]:
        if nom not in _chargees:
            _chargees.add(nom)
            chemin = os.path.join(POLICES, nom + ".ttf")
            if WIN:
                import ctypes
                ctypes.windll.gdi32.AddFontResourceExW(ctypes.c_wchar_p(chemin), 0x10, None)  # FR_PRIVATE
            else:
                ctk.FontManager.load_font(chemin)


def construire(cle, mode="sombre"):
    """Toutes les valeurs d'un thème, sans l'appliquer (sert aussi aux vignettes des réglages)."""
    th = THEMES.get(cle, THEMES["violet"])
    clair = est_clair(mode)
    bg, carte, txt, acc, acc_t, acc2, sur_acc = th["clair" if clair else "sombre"]
    filet = th.get("cartes") == "filet"
    ui, titre, chiffre = th["polices"]
    return SimpleNamespace(
        cle=cle, clair=clair, nom=T(*th["nom"]), desc=T(*th["desc"]),
        BG=bg, PANEL=carte, TXT=txt, ACC=acc, ACC_T=acc_t, ACC2=acc2, ON_ACC=sur_acc,
        COTE=bg if filet else melange(bg, carte, .55),  # barre latérale
        FIELD=melange(carte, txt if filet else acc, .1 if not clair else .07),  # zone mise en avant
        BORDER=melange(carte, txt, .85 if filet else .13), BORDER2=melange(carte, acc, .85 if filet else .42),
        TRACK=melange(carte, txt, .14), BANDE=melange(carte, acc, .24),
        ACC_H=melange(acc, "#000000" if clair else "#ffffff", .16),
        TXT2=melange(txt, carte, .2), MUTED=melange(txt, carte, .25 if clair else .34), DIM=melange(txt, carte, .36 if clair else .42),
        DANGER="#b3202f" if clair else "#ff8f9c", DANGER_FOND=melange(carte, "#e02040", .2),
        ui=ui, titre=titre, chiffre=chiffre, gras_titre=th["gras"][0], gras_chiffre=th["gras"][1],
        k=th.get("taille", 1), kt=th.get("taille_titre", th.get("taille", 1)),
        rayon=th["rayon"], bouton=th["bouton"], trait=th["trait"], filet=filet,
        nav=th["nav"], barres=th["barres"], courbe=th["courbe"], capitales=th.get("capitales", False))


def appliquer(cle, mode):
    """Change le thème en cours. L'appelant reconstruit ensuite la fenêtre."""
    charger_polices(cle if cle in THEMES else "violet")
    C.__dict__.update(construire(cle, mode).__dict__)
    ctk.set_appearance_mode("light" if C.clair else "dark")
    _theme_ctk()


def _theme_ctk():
    """Couleurs par défaut des widgets customtkinter (mêmes valeurs en clair et en sombre : on gère nous-mêmes)."""
    valeurs = {
        "CTk": dict(fg_color=C.BG), "CTkToplevel": dict(fg_color=C.BG),
        "CTkFrame": dict(fg_color=C.PANEL, top_fg_color=C.PANEL, border_color=C.BORDER),
        "CTkLabel": dict(text_color=C.TXT),
        "CTkButton": dict(fg_color=C.ACC, hover_color=C.ACC_H, border_color=C.BORDER2, text_color=C.ON_ACC),
        "CTkEntry": dict(fg_color=C.BG, border_color=C.BORDER2, text_color=C.TXT, placeholder_text_color=C.DIM),
        "CTkSwitch": dict(fg_color=C.TRACK, progress_color=C.ACC, button_color=C.TXT,
                          button_hover_color=C.TXT2, text_color=C.TXT),
        "CTkSlider": dict(fg_color=C.TRACK, progress_color=C.ACC, button_color=C.ACC_T, button_hover_color=C.TXT),
        "CTkComboBox": dict(fg_color=C.BG, border_color=C.BORDER2, button_color=C.BORDER2,
                            button_hover_color=C.ACC, text_color=C.TXT),
        "CTkOptionMenu": dict(fg_color=C.BG, button_color=C.BG, button_hover_color=C.TRACK, text_color=C.TXT),
        "DropdownMenu": dict(fg_color=C.PANEL, hover_color=C.BANDE, text_color=C.TXT),
        "CTkScrollbar": dict(button_color=C.TRACK, button_hover_color=C.BORDER2),
        "CTkSegmentedButton": dict(fg_color=C.BG, selected_color=C.ACC, selected_hover_color=C.ACC_H,
                                   unselected_color=C.BG, unselected_hover_color=C.TRACK, text_color=C.TXT),
    }
    for widget, couleurs in valeurs.items():
        for cle, coul in couleurs.items():
            if cle in ctk.ThemeManager.theme.get(widget, {}):
                ctk.ThemeManager.theme[widget][cle] = [coul, coul]


def police(taille, gras=False, genre="ui", th=None):
    """genre : ui (texte), titre, chiffre. La taille est corrigée selon la police du thème."""
    th = th or C
    if genre == "ui":
        return ctk.CTkFont(th.ui, round(taille * th.k), "bold" if gras else "normal")
    fam, poids = (th.titre, th.gras_titre) if genre == "titre" else (th.chiffre, th.gras_chiffre)
    return ctk.CTkFont(fam, round(taille * th.kt), "bold" if poids else "normal")


def police_canvas(taille, genre="ui", echelle=1.0, gras=False, th=None):
    """Même chose pour du texte dessiné sur un Canvas : taille en pixels, déjà mise à l'échelle."""
    f = police(taille, gras, genre, th)
    return f.cget("family"), -max(1, round(f.cget("size") * echelle)), f.cget("weight")


def titre(texte):
    return texte.upper() if C.capitales else texte
