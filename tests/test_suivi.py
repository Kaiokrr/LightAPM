import tests  # noqa: F401
import json
import os
import tempfile
import unittest

from detection.windows import Fenetre
from noyau.apm import Compteur
from noyau.config import DEFAUT, Config
from noyau.chemins import attendre_ecritures, ecrire_json, lire_json
from noyau.stats import DOUTE, IGNORE, JEU, Stats
from noyau.suivi import Suivi

LOL = Fenetre("league of legends.exe", r"C:\Riot Games\League of Legends\Game\League of Legends.exe", 10)
LIGHTSHOT = Fenetre("lightshot.exe", r"C:\Skillbrains\Lightshot.exe", 11, plein_ecran=True)
INCONNU = Fenetre("machin.exe", r"D:\Divers\machin.exe", 12, plein_ecran=True)


class Faux:
    """Remplace detection.windows : on choisit la fenêtre au premier plan."""

    def __init__(self):
        self.f, self.morts = None, set()

    def fenetre_active(self):
        return id(self.f) if self.f else 0

    def decrire(self, _):
        return self.f

    def processus_vivant(self, pid):
        return pid not in self.morts


class TestSuivi(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.chemin = os.path.join(self.dossier.name, "stats.json")
        self.creer()

    def creer(self, **reglages):
        self.cfg = dict(DEFAUT, **reglages)
        self.stats = Stats(self.chemin)
        self.compteur = Compteur(self.cfg, lambda: self.t)
        self.w, self.fins = Faux(), []
        self.s = Suivi(self.cfg, self.stats, self.compteur, sur_fin=lambda n, r: self.fins.append((n, r)),
                       lecteur=self.w, horloge=lambda: self.t)

    def passer(self, fenetre, secondes, aps=4):
        self.w.f = fenetre
        for _ in range(secondes * 4):
            self.s.tick()
            self.t += .25
            for _ in range(aps // 4):
                self.compteur.action()
        self.s.tick()

    def test_session_de_jeu(self):
        self.passer(LOL, 180)
        self.w.morts.add(10)
        self.passer(None, 1)
        self.assertEqual(self.fins[0][0], "League of Legends")
        r = self.fins[0][1]
        self.assertAlmostEqual(r["avg"], 240, delta=4)
        self.assertAlmostEqual(r["duration"], 180, delta=1)
        self.assertEqual(len(r["min"]), 3)

    def test_lightshot_ne_laisse_aucune_trace(self):
        self.passer(LOL, 90)
        n = self.compteur.total
        self.passer(LIGHTSHOT, 60)
        self.assertLessEqual(self.compteur.total - n, 1)
        self.assertNotIn("lightshot.exe", self.stats.apps)
        self.passer(LOL, 90)  # retour en jeu : même session
        self.assertEqual(list(self.s.ouvertes), ["league of legends.exe"])
        self.assertAlmostEqual(self.s.ouvertes["league of legends.exe"].duree, 180, delta=1)

    def test_inconnu_demande_puis_confirme(self):
        self.passer(INCONNU, 10)
        self.assertNotIn("machin.exe", self.stats.apps)
        self.passer(INCONNU, 100)
        self.assertEqual(self.stats.apps["machin.exe"]["cat"], DOUTE)
        self.s.choisir("machin.exe", True)
        self.w.morts.add(12)
        self.passer(None, 1)
        self.assertEqual(self.stats.apps["machin.exe"]["cat"], JEU)
        self.assertEqual(len(self.stats.apps["machin.exe"]["sessions"]), 1)

    def test_inconnu_refuse(self):
        self.passer(INCONNU, 60)
        self.s.choisir("machin.exe", False)
        n = self.compteur.total
        self.passer(INCONNU, 30)
        self.assertLessEqual(self.compteur.total - n, 1)
        self.assertEqual((self.stats.apps["machin.exe"]["cat"], self.s.ouvertes), (IGNORE, {}))

    def test_session_trop_courte(self):
        self.passer(LOL, 30)
        self.w.morts.add(10)
        self.passer(None, 1)
        self.assertEqual((self.fins, self.stats.jeux()), ([], []))

    def test_second_ecran(self):
        ailleurs = Fenetre(LOL.exe, LOL.chemin, 10, ecran_principal=False)
        self.passer(ailleurs, 5)
        self.assertEqual(self.s.ouvertes, {})
        self.cfg["screens"] = "tous"
        self.passer(ailleurs, 5)
        self.assertIn(LOL.exe, self.s.ouvertes)

    def test_suppression_pendant_la_partie(self):
        self.passer(LOL, 90)
        self.s.supprimer(LOL.exe)
        self.passer(LOL, 5)
        self.assertAlmostEqual(self.s.ouvertes[LOL.exe].duree, 5, delta=1)

    def test_sauvegarde_en_cours_de_partie(self):
        self.passer(LOL, 120)
        relu = Stats(self.chemin)  # comme après une coupure de courant
        self.assertEqual(len(relu.apps[LOL.exe]["sessions"]), 1)


class TestFichiers(unittest.TestCase):
    SESSION = {"start": 1, "end": 100, "duration": 90, "actions": 300, "avg": 200, "peak": 250, "low": 100}

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.chemin = os.path.join(d.name, "stats.json")

    def test_passage_depuis_la_1_6(self):
        apps = {"lightshot.exe": {"name": "Lightshot", "cat": "jeux", "path": r"C:\x\Lightshot.exe"},
                "notepad.exe": {"name": "Bloc-notes", "cat": "apps", "path": ""},
                "cs2.exe": {"name": "CS2™ Client", "cat": "jeux", "path": r"C:\cs2.exe"},
                "vieuxjeu.exe": {"name": "Vieux jeu", "cat": "jeux", "path": r"C:\disparu\vieuxjeu.exe"}}
        for a in apps.values():
            a["sessions"] = [dict(self.SESSION)]
        with open(self.chemin, "w") as f:
            json.dump({"apps": apps}, f)
        stats = Stats(self.chemin)
        cfg = dict(DEFAUT)
        Suivi(cfg, stats, Compteur(cfg), lecteur=Faux()).reclasser_anciennes()
        self.assertEqual({e: a["cat"] for e, a in stats.apps.items()},
                         {"lightshot.exe": IGNORE, "notepad.exe": IGNORE, "cs2.exe": JEU, "vieuxjeu.exe": JEU})
        self.assertEqual(stats.nom("cs2.exe"), "CS2")
        self.assertTrue(all(a["sessions"] for a in stats.apps.values()))  # rien n'est effacé
        self.assertTrue(os.path.exists(self.chemin + ".v1"))
        self.assertEqual(Stats(self.chemin).schema, 2)

    def test_fichier_abime(self):
        s = Stats(self.chemin)
        s.inscrire("cs2.exe", "", "CS2", JEU)["sessions"].append(dict(self.SESSION, min=[]))
        s.enregistrer()
        attendre_ecritures()
        s.enregistrer()  # crée la copie de secours
        attendre_ecritures()
        with open(self.chemin, "w") as f:
            f.write('{"apps": {"cs2.e')
        self.assertEqual(len(Stats(self.chemin).jeux()), 1)
        self.assertTrue([n for n in os.listdir(os.path.dirname(self.chemin)) if ".abime-" in n])

    def _config(self, **lu):
        chemin = self.chemin.replace("stats", "config")
        with open(chemin, "w") as f:
            json.dump(lu, f)
        return Config(chemin)

    def test_config_gardee(self):
        c = self._config(color="#ffffff", theme="glace", inconnu=1)
        self.assertEqual((c["color"], c["theme"], "inconnu" in c), ("#ffffff", "glace", False))

    def test_overlay_suit_le_theme(self):
        """Un overlay resté aux couleurs de la 1.x reprend celles du thème, une seule fois."""
        for lu in ({"color": "#ffffff"}, {"overlay_theme": False, "overlay_style": "chiffre"}):
            c = self._config(**lu)
            self.assertEqual((c["overlay_theme"], c["overlay_style"]), (True, "pastille"))
        c = self._config(overlay_theme=True, overlay_style="anneau")
        self.assertEqual(c["overlay_style"], "anneau")
        c = self._config(overlay_theme=False, overlay_style="chiffre", overlay_suit=True)  # choisi depuis : on respecte
        self.assertEqual((c["overlay_theme"], c["overlay_style"]), (False, "chiffre"))

    def test_ecritures_en_arriere_plan(self):
        """La dernière version demandée gagne, et relire attend la fin de l'écriture."""
        for i in range(50):
            ecrire_json(self.chemin, {"n": i})
        self.assertEqual(lire_json(self.chemin), {"n": 49})
        self.assertFalse(os.path.exists(self.chemin + ".tmp"))


if __name__ == "__main__":
    unittest.main()
