"""Emplacements des fichiers, journal d'erreurs et écriture sûre."""
import json
import os
import sys
import threading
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
FORMES = os.path.join(ASSETS, "lightapm_formes.png")  # le logo en deux formes, recolorées par le thème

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


# Les écritures partent dans un thread : un disque lent, OneDrive ou un antivirus ne figent plus la fenêtre.
_a_ecrire, _verrou, _au_travail = {}, threading.Condition(), False


def ecrire_json(chemin, donnees, **options):
    """Programme l'écriture. Si le même fichier est redemandé entre-temps, seule la dernière version compte."""
    global _au_travail
    contenu = json.dumps(donnees, ensure_ascii=False, **options)
    with _verrou:
        _a_ecrire[chemin] = contenu
        if not _au_travail:
            _au_travail = True
            threading.Thread(target=_ecrivain, name="ecriture").start()  # pas « daemon » : Python l'attend avant de quitter


def _ecrivain():
    global _au_travail
    while True:
        with _verrou:
            if not _a_ecrire:
                _au_travail = False
                _verrou.notify_all()
                return
            chemin = next(iter(_a_ecrire))
            contenu = _a_ecrire.pop(chemin)
        _ecrire(chemin, contenu)


def _ecrire(chemin, contenu):
    """Écrit à côté puis remplace d'un coup : une coupure de courant ne laisse jamais un fichier à moitié écrit."""
    tmp = chemin + ".tmp"
    for essai in range(6):  # OneDrive ou l'antivirus tiennent parfois le fichier un instant
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(contenu)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == 5:
                journaliser()
            time.sleep(.1 * (essai + 1))
        except OSError:
            journaliser()
            return


def attendre_ecritures(maxi=5.0):
    """À la fermeture, ou avant de relire : tout est sur le disque quand cette fonction revient."""
    with _verrou:
        _verrou.wait_for(lambda: not _au_travail, maxi)


def lire_json(chemin):
    attendre_ecritures()
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)
