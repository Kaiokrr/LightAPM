"""Page « En direct » : le jeu en cours, ta courbe des deux dernières minutes, tes dernières parties."""
import math
import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk
from PIL import ImageTk

from interface import decors, dessin
from interface.themes import C, police_canvas, titre
from interface.widgets import Toile, boite, bouton, carte, cliquable, defilant, texte, titre_bloc
from noyau.langue import T, chrono, duree, il_y_a
from noyau.stats import DOUTE, agreger

HAUTEUR_HERO, HAUTEUR_COURBE = 214, 150


class Accueil:
    def __init__(self, parent, app):
        self.app = app
        self.page = defilant(parent)
        self._version = None
        self.questions = boite(self.page)
        self.hero = Toile(self.page, self._hero, HAUTEUR_HERO, C.BG)
        self.hero.pack(fill="x", padx=(0, 8))
        self._textes, self._affiche = {}, {}

        c = carte(self.page)
        c.pack(fill="x", padx=(0, 8), pady=(14, 0))
        marge = 0 if C.filet else 18
        titre_bloc(c, T("Last two minutes", "Les deux dernières minutes")).pack(anchor="w", padx=marge, pady=(14, 0))
        self.courbe = Toile(c, self._courbe, HAUTEUR_COURBE)
        self.courbe.pack(fill="x", padx=marge, pady=(4, 12))

        self.chiffres = boite(self.page)
        self.chiffres.pack(fill="x", padx=(0, 8), pady=(18, 0))
        self._figures()
        self.bas = boite(self.page)
        self.bas.pack(fill="both", expand=True, padx=(0, 8), pady=(22, 0))
        self.seconde(app.etat)

    # --- Bandeau illustré ---
    def _hero(self, cv, w, h, s):
        im = decors.dessiner(C, w, h, s)
        im = decors.arrondir(im, int(C.rayon * s), C.BG, None if C.filet else C.BORDER, int(C.trait * s))
        self._image = ImageTk.PhotoImage(im)  # garder une référence, sinon Tk l'efface
        cv.create_image(0, 0, anchor="nw", image=self._image)
        g = (4 if C.filet else 26) * s
        grand, petit = police_canvas(74 if C.capitales else 88, "chiffre", s, True), police_canvas(17, "ui", s, True)
        self._textes = {
            "point": (cv.create_rectangle if not C.rayon else cv.create_oval)(g, 27 * s, g + 9 * s, 36 * s, outline=""),
            "etat": cv.create_text(g + 18 * s, 31.5 * s, anchor="w", font=police_canvas(13, "ui", s, True)),
            "nom": cv.create_text(g, 46 * s, anchor="nw", fill=C.TXT, font=police_canvas(23, "titre", s, True)),
            "apm": cv.create_text(g - 3 * s, 0, anchor="sw", fill=C.TXT if C.filet else C.ACC_T, font=grand),
            "unite": cv.create_text(0, 0, anchor="sw", fill=C.TXT2, font=petit)}
        base = h - 26 * s  # le chiffre et son unité reposent sur la même ligne
        self._bas_unite = base + tkfont.Font(font=petit).metrics("descent")
        cv.coords(self._textes["apm"], g - 3 * s, base + tkfont.Font(font=grand).metrics("descent"))
        self._affiche = {}
        self._geo = (w, h, s)
        self.direct(self.app.etat)

    def direct(self, e):
        """Appelé à chaque rafraîchissement : ne touche que ce qui a changé."""
        if not self._textes or not self.hero.winfo_exists():
            return
        libelles = {"jeu": (T("Playing", "En jeu"), C.ACC_T), "calibrage": (T("Playing, measuring", "En jeu, mesure en cours"), C.ACC_T),
                    "afk": (T("AFK, paused", "AFK, en pause"), C.MUTED), "pause": (T("Counting paused", "Comptage en pause"), C.MUTED),
                    "attente": (T("Waiting for a game", "En attente d'un jeu"), C.MUTED),
                    "libre": (T("Counting everywhere", "Comptage partout"), C.ACC_T),
                    "off": (T("Game detection is off", "Détection des jeux désactivée"), C.MUTED)}
        lib, coul = libelles[e.etat]
        nom = e.nom or T("Launch a game, I'll take it from there", "Lance un jeu, je m'occupe du reste")
        voulu = {"etat": lib, "nom": titre(nom), "apm": str(e.apm), "unite": "APM"}
        cv = self.hero
        for cle, val in voulu.items():
            if self._affiche.get(cle) != (val, coul):
                self._affiche[cle] = (val, coul)
                if cle == "nom":
                    cv.itemconfig(self._textes["nom"], text=val,
                                  font=police_canvas(23 if e.nom else 17, "titre", self._geo[2], True))
                    self._raccourcir_nom(val)
                    continue
                cv.itemconfig(self._textes[cle], text=val)
                if cle == "etat":
                    cv.itemconfig(self._textes["etat"], fill=coul)
                    cv.itemconfig(self._textes["point"], fill=coul)
                    actif = C.TXT if C.filet else C.ACC_T  # hors jeu, le dernier APM reste affiché mais s'efface
                    cv.itemconfig(self._textes["apm"], fill=actif if e.actif else C.DIM)
                elif cle == "apm":
                    x = cv.bbox(self._textes["apm"])[2] + 10 * self._geo[2]
                    cv.coords(self._textes["unite"], x, self._bas_unite)
                    if C.cle == "ambre":
                        self._aiguille(e.apm)

    def _raccourcir_nom(self, val):
        """Un nom de jeu trop long ne doit pas passer sur l'illustration."""
        cv, maxi = self.hero, self._geo[0] * (.72 if not self.app.etat.nom else .58)
        while len(val) > 4 and cv.bbox(self._textes["nom"])[2] > maxi:
            val = val[:-2].rstrip("… ") + "…"
            cv.itemconfig(self._textes["nom"], text=val)

    def _aiguille(self, apm):
        """Thème Cockpit : l'instrument du décor indique vraiment l'APM (0 à 400)."""
        w, h, s = self._geo
        cx, cy, r = decors.centre_cadran(w, h)
        a = math.radians(180 + 180 * min(1, apm / 400))
        self.hero.delete("aiguille")
        self.hero.create_line(cx - math.cos(a) * 14 * s, cy - math.sin(a) * 14 * s, cx + math.cos(a) * r * .8,
                              cy + math.sin(a) * r * .8, fill=C.TXT, width=3 * s, capstyle="round", tags="aiguille")
        self.hero.create_oval(cx - 9 * s, cy - 9 * s, cx + 9 * s, cy + 9 * s, fill=C.ACC, outline="", tags="aiguille")

    # --- Courbe en direct ---
    def _courbe(self, cv, w, h, s):
        vals = list(self.app.historique)
        gauche, droite, haut, bas = 34 * s, w - 10 * s, 10 * s, h - 10 * s
        if len(vals) < 3:
            cv.create_text(0, h / 2, anchor="w", fill=C.MUTED, font=police_canvas(13, "ui", s),
                           text=T("Your curve appears here as soon as you play.",
                                  "Ta courbe s'affiche ici dès que tu joues."))
            return
        if C.courbe == "batons":  # une colonne pour 3 secondes, sinon c'est illisible
            vals = [round(sum(vals[i:i + 3]) / len(vals[i:i + 3])) for i in range(0, len(vals), 3)]
        elif C.courbe == "points":
            vals = [round(sum(vals[i:i + 5]) / len(vals[i:i + 5])) for i in range(0, len(vals), 5)]
        vmin, vmax, pas = dessin.echelle(min(vals), max(vals))
        y = dessin.grille(cv, gauche, droite, haut, bas, vmin, vmax, pas, s)
        n, maxi = len(vals), max(len(vals), {"batons": 40, "points": 24}.get(C.courbe, 120))
        x0 = droite - (droite - gauche) * (n - 1) / (maxi - 1)
        pts = [(x0 + (droite - x0) * i / max(1, n - 1), y(v)) for i, v in enumerate(vals)]
        dessin.courbe(cv, pts, bas, s)

    # --- Chiffres de la partie ---
    def _figures(self):
        self.titre_partie = titre_bloc(self.chiffres, "")
        self.titre_partie.pack(anchor="w")
        rang = boite(self.chiffres)
        rang.pack(fill="x", pady=(6, 0))
        self.val = {}
        for i, (cle, lib) in enumerate((("avg", T("average", "moyenne")), ("peak", "peak"), ("low", "low"),
                                        ("actions", "actions"), ("duree", T("play time", "temps de jeu")))):
            rang.columnconfigure(i, weight=1, uniform="v")
            c = boite(rang)
            c.grid(row=0, column=i, sticky="ew")
            if i:
                ctk.CTkFrame(c, width=1, corner_radius=0, fg_color=C.BORDER, height=44).pack(side="left", padx=(0, 16))
            b = boite(c)
            b.pack(side="left")
            self.val[cle] = texte(b, "–", 25, True, C.ACC_T if cle == "avg" and not C.filet else C.TXT, "chiffre")
            self.val[cle].pack(anchor="w")
            texte(b, lib, 12, couleur=C.MUTED).pack(anchor="w")

    def _remplir_figures(self, e):
        if e.session:
            s = e.session
            minutes = s.minutes
            v = {"avg": round(s.moyenne) if s.duree >= 60 else "–", "peak": round(max(minutes)) if minutes else "–",
                 "low": round(min(minutes)) if minutes else "–", "actions": s.actions, "duree": chrono(s.duree)}
            entete = T("This session", "Cette partie")
        else:
            der = self.app.stats.dernieres_sessions(1)
            if der:
                nom, _, s = der[0]
                v = {"avg": s["avg"], "peak": s["peak"], "low": s["low"] or "–", "actions": s["actions"],
                     "duree": chrono(s["duration"])}
                entete = T(f"Last session, {nom}", f"Dernière partie, {nom}")
            else:
                v, entete = dict.fromkeys(self.val, "–"), T("No session yet", "Pas encore de partie")
        if self.titre_partie.cget("text") != titre(entete):
            self.titre_partie.configure(text=titre(entete))
        for cle, val in v.items():
            if self.val[cle].cget("text") != str(val):
                self.val[cle].configure(text=str(val))

    # --- Une fois par seconde ---
    def seconde(self, e):
        self._remplir_figures(e)
        if e.actif or not self._affiche.get("courbe"):
            self._affiche["courbe"] = True
            self.courbe.redessiner()
        if self.app.suivi.version != self._version:
            self._version = self.app.suivi.version
            self._questions()
            self._dernieres()

    def _questions(self):
        for w in self.questions.winfo_children():
            w.destroy()
        doutes = self.app.stats.de_categorie(DOUTE)[:3]
        if doutes:
            self.questions.pack(fill="x", before=self.hero)
        else:
            self.questions.pack_forget()
        for exe, a in doutes:
            c = carte(self.questions, mise_en_avant=True)
            c.pack(fill="x", padx=(0, 8), pady=(0, 12))
            c.columnconfigure(0, weight=1)
            g = boite(c)
            g.grid(row=0, column=0, sticky="w", padx=18, pady=14)
            texte(g, T(f"Is {a['name']} a game?", f"{a['name']}, c'est un jeu ?"), 15, True).pack(anchor="w")
            texte(g, T(f"{exe} runs in full screen, but I don't know it.",
                       f"{exe} tourne en plein écran, mais je ne le connais pas."), 12, couleur=C.MUTED).pack(anchor="w")
            d = boite(c)
            d.grid(row=0, column=1, padx=18)
            bouton(d, T("Yes, count it", "Oui, compte-le"), lambda x=exe: self.app.suivi.choisir(x, True), "plein",
                   largeur=130).pack(side="left", padx=(0, 8))
            bouton(d, T("No, ignore it", "Non, ignore-le"), lambda x=exe: self.app.suivi.choisir(x, False),
                   largeur=130).pack(side="left")

    def _dernieres(self):
        for w in self.bas.winfo_children():
            w.destroy()
        entete = boite(self.bas)
        entete.pack(fill="x", pady=(0, 6))
        titre_bloc(entete, T("Latest sessions", "Dernières parties")).pack(side="left")
        jour = agreger(self.app.stats.aujourd_hui())
        if jour["n"]:
            texte(entete, T(f"Today: {duree(jour['temps'])} played, {jour['avg']} average",
                            f"Aujourd'hui : {duree(jour['temps'])} de jeu, {jour['avg']} de moyenne"), 12,
                  couleur=C.MUTED).pack(side="right")
        sessions = self.app.stats.dernieres_sessions(5)
        if not sessions:
            texte(self.bas, T("Sessions longer than a minute are saved when you leave the game.",
                              "Les parties de plus d'une minute sont enregistrées quand tu quittes le jeu."), 13,
                  couleur=C.MUTED, largeur=560).pack(anchor="w")
            return
        maxi = max(s["peak"] for _, _, s in sessions) or 1
        for nom, exe, s in sessions:
            c = carte(self.bas)
            c.pack(fill="x", pady=(0, 6))
            c.columnconfigure(2, weight=1)
            m = 4 if C.filet else 16
            texte(c, nom, 14, True, width=170).grid(row=0, column=0, sticky="w", padx=(m, 10), pady=11)
            texte(c, f"{il_y_a(s['end'])}, {duree(s['duration'])}", 12, couleur=C.MUTED, width=170).grid(row=0, column=1, sticky="w")
            cv = Toile(c, lambda cv, w, h, k, s=s: dessin.barre(cv, 2, w - 4, h / 2, s["avg"] / maxi, s["peak"] / maxi, k), 24)
            cv.grid(row=0, column=2, sticky="ew", padx=(12, 12))
            texte(c, str(s["avg"]), 18, True, C.TXT if C.filet else C.ACC_T, "chiffre", anchor="e", width=52).grid(
                row=0, column=3, padx=(0, m))
            cliquable(c, lambda x=exe: self.app.ouvrir_jeu(x), None if C.filet else c)

    def detruire(self):
        try:
            self.page.destroy()
        except tk.TclError:
            pass
