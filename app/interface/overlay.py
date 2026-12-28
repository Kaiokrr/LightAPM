"""L'overlay : ce qu'il montre, où il est, quand il apparaît, et comment il bouge.

Le dessin est dans overlay_rendu.py, la fenêtre dans calque.py. En jeu, le mouvement reste discret : un chiffre
qui change glisse à peine, la jauge suit en douceur, et seul un nouveau record fait un éclat.
"""
import os
import re
import time

from interface import animation, calque, themes
from interface import overlay_rendu as rendu
from noyau import systeme
from noyau.chemins import POLICES, WIN, journaliser
from noyau.langue import T

COINS = ("hg", "hc", "hd", "bg", "bc", "bd")  # haut/bas + gauche/centre/droite
DECALAGE = (12, 7)  # où le contenu commence par rapport à la position enregistrée (inchangé depuis la 1.x)
ROULEMENT, RYTHME = 170, .22  # durée d'un changement de chiffre (ms), et temps minimum entre deux (s)
ENTREE, SORTIE = 280, 180
IMAGE = .030  # au plus une trentaine d'images par seconde : le jeu passe avant
DUREE_RECORD = 3.2


# ---------- Polices de Windows ----------
_chemins = {}


def fichier_police(famille, gras):
    """(chemin du .ttf, faut-il épaissir ?) pour une police installée dans Windows, ou (None, False)."""
    if (famille, gras) not in _chemins:
        _chemins[famille, gras] = _chercher_police(famille, gras)
    return _chemins[famille, gras]


def _chercher_police(famille, gras):
    if not WIN:
        return None, False
    import winreg
    dossier = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
    trouvees = {}
    for racine in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(racine, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    nom, fichier, _ = winreg.EnumValue(k, i)
                    for n in re.sub(r"\s*\((TrueType|OpenType)\)$", "", nom).split(" & "):
                        trouvees.setdefault(n.strip().lower(), os.path.join(dossier, str(fichier)))
        except OSError:
            continue
    f = famille.lower()
    for nom, epaissir in ((f + " bold", False), (f, True), (f + " regular", True)) if gras else \
            ((f, False), (f + " regular", False)):
        if nom in trouvees and os.path.exists(trouvees[nom]):
            return trouvees[nom], epaissir
    return None, False


def style_actuel(cfg, pixels_par_point, format_=None, taille=None):
    """Style résolu à partir des réglages. Les formats sans fond gardent les teintes vives de la version sombre : ils se
    lisent directement sur le jeu. Les autres suivent aussi le mode clair."""
    format_ = format_ or cfg["overlay_style"]
    th = themes.construire(cfg["theme"], "sombre" if format_ in ("chiffre", "courbe") else cfg["mode"])
    chiffre, petite = (os.path.join(POLICES, n + ".ttf") for n in themes.THEMES[th.cle]["images"])
    base = taille or max(8, round(cfg["size"] * pixels_par_point))
    corps, couleur, epaissir = round(base * th.kt / th.k if th.cle == "neon" else base), th.ACC_T, False
    if not cfg["overlay_theme"]:
        couleur = cfg["color"]
        chemin, epaissir = fichier_police(cfg["font"], cfg["bold"])
        if chemin:
            chiffre, corps = chemin, base
    return rendu.Style(th, format_, chiffre, petite, corps, base, couleur,
                       cfg["outline_color"] if cfg["outline_on"] else "", f"{th.cle}|{th.clair}|{couleur}", epaissir)


def en_chiffres(nombre):
    return tuple((c, c, 1.0) for c in str(nombre))


class Overlay:
    def __init__(self, root, cfg, demandes):
        self.root, self.cfg = root, cfg
        self.voulu = cfg["overlay_on_start"]  # affiché ou masqué par l'utilisateur (F9)
        self.verrouille = self.en_jeu = False
        self.sur_changement = lambda: None
        self.ppp = root.winfo_fpixels("1p")
        self.st = style_actuel(cfg, self.ppp)
        self.e = rendu.Etat()
        self.nombre, self._cible, self._change = 0, 0, 0.0
        self.jauge_cible, self._attenue = 0.0, False
        self.presence, self._visible = 0.0, None  # 0 : invisible, 1 : bien là
        self._record_fin, self._a_redessiner, self._taille, self._dessine = 0.0, True, None, 0.0
        animation.moteur.apres.append(self._rafraichir)
        self.calque = calque.creer(lambda x, y: demandes.append(("overlay_pose", x, y)), root)
        if not cfg["placed"] or not self._a_l_ecran(cfg["x"], cfg["y"]):
            self.placer("hd", enregistrer=False)
        self.verrouiller(cfg["start_locked"] and cfg["placed"])  # au 1er lancement : libre, pour le placer

    @property
    def anime(self):
        return self.cfg["overlay_anim"] and animation.moteur.permis()

    # --- Contenu ---
    def maj(self, apm, moyenne, peak, attenue, courbe=(), jauge=0.0):
        """Nouvelles valeurs. `jauge` : 0 à 1, où 1 est ton record sur ce jeu."""
        e, t = self.e, time.monotonic()
        self._cible, self.jauge_cible = apm, max(0.0, min(1.0, jauge))
        if self.st.format == "detail" and (e.moyenne, e.peak) != (moyenne, peak):
            e.moyenne, e.peak = moyenne, peak
            self._a_redessiner = True
        if self.st.format in ("detail", "courbe") and e.courbe != courbe:
            e.courbe = courbe
            self._a_redessiner = True
        if attenue != self._attenue:
            self._attenue = attenue
            depart, but = e.attenue, float(attenue)
            self._animer("attenue", 350, lambda x: self._poser("attenue", depart + (but - depart) * x))
        if apm != self.nombre and (t - self._change >= RYTHME or not self.anime):
            self._changer_nombre(apm, t)
        if self._record_fin and t > self._record_fin:
            self._record_fin, e.suffixe = 0.0, self.cfg["suffix"]
            self._a_redessiner = True
        if self.st.format in ("anneau", "pastille") and abs(self.jauge_cible - e.intensite) > .006 \
                and not animation.moteur.en_cours("overlay.jauge"):
            a, b = e.intensite, self.jauge_cible
            self._animer("jauge", 420, lambda x: self._poser("intensite", a + (b - a) * x))
        self._rafraichir()

    def _changer_nombre(self, apm, t):
        avant, apres = str(self.nombre), str(apm)
        self.nombre, self._change = apm, t
        if len(avant) != len(apres):
            self._poser("chiffres", en_chiffres(apm))
            return
        self._animer("nombre", ROULEMENT, lambda x: self._poser(
            "chiffres", tuple((a, b, 1.0 if a == b else x) for a, b in zip(avant, apres))))

    def _poser(self, champ, valeur):
        setattr(self.e, champ, valeur)
        self._a_redessiner = True

    def _rafraichir(self):
        """Un seul dessin par image, même si le chiffre, la jauge et l'éclat bougent en même temps."""
        if self._a_redessiner and time.monotonic() - self._dessine >= IMAGE:
            self.redessiner()

    def _animer(self, nom, duree, pas, courbe=animation.douce, fin=None):
        animation.animer("overlay." + nom, duree, pas, courbe, fin, force=self.anime and bool(self._visible))

    def celebrer(self):
        """Nouveau record : un éclat, et le mot « record » pendant quelques secondes."""
        self._record_fin = time.monotonic() + DUREE_RECORD
        self.e.suffixe = T("record", "record")
        self._animer("eclat", 1500, lambda x: self._poser("eclat", (1 - x) ** 1.6 * (.75 + .25 * abs(1 - (x * 6) % 2))),
                     lambda t: t)

    def redessiner(self):
        """Envoie l'image à l'écran. Rien n'est calculé quand l'overlay est caché."""
        if self.presence <= 0:
            return
        self._a_redessiner, self._dessine = False, time.monotonic()
        im = rendu.dessiner(self.e, self.st)
        self._garder_le_bord(im.size)
        m, p = rendu.marge(self.st), self.presence
        opacite = 1.0 if not self.verrouille else self.cfg["opacity"]
        glisse = round((1 - p) * 10) * (1 if self.cfg["y"] > self.root.winfo_screenheight() / 2 else -1)
        self.calque.afficher(im, self.cfg["x"] + DECALAGE[0] - m, self.cfg["y"] + DECALAGE[1] - m + glisse, opacite * p)

    def _garder_le_bord(self, taille):
        """Quand il change de largeur, l'overlay grandit vers le milieu de l'écran, jamais au-delà du bord."""
        if self._taille and taille != self._taille and self.cfg["placed"]:
            (vw, vh), (w, h) = self._taille, taille
            if self.cfg["x"] + vw / 2 > self.root.winfo_screenwidth() / 2:
                self.cfg["x"] += vw - w
            if self.cfg["y"] + vh / 2 > self.root.winfo_screenheight() / 2:
                self.cfg["y"] += vh - h
        self._taille = taille

    def restyler(self):
        """Un réglage d'apparence ou le thème a changé."""
        nouveau = style_actuel(self.cfg, self.ppp)
        if (nouveau.cle, nouveau.base, nouveau.police) != (self.st.cle, self.st.base, self.st.police):
            rendu.vider_memoire()
        self.st = nouveau
        if not self._record_fin:
            self.e.suffixe = self.cfg["suffix"]
        self.redessiner()

    # --- Position ---
    @staticmethod
    def _a_l_ecran(x, y):
        """L'écran où était l'overlay a pu être débranché."""
        v = systeme.ecran_virtuel()
        return v is None or (v[0] - 20 <= x <= v[0] + v[2] - 30 and v[1] - 10 <= y <= v[1] + v[3] - 30)

    def placer(self, coin, enregistrer=True):
        """Range l'overlay dans un coin ou au milieu d'un bord de l'écran principal."""
        im, marge = rendu.dessiner(self.e, self.st), rendu.marge(self.st)
        w, h = im.width - 2 * marge, im.height - 2 * marge
        W, H, bord = self.root.winfo_screenwidth(), self.root.winfo_screenheight(), 26
        but = ({"g": bord, "c": (W - w) // 2, "d": W - w - bord}[coin[1]] - DECALAGE[0],
               {"h": bord, "b": H - h - bord}[coin[0]] - DECALAGE[1])
        depart = self.cfg["x"], self.cfg["y"]
        if not enregistrer:
            self.cfg["x"], self.cfg["y"] = but
            return
        self.cfg["placed"] = True

        def pas(t):
            self.cfg["x"], self.cfg["y"] = (round(a + (b - a) * t) for a, b in zip(depart, but))
            self.redessiner()

        self._animer("place", 380, pas, fin=self.cfg.enregistrer)

    def pose(self, x, y):
        """L'utilisateur vient de le lâcher : la position est enregistrée tout de suite."""
        m = rendu.marge(self.st)
        self.cfg["x"], self.cfg["y"] = x - DECALAGE[0] + m, y - DECALAGE[1] + m
        self.cfg["placed"] = True
        self.cfg.enregistrer()
        self.redessiner()

    # --- Verrou et visibilité ---
    def verrouiller(self, oui):
        self.verrouille = oui
        if oui and not self.cfg["placed"]:
            self.cfg["placed"] = True
            self.cfg.enregistrer()
        self.e.libre = not oui
        self.calque.liberer(not oui)
        self.redessiner()
        self.actualiser()

    def basculer(self):
        """F9 : affiche ou masque."""
        self.voulu = not self.voulu
        self.actualiser()

    @property
    def masque_hors_jeu(self):
        """Prêt, mais il attend qu'un jeu passe au premier plan."""
        return self.voulu and not self._visible

    def actualiser(self, en_jeu=None):
        if en_jeu is not None:
            if en_jeu and not self.en_jeu and self._visible:
                self.calque.devant()  # certains jeux passent devant tout
            self.en_jeu = en_jeu
        visible = self.voulu and (self.en_jeu or not self.verrouille or self.cfg["overlay_when"] == "toujours")
        if visible == self._visible:
            return
        self._visible = visible
        self._apparaitre(visible)
        self.sur_changement()

    def _apparaitre(self, oui):
        depart = self.presence

        def pas(t):
            self.presence = depart + (float(oui) - depart) * t
            if self.presence > 0:
                self.redessiner()

        if oui:
            self.presence = depart = max(depart, .01)
        animation.animer("overlay.presence", ENTREE if oui else SORTIE, pas, animation.douce,
                         None if oui else self.calque.cacher, force=self.anime)

    def fermer(self):
        try:
            self.calque.detruire()
        except Exception:
            journaliser()
