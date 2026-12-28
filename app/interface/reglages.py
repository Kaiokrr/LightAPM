"""Page « Réglages ». Une fonction par rubrique ; tout s'applique et s'enregistre immédiatement."""
import time
import tkinter.font as tkfont
from functools import lru_cache
from tkinter import colorchooser, filedialog

from detection import windows
from interface import apercus, decors, overlay, overlay_rendu, themes
from interface.dialogues import dialogue
from interface.elements import (LARGEUR, Bloc, Bouton, Champ, Curseur, Dessin, Flux, Groupe, Interrupteur, Ligne2, Liste, Nav, Segments,
                                Texte, confirmer, px)
from interface.page import Page
from interface.scene import Zone
from interface.themes import C
from noyau import AUTEUR, NOM, URL_AUTEUR, URL_PROJET, VERSION, systeme
from noyau.chemins import DATA
from noyau.config import cfg
from noyau.entrees import ANNULER, EFFACER
from noyau.langue import T, nb_sessions
from noyau.stats import IGNORE, JEU

POLICES_OVERLAY = ("Consolas", "Segoe UI", "Segoe UI Semibold", "Bahnschrift", "Cascadia Mono", "Arial", "Verdana",
                   "Tahoma", "Trebuchet MS", "Courier New", "Lucida Console", "Impact", "Calibri")


@lru_cache(maxsize=1)
def polices_presentes():
    presentes = {f.lower() for f in tkfont.families()}
    return [f for f in POLICES_OVERLAY if f.lower() in presentes]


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


class Reglages(Page):
    def __init__(self, app, rubrique=None):
        super().__init__(app)
        self.rubrique, self.apercu, self.formats, self.touches = rubrique or app.rubrique, None, [], {}
        self.cote = Zone(app.scene, C.BG)
        self.nav = Nav([(k, n, k) for k, n, _ in rubriques()], self.rubrique, self.choisir, 176, taille=13, hauteur=36)

    @property
    def zones(self):
        return [self.cote, self.zone]

    def placer(self, x, y, w, h, anime=False):
        self.cote.placer(x, y, self.nav.w, h)
        if not self.cote.elements:
            self.cote.ajouter(self.nav, 0, px(24))
        ecart = self.nav.w + px(22)
        self._placer_zone(x + ecart, y, w - ecart, h, anime)

    def composer(self, anime=False):
        self.apercu, self.formats, self.touches = None, [], {}
        self._version = self.app.suivi.version
        self.zone.vider()
        f = Flux(self.zone, 0, px(24), self.largeur)
        nom, desc = next((n, d) for k, n, d in rubriques() if k == self.rubrique)
        f.titre_page(nom, desc)
        getattr(self, "_" + self.rubrique)(f)
        self.zone.finir(px(8))

    def choisir(self, rubrique):
        """Clic sur une rubrique : elle s'affiche à l'image suivante."""
        if rubrique == self.rubrique:
            return
        self.nav.montrer(rubrique)
        self.app.passer(lambda: self._montrer(rubrique), self.zone.rect)

    def _montrer(self, rubrique):
        self.rubrique = self.app.rubrique = rubrique
        self.app.entrees.capture = None
        self.composer()
        self.remonter()

    def revenir(self):
        """La page revient à l'écran."""
        if self.rubrique != self.app.rubrique:
            self.nav.pos = float(self.nav.cles.index(self.app.rubrique))
            self.nav.changer()
        self._montrer(self.app.rubrique)

    def cacher(self):
        self.app.entrees.capture = None

    def direct(self, e):
        if self.apercu and e.apm != self._apm_apercu:
            self.apercu.changer()

    def seconde(self, e):
        if self.rubrique == "detection" and self.app.suivi.version != self._version:
            self.recomposer()

    # ---------- Contrôles liés à un réglage ----------
    def _change(self, cle, val):
        cfg[cle] = val
        self.app.reglage_change(cle)
        if self.apercu:
            self.apercu.changer()
            if cle in ("color", "font", "bold", "outline_on", "outline_color"):
                for v in self.formats:
                    v.changer()

    def _bientot(self, action):
        """Laisse l'interrupteur finir son trajet avant de refaire la page."""
        rubrique = self.rubrique
        self.scene.after(200, lambda: self.rubrique == rubrique and self.zone.visible and action())

    def interrupteur(self, g, cle, label, aide=None, suite=None):
        g.ligne(label, Interrupteur(cfg[cle], lambda v: (self._change(cle, v), suite and self._bientot(suite))), aide)

    def curseur(self, g, cle, label, a, b, pas, fmt, aide=None, facteur=1):
        """`facteur` : valeur affichée = valeur enregistrée / facteur (ex. secondes montrées en minutes)."""
        genre = type(cfg[cle])

        def bouge(x):
            val = genre(round(x * facteur, 2)) if genre is float else int(round(x * facteur))
            if val != cfg[cle]:
                self._change(cle, val)

        g.ligne(label, Curseur(cfg[cle] / facteur, a, b, pas, fmt, bouge), aide)

    def choix(self, g, cle, label, options, aide=None):
        """`options` : [(valeur, nom)…]"""
        vals = [v for v, _ in options]
        g.ligne(label, Segments([n for _, n in options], vals.index(cfg[cle]) if cfg[cle] in vals else 0, lambda i: self._change(cle, vals[i])), aide)

    def couleur(self, g, cle, label):
        def teinte():
            return dict(contenu=cfg[cle].upper(), plein=cfg[cle], vif=cfg[cle], encre=themes.contraste(cfg[cle]))

        def choisir():
            c = colorchooser.askcolor(color=cfg[cle], parent=self.app.root)
            if c and c[1]:
                self._change(cle, c[1])
                b.regler(**teinte())

        b = Bouton("", choisir)
        b.regler(**teinte())
        g.ligne(label, b)

    # ---------- Apparence ----------
    def _apparence(self, f):
        with Groupe(f, T("Theme", "Thème")) as g:
            g.libre(Bloc(apercus.vignettes_themes(g.l, C.PANEL, lambda c: self._change("theme", c))))
            self.choix(g, "mode", T("Brightness", "Luminosité"), (("sombre", T("Dark", "Sombre")), ("clair", T("Light", "Clair")),
                                                                 ("windows", "Windows")),
                       T("Windows: follows your system setting", "Windows : suit le réglage de ton système"))
        with Groupe(f, T("Comfort", "Confort")) as g:
            self.choix(g, "language", T("Language", "Langue"), (("en", "English"), ("fr", "Français")))
            self.interrupteur(g, "animations", T("Animations", "Animations"),
                              T("They stop while you play", "Elles s'arrêtent pendant que tu joues"), suite=self.recomposer)
            tailles = (90, 100, 110, 125)
            actuelle = min(tailles, key=lambda t: abs(t - cfg["scale"]))
            g.ligne(T("Interface size", "Taille de l'interface"),
                    Segments([f"{t} %" for t in tailles], tailles.index(actuelle), lambda i: self._change("scale", tailles[i])))

    # ---------- Overlay ----------
    def _overlay(self, f):
        with Groupe(f, T("Format", "Format")) as g:
            e, places = px(8), []  # trois en haut, deux en bas, sur la même largeur
            for i, nom in enumerate(overlay_rendu.FORMATS):
                n, col = (3, i) if i < 3 else (2, i - 3)
                l = (g.l - (n - 1) * e) / n
                v = apercus.vignette_format(int(l), nom, self._style_overlay, self._choisir_format)
                places.append((v, int(col * (l + e)), (i >= 3) * (v.h + e)))
                self.formats.append(v)
            g.libre(Bloc(places), 4, 14)

        with Groupe(f, T("In your game", "Dans ton jeu")) as g:
            self._apm_apercu = None
            self.apercu = g.libre(Dessin(g.l, px(168), self._dessiner_apercu, C.PANEL, 1), 4, 8)
            self.curseur(g, "size", T("Size", "Taille"), 8, 96, 1, lambda v: f"{int(v)}")
            self.curseur(g, "opacity", T("Opacity", "Opacité"), .1, 1, .05, lambda v: f"{round(v * 100)} %")
            self.interrupteur(g, "overlay_anim", T("Animations", "Animations"),
                              T("Subtle: digits slide, the gauge follows, a flash for a new record",
                                "Discrètes : les chiffres glissent, la jauge suit, un éclat pour un nouveau record"))
            g.ligne(T("Label", "Étiquette"), Champ(cfg["suffix"], lambda t: self._change("suffix", t), maxi=12, vide="APM"), T("\"APM\" if empty", "« APM » si c'est vide"))

        with Groupe(f, T("Colors and font", "Couleurs et police")) as g:
            self.interrupteur(g, "overlay_theme", T("Match the theme", "Suivre le thème"),
                              T("Turn off to choose them yourself", "Désactive pour les choisir toi-même"),
                              suite=self.recomposer)
            if not cfg["overlay_theme"]:
                self.couleur(g, "color", T("Number", "Chiffre"))
                liste = polices_presentes()
                g.ligne(T("Font", "Police"), Liste(cfg["font"], liste if cfg["font"] in liste else [cfg["font"], *liste], lambda f: self._change("font", f)),
                        T("Or type a name, then Enter", "Ou tape un nom, puis Entrée"))
                self.interrupteur(g, "bold", T("Bold", "Gras"))
            self.interrupteur(g, "outline_on", T("Outline", "Contour"), T("For the Number and Trace formats", "Pour les formats Chiffre et Tracé"),
                              suite=self.recomposer)
            if cfg["outline_on"]:
                self.couleur(g, "outline_color", T("Outline color", "Couleur du contour"))

        with Groupe(f, T("Position", "Position")) as g:
            coins = [(Bouton("", lambda c=coin: self.app.overlay.placer(c), largeur=46, hauteur=30, icone=("vers_" + coin, C.TXT, 14)),
                      px(52) * (i % 3), px(36) * (i // 3)) for i, coin in enumerate(overlay.COINS)]
            g.ligne(T("Move to", "Placer"), Bloc(coins), T("Or unlock the overlay and drag it", "Ou déverrouille l'overlay et glisse-le"))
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
            for v in self.formats:
                v.changer()

    def _dessiner_apercu(self, p, w, h, s):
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
        return decors.arrondir(im, int(min(C.rayon, 12) * s), C.PANEL, C.BORDER, round(s))

    # ---------- Comptage ----------
    def _comptage(self, f):
        with Groupe(f, T("What counts", "Ce qui compte")) as g:
            self.interrupteur(g, "count_keys", T("Keyboard keys", "Touches du clavier"),
                              T("Holding a key counts once", "Une touche maintenue compte une fois"))
            self.interrupteur(g, "count_clicks", T("Mouse clicks", "Clics de souris"),
                              T("Side buttons included", "Boutons latéraux compris"))
            self.interrupteur(g, "count_scroll", T("Mouse wheel", "Molette"), T("Each notch is an action", "Chaque cran est une action"))
            self.interrupteur(g, "ignore_injected", T("Ignore macros", "Ignorer les macros"),
                              T("Only real presses count, not those sent by software",
                                "Seuls tes vrais appuis comptent, pas ceux envoyés par un logiciel"))
        with Groupe(f, T("When", "Quand")) as g:
            self.interrupteur(g, "count_only_games", T("Only in game", "Seulement en jeu"),
                              T("On the desktop, the number freezes", "Sur le bureau, le chiffre se fige"))
            self.curseur(g, "afk_delay", T("AFK after", "AFK après"), 3, 60, 1, lambda v: f"{int(v)} s",
                         T("No input: counting pauses, then resumes where it was",
                           "Sans action : le comptage se met en pause, puis reprend où il en était"))
        with Groupe(f, T("Live number", "Chiffre en direct")) as g:
            self.curseur(g, "window", T("Measured over", "Mesuré sur"), 5, 180, 5, lambda v: f"{int(v)} s",
                         T("Short reacts faster, long is steadier", "Court réagit plus vite, long est plus stable"))
            self.curseur(g, "refresh", T("Updated every", "Mis à jour toutes les"), 20, 500, 10, lambda v: f"{int(v)} ms")

    # ---------- Détection ----------
    def _detection(self, f):
        s = self.app.suivi
        with Groupe(f, T("Automatic", "Automatique")) as g:
            self.interrupteur(g, "track_apps", T("Detect my games", "Détecter mes jeux"),
                              T("Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA and more", "Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA et les autres"))
            self.interrupteur(g, "ask_unknown", T("Ask when unsure", "Demander en cas de doute"),
                              T("For an unknown program that stays in full screen", "Pour un programme inconnu qui reste en plein écran"))
            self.choix(g, "screens", T("Screens", "Écrans"), (("principal", T("Main", "Principal")), ("tous", T("All", "Tous"))),
                       T("Where a game has to be to count", "Où un jeu doit être pour compter"))

        with Groupe(f, T("Added by you", "Ajoutés par toi"),
                   T("A game isn't recognized? Open it, then pick it here.", "Un jeu n'est pas reconnu ? Ouvre-le, puis choisis-le ici.")) as g:
            g.libre(Bouton(T("Add a game that's open", "Ajouter un jeu ouvert"), self._ajouter_jeu, "plein", hauteur=36), 4, 12)
            for exe, a in sorted(self.app.stats.de_categorie(JEU), key=lambda x: x[1]["name"].lower()):
                if a["choix"]:
                    self._programme(g, exe, a, T("Undo", "Annuler"), lambda e=exe: (s.redetecter(e), self.recomposer()))

        ignores = sorted(((e, a) for e, a in self.app.stats.de_categorie(IGNORE)), key=lambda x: x[1]["name"].lower())
        with Groupe(f, T("Ignored", "Ignorés"),
                   T("Screenshot tools, browsers, launchers, Discord and hundreds of other apps are ignored without being "
                     "listed. Here are the ones you had before, or chose yourself.",
                     "Les outils de capture, navigateurs, lanceurs, Discord et des centaines d'autres applis sont ignorés "
                     "sans être listés. Voici ceux que tu avais avant, ou que tu as choisis.")
                   if ignores else T("Screenshot tools, browsers, launchers, Discord and hundreds of other apps are already ignored.",
                                     "Les outils de capture, navigateurs, lanceurs, Discord et des centaines d'autres applis sont "
                                     "déjà ignorés.")) as g:
            for exe, a in ignores:
                self._programme(g, exe, a, T("It's a game", "C'est un jeu"), lambda e=exe: (s.choisir(e, True), self.recomposer()))

    def _programme(self, g, exe, a, action, commande):
        n = len(a["sessions"])
        g.ligne(a["name"], Bouton(action, commande, largeur=120, hauteur=30),
                exe + (f", {nb_sessions(n)}" if n else ""))

    def _ajouter_jeu(self):
        ouvertes = [f for f in windows.fenetres_ouvertes() if not self.app.suivi.detecteur.classer(f).jeu]
        ouvertes.sort(key=lambda f: (not f.plein_ecran, f.titre.lower()))

        def ajouter(w, f):
            w.destroy()
            self.app.suivi.choisir(f.exe, True, f.chemin, windows.nom_programme(f.chemin, f.exe))
            self.recomposer()
            self.app.annoncer(T(f"{self.app.stats.nom(f.exe)} is now a game", f"{self.app.stats.nom(f.exe)} est maintenant un jeu"))

        def remplir(f, w):
            if not ouvertes:
                f.bas(Texte(T("Nothing else is open. Launch your game in a window or minimize it, then come back.",
                              "Rien d'autre n'est ouvert. Lance ton jeu, réduis-le, puis reviens ici."), 13, couleur=C.MUTED, largeur=420), 14)
                return
            z, haut = Zone(w.scene, C.PANEL, defile=True), px(54)
            f.y += px(14)
            z.placer(f.x, f.y, f.w + px(14), min(px(324), haut * len(ouvertes)))
            for i, o in enumerate(ouvertes):
                z.ajouter(Ligne2(f.w, haut - px(4), o.titre, o.exe, lambda o=o: ajouter(w, o)), 0, i * haut)
            z.finir()
            w.zones.append(z)
            f.y += z.rect[3] - z.rect[1]

        dialogue(self.app.root, T("Which one is your game?", "Lequel est ton jeu ?"), remplir=remplir,
                 boutons=[(T("Cancel", "Annuler"), None, False)])

    # ---------- Parties ----------
    def _sessions(self, f):
        with Groupe(f, T("Recording", "Enregistrement")) as g:
            self.curseur(g, "session_gap", T("Ends after a break of", "Finie après une absence de"), 1, 30, 1, lambda v: f"{int(v)} min",
                         T("Come back sooner and it continues", "Si tu reviens avant, elle continue"))
            self.curseur(g, "min_session", T("Shortest one kept", "Durée minimum"), .5, 10, .5,
                         lambda v: f"{v:g} min", T("Shorter sessions are forgotten", "Les parties plus courtes sont oubliées"), facteur=60)
        with Groupe(f, T("Summary", "Résumé")) as g:
            self.interrupteur(g, "session_popup", T("Show a card when it ends", "Afficher une carte à la fin"),
                              T("Average, peak and low, bottom right", "Moyenne, peak et low, en bas à droite"))
            self.curseur(g, "popup_secs", T("It stays for", "Elle reste"), 3, 60, 1, lambda v: f"{int(v)} s")
            exemple = {"duration": 2580, "actions": 9130, "avg": 212, "peak": 291, "low": 148}
            g.ligne(T("See what it looks like", "Voir à quoi elle ressemble"),
                    Bouton(T("Show an example", "Afficher un exemple"), lambda: self.app.carte_fin(T("Example", "Exemple"), exemple)))

    # ---------- Raccourcis ----------
    def _raccourcis(self, f):
        with Groupe(f, T("Keys", "Touches"), T("Click a key to change it. Esc cancels, Delete removes it. They don't count as actions.",
                                             "Clique sur une touche pour la changer. Échap annule, Suppr l'enlève. Elles ne comptent "
                                             "pas comme des actions.")) as g:
            for cle, label, aide in (
                    ("hk_lock", T("Lock or unlock the overlay", "Verrouiller ou déverrouiller l'overlay"), None),
                    ("hk_toggle", T("Show or hide the overlay", "Afficher ou masquer l'overlay"), None),
                    ("hk_pause", T("Pause counting", "Mettre le comptage en pause"), None),
                    ("hk_game", T("This is a game, or not", "C'est un jeu, ou pas"),
                     T("Switches the program in front of you", "Bascule le programme que tu as devant toi"))):
                self.touches[cle] = Bouton("", lambda c=cle: self._capturer(c), etire=True)
                self._ecrire_touche(cle)
                g.ligne(label, self.touches[cle], aide)

    def _ecrire_touche(self, cle):
        self.touches[cle].regler(contenu=cfg[cle].replace("_", " ").upper() or T("None", "Aucune"), encre=C.TXT if cfg[cle] else C.MUTED)

    def _capturer(self, cle):
        for autre in self.touches:
            self._ecrire_touche(autre)
        self.app.entrees.capture = cle
        self.touches[cle].regler(contenu=T("Press a key…", "Appuie sur une touche…"), encre=C.ACC_T)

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
            self._ecrire_touche(c)

    # ---------- Données ----------
    def _donnees(self, f):
        with Groupe(f, T("Your stats", "Tes stats")) as g:
            n = sum(len(a["sessions"]) for _, a in self.app.stats.de_categorie(JEU))
            g.ligne(T("Export to a spreadsheet", "Exporter vers un tableur"),
                    Bouton(T("Export (CSV)", "Exporter (CSV)"), self._exporter),
                    T(f"{nb_sessions(n)}, opens in Excel", f"{nb_sessions(n)}, s'ouvre dans Excel"))
            g.ligne(T("Files", "Fichiers"), Bouton(T("Open the folder", "Ouvrir le dossier"), lambda: systeme.ouvrir_dossier(DATA)),
                    T("Settings, stats and their daily backup", "Réglages, stats et leur copie de secours du jour"))
        with Groupe(f, T("Start over", "Repartir de zéro")) as g:
            g.ligne(T("Default settings", "Réglages par défaut"),
                    confirmer(Bouton(T("Reset settings", "Réinitialiser"), genre="danger"), self._reinitialiser), T("Your stats, theme and language are kept",
                                                                      "Tes stats, ton thème et ta langue sont gardés"))
            g.ligne(T("All your stats", "Toutes tes stats"),
                    confirmer(Bouton(T("Delete all stats", "Tout supprimer"), genre="danger"), self._tout_supprimer), T("Every game, for good", "Tous les jeux, définitivement"))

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
        self.recomposer()

    # ---------- Mises à jour ----------
    def _maj(self, f):
        with Groupe(f, T("Your version", "Ta version")) as g:
            maj = self.app.maj  # le bouton cherche, puis devient « Mettre à jour » quand il y a quelque chose
            b = Bouton(T("Update now", "Mettre à jour") if maj.dispo else T("Check for updates", "Rechercher des mises à jour"), self._clic_maj,
                       "plein", LARGEUR + 20, 38)
            b.eteint = maj.etat in ("cherche", "installe")
            g.ligne(f"{NOM} {VERSION}", b, maj.statut)
            g.ligne(T("What's new in this version", "Les nouveautés de cette version"), Bouton(T("Read", "Lire"), self.app.quoi_de_neuf))
        with Groupe(f, T("Automatic", "Automatique")) as g:
            self.interrupteur(g, "check_updates", T("Tell me about new versions", "Me prévenir des nouvelles versions"),
                              T("On startup, then every 4 hours. Never in the middle of a game, and nothing installs without your OK.",
                                "Au démarrage, puis toutes les 4 heures. Jamais en pleine partie, et rien ne s'installe sans ton accord."))

    def _clic_maj(self):
        if self.app.maj.dispo:
            self.app.proposer_maj()
        else:
            self.app.maj.chercher(manuel=True)
            self.actualiser_maj()

    def actualiser_maj(self):
        if self.rubrique == "maj" and self.zone.visible:
            self.recomposer()

    # ---------- Application ----------
    def _application(self, f):
        with Groupe(f, T("Startup", "Démarrage")) as g:
            self.interrupteur(g, "autostart", T("Start with Windows", "Lancer avec Windows"), T("No administrator rights needed", "Sans droits administrateur"))
            self.interrupteur(g, "start_minimized", T("Then stay minimized", "Et rester réduit"), T("Next to the clock", "À côté de l'horloge"))
        with Groupe(f, T("Window", "Fenêtre")) as g:
            self.interrupteur(g, "tray_on_minimize", T("Minimize next to the clock", "Réduire à côté de l'horloge"),
                              T("Otherwise, to the taskbar", "Sinon, dans la barre des tâches"))
            self.interrupteur(g, "close_to_tray", T("Closing only minimizes", "Fermer ne fait que réduire"),
                              T("Quit from the icon next to the clock", "Quitte alors depuis l'icône à côté de l'horloge"))
        with Groupe(f, T("About", "À propos")) as g:
            g.ligne(T("Setup assistant", "Assistant de départ"), Bouton(T("Run it again", "Relancer"), self.app.relancer_assistant))
            f.y += px(6)
            qui = Texte(f"{NOM} © {max(2026, time.localtime().tm_year)} {AUTEUR}", 13, True)
            liens = Bloc.rang([Texte(f"github.com/{AUTEUR}", 13, couleur=C.ACC_T, lien=URL_AUTEUR),
                               Texte(T("Source code", "Code source"), 13, couleur=C.ACC_T, lien=URL_PROJET)], 18)
            if qui.w + liens.w + px(20) <= g.l:
                f.rang(qui, liens, 10, 16)
            else:  # petite fenêtre
                f.bas(qui, 10)
                f.bas(liens, 4, 16)
