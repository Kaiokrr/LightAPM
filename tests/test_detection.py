import tests  # noqa: F401
import os
import tempfile
import unittest

from detection import listes
from detection.bibliotheques import Bibliotheques, jeux_steam, norme
from detection.classer import DOUTE, IGNORE, JEU, Detecteur
from detection.windows import Fenetre, nettoyer_nom


def f(chemin, **kw):
    return Fenetre(chemin.replace("/", "\\").split("\\")[-1].lower(), chemin, 42, **kw)


class TestClassement(unittest.TestCase):
    def setUp(self):
        self.choix = {}
        b = Bibliotheques()
        b.dossiers = {norme(r"E:\Steam\steamapps\common\Hollow Knight"): ("Steam", "Hollow Knight"),
                      norme(r"D:\Epic\Alan"): ("Epic Games", "Alan Wake 2")}
        b.programmes = {norme(r"D:\Vieux\quake.exe")}
        self.d = Detecteur(self.choix.get, b, r"C:\Windows")

    def cat(self, chemin, **kw):
        return self.d.classer(f(chemin, **kw)).categorie

    def test_lightshot_ignore_meme_en_plein_ecran(self):
        self.assertEqual(self.cat(r"C:\Program Files (x86)\Skillbrains\lightshot\5.5.0.7\Lightshot.exe",
                                  plein_ecran=True), IGNORE)

    def test_applis_ignorees(self):
        for exe in ("ShareX.exe", "Discord.exe", "chrome.exe", "steam.exe", "steamwebhelper.exe", "Spotify.exe",
                    "obs64.exe", "explorer.exe", "LeagueClientUx.exe", "RiotClientServices.exe", "vlc.exe",
                    "Code.exe", "Streamlabs OBS.exe", "lghub.exe", "SnippingTool.exe", "UnityCrashHandler64.exe",
                    "FooSetup.exe", "pythonw.exe"):
            self.assertEqual(self.cat("C:\\Truc\\" + exe, plein_ecran=True), IGNORE, exe)

    def test_capture_inconnue_transparente(self):
        self.assertEqual(self.cat(r"C:\Outils\capture.exe", plein_ecran=True, outil=True), IGNORE)

    def test_client_riot_dans_un_dossier_de_jeu(self):
        base = r"C:\Riot Games\League of Legends"
        self.assertEqual(self.cat(base + r"\LeagueClientUx.exe"), IGNORE)
        v = self.d.classer(f(base + r"\Game\League of Legends.exe"))
        self.assertEqual((v.categorie, v.nom), (JEU, "League of Legends"))

    def test_jeux_en_fenetre(self):
        self.assertEqual(self.cat(r"E:\Steam\steamapps\common\Hollow Knight\hollow_knight.exe"), JEU)
        self.assertEqual(self.d.classer(f(r"D:\Epic\Alan\bin\AlanWake2.exe")).nom, "Alan Wake 2")
        self.assertEqual(self.cat(r"D:\Vieux\quake.exe"), JEU)
        self.assertEqual(self.cat(r"D:\X\Truc\Binaries\Win64\Truc-Win64-Shipping.exe"), JEU)

    def test_outil_vendu_sur_steam(self):
        self.assertEqual(self.cat(r"E:\Steam\steamapps\common\wallpaper_engine\ui32.exe", plein_ecran=True), IGNORE)

    def test_plein_ecran_sans_preuve_pose_la_question(self):
        self.assertEqual(self.cat(r"D:\Divers\machin.exe", plein_ecran=True), DOUTE)
        self.assertEqual(self.cat(r"D:\Divers\machin.exe"), IGNORE)

    def test_programme_de_windows(self):
        self.assertEqual(self.cat(r"C:\Windows\System32\truc.exe", plein_ecran=True), IGNORE)

    def test_choix_utilisateur_prioritaire(self):
        self.choix["chrome.exe"], self.choix["league of legends.exe"] = JEU, IGNORE
        self.assertEqual(self.cat(r"C:\chrome.exe"), JEU)
        self.assertEqual(self.cat(r"C:\League of Legends.exe"), IGNORE)

    def test_minecraft_java(self):
        self.assertEqual(self.cat(r"C:\jre\javaw.exe", titre="Minecraft 1.21"), JEU)
        self.assertEqual(self.cat(r"C:\jre\javaw.exe", titre="Eclipse"), IGNORE)

    def test_traces_de_moteur(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.d._chercher(d, "jeu"), "")
            open(os.path.join(d, "UnityPlayer.dll"), "w").close()
            self.assertEqual(self.d._chercher(d, "jeu"), "UnityPlayer.dll")

    def test_fiches_steam(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "appmanifest_1229490.acf"), "w") as fi:
                fi.write('"AppState"\n{\n\t"appid"\t\t"1229490"\n\t"name"\t\t"ULTRAKILL"\n\t"installdir"\t\t"ULTRAKILL"\n}')
            self.assertEqual([(os.path.basename(p), n) for p, n in jeux_steam(d)], [("ULTRAKILL", "ULTRAKILL")])


class TestListes(unittest.TestCase):
    def test_coherence(self):
        self.assertFalse(set(listes.JEUX) & listes.IGNORES)
        for nom in ("lightshot.exe", "streamlabs obs.exe", "code - insiders.exe", "powertoys.colorpickerui.exe"):
            self.assertIn(nom, listes.IGNORES)
        for nom in listes.IGNORES | set(listes.JEUX):
            self.assertEqual(nom, nom.lower())
            self.assertEqual(nom.count(".exe"), 1, nom)

    def test_noms(self):
        self.assertEqual(nettoyer_nom("League of Legends (TM) Client"), "League of Legends")
        self.assertEqual(nettoyer_nom("DeadByDaylight-Win64-Shipping"), "DeadByDaylight")
        self.assertEqual(nettoyer_nom("ELDEN RING™"), "ELDEN RING")


if __name__ == "__main__":
    unittest.main()
