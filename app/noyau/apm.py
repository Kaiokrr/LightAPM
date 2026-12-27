"""Compteur d'APM.

Tout est mesuré en « temps actif » : une horloge qui n'avance que lorsqu'il faut compter (en jeu, pas AFK,
pas en pause). Quand elle s'arrête, l'APM se fige ; quand elle repart, il reprend exactement où il en était.
"""
import threading
import time
from collections import deque

MIN_FENETRE = 30.0  # au démarrage, on divise par au moins 30 s : pas de faux pic les premières secondes


class Compteur:
    def __init__(self, cfg, horloge=time.monotonic):
        self.cfg, self.horloge = cfg, horloge
        self.verrou = threading.RLock()  # les actions arrivent du thread d'écoute
        self.actions = deque()  # instants (temps actif) des actions récentes
        self.total = 0
        self.ouvert = False  # faut-il compter en ce moment ?
        self.en_pause = False  # pause demandée par l'utilisateur
        self._acquis = 0.0  # temps actif accumulé jusqu'à _depuis
        self._depuis = self._dernier = horloge()
        self._origine = 0.0  # temps actif au début du calcul en cours

    # --- Horloge de temps actif ---
    def _temps(self, t):
        if not self.ouvert or self.en_pause:
            return self._acquis
        return self._acquis + max(0.0, min(t, self._dernier + self.cfg["afk_delay"]) - self._depuis)

    def temps_actif(self):
        with self.verrou:
            return self._temps(self.horloge())

    def _figer(self, t):
        self._acquis, self._depuis = self._temps(t), t

    def ouvrir(self, ouvert):
        """Commence ou arrête de compter (entrée / sortie de jeu)."""
        with self.verrou:
            if ouvert == self.ouvert:
                return
            t = self.horloge()
            self._figer(t)
            self.ouvert = ouvert
            if ouvert:
                self._dernier = t

    def basculer_pause(self):
        with self.verrou:
            t = self.horloge()
            self._figer(t)
            self.en_pause = not self.en_pause
            self._dernier = t
            return self.en_pause

    def repartir(self):
        """Oublie l'historique (on change de jeu : l'APM du précédent n'a plus de sens)."""
        with self.verrou:
            t = self.horloge()
            self._figer(t)
            self.actions.clear()
            self._origine = self._acquis

    # --- Entrées ---
    def activite(self, t=None):
        """L'utilisateur a bougé (touche, clic, souris) : sort de l'AFK."""
        with self.verrou:
            t = self.horloge() if t is None else t
            if t > self._dernier + self.cfg["afk_delay"]:
                self._figer(t)
            self._dernier = max(self._dernier, t)

    def action(self):
        with self.verrou:
            t = self.horloge()
            self.activite(t)
            if self.ouvert and not self.en_pause:
                self.actions.append(self._temps(t))
                self.total += 1

    # --- Lecture ---
    @property
    def afk(self):
        return self.horloge() - self._dernier > self.cfg["afk_delay"]

    def lire(self):
        """(APM, calibrage) : `calibrage` tant que la fenêtre de calcul n'est pas encore pleine."""
        with self.verrou:
            t, fenetre = self._temps(self.horloge()), self.cfg["window"]
            while self.actions and self.actions[0] < t - fenetre:
                self.actions.popleft()
            ecoule = t - self._origine
            duree = max(min(ecoule, fenetre), min(MIN_FENETRE, fenetre))
            return round(len(self.actions) * 60 / duree), ecoule < fenetre
