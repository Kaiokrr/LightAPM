import tests  # noqa: F401
import os
import time
import tkinter as tk
import unittest

from interface import animation, dessin, themes
from interface import overlay_rendu as rendu
from noyau.chemins import POLICES
from noyau.config import cfg


def style(cle, format_, taille=30, mode="sombre"):
    th = themes.construire(cle, mode)
    chiffre, petite = (os.path.join(POLICES, n + ".ttf") for n in themes.THEMES[cle]["images"])
    return rendu.Style(th, format_, chiffre, petite, taille, taille, th.ACC_T, "#000000", cle + mode, False)


def etat(nombre, **kw):
    e = rendu.Etat()
    e.chiffres = tuple((c, c, 1.0) for c in str(nombre))
    e.courbe, e.moyenne, e.peak = tuple(range(100, 280, 9)), 186, 262
    for k, v in kw.items():
        setattr(e, k, v)
    return e


class TestRendu(unittest.TestCase):
    def test_tous_les_formats_dans_tous_les_themes(self):
        for cle in themes.CLES:
            for f in rendu.FORMATS:
                for taille in (8, 30, 120):
                    with self.subTest(theme=cle, format=f, taille=taille):
                        im = rendu.dessiner(etat(214), style(cle, f, taille))
                        self.assertEqual(im.mode, "RGBA")
                        self.assertGreater(im.getchannel("A").getextrema()[1], 200, "rien de visible")
                rendu.vider_memoire()

    def test_ne_saute_pas_de_largeur(self):
        """De 7 à 286 APM, l'overlay garde la même taille : il ne danse pas à l'écran."""
        for f in rendu.FORMATS:
            tailles = {rendu.dessiner(etat(n), style("violet", f)).size for n in (7, 48, 286)}
            self.assertEqual(len(tailles), 1, f)

    def test_rien_ne_touche_le_bord(self):
        """Un dessin coupé net par le bord de la fenêtre se verrait tout de suite."""
        for cle in themes.CLES:
            for f in rendu.FORMATS:
                a = rendu.dessiner(etat(888, intensite=1.0), style(cle, f)).getchannel("A")
                w, h = a.size
                bords = [a.crop(b).getextrema()[1] for b in ((0, 0, w, 1), (0, h - 1, w, h), (0, 0, 1, h), (w - 1, 0, w, h))]
                with self.subTest(theme=cle, format=f):
                    self.assertLess(max(bords), 60)

    def test_mode_clair(self):
        """Avec un thème clair, l'overlay est clair aussi (sauf l'autocollant rouge d'Arcade), et ses chiffres se lisent."""
        for cle in themes.CLES:
            im = rendu.dessiner(etat(214, intensite=.5), style(cle, "pastille", 40, "clair"))
            pleins = [p[:3] for p in zip(*[iter(im.tobytes())] * 4) if p[3] > 215]
            lum = sorted((r * 299 + g * 587 + b * 114) / 1000 for r, g, b in pleins)
            with self.subTest(theme=cle):
                if cle != "braise":
                    self.assertGreater(lum[len(lum) // 2], 170, "fond sombre")
                self.assertGreater(lum[-20] - lum[20], 95, "chiffres illisibles")

    def test_cas_limites(self):
        for f in rendu.FORMATS:
            for e in (etat(0, courbe=(), moyenne=0, peak=0), etat(1240), etat(5, courbe=(3,)), etat(90, courbe=(4, 4, 4)),
                      etat(300, eclat=1.0, suffixe="record"), etat(300, attenue=1.0, libre=True)):
                rendu.dessiner(e, style("sakura", f))


class TestTrace(unittest.TestCase):
    def test_jamais_deux_points_confondus(self):
        pts = [(i * 10, i) for i in range(11)]
        for i in range(101):
            t = dessin.jusqu_a(pts, i / 100)
            self.assertGreaterEqual(len(t), 2)
            self.assertTrue(all(a != b for a, b in zip(t, t[1:])), i)
        self.assertEqual(dessin.jusqu_a(pts, 1), pts)


class FausseHorloge:
    """Remplace la fenêtre : les images avancent quand le test le demande."""
    def __init__(self):
        self.prevu = []

    def after(self, ms, f):
        self.prevu.append((ms, f))
        return len(self.prevu)

    def image(self):  # l'horloge vise 60 images par seconde : on saute l'attente
        ms, f = self.prevu.pop(0)
        f()
        return ms


class TestMoteur(unittest.TestCase):
    def setUp(self):
        self.h, self.avant = FausseHorloge(), cfg["animations"]
        self.m = animation.Moteur(self.h)
        cfg["animations"] = True

    def tearDown(self):
        cfg["animations"] = self.avant

    def finir(self, maxi=300):
        for _ in range(maxi):
            if not self.h.prevu:
                return
            self.h.image()
            time.sleep(.002)
        self.fail("l'horloge ne s'arrête pas")

    def test_va_au_bout_et_s_arrete(self):
        vus, fini = [], []
        self.m.animer("a", 40, vus.append, fin=lambda: fini.append(1))
        self.finir()
        self.assertEqual((vus[-1], fini), (1.0, [1]))
        self.assertEqual(vus, sorted(vus))
        self.assertIsNone(self.m._job, "plus rien ne bouge : l'horloge doit dormir")

    def test_coupees_tout_arrive_d_un_coup(self):
        cfg["animations"] = False
        vus, fini = [], []
        self.m.animer("a", 400, vus.append, fin=lambda: fini.append(1))
        self.assertEqual((vus, fini, self.h.prevu), ([1.0], [1], []))

    def test_relancer_remplace(self):
        a, b, fini = [], [], []
        self.m.animer("x", 30, a.append, fin=lambda: fini.append("a"))
        self.m.animer("x", 30, b.append, fin=lambda: fini.append("b"))
        self.finir()
        self.assertEqual((a, b[-1], fini), ([], 1.0, ["b"]))

    def test_widget_detruit(self):
        def pas(t):
            raise tk.TclError("invalid command name")
        self.m.animer("x", 1000, pas)
        self.finir(3)

    def test_decor_a_l_arret_quand_personne_ne_regarde(self):
        n = []
        self.m.visible = lambda: False
        self.m.ambiance("decor", lambda dt: n.append(dt))
        delais = [self.h.image() for _ in range(6)]
        self.assertEqual(n, [])
        self.assertGreaterEqual(min(delais[1:]), 400)

    def test_retenu_attend_la_levee_du_voile(self):
        """Derrière le voile, les animations attendent ; elles se jouent ensuite en entier."""
        vus, voile = [], []
        self.m.retenu = True
        self.m.animer("page", 40, vus.append)
        self.m.animer("voile", 20, voile.append)
        for _ in range(30):
            self.h.image()
            time.sleep(.003)
        self.assertEqual((vus, voile[-1]), ([], 1.0))
        self.m.retenu = False
        self.finir()
        self.assertLess(vus[0], .9)
        self.assertEqual(vus[-1], 1.0)

    def test_une_seule_horloge(self):
        """Une animation qui en lance d'autres ne multiplie pas les horloges (l'app ralentissait au fil des clics)."""
        self.m.ambiance("decor", lambda dt: None)
        for i in range(5):
            self.m.animer(f"a{i}", 5, lambda t: None, fin=lambda i=i: self.m.animer(f"b{i}", 5, lambda t: None))
        for _ in range(12):
            self.assertEqual(len(self.h.prevu), 1)
            self.h.image()
            time.sleep(.003)

    def test_un_seul_appel_par_image(self):
        """L'overlay se dessine une fois par image, quel que soit le nombre d'animations en cours."""
        n = []
        self.m.apres.append(lambda: n.append(1))
        for c in "abc":
            self.m.animer(c, 1000, lambda t: None)
        for _ in range(5):
            self.h.image()
        self.assertEqual(len(n), 5)


class TestReglages(unittest.TestCase):
    def test_formats_connus(self):
        from noyau import config
        self.assertEqual(set(config.CHOIX["overlay_style"]), set(rendu.FORMATS))
        self.assertIn(config.DEFAUT["overlay_style"], rendu.FORMATS)


if __name__ == "__main__":
    unittest.main()
