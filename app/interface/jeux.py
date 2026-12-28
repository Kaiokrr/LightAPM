"""Page « Mes jeux » : comparaison entre les jeux, puis le détail de chacun."""
from datetime import date

from PIL import Image

from detection.windows import Fenetre
from interface import dessin
from interface.dialogues import demander_texte
from interface.elements import (Bloc, Bouton, Dessin, Element, Flux, Groupe, Segments, Texte, confirmer, ligne_carte, pol, px,
                                rang_chiffres)
from interface.page import Page
from interface.surface import couper, largeur_texte, ligne_de_base, tamponner
from interface.themes import C, melange
from noyau.langue import T, date_courte, date_heure, duree, il_y_a, nb_sessions
from noyau.stats import JEU, agreger

TRIS = ("recent", "apm", "temps", "nom")
RAISONS = {
    "choix": lambda d: T("You chose it", "Choisi par toi"),
    "connu": lambda d: T("Known game", "Jeu connu"),
    "bibliotheque": lambda d: T(f"In your {d} library", f"Dans ta bibliothèque {d}"),
    "windows": lambda d: T("Recognized by Windows' Game Bar", "Reconnu par la Game Bar de Windows"),
    "dossier": lambda d: T("Installed in a games folder", "Installé dans un dossier de jeux"),
    "moteur": lambda d: T(f"Game engine found ({d})", f"Moteur de jeu trouvé ({d})"),
}


class Jeux(Page):
    def __init__(self, app):
        super().__init__(app)
        self.exe = self.choisie = None

    def composer(self, anime=False):
        self._version, self._jour = self.app.suivi.version, date.today()  # « hier » et « aujourd'hui » changent à minuit
        self.zone.vider()
        f = Flux(self.zone, 0, px(24), self.largeur)
        if self.exe and self.exe in self.app.stats.apps and self.app.stats.apps[self.exe]["cat"] == JEU:
            self._detail(f, self.exe, anime)
        else:
            self.exe = None
            self._liste(f, anime)
        self.zone.finir(px(18))

    def revenir(self):
        """La page revient à l'écran : à jour, et toujours sur la liste."""
        if self.exe or self.app.suivi.version != self._version or self._jour != date.today():
            self.exe, self.choisie = None, None
            self.composer()
        self.remonter()

    def seconde(self, e):
        if self.app.suivi.version != self._version:
            self.choisie = None
            self.recomposer()

    def ouvrir(self, exe, fondu=True):
        def changer():
            self.exe, self.choisie = exe, None
            self.composer(anime=True)
            self.remonter()
        self.app.passer(changer) if fondu else changer()

    # --- Liste ---
    def _liste(self, f, anime):
        jeux = self.app.stats.jeux(self.app.tri)
        total = agreger([s for _, a in jeux for s in a["sessions"]])
        tri = Segments((T("Recent", "Récents"), "APM", T("Time", "Temps"), "A-Z"), TRIS.index(self.app.tri), self._trier, fond=C.BG)
        f.titre_page(T("My games", "Mes jeux"),
                     T(f"{len(jeux)} games, {duree(total['temps'])} played, {total['avg']} APM on average",
                       f"{len(jeux)} jeux, {duree(total['temps'])} de jeu, {total['avg']} APM de moyenne") if jeux else "",
                     tri if len(jeux) > 1 else None)
        if not jeux:
            with Groupe(f):
                f.bas(Texte(T("No game yet", "Pas encore de jeu"), 17, True, genre="titre"), 4, 2)
                f.bas(Texte(T("Play for more than a minute and your game shows up here. If it isn't recognized, add it "
                              "yourself: open the game, then pick it from the list.",
                              "Joue plus d'une minute et ton jeu apparaît ici. S'il n'est pas reconnu, ajoute-le toi-même : "
                              "ouvre le jeu, puis choisis-le dans la liste."), 13, couleur=C.MUTED, largeur=min(520, f.w / C.s)))
                f.bas(Bouton(T("Add a game", "Ajouter un jeu"), lambda: self.app.reglages("detection"), "plein", 160, 36), 14, 20)
            return
        maxi = max(agreger(a["sessions"])["peak"] for _, a in jeux) or 1
        for i, (exe, a) in enumerate(jeux):
            f.bas(self._ligne(f.w, exe, a, maxi, 560 if anime else 0, min(i, 8) * 55), 0, 8)

    def _trier(self, i):
        self.app.tri = TRIS[i]
        self.scene.after(120, lambda: self.app.passer(self.recomposer))  # le choix glisse d'abord

    def _ligne(self, w, exe, a, maxi, entree, delai):
        """Un jeu : nom, barre moyenne/peak à la même échelle que les autres, chiffres."""
        g = agreger(a["sessions"])
        detail = f"{nb_sessions(g['n'])}, {duree(g['temps'])}, {il_y_a(a['sessions'][-1]['end'])}"

        def dessiner(p, w, h, s):
            m, f, petit = (4 if C.filet else 18) * s, pol(16, "ui", True), pol(12)
            p.create_text(m, h * .36, text=couper(a["name"], f, 220 * s), font=f, fill=C.TXT, anchor="w")
            p.create_text(m, h * .68, text=couper(detail, petit, 225 * s), font=petit, fill=C.MUTED, anchor="w")
            for x, val, lib, coul in ((w - m - 70 * s, g["avg"], T("average", "moyenne"), C.TXT if C.filet else C.ACC_T), (w - m, g["peak"], "peak", C.TXT)):
                p.create_text(x, h * .37, text=str(val), font=pol(21, "chiffre", True), fill=coul, anchor="e")
                p.create_text(x, h * .71, text=lib, font=pol(11), fill=C.MUTED, anchor="e")
            dessin.barre(p, m + 236 * s, w - m - 142 * s, h / 2, g["avg"] / maxi * p.avance, g["peak"] / maxi * p.avance, s)

        return ligne_carte(w, 66, dessiner, lambda: self.ouvrir(exe), entree, delai)

    # --- Détail ---
    def _detail(self, f, exe, anime):
        a = self.app.stats.apps[exe]
        ss, g = a["sessions"], agreger(a["sessions"])
        verdict = self.app.suivi.detecteur.classer(Fenetre(exe, a["path"]))
        raison = RAISONS.get(verdict.raison, lambda d: "")(verdict.detail)
        actions = Bloc.rang([Bouton(T("Rename", "Renommer"), lambda: self._renommer(exe), largeur=100, fond=C.BG),
                             Bouton(T("Not a game", "Pas un jeu"), lambda: self._ignorer(exe), largeur=110, fond=C.BG)])
        retour = f.poser(Bouton("", lambda: self.ouvrir(None), largeur=38, hauteur=38, icone=("retour", C.TXT, 16), fond=C.BG), 0, px(5))
        decale = retour.w + px(14)
        f.x, f.w = f.x + decale, f.w - decale
        f.titre_page(a["name"], f"{nb_sessions(g['n'])}, {duree(g['temps'])}" + (f". {raison}" if raison else ""), actions)
        f.x, f.w = f.x - decale, f.w + decale
        if not ss:
            f.bas(Texte(T("No finished session yet.", "Aucune partie terminée pour l'instant."), 13, couleur=C.MUTED))
            self._suppression(f, exe)
            return
        tend = g["avg5"] - g["avg"]
        chiffres = [(g["avg"], T("average", "moyenne"), C.TXT if C.filet else C.ACC_T), (g["peak"], T("best peak", "meilleur peak"), C.TXT),
                    (g["low"] or "–", T("average low", "low moyen"), C.TXT),
                    (f"{'+' if tend >= 0 else '−'}{abs(tend)}", T("last 5 vs average", "5 dernières / moyenne"),
                     C.ACC2 if tend >= 0 and not C.filet else C.TXT)]
        f.bas(rang_chiffres(f.w, lambda: chiffres, 29, 62), 0, 14)
        with Groupe(f, apres=18):
            c = self.choisie
            f.titre_bloc(T("Minute by minute", "Minute par minute") if c else T("Session after session", "Partie après partie"),
                         Texte(date_heure(c["start"]) if c else T("average, between low and peak", "moyenne, entre low et peak"), 12, couleur=C.MUTED), 4)
            f.bas(Dessin(f.w, px(210), lambda cv, w, h, s: self._courbe(cv, w, h, s, ss), C.PANEL, 2, None, 700 if anime else 0), 0, 14)
        f.titre_bloc(T("Sessions", "Parties"),
                     Texte(T("Click one to see it minute by minute", "Clique sur une partie pour la voir minute par minute"), 12, couleur=C.MUTED)
                     if any(s.get("min") for s in ss) else None, 4)
        f.bas(Table(f.w, list(reversed(ss[-40:])), self.choisie, self._choisir))
        self._suppression(f, exe)

    def _choisir(self, partie):
        """Montre une partie minute par minute, ou revient à toutes."""
        self.choisie = None if self.choisie is partie else partie
        pos = self.zone.pos
        self.composer(anime=True)
        self.zone.pos = pos
        self.zone.finir()

    def _courbe(self, cv, w, h, s, ss):
        """Évolution d'une partie à l'autre ; ou minute par minute si une partie est sélectionnée."""
        gauche, droite, haut, bas = 38 * s, w - 12 * s, 12 * s, h - 24 * s
        f = pol(11)
        if self.choisie and self.choisie.get("min"):
            vals, bande = self.choisie["min"], None
            bouts = ("0", f"{len(vals)} min")
        else:
            ss = ss[-30:]
            vals, bande = [x["avg"] for x in ss], [(x["peak"], x["low"] or x["avg"]) for x in ss]
            bouts = (date_courte(ss[0]["start"]), date_courte(ss[-1]["start"]))
        bas_v = min(b for _, b in bande) if bande else min(vals)
        haut_v = max(p for p, _ in bande) if bande else max(vals)
        vmin, vmax, pas = dessin.echelle(bas_v, haut_v)
        y = dessin.grille(cv, gauche, droite, haut, bas, vmin, vmax, pas, s)
        n, bord = len(vals), 10 * s
        xs = [gauche + bord + (droite - gauche - 2 * bord) * (i / (n - 1) if n > 1 else .5) for i in range(n)]
        pts, plage = [(x, y(v)) for x, v in zip(xs, vals)], [(x, y(p), y(b)) for x, (p, b) in zip(xs, bande)] if bande else None
        dessin.courbe(cv, dessin.jusqu_a(pts, cv.avance), bas, s, plage and dessin.jusqu_a(plage, cv.avance))
        cv.create_text(xs[0], h - 8 * s, anchor="w" if n > 1 else "center", fill=C.DIM, font=f, text=bouts[0])
        if n > 1:
            cv.create_text(xs[-1], h - 8 * s, anchor="e", fill=C.DIM, font=f, text=bouts[1])

    def _suppression(self, f, exe):
        f.bas(confirmer(Bouton(T("Delete this game's stats", "Supprimer les stats de ce jeu"), None, "danger", 230, fond=C.BG),
                        lambda: self._supprimer(exe)), 20, 6)

    # --- Actions ---
    def _renommer(self, exe):
        def ok(nom):
            self.app.stats.apps[exe]["name"] = nom[:40]
            self.app.suivi.enregistrer()
            self.app.suivi.version += 1
            self.recomposer()
        demander_texte(self.app.root, T("Rename this game", "Renommer ce jeu"), self.app.stats.nom(exe), ok)

    def _quitter_detail(self):
        self.app.passer(lambda: (self.composer(), self.remonter()))

    def _ignorer(self, exe):
        nom = self.app.stats.nom(exe)
        self.exe = None
        self.app.suivi.choisir(exe, False)
        self._quitter_detail()
        self.app.annoncer(T(f"{nom} is now ignored. Undo in Settings, Game detection.",
                            f"{nom} est maintenant ignoré. Annulable dans Réglages, Détection."))

    def _supprimer(self, exe):
        self.exe = None
        self.app.suivi.supprimer(exe)
        self._quitter_detail()


class Table(Element):
    """Toutes les parties d'un jeu, en une seule image."""
    HAUT, RANG = 28, 30

    def __init__(self, w, parties, choisie, clic):
        super().__init__(w, px(self.HAUT) + px(self.RANG) * len(parties))
        self.parties, self.choisie, self.clic, self.sous, self.reactif = parties, choisie, clic, None, True
        self.colonnes = ((T("Length", "Durée"), 300), (T("Average", "Moyenne"), 216), ("Peak", 122), ("Low", 14))  # distance au bord droit

    def dessiner(self):
        im, entete, f, haut, rang = Image.new("RGB", (self.w, self.h), C.BG), pol(12), pol(13), px(self.HAUT), px(self.RANG)
        base = ligne_de_base(entete, haut / 2)
        tamponner(im, px(12), base, "Date", entete, C.MUTED)
        for nom, x in self.colonnes:
            tamponner(im, self.w - x * C.s - largeur_texte(nom, entete), base, nom, entete, C.MUTED)
        for i, p in enumerate(self.parties):
            y = haut + i * rang
            fond = C.PANEL if i % 2 == 0 and not C.filet else C.BG
            if p is self.choisie:
                fond = C.BANDE
            elif i == self.sous:
                fond = melange(fond, C.ACC, .10)
            im.paste(fond, (0, y, self.w, y + rang))
            tamponner(im, px(12), y + ligne_de_base(f, rang / 2), date_heure(p["start"]), f, C.TXT)
            for (_, d), val in zip(self.colonnes, (duree(p["duration"]), p["avg"], p["peak"], p["low"] or "–")):
                moyenne, t = d == 216, str(val)
                g = pol(13, "ui", moyenne)
                tamponner(im, self.w - d * C.s - largeur_texte(t, g), y + ligne_de_base(g, rang / 2), t, g, C.ACC_T if moyenne and not C.filet else C.TXT)
        return im

    def _ligne(self, y):
        """La partie sous la souris, si on peut la détailler."""
        i = int((y - px(self.HAUT)) // px(self.RANG))
        return i if 0 <= i < len(self.parties) and self.parties[i].get("min") else None

    def bouger(self, x, y):
        i = self._ligne(y)
        self.curseur = "hand2" if i is not None else ""
        if i != self.sous:
            self.sous = i
            self.changer()

    def entrer(self):
        pass

    def sortir(self):
        self.sous = None
        self.changer()

    def appuyer(self, x, y):
        i = self._ligne(y)
        if i is not None:
            self.clic(self.parties[i])
