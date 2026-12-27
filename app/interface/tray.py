"""Icône dans la zone de notification (chargée seulement quand l'app s'y réduit)."""
from PIL import Image

from noyau import NOM
from noyau.chemins import TUILE, journaliser
from noyau.langue import T


class Tray:
    def __init__(self, demandes):
        self.demandes, self.icone = demandes, None

    def montrer(self):
        """Renvoie False si la zone de notification n'est pas utilisable."""
        if self.icone:
            return True
        try:
            import pystray

            def demander(*d):
                return lambda icone, element: self.demandes.append(d)

            menu = pystray.Menu(
                pystray.MenuItem(T("Open", "Ouvrir"), demander("ouvrir"), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(T("Lock / unlock overlay", "Verrouiller / déverrouiller l'overlay"), demander("lock")),
                pystray.MenuItem(T("Show / hide overlay", "Afficher / masquer l'overlay"), demander("toggle")),
                pystray.MenuItem(T("Pause / resume counting", "Mettre en pause / reprendre"), demander("pause")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(T("Quit", "Quitter"), demander("quitter")))
            image = Image.open(TUILE).convert("RGBA").resize((64, 64), Image.LANCZOS)
            self.icone = pystray.Icon("lightapm", image, NOM, menu)
            self.icone.run_detached()
            return True
        except Exception:
            journaliser()
            self.icone = None
            return False

    def cacher(self):
        icone, self.icone = self.icone, None
        if icone:
            try:
                icone.stop()
            except Exception:
                journaliser()
