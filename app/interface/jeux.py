"""Page « Mes jeux » : comparaison entre les jeux, puis le détail de chacun."""
from detection.windows import Fenetre
from interface import dessin
from interface.commandes import Segments
from interface.dialogues import demander_texte
from interface.themes import C, police_canvas, titre
from interface.widgets import (Toile, boite, bouton, carte, cliquable, confirmer, defilant, texte, titre_bloc, titre_page)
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


class Jeux:
    def __init__(self, parent, app, exe=None):
        self.app, self.parent, self.exe = app, parent, exe
        self.page, self._version, self.choisie = None, None, None
        self.construire()

    def construire(self, sens=0):
        """`sens` : d'où arrive la page (1 : de la droite, on entre dans un jeu ; -1 : on revient)."""
        self.detruire()
        self._version = self.app.suivi.version
        self.page = boite(self.parent)
        if self.exe and self.exe in self.app.stats.apps and self.app.stats.apps[self.exe]["cat"] == JEU:
            self._detail(self.exe)
        else:
            self.exe = None
            self._liste()
        if self.app.page is self:
            self.app.presenter(self.page, dx=sens * 34)

    def detruire(self):
        if self.page:
            self.page.destroy()

    def direct(self, e):
        pass

    def seconde(self, e):
        if self.app.suivi.version != self._version:
            self.choisie = None
            self.construire()

    def ouvrir(self, exe):
        self.exe, self.choisie = exe, None
        self.construire(1 if exe else -1)

    # --- Liste ---
    def _liste(self):
        jeux = self.app.stats.jeux(self.app.tri)
        haut = boite(self.page)
        haut.pack(fill="x", padx=(0, 24), pady=(0, 14))  # aligné sur les cartes, barre de défilement comprise
        g = boite(haut)
        g.pack(side="left")
        total = agreger([s for _, a in jeux for s in a["sessions"]])
        titre_page(g, T("My games", "Mes jeux"),
                   T(f"{len(jeux)} games, {duree(total['temps'])} played, {total['avg']} APM on average",
                     f"{len(jeux)} jeux, {duree(total['temps'])} de jeu, {total['avg']} APM de moyenne") if jeux else "")
        if len(jeux) > 1:
            Segments(haut, (T("Recent", "Récents"), "APM", T("Time", "Temps"), "A-Z"), TRIS.index(self.app.tri),
                     self._trier, fond=C.BG).pack(side="right", anchor="s")
        zone = defilant(self.page)
        zone.pack(fill="both", expand=True)
        if not jeux:
            c = carte(zone)
            c.pack(fill="x", padx=(0, 8))
            texte(c, T("No game yet", "Pas encore de jeu"), 17, True, genre="titre").pack(anchor="w", padx=20, pady=(20, 2))
            texte(c, T("Play for more than a minute and your game shows up here. If it isn't recognized, add it "
                       "yourself: open the game, then pick it from the list.",
                       "Joue plus d'une minute et ton jeu apparaît ici. S'il n'est pas reconnu, ajoute-le toi-même : "
                       "ouvre le jeu, puis choisis-le dans la liste."), 13, couleur=C.MUTED, largeur=520).pack(
                anchor="w", padx=20)
            bouton(c, T("Add a game", "Ajouter un jeu"), lambda: self.app.reglages("detection"), "plein",
                   largeur=160, hauteur=36).pack(anchor="w", padx=20, pady=(14, 20))
            return
        maxi = max(agreger(a["sessions"])["peak"] for _, a in jeux) or 1
        for i, (exe, a) in enumerate(jeux):
            self._ligne(zone, exe, a, maxi, min(i, 8) * 55)

    def _trier(self, i):
        self.app.tri = TRIS[i]
        self.construire()

    def _ligne(self, zone, exe, a, maxi, delai):
        """Un jeu : nom, barre moyenne/peak à la même échelle que les autres, chiffres."""
        g = agreger(a["sessions"])
        c = carte(zone)
        c.pack(fill="x", padx=(0, 8), pady=(0, 8))
        c.columnconfigure(1, weight=1)
        m = 4 if C.filet else 18
        t = boite(c)
        t.grid(row=0, column=0, padx=(m, 12), pady=12, sticky="w")
        texte(t, a["name"] if len(a["name"]) < 27 else a["name"][:25] + "…", 16, True, width=215).pack(anchor="w")
        texte(t, f"{nb_sessions(g['n'])}, {duree(g['temps'])}, {il_y_a(a['sessions'][-1]['end'])}", 12,
              couleur=C.MUTED).pack(anchor="w")
        Toile(c, lambda cv, w, h, k: dessin.barre(
            cv, 2, w - 6, h / 2, g["avg"] / maxi * cv.avance, g["peak"] / maxi * cv.avance, k), 28, entree=560, delai=delai).grid(
            row=0, column=1, sticky="ew", padx=6)
        for col, (val, lib, coul) in enumerate(((g["avg"], T("average", "moyenne"), C.TXT if C.filet else C.ACC_T),
                                                (g["peak"], "peak", C.TXT)), start=2):
            b = boite(c)
            b.grid(row=0, column=col, padx=(10, m if col == 3 else 4))
            texte(b, str(val), 21, True, coul, "chiffre", anchor="e", width=58).pack(anchor="e")
            texte(b, lib, 11, couleur=C.MUTED, anchor="e").pack(anchor="e")
        cliquable(c, lambda: self.ouvrir(exe), None if C.filet else c)

    # --- Détail ---
    def _detail(self, exe):
        a = self.app.stats.apps[exe]
        ss, g = a["sessions"], agreger(a["sessions"])
        haut = boite(self.page)
        haut.pack(fill="x", padx=(0, 24), pady=(0, 14))  # aligné sur les cartes, barre de défilement comprise
        bouton(haut, "‹", lambda: self.ouvrir(None), largeur=38, hauteur=38).pack(side="left", padx=(0, 14))
        t = boite(haut)
        t.pack(side="left", fill="x", expand=True)
        verdict = self.app.suivi.detecteur.classer(Fenetre(exe, a["path"]))
        raison = RAISONS.get(verdict.raison, lambda d: "")(verdict.detail)
        titre_page(t, a["name"], f"{nb_sessions(g['n'])}, {duree(g['temps'])}" + (f". {raison}" if raison else ""))
        actions = boite(haut)
        actions.pack(side="right", anchor="n")
        bouton(actions, T("Rename", "Renommer"), lambda: self._renommer(exe), largeur=100).pack(side="left", padx=(0, 8))
        bouton(actions, T("Not a game", "Pas un jeu"), lambda: self._ignorer(exe), largeur=110).pack(side="left")

        zone = defilant(self.page)
        zone.pack(fill="both", expand=True)
        if not ss:
            texte(zone, T("No finished session yet.", "Aucune partie terminée pour l'instant."), 13,
                  couleur=C.MUTED).pack(anchor="w")
            self._suppression(zone, exe)
            return
        rang = boite(zone)
        rang.pack(fill="x", padx=(0, 8), pady=(0, 14))
        tend = g["avg5"] - g["avg"]
        for i, (val, lib, coul) in enumerate((
                (g["avg"], T("average", "moyenne"), C.TXT if C.filet else C.ACC_T), (g["peak"], T("best peak", "meilleur peak"), C.TXT),
                (g["low"] or "–", T("average low", "low moyen"), C.TXT),
                (f"{'+' if tend >= 0 else '−'}{abs(tend)}", T("last 5 vs average", "5 dernières / moyenne"),
                 C.ACC2 if tend >= 0 and not C.filet else C.TXT))):
            rang.columnconfigure(i, weight=1, uniform="r")
            b = boite(rang)
            b.grid(row=0, column=i, sticky="w")
            texte(b, str(val), 29, True, coul, "chiffre").pack(anchor="w")
            texte(b, lib, 12, couleur=C.MUTED).pack(anchor="w")

        c = carte(zone)
        c.pack(fill="x", padx=(0, 8), pady=(0, 18))
        m = 0 if C.filet else 18
        ligne = boite(c)
        ligne.pack(fill="x", padx=m, pady=(14, 0))
        self.titre_courbe = titre_bloc(ligne, "")
        self.titre_courbe.pack(side="left")
        self.note = texte(ligne, "", 12, couleur=C.MUTED)
        self.note.pack(side="right")
        self.toile = Toile(c, lambda cv, w, h, s: self._courbe(cv, w, h, s, ss), 210, entree=700)
        self.toile.pack(fill="x", padx=m, pady=(4, 14))
        self._table(zone, ss)
        self._suppression(zone, exe)

    def _courbe(self, cv, w, h, s, ss):
        """Évolution d'une partie à l'autre ; ou minute par minute si une partie est sélectionnée."""
        gauche, droite, haut, bas = 38 * s, w - 12 * s, 12 * s, h - 24 * s
        f = police_canvas(11, "ui", s)
        if self.choisie and self.choisie.get("min"):
            vals, bande = self.choisie["min"], None
            self.titre_courbe.configure(text=titre(T("Minute by minute", "Minute par minute")))
            self.note.configure(text=date_heure(self.choisie["start"]))
            bouts = ("0", f"{len(vals)} min")
        else:
            ss = ss[-30:]
            vals, bande = [x["avg"] for x in ss], [(x["peak"], x["low"] or x["avg"]) for x in ss]
            self.titre_courbe.configure(text=titre(T("Session after session", "Partie après partie")))
            self.note.configure(text=T("average, between low and peak", "moyenne, entre low et peak"))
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

    def _table(self, zone, ss):
        entete = boite(zone)
        entete.pack(fill="x", padx=(0, 8), pady=(0, 4))
        titre_bloc(entete, T("Sessions", "Parties")).pack(side="left")
        if any(s.get("min") for s in ss):
            texte(entete, T("Click one to see it minute by minute", "Clique sur une partie pour la voir minute par minute"),
                  12, couleur=C.MUTED).pack(side="right")
        table = boite(zone)
        table.pack(fill="x", padx=(0, 8))
        colonnes = ((T("Date", "Date"), 1), (T("Length", "Durée"), 90), (T("Average", "Moyenne"), 80), ("Peak", 70), ("Low", 70))

        def rangee(valeurs, fond, coul, gras=False, haut=30):
            r = boite(table, fond, height=haut)
            r.pack(fill="x")
            r.columnconfigure(0, weight=1)
            for j, (val, (_, larg)) in enumerate(zip(valeurs, colonnes)):
                texte(r, str(val), 13 if fond != "transparent" or gras else 12, gras and j == 2,
                      C.ACC_T if gras and j == 2 and not C.filet else coul, anchor="w" if j == 0 else "e",
                      width=larg if j else 120, height=haut).grid(row=0, column=j, sticky="ew",
                                                                 padx=(12 if j == 0 else 0, 14 if j == 4 else 0))
            return r

        rangee([n for n, _ in colonnes], "transparent", C.MUTED, haut=26)
        self.rangees = []
        for i, s in enumerate(reversed(ss[-40:])):
            fond = C.PANEL if i % 2 == 0 and not C.filet else C.BG
            r = rangee((date_heure(s["start"]), duree(s["duration"]), s["avg"], s["peak"], s["low"] or "–"), fond, C.TXT, True)
            if s.get("min"):
                cliquable(r, lambda s=s, r=r: self._choisir_partie(s, r))
            self.rangees.append((r, fond))

    def _choisir_partie(self, s, rangee):
        self.choisie = None if self.choisie is s else s
        for r, fond in self.rangees:
            r.configure(fg_color=C.BANDE if r is rangee and self.choisie else fond)
        self.toile.rejouer(450)

    def _suppression(self, zone, exe):
        b = bouton(zone, T("Delete this game's stats", "Supprimer les stats de ce jeu"), genre="danger", largeur=230)
        b.pack(anchor="w", pady=(20, 6))
        confirmer(b, lambda: self._supprimer(exe))

    # --- Actions ---
    def _renommer(self, exe):
        def ok(nom):
            self.app.stats.apps[exe]["name"] = nom[:40]
            self.app.suivi.enregistrer()
            self.app.suivi.version += 1
        demander_texte(self.app.root, T("Rename this game", "Renommer ce jeu"), self.app.stats.nom(exe), ok)

    def _ignorer(self, exe):
        nom = self.app.stats.nom(exe)
        self.exe = None
        self.app.suivi.choisir(exe, False)
        self.app.annoncer(T(f"{nom} is now ignored. Undo in Settings, Game detection.",
                            f"{nom} est maintenant ignoré. Annulable dans Réglages, Détection."))

    def _supprimer(self, exe):
        self.exe = None
        self.app.suivi.supprimer(exe)
