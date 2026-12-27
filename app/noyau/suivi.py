"""Suit le jeu au premier plan : ouvre et ferme les sessions, et dit au compteur quand compter."""
import os
import time

from detection import windows
from detection.classer import DOUTE, IGNORE, JEU, Detecteur, Verdict
from noyau.stats import Session

ATTENTE_DOUTE = 20  # secondes en plein écran avant de demander « c'est un jeu ? » (une capture dure moins)
PERIODE = 1.0  # secondes entre deux relectures de la même fenêtre (elle peut passer en plein écran)
SAUVEGARDE = 30


class Suivi:
    """`sur_fin(nom, resume)` est appelé quand une session enregistrée se termine."""

    def __init__(self, cfg, stats, compteur, entrees=None, sur_fin=None, lecteur=windows, horloge=time.monotonic):
        self.cfg, self.stats, self.compteur, self.entrees = cfg, stats, compteur, entrees
        self.sur_fin, self.lecteur, self.horloge = sur_fin or (lambda *_: None), lecteur, horloge
        self.detecteur = Detecteur(stats.categorie_choisie)
        self.ouvertes = {}  # exe -> Session
        self.actuel = None  # exe du jeu (ou du candidat) au premier plan
        self.fenetre, self.verdict = None, Verdict(IGNORE)
        self.dernier_jeu = None
        self._hwnd, self._lu = None, 0.0
        self._doute_depuis = None
        self._t, self._n = compteur.temps_actif(), compteur.total
        self._sauve = horloge()
        self.version = 0  # change quand les stats enregistrées changent (l'interface se rafraîchit)

    # --- Boucle : appelée environ 4 fois par seconde ---
    def tick(self):
        t, n = self.compteur.temps_actif(), self.compteur.total
        dt, dn, self._t, self._n = max(0.0, t - self._t), n - self._n, t, n
        s = self.ouvertes.get(self.actuel)
        if s:
            s.ajouter(dt, dn)
            s.vu = time.time()
        self.detecteur.biblio.actualiser()
        self._regarder()
        self._fermer_finies()
        if self.ouvertes and self.horloge() - self._sauve > SAUVEGARDE:
            self.enregistrer()

    def _regarder(self):
        hwnd, maintenant = self.lecteur.fenetre_active(), self.horloge()
        if hwnd == self._hwnd and maintenant - self._lu < PERIODE:
            return
        if hwnd != self._hwnd and self.entrees:
            self.entrees.oublier_touches()
        self._hwnd, self._lu = hwnd, maintenant
        f = self.lecteur.decrire(hwnd) if self.cfg["track_apps"] else None
        if f and self.cfg["screens"] == "principal" and not f.ecran_principal:
            f = None
        self.fenetre = f
        self.verdict = self.detecteur.classer(f) if f else Verdict(IGNORE)
        self._entrer(self._a_suivre(f, maintenant))

    def _a_suivre(self, f, maintenant):
        """exe à suivre, ou None. Un programme inconnu n'est retenu qu'après un moment en plein écran."""
        if self.verdict.categorie == DOUTE and self.cfg["ask_unknown"]:
            if self._doute_depuis is None or self._doute_depuis[0] != f.exe:
                self._doute_depuis = (f.exe, maintenant)
            connu = f.exe in self.stats.apps
            return f.exe if connu or maintenant - self._doute_depuis[1] >= ATTENTE_DOUTE else None
        self._doute_depuis = None
        if f and self.verdict.categorie == IGNORE and f.exe in self.ouvertes and self.verdict.raison == "inconnu" \
                and self.stats.apps.get(f.exe, {}).get("cat") == DOUTE:
            return f.exe  # candidat sorti du plein écran : sa session continue en attendant la réponse
        return f.exe if self.verdict.jeu else None

    def _entrer(self, exe):
        """Le programme suivi au premier plan est maintenant `exe` (None : aucun)."""
        if exe:
            f, v = self.fenetre, self.verdict
            s = self.ouvertes.get(exe)
            if s and s.pid != f.pid and not self.lecteur.processus_vivant(s.pid):  # jeu relancé
                self._fermer(s)
                s = None
            if not s:
                nom = v.nom or windows.nom_programme(f.chemin, f.exe)
                cat = JEU if v.jeu else DOUTE
                if exe not in self.stats.apps or self.stats.apps[exe]["cat"] != cat:
                    self.version += 1
                self.stats.inscrire(exe, f.chemin, nom, cat)
                self.ouvertes[exe] = Session(exe, f.pid)
            if exe != self.dernier_jeu:
                self.compteur.repartir()
                self.dernier_jeu = exe
        self.actuel = exe
        self.compteur.ouvrir(bool(exe) or not self.cfg["count_only_games"] or not self.cfg["track_apps"])

    def _fermer_finies(self):
        for exe, s in list(self.ouvertes.items()):
            if exe != self.actuel and (time.time() - s.vu > self.cfg["session_gap"] * 60
                                       or not self.lecteur.processus_vivant(s.pid)):
                self._fermer(s)

    def _fermer(self, s, annoncer=True):
        self.ouvertes.pop(s.exe, None)
        a = self.stats.apps.get(s.exe)
        if not a:
            return
        if s.duree < self.cfg["min_session"]:
            if a["cat"] == DOUTE and not a["sessions"]:  # trop court pour mériter une question
                self.stats.oublier(s.exe)
                self.version += 1
            return
        r = s.resume()
        a["sessions"].append(r)
        self.enregistrer()
        self.version += 1
        if annoncer and a["cat"] == JEU:
            self.sur_fin(a["name"], r)

    # --- Actions de l'utilisateur ---
    def choisir(self, exe, est_jeu, chemin="", nom=""):
        """« C'est un jeu » / « ce n'est pas un jeu »."""
        self.stats.choisir(exe, JEU if est_jeu else IGNORE, chemin, nom)
        if not est_jeu:
            self.ouvertes.pop(exe, None)
        self._relire()

    def redetecter(self, exe):
        """Oublie la décision de l'utilisateur : la détection automatique reprend la main."""
        a = self.stats.apps.get(exe)
        if a and a["sessions"]:
            a["choix"] = False
            a["cat"] = self.detecteur.classer(windows.Fenetre(exe, a["path"])).categorie
        else:
            self.stats.oublier(exe)
        self._relire()

    def supprimer(self, exe):
        self.stats.oublier(exe)
        self.ouvertes.pop(exe, None)
        self._relire()

    def relire(self):
        """Refait la détection tout de suite (un réglage a changé)."""
        self._hwnd = None

    def _relire(self):
        self.relire()
        self.actuel = self.actuel if self.actuel in self.ouvertes else None
        self.version += 1
        self.enregistrer()

    def enregistrer(self):
        self._sauve = self.horloge()
        self.stats.enregistrer(self.ouvertes.values(), self.cfg["min_session"])

    def arreter(self):
        for s in list(self.ouvertes.values()):
            self._fermer(s, annoncer=False)
        self.enregistrer()

    def reclasser_anciennes(self):
        """Au premier lancement de la 2.0 : applique la nouvelle détection aux stats existantes."""
        if windows.WIN:
            self.detecteur.biblio.relire()

        def classer(exe, chemin):
            v = self.detecteur.classer(windows.Fenetre(exe, chemin))
            if v.jeu or v.raison != "inconnu":
                return v.categorie
            # Aucune preuve : on demande si le programme est encore là, sinon on garde l'ancien classement
            return DOUTE if chemin and os.path.exists(chemin) and self.stats.apps[exe]["cat"] == JEU else \
                (JEU if self.stats.apps[exe]["cat"] == JEU else IGNORE)

        if self.stats.reclasser(classer):
            for a in self.stats.apps.values():  # « League of Legends (TM) Client » -> « League of Legends »
                a["name"] = windows.nettoyer_nom(a["name"]) or a["name"]
            self.enregistrer()
