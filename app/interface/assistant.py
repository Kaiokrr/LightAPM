"""Assistant du premier démarrage : langue et thème, overlay, démarrage. Trois étapes, tout reste modifiable."""
import tkinter as tk

import customtkinter as ctk

from interface import themes
from interface.reglages import poser_vignette, vignette
from interface.themes import C
from interface.widgets import boite, bouton, carte, defilant, segments, texte, titre_page
from noyau.config import cfg
from noyau.langue import T


class Assistant:
    def __init__(self, parent, app, terminer):
        self.app, self.parent, self.terminer = app, parent, terminer
        self.etape = app.etape_assistant
        self.page = boite(parent)
        self.page.pack(fill="both", expand=True, padx=70, pady=(34, 28))
        etapes = (self._bienvenue, self._comptage, self._demarrage)
        titres = ((T("Welcome to lightAPM", "Bienvenue sur lightAPM"),
                   T("Pick your language and your theme.", "Choisis ta langue et ton thème.")),
                  (T("Your actions, in your games", "Tes actions, dans tes jeux"),
                   T("Games are detected on their own. The rest of your PC is ignored.",
                     "Les jeux sont détectés tout seuls. Le reste de ton PC est ignoré.")),
                  (T("Last thing", "Dernière chose"),
                   T("How lightAPM starts. Everything can be changed later in Settings.",
                     "Comment lightAPM se lance. Tout reste modifiable dans Réglages.")))
        prog = boite(self.page)
        prog.pack(fill="x", padx=(0, 24), pady=(0, 22))
        for i in range(3):
            prog.columnconfigure(i, weight=1, uniform="p")
            ctk.CTkFrame(prog, height=4, corner_radius=2 if C.rayon else 0, fg_color=C.ACC if i <= self.etape else C.TRACK).grid(
                row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0 if i == 2 else 4))
        haut = boite(self.page)
        haut.pack(fill="x", pady=(0, 16))
        titre_page(haut, *titres[self.etape])
        bas = boite(self.page)
        bas.pack(side="bottom", fill="x", padx=(0, 24), pady=(16, 0))
        if self.etape:
            bouton(bas, T("Back", "Retour"), lambda: self._aller(-1), largeur=110, hauteur=40).pack(side="left")
        else:
            bouton(bas, T("Skip", "Passer"), terminer, "discret", 110, 40).pack(side="left")
        if self.etape == 2:
            bouton(bas, T("Let's play", "C'est parti"), terminer, "plein", 170, 40).pack(side="right")
        else:
            bouton(bas, T("Next", "Suivant"), lambda: self._aller(1), "plein", 170, 40).pack(side="right")
        self.zone = defilant(self.page)
        self.zone.pack(fill="both", expand=True)
        etapes[self.etape]()

    def _aller(self, d):
        self.app.etape_assistant += d
        self.app.construire()

    def _interrupteur(self, cle, nom, aide):
        c = carte(self.zone)
        c.pack(fill="x", padx=(0, 8), pady=(0, 8))
        c.columnconfigure(0, weight=1)
        m = 4 if C.filet else 18
        g = boite(c)
        g.grid(row=0, column=0, sticky="w", padx=m, pady=12)
        texte(g, nom, 15, True).pack(anchor="w")
        texte(g, aide, 13, couleur=C.MUTED, largeur=520).pack(anchor="w")
        v = tk.IntVar(value=int(cfg[cle]))
        ctk.CTkSwitch(c, text="", variable=v, width=46, command=lambda: self.app.reglage_change(cle, bool(v.get()))).grid(
            row=0, column=1, padx=(8, m - 8 if m > 8 else 0))

    def _bienvenue(self):
        haut = boite(self.zone)
        haut.pack(fill="x", padx=(0, 8), pady=(0, 12))
        segments(haut, ("English", "Français"), int(cfg["language"] == "fr"),
                 lambda i: self.app.reglage_change("language", ("en", "fr")[i]), 34).pack(side="left")
        segments(haut, (T("Dark", "Sombre"), T("Light", "Clair")), int(themes.est_clair(cfg["mode"])),
                 lambda i: self.app.reglage_change("mode", ("sombre", "clair")[i]), 34).pack(side="right")
        grille = boite(self.zone)
        grille.pack(fill="x", padx=(0, 8))
        for i, cle in enumerate(themes.CLES):
            grille.columnconfigure(i % 2, weight=1, uniform="t")
            poser_vignette(vignette(grille, cle, lambda c: self.app.reglage_change("theme", c)), i)

    def _comptage(self):
        self._interrupteur("count_keys", T("Keyboard", "Clavier"), T("Holding a key counts once.", "Une touche maintenue compte une fois."))
        self._interrupteur("count_clicks", T("Mouse clicks", "Clics de souris"), T("Side buttons included.", "Boutons latéraux compris."))
        self._interrupteur("count_scroll", T("Mouse wheel", "Molette"), T("Each notch is an action.", "Chaque cran est une action."))
        self._interrupteur("session_popup", T("Summary after each session", "Résumé après chaque partie"),
                           T("A small card with your average, peak and low.", "Une petite carte avec ta moyenne, ton peak et ton low."))

    def _demarrage(self):
        self._interrupteur("overlay_on_start", T("Overlay in game", "Overlay en jeu"),
                           T(f"Your APM on top of the game. {cfg['hk_toggle'].upper()} shows or hides it.",
                             f"Ton APM par-dessus le jeu. {cfg['hk_toggle'].upper()} l'affiche ou le masque."))
        self._interrupteur("autostart", T("Start with Windows", "Lancer avec Windows"),
                           T("Quietly, next to the clock.", "Discrètement, à côté de l'horloge."))
        self._interrupteur("check_updates", T("Check for updates", "Vérifier les mises à jour"),
                           T("Nothing installs without your OK.", "Rien ne s'installe sans ton accord."))

    def direct(self, e):
        pass

    def seconde(self, e):
        pass

    def detruire(self):
        self.page.destroy()
