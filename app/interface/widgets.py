"""Briques communes de l'interface, à la forme du thème en cours."""
import tkinter as tk
import webbrowser

import customtkinter as ctk

from interface.themes import C, police, titre
from noyau.langue import T

LARGEUR = 210  # largeur commune des contrôles : tout s'aligne à droite


def echelle_ui(w):
    """Facteur entre les tailles customtkinter et les pixels, pour dessiner juste sur les Canvas."""
    return ctk.ScalingTracker.get_widget_scaling(w)


def boite(parent, couleur="transparent", **kw):
    """Cadre invisible, pour la mise en page."""
    kw.setdefault("width", 1)
    kw.setdefault("height", 1)  # sinon customtkinter réserve 200 x 200 à un cadre vide
    return ctk.CTkFrame(parent, fg_color=couleur, corner_radius=0, **kw)


def carte(parent, mise_en_avant=False, **kw):
    """Bloc de contenu. Le thème Encre remplace les cadres par un simple filet en haut."""
    if C.filet:
        f = ctk.CTkFrame(parent, corner_radius=0, border_width=0, fg_color=C.PANEL, **kw)
        ctk.CTkFrame(f, height=2 if mise_en_avant else 1, corner_radius=0, fg_color=C.TXT).place(relx=0, rely=0,
                                                                                                relwidth=1)
        return f
    return ctk.CTkFrame(parent, corner_radius=C.rayon, border_width=C.trait,
                        border_color=C.BORDER2 if mise_en_avant else C.BORDER,
                        fg_color=C.FIELD if mise_en_avant else C.PANEL, **kw)


def texte(parent, contenu="", taille=13, gras=False, couleur=None, genre="ui", largeur=0, **kw):
    """Label aligné à gauche. `largeur` : retour à la ligne automatique."""
    kw.setdefault("anchor", "w")
    if largeur:
        kw.update(wraplength=largeur, justify="left")
    f = police(taille, gras, genre)
    kw.setdefault("height", round(f.cget("size") * 1.45))
    return ctk.CTkLabel(parent, text=contenu, font=f, text_color=couleur or C.TXT, **kw)


def titre_page(parent, contenu, sous_titre=""):
    texte(parent, titre(contenu), 25, True, genre="titre").pack(fill="x")
    if sous_titre:
        texte(parent, sous_titre, 13, couleur=C.MUTED).pack(fill="x", pady=(1, 0))


def titre_bloc(parent, contenu, **kw):
    return texte(parent, titre(contenu), 14, True, genre="titre" if C.capitales or C.cle == "neon" else "ui", **kw)


def bouton(parent, contenu, commande=None, genre="trait", largeur=LARGEUR, hauteur=32, **kw):
    """genre : plein (action principale), trait, discret, danger."""
    styles = {"plein": dict(fg_color=C.ACC, hover_color=C.ACC_H, text_color=C.ON_ACC, border_width=0),
              "trait": dict(fg_color=C.BG if not C.filet else C.PANEL, hover_color=C.TRACK, text_color=C.TXT,
                            border_width=max(1, C.trait), border_color=C.BORDER2),
              "discret": dict(fg_color="transparent", hover_color=C.TRACK, text_color=C.TXT2, border_width=0),
              "danger": dict(fg_color=C.BG if not C.filet else C.PANEL, hover_color=C.DANGER_FOND,
                             text_color=C.DANGER, border_width=max(1, C.trait), border_color=C.BORDER)}
    opts = dict(styles[genre], corner_radius=C.bouton, height=hauteur, width=largeur, font=police(13, genre == "plein"))
    opts.update(kw)
    return ctk.CTkButton(parent, text=titre(contenu), command=commande, **opts)


def confirmer(b, action):
    """Bouton à deux clics : le premier demande « Confirmer ? », pour éviter les accidents."""
    initial, etat = b.cget("text"), {"arme": False}

    def desarmer():
        etat["arme"] = False
        if b.winfo_exists():
            b.configure(text=initial, fg_color=C.BG if not C.filet else C.PANEL)

    def clic():
        if etat["arme"]:
            desarmer()
            action()
        else:
            etat["arme"] = True
            b.configure(text=titre(T("Confirm?", "Confirmer ?")), fg_color=C.DANGER_FOND)
            b.after(3000, desarmer)

    b.configure(command=clic)
    return b


def cliquable(widget, action, survol=None):
    """Rend un cadre et tout son contenu cliquable. `survol` : cadre dont la bordure réagit à la souris."""
    widget.bind("<Button-1>", lambda e: action())
    if survol is not None:
        widget.bind("<Enter>", lambda e: survol.configure(border_color=C.ACC, border_width=max(1, C.trait)), add="+")
        widget.bind("<Leave>", lambda e: survol.configure(border_color=C.BORDER, border_width=C.trait), add="+")
    try:
        widget.configure(cursor="hand2")
    except (tk.TclError, ValueError):
        pass
    for enfant in widget.winfo_children():
        cliquable(enfant, action, survol)


def lien(parent, contenu, url, taille=11, couleur=None):
    """Texte discret qui ouvre une page web."""
    l = texte(parent, contenu, taille, couleur=couleur or C.MUTED)
    l.configure(cursor="hand2")
    l.bind("<Button-1>", lambda e: webbrowser.open(url))
    l.bind("<Enter>", lambda e: l.configure(text_color=C.ACC_T))
    l.bind("<Leave>", lambda e: l.configure(text_color=couleur or C.MUTED))
    return l


def defilant(parent):
    """Zone qui défile. La barre ne prend de place que si elle sert."""
    z = ctk.CTkScrollableFrame(parent, fg_color="transparent", corner_radius=0)
    barre = getattr(z, "_scrollbar", None)
    toile = getattr(z, "_parent_canvas", None)
    if barre and toile:
        def ajuster(haut, bas):
            barre.set(haut, bas)
            if float(haut) <= 0 and float(bas) >= 1:
                barre.configure(button_color=C.BG, button_hover_color=C.BG)
            else:
                barre.configure(button_color=C.TRACK, button_hover_color=C.BORDER2)
        toile.configure(yscrollcommand=ajuster)
    return z


def segments(parent, noms, actif, commande, hauteur=32):
    """Choix parmi quelques options, toutes visibles. `commande` reçoit le numéro de l'option."""
    marge = " " * (1 if C.bouton > 6 or C.nav == "invite" else 3)  # customtkinter ne laisse de l'air que si les coins sont ronds
    noms = [marge + titre(n) + marge for n in noms]
    s = ctk.CTkSegmentedButton(parent, values=noms, font=police(12), height=hauteur,
                               corner_radius=C.bouton, border_width=3, text_color=C.TXT2, fg_color=C.BG,
                               selected_color=C.BANDE if not C.filet else C.TRACK, unselected_color=C.BG,
                               selected_hover_color=C.BANDE if not C.filet else C.TRACK, unselected_hover_color=C.TRACK,
                               command=lambda n: commande(noms.index(n)))
    s.set(noms[actif])
    return s


class Nav:
    """Navigation verticale. Chaque thème marque l'élément actif à sa façon (C.nav)."""

    def __init__(self, parent, elements, commande, taille=14, hauteur=38):
        """`elements` : [(clé, nom, icône ou None)…]. Une icône est une fonction (couleur, taille) -> CTkImage."""
        self.commande, self.taille, self.elements = commande, taille, {}
        for cle, nom, icone in elements:
            f = boite(parent)
            f.pack(fill="x", pady=1)
            f.columnconfigure(1, weight=1)
            marque = ctk.CTkFrame(f, width=3, height=hauteur - 12, corner_radius=0, fg_color="transparent")
            if C.nav in ("barre", "voyant"):
                if C.nav == "voyant":
                    marque.configure(width=8, height=8, corner_radius=4)
                marque.grid(row=0, column=0, padx=(2, 4))
            b = ctk.CTkButton(f, text="", height=hauteur, width=10, anchor="w", corner_radius=C.bouton,
                              fg_color="transparent", hover_color=C.TRACK, command=lambda c=cle: commande(c))
            b.grid(row=0, column=1, sticky="ew")
            images = icone and C.nav != "invite" and (icone(C.MUTED), icone(self._couleur_actif()))
            self.elements[cle] = (nom, b, marque, images)
        self.actif = None

    @staticmethod
    def _couleur_actif():
        return C.ON_ACC if C.nav == "bloc" else C.ACC_T

    def montrer(self, actif):
        self.actif = actif
        for cle, (nom, b, marque, images) in self.elements.items():
            on = cle == actif
            fond = {"pilule": C.BANDE, "bloc": C.ACC}.get(C.nav, "transparent") if on else "transparent"
            coul = self._couleur_actif() if on and C.nav in ("bloc", "invite", "barre") else (C.TXT if on else C.TXT2)
            txt = titre(nom)
            if C.nav == "invite":
                txt = ("> " if on else "  ") + nom.lower() + ("_" if on else "")
            genre = "titre" if C.capitales else "ui"
            f = police(self.taille, on, genre)
            if C.nav == "souligne":
                f = ctk.CTkFont(f.cget("family"), f.cget("size"), "bold" if on else "normal", underline=on)
            b.configure(text=txt, fg_color=fond, text_color=coul, font=f,
                        hover_color=C.ACC_H if on and C.nav == "bloc" else C.TRACK)
            if images:
                b.configure(image=images[on], compound="left")
            marque.configure(fg_color=(C.ACC if on else (C.TRACK if C.nav == "voyant" else "transparent"))
                             if C.nav in ("barre", "voyant") else "transparent")


class Groupe:
    """Carte de réglages : un titre, puis des lignes « libellé … contrôle »."""

    def __init__(self, page, nom, aide=""):
        self.c = carte(page)
        self.c.pack(fill="x", padx=(0, 8), pady=(0, 14))
        self.c.columnconfigure(0, weight=1)
        self.marge = 0 if C.filet else 18
        titre_bloc(self.c, nom).grid(row=0, column=0, columnspan=2, sticky="w", padx=self.marge, pady=(14, 0 if aide else 4))
        self.r = 1
        if aide:
            texte(self.c, aide, 12, couleur=C.MUTED, largeur=470).grid(row=1, column=0, columnspan=2, sticky="w",
                                                                      padx=self.marge, pady=(0, 6))
            self.r = 2
        self._premiere = True

    def _filet(self):
        if not self._premiere:
            ctk.CTkFrame(self.c, fg_color=C.TRACK, height=1, corner_radius=0).grid(
                row=self.r, column=0, columnspan=2, sticky="ew", padx=self.marge)
            self.r += 1
        self._premiere = False

    def ligne(self, label, widget, aide=None, retrait=0):
        """Renvoie le label d'aide, modifiable (utile pour un état : « Vérification… »)."""
        self._filet()
        g = boite(self.c)
        g.grid(row=self.r, column=0, sticky="w", padx=(self.marge, 12), pady=10)
        texte(g, label, 13).pack(anchor="w")
        info = None
        if aide is not None:
            info = texte(g, aide, 12, couleur=C.MUTED, largeur=300)
            info.pack(anchor="w")
        widget.grid(row=self.r, column=1, sticky="e", padx=(0, max(0, self.marge - retrait)), pady=10)
        self.r += 1
        return info

    def libre(self, widget, pady=(6, 14)):
        """Pose un widget sur toute la largeur de la carte."""
        widget.grid(row=self.r, column=0, columnspan=2, sticky="ew", padx=self.marge, pady=pady)
        self.r += 1
        self._premiere = True


def image_ctk(im, taille):
    return ctk.CTkImage(light_image=im, dark_image=im, size=taille)


class Toile(tk.Canvas):
    """Canvas qui se redessine tout seul, une seule fois, quand sa taille change."""

    def __init__(self, parent, dessiner, hauteur, fond=None):
        self.s = echelle_ui(parent)
        super().__init__(parent, bg=fond or C.PANEL, highlightthickness=0, height=int(hauteur * self.s), width=10)
        self._dessiner, self._job, self._taille = dessiner, None, None
        self.bind("<Configure>", self._change)
        self.bind("<Destroy>", lambda e: self._job and self.after_cancel(self._job))

    def _change(self, e):
        if (e.width, e.height) != self._taille:
            self._taille = (e.width, e.height)
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(15, self.redessiner)

    def redessiner(self):
        self._job = None
        if self.winfo_exists() and self.winfo_width() > 20:
            self.delete("all")
            self._dessiner(self, self.winfo_width(), self.winfo_height(), self.s)
