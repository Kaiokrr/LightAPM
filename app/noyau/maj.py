"""Mises à jour : cherchées sur GitHub, proposées, jamais installées sans l'accord de l'utilisateur.

L'app lit `version.json` sur la branche main du dépôt. Dès qu'une version plus récente y est envoyée, elle est
proposée au démarrage suivant, ou en cours de route si lightAPM reste ouvert.
"""
import json
import re
import threading
import time

import lightapm
from noyau import URL_VERSION, VERSION
from noyau.chemins import journaliser
from noyau.config import cfg
from noyau.langue import T

INTERVALLE = 4 * 3600  # l'app peut rester ouverte des jours dans la zone de notification
NOUVEL_ESSAI = 10 * 60  # pas d'Internet (PC qui vient de démarrer…) : on réessaie plus vite


def numero(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


class MiseAJour:
    """Le travail se fait en arrière-plan ; les résultats arrivent dans `demandes`, lues par l'interface."""

    def __init__(self, demandes, version=VERSION, horloge=time.monotonic):
        self.demandes, self.version, self.horloge = demandes, version, horloge
        self.etat = ""  # "", cherche, a_jour, dispo, erreur, installe
        self.manifeste = None  # contenu de version.json quand une mise à jour existe
        self.refusee = ""  # version déjà refusée depuis le démarrage : on n'insiste pas
        self.prochaine = horloge() + 5  # laisse l'app s'ouvrir tranquillement

    @property
    def statut(self):
        nouvelle = self.manifeste["version"] if self.manifeste else ""
        return {"": T("Not checked yet", "Pas encore vérifié"),
                "cherche": T("Checking…", "Recherche en cours…"),
                "a_jour": T("You're up to date", "Tu es à jour"),
                "dispo": T(f"Version {nouvelle} is available", f"La version {nouvelle} est disponible"),
                "erreur": T("Couldn't reach GitHub. Check your connection.", "GitHub est injoignable. Vérifie ta connexion."),
                "installe": T("Installing…", "Installation en cours…")}[self.etat]

    @property
    def dispo(self):
        return self.etat == "dispo"

    @property
    def a_proposer(self):
        return self.dispo and self.manifeste["version"] != self.refusee

    def c_est_l_heure(self):
        """Faut-il chercher maintenant ? (recherche automatique, si elle est activée)"""
        return cfg["check_updates"] and self.etat not in ("cherche", "dispo", "installe") \
            and self.horloge() >= self.prochaine

    def chercher(self, manuel=False):
        if self.etat in ("cherche", "installe"):
            return
        self.etat = "cherche"
        if manuel:
            self.refusee = ""

        def travail():
            try:
                m = json.loads(lightapm.telecharger(cfg["update_url"] or URL_VERSION, 10))
                nouvelle = numero(m["version"]) > numero(self.version)
                self.manifeste = m if nouvelle else None
                self.etat = "dispo" if nouvelle else "a_jour"
                self.prochaine = self.horloge() + INTERVALLE
            except Exception:  # hors ligne, GitHub en panne, fichier illisible
                self.manifeste, self.etat = None, "erreur"
                self.prochaine = self.horloge() + NOUVEL_ESSAI
            self.demandes.append(("maj_etat", manuel))

        threading.Thread(target=travail, daemon=True).start()

    def refuser(self):
        self.refusee = self.manifeste["version"]

    def notes(self):
        m = self.manifeste
        return (m.get("notes_fr") if cfg["language"] == "fr" else None) or m.get("notes") or []

    def installer(self):
        if self.etat == "installe":
            return
        self.etat = "installe"

        def travail():
            try:
                lightapm.installer(self.manifeste, lambda part: self.demandes.append(("maj_progres", part)))
                self.demandes.append(("maj_faite",))
            except Exception as e:
                journaliser()
                self.etat = "dispo"
                self.demandes.append(("maj_echec", T(f"The update failed, nothing was changed. {e}",
                                                     f"La mise à jour a échoué, rien n'a été modifié. {e}")))

        threading.Thread(target=travail, daemon=True).start()
