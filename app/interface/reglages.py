"""Page « Réglages ». Une fonction par rubrique ; tout s'applique et s'enregistre immédiatement."""
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import colorchooser, filedialog

import customtkinter as ctk
from PIL import ImageTk

from detection import windows
from interface import apercus, decors, overlay, overlay_rendu, themes
from interface.commandes import Interrupteur, Nav, Segments
from interface.dialogues import dialogue
from interface.icones import fabrique
from interface.themes import C, police, titre
from interface.widgets import (LARGEUR, Groupe, Toile, boite, bouton, cliquable, confirmer, defilant, lien, texte,
                               titre_page)
from noyau import AUTEUR, NOM, URL_AUTEUR, URL_PROJET, VERSION, systeme
from noyau.chemins import DATA
from noyau.config import cfg
from noyau.entrees import ANNULER, EFFACER
from noyau.langue import T, nb_sessions
from noyau.stats import IGNORE, JEU

POLICES_OVERLAY = ("Consolas", "Segoe UI", "Segoe UI Semibold", "Bahnschrift", "Cascadia Mono", "Arial", "Verdana",
                   "Tahoma", "Trebuchet MS", "Courier New", "Lucida Console", "Impact", "Calibri")


def rubriques():
    return (("apparence", T("Appearance", "Apparence"), T("Theme, light or dark, language", "Thème, clair ou sombre, langue")),
            ("overlay", "Overlay", T("The counter on top of your games", "Le compteur par-dessus tes jeux")),
            ("comptage", T("Counting", "Comptage"), T("What counts as an action, and when", "Ce qui compte comme une action, et quand")),
            ("detection", T("Game detection", "Détection"), T("Only your games are counted, never your apps",
                                                              "Seuls tes jeux comptent, jamais tes applis")),
            ("sessions", T("Sessions", "Parties"), T("When a session starts and ends", "Quand une partie commence et se termine")),
            ("raccourcis", T("Hotkeys", "Raccourcis"), T("They work inside your games", "Ils marchent en pleine partie")),
            ("donnees", T("Data", "Données"), T("Your stats stay on this PC", "Tes stats restent sur ce PC")),
            ("maj", T("Updates", "Mises à jour"), T("New versions come from GitHub", "Les nouvelles versions viennent de GitHub")),
            ("application", "Application", T("Startup, window, about", "Démarrage, fenêtre, à propos")))


class Reglages:
    def __init__(self, parent, app, rubrique="apparence"):
        self.app = app
        self.page = boite(parent)
        self.page.columnconfigure(1, weight=1)
        self.page.rowconfigure(0, weight=1)
        cote = boite(self.page, width=176)
        cote.grid(row=0, column=0, sticky="nsw", padx=(0, 22))
        cote.pack_propagate(False)
        self.nav = Nav(cote, [(k, n, fabrique(k)) for k, n, _ in rubriques()], self.montrer, 176, taille=13, hauteur=36)
        self.nav.pack(anchor="nw")
        self.contenu = boite(self.page)
        self.contenu.grid(row=0, column=1, sticky="nsew")
        self.zone = None
        self.montrer(rubrique)

    def montrer(self, rubrique):
        self.rubrique = self.app.rubrique = rubrique
        self.apercu = self.statut_maj = self.b_maj = None
        self.touches = {}
        self.app.entrees.capture = None
        if self.zone:
            self.zone.destroy()
        self.zone = defilant(self.contenu)
        nom, desc = next((n, d) for k, n, d in rubriques() if k == rubrique)
        entete = boite(self.zone)
        entete.pack(fill="x", pady=(0, 16))
        titre_page(entete, nom, desc)
        getattr(self, "_" + rubrique)(self.zone)
        self.zone.pack(fill="both", expand=True)
        self.nav.montrer(rubrique)
        self._version = self.app.suivi.version

    def detruire(self):
        self.app.entrees.capture = None
        self.page.destroy()

    def direct(self, e):
        if self.apercu and self.apercu.winfo_exists() and e.apm != self._apm_apercu:
            self.apercu.redessiner()

    def seconde(self, e):
        if self.rubrique == "detection" and self.app.suivi.version != self._version:
            self.montrer("detection")

    # ---------- Contrôles liés à un réglage ----------
    def _change(self, cle, val):
        cfg[cle] = val
        self.app.reglage_change(cle)
        if self.apercu and self.apercu.winfo_exists():
            self.apercu.redessiner()
            if cle in ("color", "font", "bold", "outline_on", "outline_color"):
                for cv in self.formats:
                    cv.redessiner()

    def interrupteur(self, g, cle, label, aide=None, suite=None):
        def clic(v):
            self._change(cle, v)
            if suite:
                self.page.after(210, suite)  # laisse l'interrupteur finir son trajet

        g.ligne(label, Interrupteur(g.c, cfg[cle], clic), aide)

    def curseur(self, g, cle, label, a, b, pas, fmt, aide=None, facteur=1):
        """`facteur` : valeur affichée = valeur enregistrée / facteur (ex. secondes montrées en minutes)."""
        box = boite(g.c, width=LARGEUR, height=30)
        box.grid_propagate(False)
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        lbl = texte(box, fmt(cfg[cle] / facteur), 13, True, C.ACC_T, anchor="e", width=58)
        genre = type(cfg[cle])

        def bouge(x):
            x = round(x / pas) * pas
            lbl.configure(text=fmt(x))
            val = genre(round(x * facteur, 2)) if genre is float else int(round(x * facteur))
            if val != cfg[cle]:
                self._change(cle, val)

        s = ctk.CTkSlider(box, from_=a, to=b, number_of_steps=round((b - a) / pas), command=bouge)
        s.set(max(a, min(b, cfg[cle] / facteur)))
        s.grid(row=0, column=0, sticky="ew")
        lbl.grid(row=0, column=1, padx=(8, 0))
        g.ligne(label, box, aide)

    def choix(self, g, cle, label, options, aide=None, suite=None):
        """`options` : [(valeur, nom)…]"""
        vals = [v for v, _ in options]

        def clic(i):
            self._change(cle, vals[i])
            if suite:
                suite()

        actif = vals.index(cfg[cle]) if cfg[cle] in vals else 0
        g.ligne(label, Segments(g.c, [n for _, n in options], actif, clic), aide)

    def couleur(self, g, cle, label):
        b = bouton(g.c, cfg[cle].upper())

        def peindre():
            fond = cfg[cle]
            b.configure(text=fond.upper(), fg_color=fond, hover_color=fond, text_color=themes.contraste(fond))

        def choisir():
            c = colorchooser.askcolor(color=cfg[cle], parent=self.app.root)
            if c and c[1]:
                self._change(cle, c[1])
                peindre()

        b.configure(command=choisir)
        peindre()
        g.ligne(label, b)

    # ---------- Apparence ----------
    def _apparence(self, z):
        g = Groupe(z, T("Theme", "Thème"))
        grille = boite(g.c)
        for i in range(2):
            grille.columnconfigure(i, weight=1, uniform="t")
        for i, cle in enumerate(themes.CLES):
            apercus.poser_vignette(apercus.vignette_theme(grille, cle, lambda c: self._change("theme", c)), i)
        g.libre(grille)
        self.choix(g, "mode", T("Brightness", "Luminosité"), (("sombre", T("Dark", "Sombre")), ("clair", T("Light", "Clair")),
                                                             ("windows", "Windows")),
                   T("Windows: follows your system setting", "Windows : suit le réglage de ton système"))
        g = Groupe(z, T("Comfort", "Confort"))
        self.choix(g, "language", T("Language", "Langue"), (("en", "English"), ("fr", "Français")))
        self.interrupteur(g, "animations", T("Animations", "Animations"),
                          T("They stop while you play", "Elles s'arrêtent pendant que tu joues"), suite=self.app.construire)
        tailles = (90, 100, 110, 125)
        actuelle = min(tailles, key=lambda t: abs(t - cfg["scale"]))
        g.ligne(T("Interface size", "Taille de l'interface"),
                Segments(g.c, [f"{t} %" for t in tailles], tailles.index(actuelle), lambda i: self._change("scale", tailles[i])))

    # ---------- Overlay ----------
    def _overlay(self, z):
        g = Groupe(z, T("Format", "Format"))
        grille = boite(g.c)
        self.formats = []
        for i, f in enumerate(overlay_rendu.FORMATS):
            cv = apercus.vignette_format(grille, f, self._style_overlay, self._choisir_format)
            cv.grid(row=i // 3, column=(i * 2) if i < 3 else (i - 3) * 3, columnspan=2 if i < 3 else 3, sticky="ew", padx=4, pady=4)
            self.formats.append(cv)
        for i in range(6):  # trois en haut, deux en bas, sur la même largeur
            grille.columnconfigure(i, weight=1, uniform="f")
        g.libre(grille, (4, 14))

        g = Groupe(z, T("In your game", "Dans ton jeu"))
        self._apm_apercu = None
        self.apercu = Toile(g.c, self._dessiner_apercu, 168)
        g.libre(self.apercu, (4, 8))
        self.curseur(g, "size", T("Size", "Taille"), 8, 96, 1, lambda v: f"{int(v)}")
        self.curseur(g, "opacity", T("Opacity", "Opacité"), .1, 1, .05, lambda v: f"{round(v * 100)} %")
        self.interrupteur(g, "overlay_anim", T("Animations", "Animations"),
                          T("Subtle: digits slide, the gauge follows, a flash for a new record",
                            "Discrètes : les chiffres glissent, la jauge suit, un éclat pour un nouveau record"))
        v = tk.StringVar(value=cfg["suffix"])
        v.trace_add("write", lambda *_: self._change("suffix", v.get()[:12]))
        e = ctk.CTkEntry(g.c, textvariable=v, width=LARGEUR, height=32, corner_radius=C.bouton, border_width=1, font=police(13))
        g.ligne(T("Label", "Étiquette"), e, T("\"APM\" if empty", "« APM » si c'est vide"))

        g = Groupe(z, T("Colors and font", "Couleurs et police"))
        self.interrupteur(g, "overlay_theme", T("Match the theme", "Suivre le thème"),
                          T("Turn off to choose them yourself", "Désactive pour les choisir toi-même"),
                          suite=lambda: self.montrer("overlay"))
        if not cfg["overlay_theme"]:
            self.couleur(g, "color", T("Number", "Chiffre"))
            presentes = {f.lower() for f in tkfont.families()}
            liste = [f for f in POLICES_OVERLAY if f.lower() in presentes]
            if cfg["font"] not in liste:
                liste.insert(0, cfg["font"])
            combo = ctk.CTkComboBox(g.c, values=liste, width=LARGEUR, height=32, corner_radius=C.bouton, border_width=1,
                                    font=police(13), dropdown_font=police(13), command=lambda f: self._change("font", f))
            combo.set(cfg["font"])
            combo.bind("<Return>", lambda e: self._change("font", combo.get()))
            g.ligne(T("Font", "Police"), combo, T("Or type a name, then Enter", "Ou tape un nom, puis Entrée"))
            self.interrupteur(g, "bold", T("Bold", "Gras"))
        self.interrupteur(g, "outline_on", T("Outline", "Contour"), T("For the Number and Trace formats", "Pour les formats Chiffre et Tracé"),
                          suite=lambda: self.montrer("overlay"))
        if cfg["outline_on"]:
            self.couleur(g, "outline_color", T("Outline color", "Couleur du contour"))

        g = Groupe(z, T("Position", "Position"))
        coins = boite(g.c)
        for i, (coin, fl) in enumerate(zip(overlay.COINS, "↖↑↗↙↓↘")):
            bouton(coins, fl, lambda c=coin: self.app.overlay.placer(c), largeur=46, hauteur=30).grid(
                row=i // 3, column=i % 3, padx=(6, 0), pady=(0 if i < 3 else 6, 0))
        g.ligne(T("Move to", "Placer"), coins, T("Or unlock the overlay and drag it", "Ou déverrouille l'overlay et glisse-le"))
        self.choix(g, "overlay_when", T("Show it", "L'afficher"), (("jeu", T("In game", "En jeu")), ("toujours", T("Always", "Toujours"))),
                   T("In game: it hides on the desktop", "En jeu : il se cache sur le bureau"))
        self.interrupteur(g, "overlay_on_start", T("Shown on startup", "Visible au démarrage"))
        self.interrupteur(g, "start_locked", T("Locked on startup", "Verrouillé au démarrage"),
                          T("Locked, clicks go through it", "Verrouillé, les clics le traversent"))

    def _style_overlay(self, format_, taille):
        return overlay.style_actuel(cfg, 1, format_, taille)

    def _choisir_format(self, format_):
        if format_ != cfg["overlay_style"]:
            self._change("overlay_style", format_)
            for cv in self.formats:
                cv.redessiner()

    def _dessiner_apercu(self, cv, w, h, s):
        """Moitié jour, moitié nuit, à la vraie taille : on voit tout de suite si c'est lisible partout."""
        e = self.app.etat
        self._apm_apercu = e.apm
        im = apercus.scene(w, h, False).copy()
        im.paste(apercus.scene(w, h, True).crop((w // 2, 0, w, h)), (w // 2, 0))
        st = self._style_overlay(cfg["overlay_style"], min(66 * s, max(8, cfg["size"] * self.app.overlay.ppp)).__round__())
        exemple = apercus.etat_exemple(e.apm if e.actif else 214)
        exemple.suffixe = cfg["suffix"]
        dessus = overlay_rendu.dessiner(exemple, st)
        a = cfg["opacity"]
        dessus.putalpha(dessus.getchannel("A").point(lambda v: int(v * a)))
        for cx in (w * .25, w * .75):
            apercus.poser(im, dessus, cx, h / 2)
        im = decors.arrondir(im, int(min(C.rayon, 12) * s), C.PANEL, C.BORDER, round(s))
        self._image_apercu = ImageTk.PhotoImage(im)
        cv.create_image(0, 0, anchor="nw", image=self._image_apercu)

    # ---------- Comptage ----------
    def _comptage(self, z):
        g = Groupe(z, T("What counts", "Ce qui compte"))
        self.interrupteur(g, "count_keys", T("Keyboard keys", "Touches du clavier"),
                          T("Holding a key counts once", "Une touche maintenue compte une fois"))
        self.interrupteur(g, "count_clicks", T("Mouse clicks", "Clics de souris"),
                          T("Side buttons included", "Boutons latéraux compris"))
        self.interrupteur(g, "count_scroll", T("Mouse wheel", "Molette"), T("Each notch is an action", "Chaque cran est une action"))
        self.interrupteur(g, "ignore_injected", T("Ignore macros", "Ignorer les macros"),
                          T("Only real presses count, not those sent by software",
                            "Seuls tes vrais appuis comptent, pas ceux envoyés par un logiciel"))
        g = Groupe(z, T("When", "Quand"))
        self.interrupteur(g, "count_only_games", T("Only in game", "Seulement en jeu"),
                          T("On the desktop, the number freezes", "Sur le bureau, le chiffre se fige"))
        self.curseur(g, "afk_delay", T("AFK after", "AFK après"), 3, 60, 1, lambda v: f"{int(v)} s",
                     T("No input: counting pauses, then resumes where it was",
                       "Sans action : le comptage se met en pause, puis reprend où il en était"))
        g = Groupe(z, T("Live number", "Chiffre en direct"))
        self.curseur(g, "window", T("Measured over", "Mesuré sur"), 5, 180, 5, lambda v: f"{int(v)} s",
                     T("Short reacts faster, long is steadier", "Court réagit plus vite, long est plus stable"))
        self.curseur(g, "refresh", T("Updated every", "Mis à jour toutes les"), 20, 500, 10, lambda v: f"{int(v)} ms")

    # ---------- Détection ----------
    def _detection(self, z):
        s = self.app.suivi
        g = Groupe(z, T("Automatic", "Automatique"))
        self.interrupteur(g, "track_apps", T("Detect my games", "Détecter mes jeux"),
                          T("Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA and more", "Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA et les autres"))
        self.interrupteur(g, "ask_unknown", T("Ask when unsure", "Demander en cas de doute"),
                          T("For an unknown program that stays in full screen", "Pour un programme inconnu qui reste en plein écran"))
        self.choix(g, "screens", T("Screens", "Écrans"), (("principal", T("Main", "Principal")), ("tous", T("All", "Tous"))),
                   T("Where a game has to be to count", "Où un jeu doit être pour compter"))

        g = Groupe(z, T("Added by you", "Ajoutés par toi"),
                   T("A game isn't recognized? Open it, then pick it here.", "Un jeu n'est pas reconnu ? Ouvre-le, puis choisis-le ici."))
        g.libre(bouton(g.c, T("Add a game that's open", "Ajouter un jeu ouvert"), self._ajouter_jeu, "plein", hauteur=36), (4, 12))
        for exe, a in sorted(self.app.stats.de_categorie(JEU), key=lambda x: x[1]["name"].lower()):
            if a["choix"]:
                self._programme(g, exe, a, T("Undo", "Annuler"), lambda e=exe: s.redetecter(e))

        ignores = sorted(((e, a) for e, a in self.app.stats.de_categorie(IGNORE)), key=lambda x: x[1]["name"].lower())
        g = Groupe(z, T("Ignored", "Ignorés"),
                   T("Screenshot tools, browsers, launchers, Discord and hundreds of other apps are ignored without being "
                     "listed. Here are the ones you had before, or chose yourself.",
                     "Les outils de capture, navigateurs, lanceurs, Discord et des centaines d'autres applis sont ignorés "
                     "sans être listés. Voici ceux que tu avais avant, ou que tu as choisis.")
                   if ignores else T("Screenshot tools, browsers, launchers, Discord and hundreds of other apps are already ignored.",
                                     "Les outils de capture, navigateurs, lanceurs, Discord et des centaines d'autres applis sont "
                                     "déjà ignorés."))
        for exe, a in ignores:
            self._programme(g, exe, a, T("It's a game", "C'est un jeu"), lambda e=exe: s.choisir(e, True))
        boite(g.c, height=6).grid(row=g.r, column=0)

    def _programme(self, g, exe, a, action, commande):
        n = len(a["sessions"])
        g.ligne(a["name"], bouton(g.c, action, commande, largeur=120, hauteur=30),
                exe + (f", {nb_sessions(n)}" if n else ""))

    def _ajouter_jeu(self):
        ouvertes = [f for f in windows.fenetres_ouvertes() if not self.app.suivi.detecteur.classer(f).jeu]
        ouvertes.sort(key=lambda f: (not f.plein_ecran, f.titre.lower()))

        def remplir(cadre, w):
            if not ouvertes:
                texte(cadre, T("Nothing else is open. Launch your game in a window or minimize it, then come back.",
                               "Rien d'autre n'est ouvert. Lance ton jeu, réduis-le, puis reviens ici."), 13,
                      couleur=C.MUTED, largeur=420).pack(anchor="w", pady=(14, 0))
                return
            zone = ctk.CTkScrollableFrame(cadre, fg_color=C.BG, corner_radius=C.bouton, height=min(300, 52 * len(ouvertes)))
            zone.pack(fill="x", pady=(14, 0))

            def ajouter(f):
                w.destroy()
                self.app.suivi.choisir(f.exe, True, f.chemin, windows.nom_programme(f.chemin, f.exe))
                self.app.annoncer(T(f"{self.app.stats.nom(f.exe)} is now a game", f"{self.app.stats.nom(f.exe)} est maintenant un jeu"))

            for f in ouvertes:
                r = ctk.CTkFrame(zone, fg_color=C.PANEL, corner_radius=C.bouton)
                r.pack(fill="x", pady=2)
                texte(r, f.titre[:52], 13, True).pack(anchor="w", padx=12, pady=(6, 0))
                texte(r, f.exe, 12, couleur=C.MUTED).pack(anchor="w", padx=12, pady=(0, 6))
                cliquable(r, lambda f=f: ajouter(f), r)

        dialogue(self.app.root, T("Which one is your game?", "Lequel est ton jeu ?"), remplir=remplir,
                 boutons=[(T("Cancel", "Annuler"), None, False)])

    # ---------- Parties ----------
    def _sessions(self, z):
        g = Groupe(z, T("Recording", "Enregistrement"))
        self.curseur(g, "session_gap", T("Ends after a break of", "Finie après une absence de"), 1, 30, 1, lambda v: f"{int(v)} min",
                     T("Come back sooner and it continues", "Si tu reviens avant, elle continue"))
        self.curseur(g, "min_session", T("Shortest one kept", "Durée minimum"), .5, 10, .5,
                     lambda v: f"{v:g} min", T("Shorter sessions are forgotten", "Les parties plus courtes sont oubliées"), facteur=60)
        g = Groupe(z, T("Summary", "Résumé"))
        self.interrupteur(g, "session_popup", T("Show a card when it ends", "Afficher une carte à la fin"),
                          T("Average, peak and low, bottom right", "Moyenne, peak et low, en bas à droite"))
        self.curseur(g, "popup_secs", T("It stays for", "Elle reste"), 3, 60, 1, lambda v: f"{int(v)} s")
        exemple = {"duration": 2580, "actions": 9130, "avg": 212, "peak": 291, "low": 148}
        g.ligne(T("See what it looks like", "Voir à quoi elle ressemble"),
                bouton(g.c, T("Show an example", "Afficher un exemple"),
                       lambda: self.app.carte_fin(T("Example", "Exemple"), exemple)))

    # ---------- Raccourcis ----------
    def _raccourcis(self, z):
        g = Groupe(z, T("Keys", "Touches"), T("Click a key to change it. Esc cancels, Delete removes it. They don't count as actions.",
                                             "Clique sur une touche pour la changer. Échap annule, Suppr l'enlève. Elles ne comptent "
                                             "pas comme des actions."))
        for cle, label, aide in (
                ("hk_lock", T("Lock or unlock the overlay", "Verrouiller ou déverrouiller l'overlay"), None),
                ("hk_toggle", T("Show or hide the overlay", "Afficher ou masquer l'overlay"), None),
                ("hk_pause", T("Pause counting", "Mettre le comptage en pause"), None),
                ("hk_game", T("This is a game, or not", "C'est un jeu, ou pas"),
                 T("Switches the program in front of you", "Bascule le programme que tu as devant toi"))):
            b = bouton(g.c, "", lambda c=cle: self._capturer(c))
            self.touches[cle] = b
            self._ecrire_touche(cle)
            g.ligne(label, b, aide)

    def _ecrire_touche(self, cle):
        self.touches[cle].configure(text=cfg[cle].replace("_", " ").upper() or T("None", "Aucune"),
                                    text_color=C.TXT if cfg[cle] else C.MUTED)

    def _capturer(self, cle):
        for autre in self.touches:
            self._ecrire_touche(autre)
        self.app.entrees.capture = cle
        self.touches[cle].configure(text=T("Press a key…", "Appuie sur une touche…"), text_color=C.ACC_T)

    def touche_capturee(self, cle, nom):
        if nom in EFFACER:
            cfg[cle] = ""
        elif nom != ANNULER:
            for autre in ("hk_lock", "hk_toggle", "hk_pause", "hk_game"):  # une touche, une action
                if autre != cle and cfg[autre] == nom:
                    cfg[autre] = ""
            cfg[cle] = nom
        self.app.enregistrer_bientot()
        for c in self.touches:
            if self.touches[c].winfo_exists():
                self._ecrire_touche(c)

    # ---------- Données ----------
    def _donnees(self, z):
        g = Groupe(z, T("Your stats", "Tes stats"))
        n = sum(len(a["sessions"]) for _, a in self.app.stats.de_categorie(JEU))
        g.ligne(T("Export to a spreadsheet", "Exporter vers un tableur"),
                bouton(g.c, T("Export (CSV)", "Exporter (CSV)"), self._exporter),
                T(f"{nb_sessions(n)}, opens in Excel", f"{nb_sessions(n)}, s'ouvre dans Excel"))
        g.ligne(T("Files", "Fichiers"), bouton(g.c, T("Open the folder", "Ouvrir le dossier"), lambda: systeme.ouvrir_dossier(DATA)),
                T("Settings, stats and their daily backup", "Réglages, stats et leur copie de secours du jour"))
        g = Groupe(z, T("Start over", "Repartir de zéro"))
        b = bouton(g.c, T("Reset settings", "Réinitialiser"), genre="danger")
        confirmer(b, self._reinitialiser)
        g.ligne(T("Default settings", "Réglages par défaut"), b, T("Your stats, theme and language are kept",
                                                                  "Tes stats, ton thème et ta langue sont gardés"))
        b = bouton(g.c, T("Delete all stats", "Tout supprimer"), genre="danger")
        confirmer(b, self._tout_supprimer)
        g.ligne(T("All your stats", "Toutes tes stats"), b, T("Every game, for good", "Tous les jeux, définitivement"))

    def _exporter(self):
        chemin = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                              initialfile=f"lightAPM {time.strftime('%Y-%m-%d')}.csv")
        if chemin:
            try:
                self.app.stats.exporter_csv(chemin)
                self.app.annoncer(T("Stats exported", "Stats exportées"))
            except OSError as e:
                self.app.annoncer(T(f"Couldn't write the file: {e.strerror}", f"Impossible d'écrire le fichier : {e.strerror}"))

    def _reinitialiser(self):
        cfg.reinitialiser()
        self.app.reglage_change("scale")

    def _tout_supprimer(self):
        for exe, a in list(self.app.stats.apps.items()):
            if a["cat"] != IGNORE:
                self.app.suivi.supprimer(exe)
        self.montrer("donnees")

    # ---------- Mises à jour ----------
    def _maj(self, z):
        g = Groupe(z, T("Your version", "Ta version"))
        self.b_maj = bouton(g.c, "", self._clic_maj, "plein", LARGEUR + 20, 38)
        self.statut_maj = g.ligne(f"{NOM} {VERSION}", self.b_maj, "")
        g.ligne(T("What's new in this version", "Les nouveautés de cette version"), bouton(g.c, T("Read", "Lire"), self.app.quoi_de_neuf))
        g = Groupe(z, T("Automatic", "Automatique"))
        self.interrupteur(g, "check_updates", T("Tell me about new versions", "Me prévenir des nouvelles versions"),
                          T("On startup, then every 4 hours. Never in the middle of a game, and nothing installs without your OK.",
                            "Au démarrage, puis toutes les 4 heures. Jamais en pleine partie, et rien ne s'installe sans ton accord."))
        self.actualiser_maj()

    def _clic_maj(self):
        if self.app.maj.dispo:
            self.app.proposer_maj()
        else:
            self.app.maj.chercher(manuel=True)
            self.actualiser_maj()

    def actualiser_maj(self):
        """Le bouton cherche, puis devient « Mettre à jour » quand il y a quelque chose."""
        maj = self.app.maj
        if self.b_maj and self.b_maj.winfo_exists():
            self.statut_maj.configure(text=maj.statut)
            self.b_maj.configure(text=titre(T("Update now", "Mettre à jour") if maj.dispo else
                                            T("Check for updates", "Rechercher des mises à jour")),
                                 state="disabled" if maj.etat in ("cherche", "installe") else "normal")

    # ---------- Application ----------
    def _application(self, z):
        g = Groupe(z, T("Startup", "Démarrage"))
        self.interrupteur(g, "autostart", T("Start with Windows", "Lancer avec Windows"), T("No administrator rights needed", "Sans droits administrateur"))
        self.interrupteur(g, "start_minimized", T("Then stay minimized", "Et rester réduit"), T("Next to the clock", "À côté de l'horloge"))
        g = Groupe(z, T("Window", "Fenêtre"))
        self.interrupteur(g, "tray_on_minimize", T("Minimize next to the clock", "Réduire à côté de l'horloge"),
                          T("Otherwise, to the taskbar", "Sinon, dans la barre des tâches"))
        self.interrupteur(g, "close_to_tray", T("Closing only minimizes", "Fermer ne fait que réduire"),
                          T("Quit from the icon next to the clock", "Quitte alors depuis l'icône à côté de l'horloge"))
        g = Groupe(z, T("About", "À propos"))
        g.ligne(T("Setup assistant", "Assistant de départ"), bouton(g.c, T("Run it again", "Relancer"), self.app.relancer_assistant))
        pied = boite(g.c)
        texte(pied, f"{NOM} © {max(2026, time.localtime().tm_year)} {AUTEUR}", 13, True).pack(side="left")
        lien(pied, T("Source code", "Code source"), URL_PROJET, 13, C.ACC_T).pack(side="right", padx=(18, 0))
        lien(pied, f"github.com/{AUTEUR}", URL_AUTEUR, 13, C.ACC_T).pack(side="right")
        g.libre(pied, (10, 16))
