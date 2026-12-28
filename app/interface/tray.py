"""Icône dans la zone de notification (chargée seulement quand l'app s'y réduit)."""
from interface.embleme import tuile
from interface.themes import C
from noyau import NOM
from noyau.chemins import journaliser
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
            self.icone = pystray.Icon("lightapm", tuile(C, 32), NOM, menu)
            self.icone.run_detached()
            return True
        except Exception:
            journaliser()
            self.icone = None
            return False

    def habiller(self):
        """Le thème a changé : l'icône aussi."""
        if self.icone:
            try:
                self.icone.icon = tuile(C, 32)
            except Exception:
                journaliser()

    def cacher(self):
        icone, self.icone = self.icone, None
        if icone:
            try:
                icone.stop()
            except Exception:
                journaliser()
