"""Boîtes de dialogue et cartes qui apparaissent par-dessus le reste."""
import tkinter as tk

from interface.animation import animer
from interface.elements import Bloc, Bouton, Champ, Flux, Rond, Texte, pol, px
from interface.scene import Scene, Zone
from interface.surface import largeur_texte
from interface.themes import C
from noyau import systeme
from noyau.langue import T, duree


class Surgissante(tk.Toplevel):
    """Petite fenêtre sans cadre. `contenu(flux, w)` la remplit ; sa hauteur s'y adapte."""

    def __init__(self, root, largeur, contenu, contour, marges=(26, 22), clic=None):
        super().__init__(root, bg=C.PANEL)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.l, self.contenu, self.contour, self.marges, self.message = px(largeur) + 2 * px(marges[0]), contenu, contour, marges, ("", None)
        self.scene = Scene(self)
        self.scene.clic_fond = clic
        self.scene.place(x=0, y=0, relwidth=1, relheight=1)
        self.zones = []
        self.composer()

    def composer(self):
        self.zones = [Zone(self.scene, C.PANEL, bord=self.contour)]
        f = Flux(self.zones[0], px(self.marges[0]), px(self.marges[1]), self.l - 2 * px(self.marges[0]))
        self.contenu(f, self)
        self.h = f.y + px(self.marges[1])
        self.zones[0].placer(0, 0, self.l, self.h)
        self.scene.zones = self.zones
        self.geometry(f"{self.l}x{self.h}")
        self.scene.dimensionner(self.l, self.h)
        self.scene.salir((0, 0, self.l, self.h))

    def dire(self, message, couleur=None):
        """Écrit une ligne d'état au-dessus des boutons."""
        self.message = message, couleur
        self.composer()

    def entrer(self, x, y, dx=0, dy=0):
        """Apparaît en fondu, en glissant vers sa place."""
        self.attributes("-alpha", 0.0)
        self.geometry(f"+{x + dx}+{y + dy}")
        self.deiconify()

        def pas(t):
            self.attributes("-alpha", t)
            self.geometry(f"+{round(x + dx * (1 - t))}+{round(y + dy * (1 - t))}")
        animer(f"entree{id(self)}", 200, pas)

    def sortir(self):
        animer(f"entree{id(self)}", 240, lambda t: self.attributes("-alpha", 1 - t), fin=self.destroy)


def dialogue(root, titre, sous_titre="", points=(), boutons=None, largeur=430, remplir=None, fermer=None):
    """`boutons` : [(texte, action(w) ou None pour fermer, principal)]. `remplir(flux, w)` ajoute du contenu.
    `fermer(w)` remplace la fermeture par Échap."""
    def contenu(f, w):
        f.bas(Texte(titre, 19, True, genre="titre", largeur=largeur))
        if sous_titre:
            f.bas(Texte(sous_titre, 13, couleur=C.MUTED, largeur=largeur), 4)
        if points:
            f.y += px(14)
        for p in points:
            f.poser(Rond(6, C.ACC, C.PANEL), 0, px(7))
            f.bas(Texte(p, 13, couleur=C.TXT2, largeur=largeur - 30), 0, 6, px(18))
        if remplir:
            remplir(f, w)
        if w.message[0]:
            f.bas(Texte(w.message[0], 12, couleur=w.message[1] or C.MUTED, largeur=largeur), 10)
        rang = Bloc.rang([Bouton(texte, (lambda a=action: a(w)) if action else w.destroy, "plein" if principal else "trait", 130, 36)
                          for texte, action, principal in boutons or [("OK", None, True)]])
        f.y += px(18)
        f.poser(rang, 0, 0, True)
        f.y += rang.h

    w = Surgissante(root, largeur, contenu, C.BORDER2)
    x = root.winfo_rootx() + (root.winfo_width() - w.l) // 2
    y = root.winfo_rooty() + (root.winfo_height() - w.h) // 3
    w.entrer(max(0, x), max(0, y), dy=14)
    w.bind("<Escape>", lambda e: fermer(w) if fermer else w.destroy())
    try:
        w.grab_set()
        w.focus_force()
    except tk.TclError:
        pass
    return w


def demander_texte(root, titre, valeur, valider):
    """Petite saisie : `valider(texte)` est appelé si quelque chose a été écrit."""
    def ok(w):
        nom = champ.valeur.strip()
        w.destroy()
        if nom:
            valider(nom)

    champ = Champ(valeur, lambda t: None, 430, 36, valider=lambda: ok(w), maxi=40)
    w = dialogue(root, titre, remplir=lambda f, w: f.bas(champ, 14), boutons=[(T("Cancel", "Annuler"), None, False),
                                                                             (T("Save", "Enregistrer"), ok, True)])
    root.after(60, lambda: champ.zone.visible and w.winfo_exists() and champ.ecrire())


def _en_bas_a_droite(root, w, secondes):
    _, _, droite, bas = systeme.zone_travail(root)
    w.entrer(droite - w.l - 16, bas - w.h - 16, dx=46)
    root.after(int(secondes * 1000), lambda: w.winfo_exists() and w.sortir())


def resume_session(root, nom, r, secondes):
    """Carte de fin de partie, en bas à droite. Se ferme seule, ou au clic."""
    detail = T(f"{duree(r['duration'])} played, {r['actions']} actions", f"{duree(r['duration'])} de jeu, {r['actions']} actions")

    def contenu(f, w):
        f.bas(Texte(nom, 18, True, genre="titre", maxi=f.w))
        f.bas(Texte(detail, 12, couleur=C.MUTED), 0, 12)
        haut = f.y
        for lib, cle in ((T("Average", "Moyenne"), "avg"), ("Peak", "peak"), ("Low", "low")):
            f.y = haut
            v = f.bas(Texte(str(r[cle]), 26, True, C.ACC_T if cle == "avg" and not C.filet else C.TXT, "chiffre"))
            t = f.bas(Texte(lib, 12, couleur=C.MUTED))
            f.x += max(v.w, t.w) + px(26)

    large = max(largeur_texte(nom, pol(18, "titre", True)), largeur_texte(detail, pol(12))) / C.s
    w = Surgissante(root, min(420, max(230, large + 4)), contenu, C.ACC, (20, 16), lambda: w.destroy())
    _en_bas_a_droite(root, w, secondes)


def message_bref(root, contenu, secondes=3, action=None):
    """Petit message en bas à droite. `action` : ce que fait le clic, en plus de le fermer."""
    large = min(460, largeur_texte(contenu, pol(14, "ui", True)) / C.s + 4)
    w = Surgissante(root, large, lambda f, w: f.bas(Texte(contenu, 14, True, largeur=large)), C.ACC if action else C.BORDER2, (20, 14),
                    lambda: (w.destroy(), action and action()))
    _en_bas_a_droite(root, w, secondes)
