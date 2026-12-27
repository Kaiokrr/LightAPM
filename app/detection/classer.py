"""Décide si une fenêtre est un jeu.

Du plus sûr au moins sûr : ton choix, les listes connues, les bibliothèques de jeux, la Game Bar, puis les
traces laissées par un moteur de jeu à côté du programme. Être en plein écran ne suffit jamais : une capture
d'écran ou une vidéo le sont aussi. Dans ce cas, et seulement dans ce cas, on te pose la question.
"""
import glob
import os
from dataclasses import dataclass

from detection import listes
from detection.bibliotheques import Bibliotheques, norme
from noyau.chemins import journaliser

JEU, IGNORE, DOUTE = "jeux", "ignore", "doute"

# Fichiers posés à côté du .exe par les moteurs de jeu et les anti-triche
TRACES = ("UnityPlayer.dll", "GameAssembly.dll", "UnityCrashHandler64.exe", "UnityCrashHandler32.exe", "steam_api64.dll",
          "steam_api.dll", "steam_appid.txt", "MicrosoftGame.config", "data.win", "EasyAntiCheat", "BattlEye",
          "EOSSDK-Win64-Shipping.dll", "GalaxyPeer64.dll", "Galaxy64.dll", "rgss3a", "RGSS301.dll", "renpy",
          "D3D12\\D3D12Core.dll", "bink2w64.dll")


@dataclass(frozen=True)
class Verdict:
    categorie: str  # JEU, IGNORE ou DOUTE
    raison: str = ""  # clé d'explication, voir RAISONS dans interface/jeux.py
    detail: str = ""  # boutique, ou nom trouvé
    nom: str = ""  # nom du jeu quand la bibliothèque le donne

    @property
    def jeu(self):
        return self.categorie == JEU


class Detecteur:
    def __init__(self, choix, bibliotheques=None, systeme=None):
        """`choix(exe)` renvoie la catégorie décidée par l'utilisateur, ou None."""
        self.choix = choix
        self.biblio = bibliotheques or Bibliotheques()
        self.systeme = norme(systeme or os.environ.get("SystemRoot", r"C:\Windows")) + "\\"
        self._traces = {}  # dossier -> trace trouvée (les fichiers ne bougent pas)

    def classer(self, f):
        voulu = self.choix(f.exe)
        if voulu in (JEU, IGNORE):
            return Verdict(voulu, "choix")
        chemin = norme(f.chemin)
        # 1. Ce qui n'est jamais un jeu
        if f.exe in listes.IGNORES:
            return Verdict(IGNORE, "connu")
        if chemin.startswith(self.systeme):
            return Verdict(IGNORE, "systeme")
        if f.exe not in listes.JEUX and any(m in f.exe for m in listes.UTILITAIRES):
            return Verdict(IGNORE, "utilitaire")
        if any("\\" + d in chemin for d in listes.DOSSIERS_OUTILS):
            return Verdict(IGNORE, "outil")
        # 2. Ce qui en est un à coup sûr
        trouve = self.biblio.trouver(f.chemin) if chemin else None
        if f.exe in listes.JEUX:
            return Verdict(JEU, "connu", nom=listes.JEUX[f.exe])
        if trouve:
            return Verdict(JEU, "bibliotheque", trouve[0], trouve[1])
        if chemin in self.biblio.programmes:
            return Verdict(JEU, "windows")
        if f.exe == "javaw.exe" or f.exe.startswith("gta5_") or "gtaprocess" in f.exe:
            return self._cas_particulier(f)
        if any(d in chemin + "\\" for d in listes.DOSSIERS_JEUX):
            return Verdict(JEU, "dossier")
        # 3. Un moteur de jeu laisse des traces
        trace = "shipping.exe" if f.exe.endswith("-shipping.exe") else self._trace(f.chemin)
        if trace:
            return Verdict(JEU, "moteur", trace)
        # 4. Aucune preuve : une vraie fenêtre en plein écran mérite une question, le reste est ignoré
        if (f.plein_ecran and not f.outil) or f.exclusif:
            return Verdict(DOUTE, "plein_ecran")
        return Verdict(IGNORE, "inconnu")

    @staticmethod
    def _cas_particulier(f):
        if f.exe != "javaw.exe":
            return Verdict(JEU, "connu", nom="GTA V (FiveM)")
        if f.titre.startswith("Minecraft") or f.classe in ("GLFW30", "LWJGL"):  # Java sert à tout, pas qu'à Minecraft
            return Verdict(JEU, "connu", nom="Minecraft")
        return Verdict(IGNORE, "inconnu")

    def _trace(self, chemin):
        dossier = os.path.dirname(chemin)
        if not dossier:
            return ""
        if dossier not in self._traces:
            self._traces[dossier] = self._chercher(dossier, os.path.splitext(os.path.basename(chemin))[0])
        return self._traces[dossier]

    @staticmethod
    def _chercher(dossier, base):
        try:
            for trace in TRACES:
                if os.path.exists(os.path.join(dossier, trace)):
                    return trace
            if os.path.isdir(os.path.join(dossier, base + "_Data", "Managed")):
                return "Unity"
            if os.path.exists(os.path.join(dossier, base + ".pck")):
                return "Godot"
            # Les jeux Xbox ont leur fiche à la racine du paquet, parfois plusieurs dossiers plus haut
            haut = dossier
            for _ in range(4):
                haut = os.path.dirname(haut)
                if os.path.exists(os.path.join(haut, "MicrosoftGame.config")):
                    return "MicrosoftGame.config"
            if glob.glob(os.path.join(glob.escape(dossier), "*.rgss*")):
                return "RPG Maker"
        except OSError:
            journaliser()
        return ""
