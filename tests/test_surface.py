import tests  # noqa: F401
import struct
import unittest

from PIL import Image

from interface import ambiances, dessin, themes
from interface.surface import Peintre, couper, largeur_texte
from noyau.brut import lire_paquet, touche_precise


def souris(boutons=0, appareil=7):
    return struct.pack("<IIQQ", 0, 48, appareil, 0) + struct.pack("<HHHHIiiI", 0, 0, boutons, 0, 0, 3, -2, 0)


def clavier(vk, code=0, options=0, appareil=7):
    b = struct.pack("<IIQQ", 1, 40, appareil, 0) + struct.pack("<HHHHII", code, options, 0, vk, 0x100, 0)
    return b.ljust(40, b"\0")


class TestEntreesBrutes(unittest.TestCase):
    def test_paquet(self):
        p = [souris(), souris(0x0001), clavier(0x41), souris(0x0002), clavier(0x41, options=1), souris(0x0400), souris(0x0004 | 0x0800, 0)]
        self.assertEqual(lire_paquet(memoryview(b"".join(p)), len(p)), [
            ("clic", False), ("touche", 0x41, True, False), ("touche", 0x41, False, False), ("molette", False),
            ("clic", True), ("molette", True)])

    def test_mouvements_seuls(self):
        self.assertEqual(lire_paquet(memoryview(souris() * 200), 200), [])

    def test_gauche_et_droite(self):
        self.assertEqual([touche_precise(*x) for x in ((0x10, 0x2A, 0), (0x10, 0x36, 0), (0x11, 0x1D, 0), (0x11, 0x1D, 2), (0x12, 0x38, 2), (0x41, 0, 0))],
                         [0xA0, 0xA1, 0xA2, 0xA3, 0xA5, 0x41])

    def test_fausse_touche(self):
        self.assertEqual(lire_paquet(memoryview(clavier(0xFF)), 1), [])


class TestDessin(unittest.TestCase):
    def tearDown(self):
        themes.appliquer("violet", "sombre")

    def test_peintre(self):
        p = Peintre(60, 40, "#000000", 3)
        p.create_rectangle(10, 10, 20, 20, fill="#ff0000")
        p.create_line(30, 0, 30, 40, fill="#00ff00", width=4)
        p.create_line(0, 35, 60, 5, 60, 35, fill="#0000ff", smooth=True)
        im = p.finir()
        self.assertEqual((im.size, im.getpixel((15, 15)), im.getpixel((9, 15)), im.getpixel((30, 3))),
                         ((60, 40), (255, 0, 0), (0, 0, 0), (0, 255, 0)))

    def test_couper(self):
        f = ("Barlow", -14, "normal")
        self.assertEqual(couper("ULTRAKILL", f, 500), "ULTRAKILL")
        court = couper("League of Legends", f, 60)
        self.assertTrue(court.endswith("…") and largeur_texte(court, f) <= 60)

    def test_courbes_de_tous_les_themes(self):
        pts = [(i * 8, 30 + (i * 37) % 50) for i in range(20)]
        for cle in themes.CLES:
            themes.appliquer(cle, "sombre")
            for points in (pts, pts[:1], pts[:2]):
                p = Peintre(170, 100, "#000000", 2)
                dessin.courbe(p, points, 95, 1.0, [(x, y - 10, y + 10) for x, y in points])
                dessin.barre(p, 5, 160, 50, .6, .8)
                self.assertGreater(p.finir().convert("L").getextrema()[1], 60)

    def test_decors_animes(self):
        """Chaque décor vit longtemps sans erreur, et change vraiment d'image."""
        for cle in themes.CLES:
            themes.appliquer(cle, "sombre")
            a = ambiances.creer(700, 160, 1.0)
            vus = set()
            for i in range(400):
                a.pas(1 / 60 if i % 50 else .1, (i * 7) % 420)
                if i % 25 == 0:
                    im = Image.new("RGB", (700, 160), themes.C.PANEL)
                    a.peindre(im)
                    vus.add(im.tobytes())
            a.fixe(200)
            a.peindre(im)
            self.assertGreater(len(vus), 3, cle)


if __name__ == "__main__":
    unittest.main()
