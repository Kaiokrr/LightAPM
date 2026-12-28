"""Moteur d'animation : une seule horloge pour toute l'app, arrêtée dès que plus rien ne bouge.

    animer("cle", 200, lambda t: ..., fin=...)   appelle la fonction avec t de 0 à 1
    ambiance("cle", lambda dt: ...)              mouvement continu (décor), tant que `visible()` est vrai
"""
import ctypes
import tkinter as tk
import time

from noyau.chemins import WIN, journaliser
from noyau.config import cfg

IMAGES = (1 / 60, 1 / 30, 1 / 20)  # rythmes possibles : on descend tout seul si le PC ne suit pas
REPIT = .2  # s laissées à une nouvelle page pour se peindre avant que son décor ne bouge


# ---------- Courbes : 0 -> 1 ----------
def douce(t):
    """Départ franc, arrivée en douceur."""
    return 1 - (1 - t) ** 3


def aller_retour(t):
    return t * t * (3 - 2 * t)


def rebond(t):
    """Dépasse un peu la cible avant de s'y poser."""
    c = 1.4
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def windows_anime():
    """Respecte « Effets d'animation » de Windows (Accessibilité)."""
    if not WIN:
        return True
    oui = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(oui), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(oui.value)


class Moteur:
    def __init__(self, root):
        self.root, self.taches, self.ambiances = root, {}, {}
        self.visible = lambda: True  # la fenêtre est-elle regardée ? (décor à l'arrêt sinon)
        self.apres = []  # appelés une fois par image, quand toutes les animations ont avancé
        self._job, self._permis, self._relu = None, True, 0.0
        self.rythme, self._cout, self._depuis, self._precis = 0, 0.0, 0.0, False
        self.retenu, self._avant = False, 0.0  # retenu : tout attend, sauf le voile et l'overlay

    def permis(self):
        if time.monotonic() - self._relu > 5:
            self._relu, self._permis = time.monotonic(), windows_anime()
        return self._permis

    @property
    def actif(self):
        return cfg["animations"] and self.permis()

    # --- Animations courtes ---
    def animer(self, cle, duree, pas, courbe=douce, fin=None, delai=0, force=None):
        """Relancer la même clé remplace l'animation en cours. `force` : remplace le réglage général."""
        if not (self.actif if force is None else force) or duree <= 0:
            self.taches.pop(cle, None)
            self._appeler(pas, 1.0)
            if fin:
                self._appeler(fin)
            return
        self.taches[cle] = [time.perf_counter() + delai / 1000, duree / 1000, pas, courbe, fin]
        self._reveiller()

    def arreter(self, cle):
        self.taches.pop(cle, None)

    def en_cours(self, cle):
        return cle in self.taches

    # --- Mouvements continus ---
    def ambiance(self, cle, pas, fps=60):
        self.ambiances[cle] = [pas, 1 / fps, time.perf_counter() + REPIT]
        self._reveiller()

    def oublier(self, cle):
        self.ambiances.pop(cle, None)

    # --- Horloge ---
    def _reveiller(self):
        if self._job is None:
            self._precision(True)
            self._job = self.root.after(1, self._image)

    def eteindre(self):
        """L'app se ferme."""
        if self._job and self._job != "en cours":
            self.root.after_cancel(self._job)
        self.taches.clear()
        self.ambiances.clear()
        self._precision(False)

    def _precision(self, oui):
        """Sans ça, les minuteries de Windows avancent par bonds de 16 ms : une image sur deux saute."""
        if WIN and oui != self._precis:
            self._precis = oui
            (ctypes.windll.winmm.timeBeginPeriod if oui else ctypes.windll.winmm.timeEndPeriod)(1)

    def _adapter(self, cout):
        """Garde de la marge : si dessiner prend plus de la moitié du temps, on affiche moins d'images, régulières."""
        self._cout += (min(cout, .03) - self._cout) * .05  # une page qui se construit n'est pas un PC lent
        t = time.monotonic()
        if t - self._depuis > 1:
            if self._cout > IMAGES[self.rythme] * .65 and self.rythme < len(IMAGES) - 1:
                self.rythme, self._depuis = self.rythme + 1, t
            elif self.rythme and self._cout < IMAGES[self.rythme - 1] * .45 and t - self._depuis > 3:
                self.rythme, self._depuis = self.rythme - 1, t

    def _image(self):
        self._job = "en cours"  # une animation lancée pendant cette image ne doit pas démarrer une deuxième horloge
        try:
            self._job = self._avancer()
        except tk.TclError:  # la fenêtre vient de se fermer
            self._job = None

    def _avancer(self):
        """Fait avancer tout ce qui bouge. Renvoie le prochain rendez-vous, ou None si plus rien ne bouge."""
        t = time.perf_counter()
        ecoule, self._avant = min(.1, t - self._avant), t
        for cle, tache in list(self.taches.items()):
            if self.retenu and not cle.startswith(("voile", "overlay")):
                tache[0] += ecoule
                continue
            debut, duree, pas, courbe, fin = tache
            if t < debut or self.taches.get(cle) is not tache:
                continue
            x = min(1.0, (t - debut) / duree)
            vivant = self._appeler(pas, courbe(x) if x < 1 else 1.0)
            if (x >= 1 or not vivant) and self.taches.get(cle) is tache:
                del self.taches[cle]
                if fin and vivant:
                    self._appeler(fin)
        for f in self.apres:
            self._appeler(f)
        regarde = bool(self.ambiances) and self.actif and not self.retenu and self.visible()
        if regarde:
            for cle, a in list(self.ambiances.items()):
                if t - a[2] >= a[1] * .7:
                    dt, a[2] = min(.1, t - a[2]), t
                    if not self._appeler(a[0], dt):
                        self.ambiances.pop(cle, None)
        if self.taches or regarde:
            passe = time.perf_counter() - t
            self._adapter(passe)
            return self.root.after(max(1, round((IMAGES[self.rythme] - passe) * 1000)), self._image)
        self._precision(False)
        if self.ambiances:  # personne ne regarde : on vérifie de temps en temps
            return self.root.after(100 if self.retenu else 400, self._image)
        return None

    @staticmethod
    def _appeler(f, *args):
        """Renvoie False si le widget animé n'existe plus."""
        try:
            f(*args)
            return True
        except tk.TclError:
            return False
        except Exception:
            journaliser()
            return False


moteur = None  # créé par la fenêtre principale


def demarrer(root):
    global moteur
    moteur = Moteur(root)
    return moteur


def animer(*args, **kw):
    moteur.animer(*args, **kw)
