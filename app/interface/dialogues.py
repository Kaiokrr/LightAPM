"""Boîtes de dialogue et cartes qui apparaissent par-dessus le reste."""
import tkinter as tk

import customtkinter as ctk

from interface.animation import animer
from interface.themes import C
from interface.widgets import boite, bouton, cliquable, texte
from noyau import systeme
from noyau.langue import T, duree


def _surgissante(root, contour):
    w = tk.Toplevel(root)
    w.withdraw()
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    w.configure(bg=contour)
    f = ctk.CTkFrame(w, corner_radius=0, fg_color=C.PANEL)
    f.pack(padx=max(1, C.trait), pady=max(1, C.trait))
    return w, f


def _entrer(w, x, y, dx=0, dy=0):
    """Apparaît en fondu, en glissant vers sa place."""
    w.attributes("-alpha", 0.0)
    w.geometry(f"+{x + dx}+{y + dy}")
    w.deiconify()

    def pas(t):
        w.attributes("-alpha", t)
        w.geometry(f"+{round(x + dx * (1 - t))}+{round(y + dy * (1 - t))}")

    animer(f"entree{id(w)}", 230, pas)


def _sortir(w):
    animer(f"entree{id(w)}", 260, lambda t: w.attributes("-alpha", 1 - t), fin=w.destroy)


def dialogue(root, titre, sous_titre="", points=(), boutons=None, largeur=430, remplir=None, fermer=None):
    """`boutons` : [(texte, action(w) ou None pour fermer, principal)]. `remplir(cadre, w)` ajoute du contenu.
    `fermer(w)` remplace la fermeture par Échap."""
    w, f = _surgissante(root, C.BORDER2)
    dedans = boite(f)
    dedans.pack(padx=26, pady=22)
    boite(dedans, width=largeur, height=1).pack()
    texte(dedans, titre, 19, True, genre="titre", largeur=largeur).pack(fill="x")
    if sous_titre:
        texte(dedans, sous_titre, 13, couleur=C.MUTED, largeur=largeur).pack(fill="x", pady=(4, 0))
    if points:
        liste = boite(dedans)
        liste.pack(fill="x", pady=(14, 0))
        for p in points:
            ligne = boite(liste)
            ligne.pack(fill="x", pady=3)
            ctk.CTkFrame(ligne, width=6, height=6, corner_radius=3 if C.rayon else 0, fg_color=C.ACC).pack(
                side="left", anchor="n", pady=(7, 0))
            texte(ligne, p, 13, couleur=C.TXT2, largeur=largeur - 30).pack(side="left", padx=(12, 0))
    if remplir:
        remplir(dedans, w)
    w.statut = texte(dedans, "", 12, couleur=C.MUTED, largeur=largeur)
    w.statut.pack(fill="x", pady=(8, 0))
    bas = boite(dedans)
    bas.pack(fill="x", pady=(8, 0))
    for contenu, action, principal in reversed(boutons or [("OK", None, True)]):
        bouton(bas, contenu, (lambda a=action: a(w)) if action else w.destroy, "plein" if principal else "trait",
               largeur=130, hauteur=36).pack(side="right", padx=(8, 0))
    w.update_idletasks()
    x = root.winfo_rootx() + (root.winfo_width() - w.winfo_reqwidth()) // 2
    y = root.winfo_rooty() + (root.winfo_height() - w.winfo_reqheight()) // 3
    _entrer(w, max(0, x), max(0, y), dy=14)
    w.bind("<Escape>", lambda e: fermer(w) if fermer else w.destroy())
    try:
        w.grab_set()
        w.focus_force()
    except tk.TclError:
        pass
    return w


def demander_texte(root, titre, valeur, valider):
    """Petite saisie : `valider(texte)` est appelé si quelque chose a été écrit."""
    var = tk.StringVar(value=valeur)

    def ok(w):
        nom = var.get().strip()
        w.destroy()
        if nom:
            valider(nom)

    def remplir(cadre, w):
        e = ctk.CTkEntry(cadre, textvariable=var, height=36, corner_radius=C.bouton, border_width=1)
        e.pack(fill="x", pady=(14, 0))
        e.bind("<Return>", lambda _: ok(w))
        w.after(60, lambda: (e.focus_set(), e.select_range(0, "end")))

    dialogue(root, titre, remplir=remplir, boutons=[(T("Cancel", "Annuler"), None, False),
                                                    (T("Save", "Enregistrer"), ok, True)])


def _en_bas_a_droite(root, w, secondes):
    w.update_idletasks()
    _, _, droite, bas = systeme.zone_travail(root)
    _entrer(w, droite - w.winfo_reqwidth() - 16, bas - w.winfo_reqheight() - 16, dx=46)
    w.after(int(secondes * 1000), lambda: w.winfo_exists() and _sortir(w))


def resume_session(root, nom, r, secondes):
    """Carte de fin de partie, en bas à droite. Se ferme seule, ou au clic."""
    w, f = _surgissante(root, C.ACC)
    dedans = boite(f)
    dedans.pack(padx=20, pady=16)
    texte(dedans, nom, 18, True, genre="titre").pack(fill="x")
    texte(dedans, T(f"{duree(r['duration'])} played, {r['actions']} actions",
                    f"{duree(r['duration'])} de jeu, {r['actions']} actions"), 12, couleur=C.MUTED).pack(fill="x")
    ligne = boite(dedans)
    ligne.pack(fill="x", pady=(12, 0))
    for i, (lib, cle) in enumerate(((T("Average", "Moyenne"), "avg"), ("Peak", "peak"), ("Low", "low"))):
        c = boite(ligne)
        c.pack(side="left", padx=(0 if i == 0 else 26, 0))
        texte(c, str(r[cle]), 26, True, C.ACC_T if i == 0 else C.TXT, "chiffre").pack(anchor="w")
        texte(c, lib, 12, couleur=C.MUTED).pack(anchor="w")
    cliquable(f, w.destroy)
    _en_bas_a_droite(root, w, secondes)


def message_bref(root, contenu, secondes=3, action=None):
    """Petit message en bas à droite. `action` : ce que fait le clic, en plus de le fermer."""
    w, f = _surgissante(root, C.ACC if action else C.BORDER2)
    texte(f, contenu, 14, True).pack(padx=20, pady=14)
    cliquable(f, lambda: (w.destroy(), action and action()))
    _en_bas_a_droite(root, w, secondes)
