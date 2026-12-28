"""Assistant du premier démarrage : langue et thème, overlay, démarrage. Trois étapes, tout reste modifiable."""
from interface import apercus, themes
from interface.elements import Bloc, Bouton, Filet, Flux, Groupe, Interrupteur, Logo, Segments, px
from interface.page import Page
from interface.scene import Zone
from interface.themes import C
from noyau.config import cfg
from noyau.langue import T


class Assistant(Page):
    def __init__(self, app, terminer):
        super().__init__(app)
        self.terminer = terminer
        self.haut, self.bas = Zone(app.scene), Zone(app.scene)

    @property
    def etape(self):
        return self.app.etape_assistant

    @property
    def zones(self):
        return [self.haut, self.zone, self.bas]

    def placer(self, x, y, w, h, anime=False):
        marge = px(70)
        self.cadre = x + marge, y, w - 2 * marge, h
        self._bords()
        self._placer_zone(x + marge, self.haut.rect[3], w - 2 * marge + px(26), self.bas.rect[1] - self.haut.rect[3], anime)

    def _bords(self):
        """L'avancement et le titre en haut, les boutons en bas : ils ne défilent pas."""
        x, y, w, h = self.cadre
        titres = ((T("Welcome to lightAPM", "Bienvenue sur lightAPM"), T("Pick your language and your theme.", "Choisis ta langue et ton thème.")),
                  (T("Your actions, in your games", "Tes actions, dans tes jeux"),
                   T("Games are detected on their own. The rest of your PC is ignored.",
                     "Les jeux sont détectés tout seuls. Le reste de ton PC est ignoré.")),
                  (T("Last thing", "Dernière chose"),
                   T("How lightAPM starts. Everything can be changed later in Settings.",
                     "Comment lightAPM se lance. Tout reste modifiable dans Réglages.")))
        self.haut.vider()
        self.bas.vider()
        f = Flux(self.haut, 0, px(34), w)
        l = (w - 2 * px(8)) // 3
        f.bas(Bloc([(Filet(l, px(4), C.ACC if i <= self.etape else C.TRACK), i * (l + px(8)), 0) for i in range(3)]), 0, 22)
        f.titre_page(*titres[self.etape], droite=Logo(px(46)))
        self.haut.placer(x, y, w, f.y)
        pied = px(16 + 40 + 28)
        self.bas.placer(x, y + h - pied, w, pied)
        dernier = self.etape == 2
        Flux(self.bas, 0, px(16), w).rang(
            Bouton(T("Back", "Retour"), lambda: self._aller(-1), largeur=110, hauteur=40, fond=C.BG) if self.etape else
            Bouton(T("Skip", "Passer"), self.terminer, "discret", 110, 40, fond=C.BG),
            Bouton(T("Let's play", "C'est parti") if dernier else T("Next", "Suivant"), self.terminer if dernier else lambda: self._aller(1),
                   "plein", 170, 40, fond=C.BG))

    def composer(self, anime=False):
        self.zone.vider()
        f = Flux(self.zone, 0, 0, self.largeur)
        (self._bienvenue, self._comptage, self._demarrage)[self.etape](f)
        self.zone.finir(px(8))

    def _aller(self, d):
        def changer():
            self.app.etape_assistant += d
            self._bords()
            self.composer()
            self.remonter()
        self.app.passer(changer)

    def _interrupteur(self, f, cle, nom, aide):
        with Groupe(f, apres=8) as g:
            f.y -= px(8)
            g.ligne(nom, Interrupteur(cfg[cle], lambda v: self.app.reglage_change(cle, v)), aide)
            f.y += px(6)

    def _bienvenue(self, f):
        f.rang(Segments(("English", "Français"), int(cfg["language"] == "fr"), lambda i: self.app.reglage_change("language", ("en", "fr")[i]), 34, C.BG),
               Segments((T("Dark", "Sombre"), T("Light", "Clair")), int(themes.est_clair(cfg["mode"])),
                        lambda i: self.app.reglage_change("mode", ("sombre", "clair")[i]), 34, C.BG), 0, 12)
        f.bas(Bloc(apercus.vignettes_themes(f.w, C.BG, lambda c: self.app.reglage_change("theme", c))))

    def _comptage(self, f):
        self._interrupteur(f, "count_keys", T("Keyboard", "Clavier"), T("Holding a key counts once.", "Une touche maintenue compte une fois."))
        self._interrupteur(f, "count_clicks", T("Mouse clicks", "Clics de souris"), T("Side buttons included.", "Boutons latéraux compris."))
        self._interrupteur(f, "count_scroll", T("Mouse wheel", "Molette"), T("Each notch is an action.", "Chaque cran est une action."))
        self._interrupteur(f, "session_popup", T("Summary after each session", "Résumé après chaque partie"),
                           T("A small card with your average, peak and low.", "Une petite carte avec ta moyenne, ton peak et ton low."))

    def _demarrage(self, f):
        self._interrupteur(f, "overlay_on_start", T("Overlay in game", "Overlay en jeu"),
                           T(f"Your APM on top of the game. {cfg['hk_toggle'].upper()} shows or hides it.",
                             f"Ton APM par-dessus le jeu. {cfg['hk_toggle'].upper()} l'affiche ou le masque."))
        self._interrupteur(f, "autostart", T("Start with Windows", "Lancer avec Windows"),
                           T("Quietly, next to the clock.", "Discrètement, à côté de l'horloge."))
        self._interrupteur(f, "check_updates", T("Check for updates", "Vérifier les mises à jour"),
                           T("Nothing installs without your OK.", "Rien ne s'installe sans ton accord."))
