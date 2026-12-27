"""Emplacements des fichiers, journal d'erreurs et écriture sûre."""
import json
import os
import sys
import time
import traceback

WIN = sys.platform == "win32"
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # app/
RACINE = os.path.dirname(APP)  # racine du projet (lightAPM.exe, README…)
ASSETS = os.path.join(APP, "assets")
POLICES = os.path.join(ASSETS, "polices")
DATA = os.environ.get("LIGHTAPM_DATA") or os.path.join(RACINE, "data")  # données perso, jamais publiées
os.makedirs(DATA, exist_ok=True)

ENTREE = os.path.join(APP, "lightapm.py")
LANCEUR = os.path.join(RACINE, "lightAPM.exe")
CONFIG = os.path.join(DATA, "config.json")
STATS = os.path.join(DATA, "stats.json")
JOURNAL = os.path.join(DATA, "lightapm.log")
APPEL = os.path.join(DATA, "afficher.flag")  # un 2e lancement demande à l'instance ouverte de se montrer
ICO = os.path.join(ASSETS, "lightapm_icon.ico")
TUILE = os.path.join(ASSETS, "lightapm_tile.png")
LOGO = os.path.join(ASSETS, "lightapm_logo.png")

TAILLE_MAX_JOURNAL = 256 * 1024


def journaliser(*exc):
    """Écrit une erreur dans data/lightapm.log (sans argument : l'exception en cours)."""
    exc = exc or sys.exc_info()
    try:
        if os.path.exists(JOURNAL) and os.path.getsize(JOURNAL) > TAILLE_MAX_JOURNAL:
            os.replace(JOURNAL, JOURNAL + ".ancien")
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n") + "".join(traceback.format_exception(*exc)) + "\n")
    except Exception:
        pass


def ecrire_json(chemin, donnees, **options):
    """Écrit à côté puis remplace d'un coup : une coupure de courant ne laisse jamais un fichier à moitié écrit."""
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, **options)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, chemin)


def lire_json(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)
