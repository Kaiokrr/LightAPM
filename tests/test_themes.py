import tests  # noqa: F401
import os
import unittest

from interface import themes
from noyau.chemins import POLICES


def luminance(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v)
    return .2126 * r + .7152 * g + .0722 * b


def rapport(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + .05) / (y + .05)


class TestThemes(unittest.TestCase):
    def test_lisibles(self):
        """Contraste WCAG : 4,5 pour le texte, dans les 7 thèmes en sombre et en clair."""
        for cle in themes.CLES:
            for mode in ("sombre", "clair"):
                t = themes.construire(cle, mode)
                for texte, fond, mini in (("TXT", "BG", 7), ("TXT", "PANEL", 7), ("TXT2", "PANEL", 4.5),
                                          ("MUTED", "PANEL", 4.5), ("MUTED", "BG", 4.5), ("MUTED", "COTE", 4.5),
                                          ("DIM", "PANEL", 3.5), ("ACC_T", "PANEL", 4.5), ("ACC_T", "BG", 4.5),
                                          ("ON_ACC", "ACC", 4.5), ("ACC2", "PANEL", 3), ("DANGER", "PANEL", 4.5),
                                          ("TXT", "FIELD", 7), ("MUTED", "FIELD", 4)):
                    r = rapport(getattr(t, texte), getattr(t, fond))
                    with self.subTest(theme=cle, mode=mode, texte=texte, fond=fond):
                        self.assertGreaterEqual(r, mini)

    def test_polices_presentes(self):
        for cle, th in themes.THEMES.items():
            for nom in th["fichiers"]:
                self.assertTrue(os.path.exists(os.path.join(POLICES, nom + ".ttf")), nom)

    def test_themes_tous_differents(self):
        formes = [(t["nav"], t["barres"], t["courbe"], t["rayon"], t["polices"]) for t in themes.THEMES.values()]
        self.assertEqual(len(set(formes)), len(formes))


if __name__ == "__main__":
    unittest.main()
