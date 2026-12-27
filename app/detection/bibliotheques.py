"""Où les jeux sont installés, d'après Steam, Epic, GOG, Ubisoft, EA, Riot, Xbox et Windows lui-même.

Un programme rangé dans l'un de ces dossiers est un jeu, sans avoir à le deviner.
"""
import glob
import json
import os
import re
import threading
import time

from noyau.chemins import WIN, journaliser

RELECTURE = 600  # secondes : un jeu installé entre-temps est vu au bout de 10 min au plus


def norme(chemin):
    return chemin.replace("/", "\\").rstrip("\\").lower()


def _lire(chemin):
    with open(chemin, encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------- Registre ----------
def _registre(racine, cle, valeur):
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, racine), cle) as k:
            return str(winreg.QueryValueEx(k, valeur)[0])
    except OSError:
        return ""


def _sous_cles(racine, cle):
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, racine), cle) as k:
            return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    except OSError:
        return []


def _installes(cle, *valeurs):
    """Dossiers inscrits par une boutique dans HKLM\\SOFTWARE[\\WOW6432Node]\\<cle>\\<jeu>."""
    for base in ("SOFTWARE\\WOW6432Node\\", "SOFTWARE\\"):
        for jeu in _sous_cles("HKEY_LOCAL_MACHINE", base + cle):
            for v in valeurs:
                chemin = _registre("HKEY_LOCAL_MACHINE", f"{base}{cle}\\{jeu}", v)
                if chemin:
                    yield chemin, ""
                    break


# ---------- Boutiques : chacune donne des (dossier, nom du jeu ou "") ----------
def steam():
    base = _registre("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath") \
        or _registre("HKEY_LOCAL_MACHINE", r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")
    if not base:
        return
    bibliotheques = {base}
    vdf = os.path.join(base, "steamapps", "libraryfolders.vdf")
    if os.path.exists(vdf):
        bibliotheques |= {p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', _lire(vdf))}
    for b in bibliotheques:
        yield from jeux_steam(os.path.join(b, "steamapps"))


def jeux_steam(steamapps):
    for fiche in glob.glob(os.path.join(glob.escape(steamapps), "appmanifest_*.acf")):
        champs = dict(re.findall(r'"(name|installdir)"\s+"([^"]+)"', _lire(fiche)))
        if champs.get("installdir"):
            yield os.path.join(steamapps, "common", champs["installdir"]), champs.get("name", "")


def epic():
    dossier = os.path.expandvars(r"%PROGRAMDATA%\Epic\EpicGamesLauncher\Data\Manifests")
    for fiche in glob.glob(os.path.join(dossier, "*.item")):
        d = json.loads(_lire(fiche))
        if d.get("InstallLocation") and "games" in [c.lower() for c in d.get("AppCategories", ["games"])]:
            yield d["InstallLocation"], d.get("DisplayName", "")


def gog():
    for base in ("SOFTWARE\\WOW6432Node\\", "SOFTWARE\\"):
        for jeu in _sous_cles("HKEY_LOCAL_MACHINE", base + r"GOG.com\Games"):
            cle = f"{base}GOG.com\\Games\\{jeu}"
            chemin = _registre("HKEY_LOCAL_MACHINE", cle, "path")
            if chemin:
                yield chemin, _registre("HKEY_LOCAL_MACHINE", cle, "gameName")


def ubisoft():
    yield from _installes(r"Ubisoft\Launcher\Installs", "InstallDir")


def ea():
    yield from _installes("EA Games", "Install Dir", "InstallDir")
    yield from _installes("Respawn", "Install Dir")


def riot():
    for fiche in glob.glob(os.path.expandvars(r"%PROGRAMDATA%\Riot Games\Metadata\*\*.product_settings.yaml")):
        m = re.search(r'product_install_full_path:\s*"?([^"\r\n]+)', _lire(fiche))
        if m:
            yield m.group(1).strip(), ""


def xbox():
    """Chaque disque avec des jeux Xbox a un fichier .GamingRoot : « RGBX » + 4 octets + dossier en UTF-16."""
    for lettre in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        marque = f"{lettre}:\\.GamingRoot"
        if os.path.exists(marque):
            with open(marque, "rb") as f:
                brut = f.read()
            dossier = brut[8:].decode("utf-16-le", "ignore").split("\0")[0] if brut[:4] == b"RGBX" else "XboxGames"
            yield f"{lettre}:\\{dossier}", ""


def jeux_de_windows():
    """Programmes que la Game Bar de Windows a reconnus comme des jeux."""
    base = r"System\GameConfigStore\Children"
    for cle in _sous_cles("HKEY_CURRENT_USER", base):
        chemin = _registre("HKEY_CURRENT_USER", f"{base}\\{cle}", "MatchedExeFullPath")
        if chemin:
            yield chemin


BOUTIQUES = (("Steam", steam), ("Epic Games", epic), ("GOG", gog), ("Ubisoft Connect", ubisoft), ("EA", ea),
             ("Riot Games", riot), ("Xbox", xbox))


class Bibliotheques:
    """Index des dossiers de jeux, relu de temps en temps en arrière-plan."""

    def __init__(self):
        self.dossiers = {}  # dossier normalisé -> (boutique, nom du jeu)
        self.programmes = set()  # chemins complets connus de la Game Bar
        self.lu = 0.0

    def relire(self):
        dossiers, programmes = {}, set()
        for boutique, lister in BOUTIQUES:
            try:
                for dossier, nom in lister():
                    if len(norme(dossier)) > 3:  # jamais la racine d'un disque
                        dossiers[norme(dossier)] = (boutique, nom)
            except Exception:
                journaliser()
        try:
            programmes = {norme(p) for p in jeux_de_windows()}
        except Exception:
            journaliser()
        self.dossiers, self.programmes = dossiers, programmes

    def actualiser(self):
        """À appeler régulièrement : relit les bibliothèques en arrière-plan quand c'est l'heure."""
        if WIN and (not self.lu or time.monotonic() - self.lu > RELECTURE):
            self.lu = time.monotonic()
            threading.Thread(target=self.relire, daemon=True).start()

    def trouver(self, chemin):
        """(boutique, nom du jeu) si `chemin` est dans un dossier de jeu connu, sinon None."""
        p = norme(chemin)
        while "\\" in p:
            p = p.rsplit("\\", 1)[0]
            if p in self.dossiers:
                return self.dossiers[p]
        return None
