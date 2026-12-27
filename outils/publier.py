"""Prépare une nouvelle version : vérifie que tout est cohérent et écrit version.json.

    python outils/publier.py

Avant : change VERSION dans app/noyau/__init__.py et app/lightapm.py, et ajoute les nouveautés dans
app/noyau/nouveautes.py. Après : envoie tout sur GitHub (branche main). Au prochain démarrage, l'app propose
la mise à jour et vérifie chaque fichier grâce aux empreintes écrites ici.
"""
import hashlib
import json
import os
import re
import sys
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://raw.githubusercontent.com/Kaiokrr/LightAPM/main/"
TEXTES = (".py", ".txt", ".md")


def lire(chemin):
    """Contenu tel qu'il sera sur GitHub (fins de ligne Unix, voir .gitattributes)."""
    with open(chemin, "rb") as f:
        brut = f.read()
    return brut.replace(b"\r\n", b"\n") if chemin.endswith(TEXTES) else brut


def fichiers():
    for dossier, sous, noms in os.walk(os.path.join(RACINE, "app")):
        sous[:] = sorted(d for d in sous if d != "__pycache__")
        for nom in sorted(noms):
            if not nom.endswith((".pyc", ".bak", ".new")):
                yield os.path.join(dossier, nom)


def main():
    versions = {re.search(r'^VERSION = "(.+?)"', lire(os.path.join(RACINE, "app", p)).decode(), re.M).group(1)
                for p in ("lightapm.py", os.path.join("noyau", "__init__.py"))}
    if len(versions) != 1:
        sys.exit(f"Les deux VERSION sont différentes : {versions}")
    version = versions.pop()
    sys.path[:0] = [os.path.join(RACINE, "app"), RACINE]
    from noyau.nouveautes import NOUVEAUTES
    if version not in NOUVEAUTES:
        sys.exit(f"Ajoute les nouveautés de la {version} dans app/noyau/nouveautes.py")
    if not unittest.main(module=None, argv=["tests", "discover", "-s", RACINE, "-q"], exit=False).result.wasSuccessful():
        sys.exit("Des tests échouent : rien n'a été écrit.")
    empreintes = {os.path.relpath(c, RACINE).replace(os.sep, "/"): hashlib.sha256(lire(c)).hexdigest()
                  for c in fichiers()}
    with open(os.path.join(RACINE, "version.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": version, "url": BASE + "app/lightapm.py", "base": BASE,
                   "notes": NOUVEAUTES[version]["en"], "notes_fr": NOUVEAUTES[version]["fr"], "files": empreintes},
                  f, ensure_ascii=False, indent=2)
        f.write("\n")
    for nom in ("README.md", "README.fr.md"):  # le numéro affiché en haut des README
        chemin = os.path.join(RACINE, nom)
        if os.path.exists(chemin):
            texte = re.sub(r"badge/version-[\d.]+-", f"badge/version-{version}-", lire(chemin).decode("utf-8"))
            with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                f.write(texte)
    print(f"version.json prêt : {version}, {len(empreintes)} fichiers.")


if __name__ == "__main__":
    main()
