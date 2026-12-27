"""Mises à jour : proposées, jamais installées sans l'accord de l'utilisateur."""
import json
import re
import threading

import lightapm
from noyau import URL_VERSION, VERSION
from noyau.chemins import journaliser
from noyau.config import cfg
from noyau.langue import T


def numero(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


class MiseAJour:
    """Le travail se fait en arrière-plan ; les résultats arrivent dans `demandes`, lues par l'interface."""

    def __init__(self, demandes):
        self.demandes, self.statut, self.manifeste = demandes, "", None

    def verifier(self, manuel=False):
        def travail():
            try:
                m = json.loads(lightapm.telecharger(cfg["update_url"] or URL_VERSION, 10))
                if numero(m["version"]) > numero(VERSION):
                    self.manifeste = m
                    self.statut = T(f"Version {m['version']} is available", f"La version {m['version']} est disponible")
                    self.demandes.append(("maj_dispo", manuel))
                    return
                self.statut = T("You're up to date", "Tu es à jour")
            except Exception as e:
                self.statut = T(f"Couldn't check ({e.__class__.__name__})", f"Vérification impossible ({e.__class__.__name__})")
            self.demandes.append(("maj_statut",))

        threading.Thread(target=travail, daemon=True).start()

    def notes(self):
        m = self.manifeste
        return (m.get("notes_fr") if cfg["language"] == "fr" else None) or m.get("notes") or []

    def installer(self):
        def travail():
            try:
                lightapm.installer(self.manifeste, lambda part: self.demandes.append(("maj_progres", part)))
                self.demandes.append(("maj_faite",))
            except Exception as e:
                journaliser()
                self.demandes.append(("maj_echec", T(f"The update failed: {e}", f"La mise à jour a échoué : {e}")))

        threading.Thread(target=travail, daemon=True).start()
