"""Ce que toutes les pages ont en commun."""
from interface.elements import px
from interface.scene import Zone
from interface.themes import C


class Page:
    """Une page remplit une zone qui défile. `composer` place tout son contenu ; c'est assez rapide (quelques
    millisecondes) pour tout refaire dès que quelque chose change, au lieu de retoucher morceau par morceau."""

    def __init__(self, app):
        self.app, self.scene, self.largeur = app, app.scene, 0
        self.zone = Zone(app.scene, C.BG, defile=True)

    @property
    def zones(self):
        return [self.zone]

    def placer(self, x, y, w, h, anime=False):
        """Donne sa place à la page. Le contenu n'est refait que si la largeur change."""
        self._placer_zone(x, y, w, h, anime)

    def _placer_zone(self, x, y, w, h, anime=False):
        marge = px(26)  # la barre de défilement vit dans la marge de droite
        self.zone.placer(x, y, w, h)
        if self.largeur != w - marge:
            self.largeur = w - marge
            self.composer(anime)

    def composer(self, anime=False):
        raise NotImplementedError

    def recomposer(self):
        """Refait le contenu sans bouger la page."""
        pos = self.zone.pos
        self.composer()
        self.zone.pos = pos
        self.zone.finir()
        self.scene.relire_souris()

    def affiner(self):
        """La fenêtre a fini de changer de taille : les illustrations étirées sont redessinées pour de vrai."""
        self.recomposer()

    def remonter(self):
        self.zone.pos = 0.0
        self.zone.finir()

    # --- Appelés par la fenêtre ---
    def revenir(self):
        """La page arrive à l'écran."""

    def cacher(self):
        """La page quitte l'écran."""

    def direct(self, e):
        """À chaque nouvelle mesure de l'APM."""

    def seconde(self, e):
        """Une fois par seconde."""
