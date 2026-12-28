import tests  # noqa: F401
import os
import tempfile
import unittest
from types import SimpleNamespace

from PIL import Image

from interface import animation, elements, embleme, themes
from interface.elements import Bouton, Carte, Champ, Curseur, Filet, Flux, Groupe, Interrupteur, Segments, Texte, px
from interface.scene import Zone, croiser
from interface.themes import C
from noyau.config import cfg


class FausseScene:
    """Juste ce qu'il faut pour composer des pages sans ouvrir de fenêtre."""

    def __init__(self, taille=(1040, 740)):
        self.zones, self.taille, self.sales = [], taille, []
        self.salir = self.sales.append
        self.after = lambda *a: None
        self.fermer_saisie = self.relire_souris = lambda: None


def tout_de_suite(cle, duree, pas, fin=None, **_):
    pas(1.0)
    if fin:
        fin()


class Base(unittest.TestCase):
    def setUp(self):
        self._animer, animation.animer = animation.animer, tout_de_suite
        self._cfg = dict(cfg)
        themes.appliquer("violet", "sombre")

    def tearDown(self):
        animation.animer = self._animer
        cfg.update(self._cfg)
        C.s = 1.0
        themes.appliquer("violet", "sombre")


class TestScene(Base):
    def test_croiser(self):
        self.assertEqual(croiser((0, 0, 10, 10), (5, 5, 20, 20)), (5, 5, 10, 10))
        self.assertIsNone(croiser((0, 0, 10, 10), (10, 0, 20, 10)))

    def test_souris_et_defilement(self):
        scene = FausseScene()
        z = Zone(scene, defile=True)
        scene.zones = [z]
        z.placer(100, 0, 300, 200)
        vus = []
        for i in range(10):
            z.ajouter(Bouton(str(i), lambda i=i: vus.append(i), largeur=80, hauteur=40), 0, i * 50)
        z.finir(10)
        self.assertEqual(z.course, 9 * 50 + 40 + 10 - 200)
        z.sous(110, 60).appuyer(0, 0)
        z.aller(100)
        z.sous(110, 60).appuyer(0, 0)
        self.assertEqual(vus, [1, 3])
        self.assertIsNone(z.sous(50, 60))
        z.aller(9999)
        self.assertEqual(z.pos, z.course)
        im = Image.new("RGB", (400, 200))
        z.peindre(im, (100, 0, 400, 200))
        self.assertEqual(im.getpixel((390, 5)), themes_rgb(C.BG))

    def test_controles(self):
        scene, recu = FausseScene(), []
        z = Zone(scene)
        z.placer(0, 0, 900, 600)
        i = z.ajouter(Interrupteur(False, recu.append), 0, 0)
        i.appuyer(1, 1)
        s = z.ajouter(Segments(("a", "b", "c"), 0, recu.append), 0, 50)
        s.appuyer(s.w - 2, 5)
        s.appuyer(s.w - 2, 5)  # déjà choisi : rien
        c = z.ajouter(Curseur(10, 0, 100, 5, str, recu.append), 0, 100)
        c.glisser(-50, 0)
        c.glisser(9999, 0)
        self.assertEqual(recu, [True, 2, 0, 100])
        t = z.ajouter(Texte("court"), 500, 0, "e")
        droite = t.x + t.w
        t.ecrire("beaucoup plus long")
        self.assertEqual(t.x + t.w, droite)

    def test_confirmer(self):
        fait, z = [], Zone(FausseScene())
        b = z.ajouter(elements.confirmer(Bouton("Supprimer", None, "danger"), lambda: fait.append(1)), 0, 0)
        b.appuyer(0, 0)
        self.assertEqual(fait, [])
        b.appuyer(0, 0)
        self.assertEqual((fait, b.contenu), ([1], "Supprimer"))

    def test_groupe(self):
        z = Zone(FausseScene())
        f = Flux(z, 0, 10, 500)
        with Groupe(f, "Titre", "Une aide") as g:
            g.ligne("Un réglage", Interrupteur(True, None), "Explication " * 12)
        fond = z.elements[0]
        self.assertIsInstance(fond, Carte)
        self.assertTrue(all(e.y + e.h <= fond.y + fond.h and e.x + e.w <= fond.w for e in z.elements))


def themes_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


class TestReglages(Base):
    """Toutes les rubriques, dans tous les thèmes et les deux langues : rien ne se chevauche, rien ne déborde."""

    def app(self, scene):
        from noyau.maj import MiseAJour
        from noyau.stats import Stats
        etat = SimpleNamespace(apm=214, actif=True)
        return SimpleNamespace(scene=scene, rubrique="apparence", entrees=SimpleNamespace(capture=None), stats=Stats(), etat=etat, maj=MiseAJour([]),
                               suivi=SimpleNamespace(version=0), overlay=SimpleNamespace(ppp=1.33), reglage_change=lambda *a: None,
                               quoi_de_neuf=None, relancer_assistant=None, root=None)

    def test_mise_en_page(self):
        from interface import reglages
        reglages.polices_presentes.cache_clear()
        reglages.tkfont, vrai = SimpleNamespace(families=lambda: ("Consolas", "Arial")), reglages.tkfont
        cfg["overlay_theme"], cfg["outline_on"] = False, True
        try:
            for echelle, largeur in ((1.0, 747), (1.25, 980 - 291)):
                C.s = echelle
                for langue in ("fr", "en"):
                    cfg["language"] = langue
                    for cle in themes.CLES:
                        themes.appliquer(cle, "sombre")
                        page = reglages.Reglages(self.app(FausseScene()))
                        for rubrique, _, _ in reglages.rubriques():
                            page.rubrique, page.largeur = rubrique, 0
                            page.placer(0, 0, largeur, 740)
                            self.verifier(page, f"{cle} {langue} {echelle} {rubrique}")
        finally:
            reglages.tkfont = vrai
            reglages.polices_presentes.cache_clear()

    def verifier(self, page, ou):
        el = [e for e in page.zone.elements if not isinstance(e, (Carte, Filet))]
        self.assertGreater(len(el), 3, ou)
        for i, a in enumerate(el):
            self.assertGreaterEqual(a.x, 0, ou)
            self.assertLessEqual(a.x + a.w, page.largeur, (ou, getattr(a, "contenu", type(a).__name__)))
            ra = a.x, a.y, a.x + a.w, a.y + a.h
            for b in el[i + 1:]:
                r = croiser(ra, (b.x, b.y, b.x + b.w, b.y + b.h))
                self.assertIsNone(r, (ou, getattr(a, "contenu", type(a).__name__), getattr(b, "contenu", type(b).__name__)))
        for e in (e for e in el if isinstance(e, (Bouton, Segments, Champ, Curseur, Interrupteur))):
            self.assertEqual(e.image().size, (e.w, e.h), ou)


class TestEmbleme(Base):
    def test_un_logo_par_theme(self):
        images = {embleme.tuile(themes.construire(cle, mode), 48).tobytes() for cle in themes.CLES for mode in ("sombre", "clair")}
        self.assertEqual(len(images), 2 * len(themes.CLES))

    def test_icone_windows(self):
        with tempfile.TemporaryDirectory() as d:
            vrai, embleme.DATA = embleme.DATA, d
            try:
                chemin = embleme.fichier_icone(themes.construire("sakura", "clair"))
                with Image.open(chemin) as im:
                    self.assertEqual(im.info["sizes"], {(n, n) for n in embleme.TAILLES_ICO})
                self.assertEqual(os.listdir(os.path.dirname(chemin)), ["sakura-clair-1.ico"])
            finally:
                embleme.DATA = vrai

    def test_echelle(self):
        C.s = 1.5
        self.assertEqual(px(10), 15)


if __name__ == "__main__":
    unittest.main()
