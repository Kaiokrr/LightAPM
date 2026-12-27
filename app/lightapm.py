"""
lightAPM : ton APM en direct par-dessus tes jeux, et tes stats par jeu.

Lancement normal : lightAPM.exe à la racine du projet (installe ce qu'il faut au premier lancement).
Depuis le code :   pip install -r requirements.txt, puis pythonw app/lightapm.py

    app/lightapm.py    ce fichier : démarre l'app, et la complète après une mise à jour
    app/noyau/         réglages, comptage, sessions, statistiques, mises à jour
    app/detection/     quelle fenêtre est au premier plan, et est-ce un jeu ?
    app/interface/     fenêtre, overlay, thèmes
    app/assets/        logo, icônes et polices
    data/              tes réglages et tes stats (jamais publiés)

Jusqu'à la 1.6, l'app tenait dans ce seul fichier et les mises à jour ne remplaçaient que lui. Il sait donc
aller chercher tout le reste : c'est ce qui permet de passer d'une 1.x à la 2.0 sans rien réinstaller.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request

VERSION = "2.0.0"
APP = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(APP)
URL_VERSION = "https://raw.githubusercontent.com/Kaiokrr/LightAPM/main/version.json"


# ---------- Installation d'une version (utilisée aussi par noyau/maj.py) ----------
def telecharger(url, delai=30):
    req = urllib.request.Request(url, headers={"User-Agent": f"lightAPM/{VERSION}", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=delai) as r:
        return r.read()


def empreinte(chemin):
    try:
        with open(chemin, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def chemin_sur(relatif):
    """Chemin local d'un fichier du projet ; refuse tout ce qui sortirait de app/."""
    chemin = os.path.normpath(os.path.join(RACINE, relatif))
    if not chemin.startswith(APP + os.sep) or not relatif.startswith("app/"):
        raise ValueError(f"chemin refusé : {relatif}")
    return chemin


def installer(manifeste, progres=lambda part: None):
    """Installe la version décrite par `version.json`. Tout est téléchargé et vérifié (SHA-256) avant de
    remplacer le moindre fichier : une coupure en route ne laisse jamais une app à moitié à jour."""
    a_prendre = [(rel, sha) for rel, sha in manifeste["files"].items() if empreinte(chemin_sur(rel)) != sha]
    nouveaux = []
    try:
        for i, (rel, sha) in enumerate(a_prendre):
            brut = telecharger(manifeste["base"] + rel)
            if hashlib.sha256(brut).hexdigest() != sha:
                raise ValueError(f"{rel} : le fichier reçu ne correspond pas, réessaie dans quelques minutes")
            if rel.endswith(".py"):
                compile(brut.decode("utf-8"), rel, "exec")
            cible = chemin_sur(rel)
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            with open(cible + ".new", "wb") as f:
                f.write(brut)
            nouveaux.append(cible)
            progres((i + 1) / len(a_prendre))
        for cible in nouveaux:
            os.replace(cible + ".new", cible)
    finally:
        for cible in nouveaux:
            if os.path.exists(cible + ".new"):
                os.remove(cible + ".new")
    return len(nouveaux)


# ---------- Passage d'une 1.x à la 2.x ----------
def complete():
    """Les dossiers de l'app sont-ils là, et à la même version que ce fichier ?"""
    try:
        with open(os.path.join(APP, "noyau", "__init__.py"), encoding="utf-8") as f:
            return f'VERSION = "{VERSION}"' in f.read()
    except OSError:
        return False


def completer():
    """Télécharge les fichiers manquants derrière une petite fenêtre. Renvoie un message d'erreur, ou ''."""
    import threading
    import tkinter as tk
    try:
        with open(os.path.join(RACINE, "data", "config.json"), encoding="utf-8") as f:
            config = json.load(f)
    except (OSError, ValueError):
        config = {}
    francais = config.get("language") == "fr"
    w = tk.Tk()
    w.title("lightAPM")
    w.configure(bg="#0b0715")
    w.resizable(False, False)
    tk.Label(w, text="Mise à jour de lightAPM…" if francais else "Updating lightAPM…", bg="#0b0715", fg="#f4effd",
             font=("Segoe UI", 12)).pack(padx=40, pady=(26, 12))
    barre = tk.Canvas(w, width=300, height=6, bg="#2a1d44", highlightthickness=0)
    barre.pack(padx=40, pady=(0, 28))
    plein = barre.create_rectangle(0, 0, 0, 6, fill="#a855f7", outline="")
    etat = {"part": 0.0, "fini": False, "erreur": ""}

    def travail():
        try:
            installer(json.loads(telecharger(config.get("update_url") or URL_VERSION)), lambda p: etat.update(part=p))
        except Exception as e:
            etat["erreur"] = str(e) or e.__class__.__name__
        etat["fini"] = True

    def suivre():
        barre.coords(plein, 0, 0, 300 * etat["part"], 6)
        w.destroy() if etat["fini"] else w.after(80, suivre)

    threading.Thread(target=travail, daemon=True).start()
    suivre()
    w.eval("tk::PlaceWindow . center")
    w.mainloop()
    return etat["erreur"]


def revenir_en_arriere(erreur):
    """La mise à jour n'a pas pu se terminer : on remet l'ancienne version, qui marchait."""
    from tkinter import Tk, messagebox
    moi, ancienne = os.path.abspath(__file__), os.path.abspath(__file__) + ".bak"
    w = Tk()
    w.withdraw()
    if os.path.exists(ancienne):
        shutil.copy2(ancienne, moi)
        messagebox.showwarning("lightAPM", f"The update couldn't be completed, your previous version is back.\n"
                                           f"La mise à jour n'a pas abouti, ta version précédente est rétablie.\n\n{erreur}")
        subprocess.Popen([sys.executable, moi, "--restart"], cwd=APP, close_fds=True)
    else:
        messagebox.showerror("lightAPM", "Some files are missing. Download lightAPM again:\n"
                                         "Des fichiers manquent. Retélécharge lightAPM :\n"
                                         f"https://github.com/Kaiokrr/LightAPM/releases/latest\n\n{erreur}")
    w.destroy()


def main():
    if not complete():
        erreur = completer()
        if erreur or not complete():
            revenir_en_arriere(erreur)
            return
    if APP not in sys.path:
        sys.path.insert(0, APP)
    from interface.fenetre import demarrer
    demarrer()


if __name__ == "__main__":
    main()
