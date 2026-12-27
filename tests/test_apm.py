import tests  # noqa: F401
import unittest

from noyau.apm import Compteur
from noyau.config import DEFAUT, valider


class Horloge:
    t = 1000.0

    def __call__(self):
        return self.t


class TestCompteur(unittest.TestCase):
    def setUp(self):
        self.h = Horloge()
        self.c = Compteur(dict(DEFAUT, window=60, afk_delay=10), self.h)

    def jouer(self, secondes, par_seconde):
        for _ in range(secondes):
            for _ in range(par_seconde):
                self.h.t += 1 / par_seconde
                self.c.action()

    def test_rien_hors_jeu(self):
        self.jouer(20, 5)
        self.assertEqual((self.c.total, self.c.lire()[0]), (0, 0))

    def test_apm_stable(self):
        self.c.ouvrir(True)
        self.jouer(90, 4)
        apm, calibrage = self.c.lire()
        self.assertAlmostEqual(apm, 240, delta=5)
        self.assertFalse(calibrage)

    def test_pas_de_faux_pic_au_lancement(self):
        self.c.ouvrir(True)
        self.jouer(2, 5)
        self.assertLessEqual(self.c.lire()[0], 20)

    def test_quitter_le_jeu_fige_puis_reprend(self):
        self.c.ouvrir(True)
        self.jouer(60, 3)
        avant, temps = self.c.lire()[0], self.c.temps_actif()
        self.c.ouvrir(False)
        self.jouer(300, 8)  # Discord, navigateur… : rien ne doit compter
        self.assertEqual((self.c.lire()[0], self.c.temps_actif()), (avant, temps))
        self.c.ouvrir(True)
        self.assertEqual(self.c.lire()[0], avant)

    def test_afk(self):
        self.c.ouvrir(True)
        self.jouer(60, 2)
        temps = self.c.temps_actif()
        self.h.t += 600
        self.assertTrue(self.c.afk)
        self.assertAlmostEqual(self.c.temps_actif() - temps, 10, delta=.01)  # seulement le délai AFK
        self.c.action()
        self.assertAlmostEqual(self.c.lire()[0], 101, delta=3)

    def test_pause_manuelle(self):
        self.c.ouvrir(True)
        self.jouer(10, 2)
        n = self.c.total
        self.assertTrue(self.c.basculer_pause())
        self.jouer(10, 2)
        self.assertEqual(self.c.total, n)
        self.assertFalse(self.c.basculer_pause())
        self.jouer(1, 2)
        self.assertEqual(self.c.total, n + 2)


class TestConfig(unittest.TestCase):
    def test_valeurs_abimees(self):
        self.assertEqual(valider("size", "gros"), DEFAUT["size"])
        self.assertEqual(valider("size", 9999), 120)
        self.assertEqual(valider("count_keys", 1), True)
        self.assertEqual(valider("overlay_when", "???"), "jeu")
        self.assertIsInstance(valider("opacity", 1), float)


if __name__ == "__main__":
    unittest.main()
