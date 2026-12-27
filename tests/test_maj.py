import tests  # noqa: F401
import functools
import hashlib
import http.server
import json
import os
import tempfile
import threading
import time
import unittest
from collections import deque

import lightapm
from noyau import maj
from noyau.config import cfg


class Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class TestMiseAJour(unittest.TestCase):
    """Un faux GitHub sur ce PC, et un faux dossier lightAPM à mettre à jour."""

    def setUp(self):
        self.github, self.pc = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        self.addCleanup(self.github.cleanup)
        self.addCleanup(self.pc.cleanup)
        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                       functools.partial(Silencieux, directory=self.github.name))
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        self.addCleanup(self.serveur.server_close)
        self.addCleanup(self.serveur.shutdown)
        self.base = f"http://127.0.0.1:{self.serveur.server_port}/"
        anciens = lightapm.APP, lightapm.RACINE, cfg["update_url"]
        self.addCleanup(lambda: (setattr(lightapm, "APP", anciens[0]), setattr(lightapm, "RACINE", anciens[1]),
                                 cfg.update(update_url=anciens[2])))
        lightapm.RACINE, lightapm.APP = self.pc.name, os.path.join(self.pc.name, "app")
        cfg["update_url"] = self.base + "version.json"
        self.ecrire(self.pc.name, "app/a.py", "x = 1\n")
        self.t, self.demandes = 0.0, deque()
        self.m = maj.MiseAJour(self.demandes, "2.0.0", lambda: self.t)

    @staticmethod
    def ecrire(racine, rel, texte):
        chemin = os.path.join(racine, rel)
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "w", newline="\n") as f:
            f.write(texte)

    def publier(self, version, **fichiers):
        empreintes = {}
        for nom, texte in fichiers.items():
            self.ecrire(self.github.name, f"app/{nom}.py", texte)
            empreintes[f"app/{nom}.py"] = hashlib.sha256(texte.encode()).hexdigest()
        d = {"version": version, "base": self.base, "notes": ["New"], "notes_fr": ["Nouveau"], "files": empreintes}
        with open(os.path.join(self.github.name, "version.json"), "w") as f:
            json.dump(d, f)
        return d

    def attendre(self, *noms):
        fin = time.time() + 10
        while time.time() < fin:
            while self.demandes:
                d = self.demandes.popleft()
                if d[0] in noms:
                    return d
            time.sleep(.01)
        self.fail(f"rien reçu parmi {noms}")

    def lu(self, rel):
        with open(os.path.join(self.pc.name, rel)) as f:
            return f.read()

    def test_nouvelle_version_trouvee_puis_installee(self):
        self.publier("2.1.0", a="x = 2\n", b="y = 3\n")
        self.m.chercher()
        self.assertEqual(self.attendre("maj_etat"), ("maj_etat", False))
        self.assertTrue(self.m.a_proposer)
        self.m.installer()
        self.assertEqual(self.attendre("maj_faite", "maj_echec")[0], "maj_faite")
        self.assertEqual((self.lu("app/a.py"), self.lu("app/b.py")), ("x = 2\n", "y = 3\n"))

    def test_deja_a_jour(self):
        for version in ("2.0.0", "1.9.9"):
            self.publier(version, a="x = 1\n")
            self.m.chercher(manuel=True)
            self.attendre("maj_etat")
            self.assertEqual((self.m.etat, self.m.a_proposer), ("a_jour", False))

    def test_refus_puis_recherche_manuelle(self):
        self.publier("2.1.0", a="x = 2\n")
        self.m.chercher()
        self.attendre("maj_etat")
        self.m.refuser()
        self.assertFalse(self.m.a_proposer)
        self.assertTrue(self.m.dispo)  # le bouton reste là
        self.m.chercher(manuel=True)
        self.attendre("maj_etat")
        self.assertTrue(self.m.a_proposer)

    def test_recherche_reguliere_et_hors_ligne(self):
        self.assertFalse(self.m.c_est_l_heure())
        self.t = 5
        self.assertTrue(self.m.c_est_l_heure())
        self.m.chercher()  # aucun version.json : comme GitHub injoignable
        self.attendre("maj_etat")
        self.assertEqual(self.m.etat, "erreur")
        self.t += maj.NOUVEL_ESSAI
        self.assertTrue(self.m.c_est_l_heure())
        self.publier("2.0.0", a="x = 1\n")
        self.m.chercher()
        self.attendre("maj_etat")
        self.t += maj.INTERVALLE - 1
        self.assertFalse(self.m.c_est_l_heure())
        self.t += 1
        self.assertTrue(self.m.c_est_l_heure())
        cfg["check_updates"] = False
        self.addCleanup(cfg.update, check_updates=True)
        self.assertFalse(self.m.c_est_l_heure())

    def test_fichier_corrompu_ne_change_rien(self):
        self.publier("2.1.0", b="y = 3\n", a="x = 2\n")
        self.ecrire(self.github.name, "app/a.py", "abîmé en route")
        self.m.chercher()
        self.attendre("maj_etat")
        self.m.installer()
        self.assertEqual(self.attendre("maj_faite", "maj_echec")[0], "maj_echec")
        self.assertEqual((self.lu("app/a.py"), os.listdir(lightapm.APP)), ("x = 1\n", ["a.py"]))
        self.assertTrue(self.m.dispo)  # on peut réessayer

    def test_chemins_hors_de_l_app_refuses(self):
        for rel in ("../mal.py", "app/../../mal.py", "data/stats.json", "/etc/passwd"):
            with self.assertRaises(ValueError):
                lightapm.chemin_sur(rel)


if __name__ == "__main__":
    unittest.main()
