"""Page « En direct » : le jeu en cours, ta courbe des deux dernières minutes, tes dernières parties."""
import time
from itertools import groupby

from PIL import ImageDraw

from interface import ambiances, animation, decors, dessin
from interface.elements import (Bloc, Bouton, Element, Flux, Groupe, Texte, ligne_carte, pol, px, rang_chiffres)
from interface.page import Page
from interface.surface import Peintre, couper, ligne_de_base, police_pil, tamponner
from interface.themes import C, titre
from noyau.langue import T, chrono, duree, il_y_a
from noyau.stats import DOUTE, agreger

HAUTEUR_HERO, HAUTEUR_COURBE = 214, 150


@decors.illustration
def fond_bandeau(w, h, cle, clair, s):
    """Le décor fixe du thème en cours : le dessiner prend un moment, il est gardé."""
    return decors.encre(w, h, C, s, 0, False) if cle == "mono" else decors.dessiner(C, w, h, s)


class Bandeau(Element):
    """Le décor du thème, animé, avec l'état, le jeu et l'APM par-dessus."""

    def __init__(self, app, w, t=0.0):
        super().__init__(w, px(HAUTEUR_HERO))
        self.app, self.infos, self.pose_faite = app, None, False
        self.vu, self.cible = 0.0, float(app.etat.apm)  # le chiffre monte jusqu'à l'APM à l'ouverture
        self.fond = fond_bandeau(self.w, self.h, C.cle, C.clair, C.s)
        self.cadre = () if C.filet else decors.cadre(self.w, self.h, int(C.rayon * C.s), C.BG, C.BORDER, int(C.trait * C.s))
        self.vie = ambiances.creer(self.w, self.h, C.s)
        self.vie.t, self.ne = t, time.monotonic()
        self.grand = pol(74 if C.capitales else 88, "chiffre", True)
        self.lire(app.etat)

    def lire(self, e):
        """Ce qu'il faut écrire. Renvoie vrai si quelque chose a changé."""
        libelle, vif = {"jeu": (T("Playing", "En jeu"), True), "calibrage": (T("Playing, measuring", "En jeu, mesure en cours"), True),
                        "afk": (T("AFK, paused", "AFK, en pause"), False), "pause": (T("Counting paused", "Comptage en pause"), False),
                        "attente": (T("Waiting for a game", "En attente d'un jeu"), False),
                        "libre": (T("Counting everywhere", "Comptage partout"), True),
                        "off": (T("Game detection is off", "Détection des jeux désactivée"), False)}[e.etat]
        infos = libelle, vif, e.nom, e.actif
        change, self.infos, self.cible = infos != self.infos, infos, float(e.apm)
        if change:
            f = pol(23 if e.nom else 17, "titre", True)
            nom = titre(e.nom or T("Launch a game, I'll take it from there", "Lance un jeu, je m'occupe du reste"))
            self.nom = couper(nom, f, self.w * (.60 if e.nom else .72)), f  # ne passe pas sur l'illustration
        return change

    def avancer(self, dt):
        """Une image de plus : le décor bouge, le chiffre rejoint l'APM."""
        self.vie.pas(dt, self.cible if self.infos[3] else 0)
        ecart = self.cible - self.vu
        self.vu = self.cible if abs(ecart) < .6 else self.vu + ecart * min(1, dt * 9)
        self.changer()

    def poser(self, change):
        """Sans animation (coupée, ou fenêtre pas regardée) : on ne redessine que si l'affichage change."""
        if change or round(self.vu) != round(self.cible) or not self.pose_faite:
            self.vu, self.pose_faite = self.cible, True
            self.vie.fixe(self.cible if self.infos[3] else 0)
            self.changer()

    def dessiner(self):
        im, s = self.fond.copy(), C.s
        self.vie.peindre(im)
        libelle, vif, _, actif = self.infos
        d, g, h = ImageDraw.Draw(im), (4 if C.filet else 26) * s, self.h
        coul = C.ACC_T if vif else C.MUTED
        point = [round(g), round(27 * s), round(g + 9 * s), round(36 * s)]
        d.ellipse(point, fill=coul) if C.rayon else d.rectangle(point, fill=coul)
        f, (nom, fn) = pol(13, "ui", True), self.nom
        tamponner(im, g + 18 * s, ligne_de_base(f, 31.5 * s), libelle, f, coul)
        tamponner(im, g, ligne_de_base(fn, 46 * s, "nw"), nom, fn, C.TXT)
        # le chiffre et son unité reposent sur la même ligne ; hors jeu, le dernier APM reste affiché mais s'efface
        base, t = h - 26 * s, str(round(self.vu))
        tamponner(im, g - 3 * s, base, t, self.grand, (C.TXT if C.filet else C.ACC_T) if actif else C.DIM)
        tamponner(im, g + police_pil(self.grand).getlength(t) + 8 * s, base, "APM", pol(17, "ui", True), C.TXT2)
        for bande, masque, ou in self.cadre:
            im.paste(bande, ou, masque)
        return im


class CourbeDirecte(Element):
    """Les deux dernières minutes. Le nouveau point entre par la droite et glisse à sa place en une seconde."""
    def __init__(self, app, w):
        super().__init__(w, px(HAUTEUR_COURBE))
        self.app, self.reste, self.pas_x, self.bande = app, 0.0, 1.0, None
        self.K = 4 if w < 1200 else 3  # dessinée plus grande : lissée, et décalable au quart (ou au tiers) de pixel
        self.recalculer(False)

    def _montrer(self, im):
        self._image = im
        if self.zone:
            self.zone.salir(self)

    def dessiner(self):
        self.recalculer(False)
        return self._image

    def _valeurs(self):
        """Les APM à tracer. Colonnes et points regroupent quelques secondes, toujours les mêmes, pour ne pas trembler."""
        vals, n = list(self.app.historique), {"batons": 3, "points": 5}.get(C.courbe, 1)
        if n > 1:
            premier = self.app.secondes - len(vals)
            vals = [round(sum(g) / len(g)) for g in ([v for _, v in g] for _, g in
                                                     groupby(enumerate(vals, premier), key=lambda x: x[0] // n))]
        return vals

    def recalculer(self, nouveau=True):
        """Une fois par seconde : redessine la courbe entière, une marge en plus à droite."""
        w, h, s, vals = self.w, self.h, C.s, self._valeurs()
        gauche, droite, haut, bas = round(34 * s), round(w - 10 * s), 10 * s, h - 10 * s
        self.reste, self.bande, self.bornes = 0.0, None, (gauche, droite)
        if len(vals) < 3:
            p = Peintre(w, h, C.PANEL, 1)
            p.create_text(0, h / 2, anchor="w", fill=C.MUTED, font=pol(13),
                          text=T("Your curve appears here as soon as you play.", "Ta courbe s'affiche ici dès que tu joues."))
            self._montrer(p.finir())
            return
        vmin, vmax, pas = dessin.echelle(min(vals), max(vals))
        axe = Peintre(w, h, C.PANEL, 1)
        y = dessin.grille(axe, gauche, droite, haut, bas, vmin, vmax, pas, s)
        self.axe = axe.finir()
        n, maxi = len(vals), max(len(vals), {"batons": 41, "points": 25}.get(C.courbe, 120))
        large = droite - gauche
        self.pas_x = large / (maxi - 1)
        glisse = nouveau and maxi >= 120 and animation.moteur.actif and animation.moteur.visible()
        marge = int(self.pas_x) + 3 if glisse else int(8 * s)
        p = Peintre(large + marge, h, C.PANEL, self.K)
        dessin.grille(p, 0, large + marge, haut, bas, vmin, vmax, pas, s, False)
        bout = large + (self.pas_x if glisse else 0)
        pts = [(bout - (n - 1 - i) * self.pas_x, y(v)) for i, v in enumerate(vals)]
        dessin.courbe(p, pts, bas, s, dernier=not glisse)
        self.bande, self.phases = p.im, {}
        self.ys = pts[-2][1], pts[-1][1]
        self.reste = self.pas_x if glisse else 0.0
        self.glisse, self._vu = glisse, None
        self._peindre()

    def avancer(self, dt):
        if self.bande and self.glisse and self.reste > 0:
            self.reste = max(0.0, self.reste - self.pas_x * dt)
            self._peindre()

    def _peindre(self):
        """N'affiche que si la courbe a bougé d'au moins une fraction de pixel."""
        k, (gauche, droite), h = self.K, self.bornes, self.h
        parcouru = round((self.pas_x - self.reste) * k) if self.glisse else 0
        if parcouru == self._vu:
            return
        self._vu, (x, phase) = parcouru, divmod(parcouru, k)
        if phase not in self.phases:
            l = (self.bande.width - phase) // k
            self.phases[phase] = self.bande.reduce(k, (phase, 0, phase + l * k, h * k))
        im = self.axe.copy()
        im.paste(self.phases[phase].crop((x, 0, x + droite - gauche + (0 if self.glisse else int(8 * C.s)), h)), (gauche, 0))
        if self.glisse:
            avance = 1 - self.reste / self.pas_x
            dessin.tete(im, droite, self.ys[0] + (self.ys[1] - self.ys[0]) * avance, C.s)
        self._montrer(im)


class Accueil(Page):
    def __init__(self, app):
        super().__init__(app)
        self.hero = self.courbe = None
        self._version, self._figures = None, None

    # --- Contenu ---
    def composer(self, anime=False):
        app, w = self.app, self.largeur
        if self.hero is None or self.hero.w != w:  # le décor et la courbe survivent aux changements de contenu
            self.hero, self.courbe = Bandeau(app, w, self.hero.vie.t if self.hero else 0.0), None
        self._version = app.suivi.version
        self._lire_figures(app.etat)
        self.zone.vider()
        f = Flux(self.zone, 0, px(24), w)
        self._questions(f)
        f.bas(self.hero, 0, 14)
        with Groupe(f, T("Last two minutes", "Les deux dernières minutes"), apres=18) as g:
            if self.courbe is None:
                self.courbe = CourbeDirecte(app, g.l)
            f.bas(self.courbe, 0, 12)
        self.titre_partie = f.bas(Texte(titre(self._figures[0]), 14, True, genre="titre" if C.capitales or C.cle == "neon" else "ui"), 0, 6)
        self.chiffres = f.bas(rang_chiffres(w, lambda: self._figures[1], 25, 56, filets=True), 0, 22)
        self._dernieres(f, anime)
        self.zone.finir(px(18))

    def revenir(self):
        """La page revient à l'écran."""
        animation.moteur.ambiance("direct", self._vivre)

    def cacher(self):
        animation.moteur.oublier("direct")

    def affiner(self):
        self.hero.fond = fond_bandeau(self.hero.w, self.hero.h, C.cle, C.clair, C.s)
        self.hero.changer()

    def _vivre(self, dt):
        self.hero.avancer(dt)
        self.courbe.avancer(dt)

    def direct(self, e):
        """Appelé à chaque rafraîchissement."""
        change = self.hero.lire(e)
        if not animation.moteur.actif or not animation.moteur.visible() and time.monotonic() - self.hero.ne > .8:
            self.hero.poser(change)
        else:
            self.hero.pose_faite = False

    # --- Chiffres de la partie ---
    def _lire_figures(self, e):
        noms = {"avg": T("average", "moyenne"), "peak": "peak", "low": "low", "actions": "actions", "duree": T("play time", "temps de jeu")}
        if e.session:
            s, minutes = e.session, e.session.minutes
            v = {"avg": round(s.moyenne) if s.duree >= 60 else "–", "peak": round(max(minutes)) if minutes else "–",
                 "low": round(min(minutes)) if minutes else "–", "actions": s.actions, "duree": chrono(s.duree)}
            entete = T("This session", "Cette partie")
        else:
            der = self.app.stats.dernieres_sessions(1)
            if der:
                nom, _, s = der[0]
                v = {"avg": s["avg"], "peak": s["peak"], "low": s["low"] or "–", "actions": s["actions"], "duree": chrono(s["duration"])}
                entete = T(f"Last session, {nom}", f"Dernière partie, {nom}")
            else:
                v, entete = dict.fromkeys(noms, "–"), T("No session yet", "Pas encore de partie")
        nouvelles = entete, [(v[c], n, C.ACC_T if c == "avg" and not C.filet else C.TXT) for c, n in noms.items()]
        change, self._figures = nouvelles != self._figures, nouvelles
        return change

    # --- Une fois par seconde ---
    def seconde(self, e):
        avant = self._figures[0]
        if self._lire_figures(e):
            if self._figures[0] != avant:
                self.titre_partie.ecrire(titre(self._figures[0]))
            self.chiffres.changer()
        if e.actif:
            self.courbe.recalculer()
        if self.app.suivi.version != self._version:
            self.recomposer()

    def _questions(self, f):
        for exe, a in self.app.stats.de_categorie(DOUTE)[:3]:
            with Groupe(f, avant=True, apres=12):
                rep = Bloc.rang([Bouton(T("Yes, count it", "Oui, compte-le"), lambda x=exe: self._repondre(x, True), "plein", 130, fond=C.FIELD),
                                 Bouton(T("No, ignore it", "Non, ignore-le"), lambda x=exe: self._repondre(x, False), "trait", 130, fond=C.FIELD)])
                l = (f.w - rep.w) / C.s - 16
                question = Texte(T(f"Is {a['name']} a game?", f"{a['name']}, c'est un jeu ?"), 15, True, largeur=l)
                detail = Texte(T(f"{exe} runs in full screen, but I don't know it.", f"{exe} tourne en plein écran, mais je ne le connais pas."),
                               12, couleur=C.MUTED, largeur=l)
                haut = max(question.h + detail.h, rep.h)
                f.poser(question, 0, (haut - question.h - detail.h) // 2)
                f.poser(detail, 0, (haut - question.h - detail.h) // 2 + question.h)
                f.poser(rep, 0, (haut - rep.h) // 2, True)
                f.y += haut + px(14)

    def _repondre(self, exe, jeu):
        self.app.suivi.choisir(exe, jeu)
        self.recomposer()

    def _dernieres(self, f, anime):
        jour = agreger(self.app.stats.aujourd_hui())
        f.titre_bloc(T("Latest sessions", "Dernières parties"),
                     Texte(T(f"Today: {duree(jour['temps'])} played, {jour['avg']} average",
                             f"Aujourd'hui : {duree(jour['temps'])} de jeu, {jour['avg']} de moyenne"), 12, couleur=C.MUTED) if jour["n"] else None)
        sessions = self.app.stats.dernieres_sessions(5)
        if not sessions:
            f.bas(Texte(T("Sessions longer than a minute are saved when you leave the game.",
                          "Les parties de plus d'une minute sont enregistrées quand tu quittes le jeu."), 13, couleur=C.MUTED, largeur=560))
            return
        maxi = max(s["peak"] for _, _, s in sessions) or 1
        for i, (nom, exe, partie) in enumerate(sessions):
            def dessiner(p, w, h, s, nom=nom, partie=partie):
                m, y, f = (4 if C.filet else 16) * s, h / 2, pol(14, "ui", True)
                p.create_text(m, y, text=couper(nom, f, 170 * s), font=f, fill=C.TXT, anchor="w")
                p.create_text(m + 182 * s, y, text=f"{il_y_a(partie['end'])}, {duree(partie['duration'])}", font=pol(12), fill=C.MUTED, anchor="w")
                dessin.barre(p, m + 366 * s, w - m - 66 * s, y, partie["avg"] / maxi * p.avance, partie["peak"] / maxi * p.avance, s)
                p.create_text(w - m, y, text=str(partie["avg"]), font=pol(18, "chiffre", True), fill=C.TXT if C.filet else C.ACC_T, anchor="e")
            f.bas(ligne_carte(f.w, 46, dessiner, lambda x=exe: self.app.ouvrir_jeu(x), 520 if anime else 0, 60 * i), 0, 6)
