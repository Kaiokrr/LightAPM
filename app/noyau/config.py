"""Réglages de l'utilisateur (data/config.json)."""
import os

from noyau.chemins import CONFIG, ecrire_json, journaliser, lire_json

DEFAUT = {
    # Apparence
    "language": "en", "theme": "violet", "mode": "sombre", "scale": 100, "animations": True,
    # Overlay
    "x": 30, "y": 30, "placed": False, "start_locked": True, "overlay_on_start": True,
    "overlay_when": "jeu",  # "jeu" : seulement quand un jeu est au premier plan ; "toujours"
    "overlay_style": "pastille",  # chiffre, pastille, anneau, courbe, detail
    "overlay_anim": True,
    "overlay_theme": True,  # police et couleurs du thème ; sinon les réglages ci-dessous
    "size": 22, "font": "Consolas", "bold": True, "color": "#c084fc",
    "outline_on": True, "outline_color": "#000000", "opacity": 0.85, "suffix": "",
    # Comptage
    "count_keys": True, "count_clicks": True, "count_scroll": True,
    "ignore_injected": False, "count_only_games": True,
    "window": 60, "refresh": 100, "afk_delay": 10,
    # Jeux et sessions
    "track_apps": True, "screens": "principal", "ask_unknown": True,
    "session_gap": 5, "min_session": 60, "session_popup": True, "popup_secs": 12,
    # Raccourcis ("" = désactivé)
    "hk_lock": "f8", "hk_toggle": "f9", "hk_pause": "", "hk_game": "",
    # Application
    "tray_on_minimize": True, "close_to_tray": False, "autostart": False, "start_minimized": True,
    "check_updates": True, "update_url": "", "win_geom": "", "setup_done": False, "last_version": "",
}

BORNES = {"size": (8, 120), "window": (5, 180), "refresh": (20, 500), "opacity": (0.1, 1.0), "afk_delay": (3, 60),
          "session_gap": (1, 30), "min_session": (30, 600), "popup_secs": (3, 60), "scale": (80, 150)}
CHOIX = {"language": ("en", "fr"), "mode": ("sombre", "clair", "windows"), "overlay_when": ("jeu", "toujours"),
         "overlay_style": ("chiffre", "pastille", "anneau", "courbe", "detail"), "screens": ("principal", "tous")}

# Conservés par « Tout réinitialiser »
A_GARDER = ("x", "y", "placed", "language", "theme", "mode", "setup_done", "win_geom", "last_version",
            "update_url", "autostart")


class Config(dict):
    """Dictionnaire des réglages, validé à la lecture et enregistré d'un coup."""

    def __init__(self, chemin=CONFIG):
        super().__init__(DEFAUT)
        self.chemin = chemin
        self.existait = os.path.exists(chemin)
        if self.existait:
            try:
                self._reprendre(lire_json(chemin))
            except Exception:
                journaliser()

    def _reprendre(self, lu):
        if not isinstance(lu, dict):
            return
        for cle, val in lu.items():
            if cle in DEFAUT:
                self[cle] = valider(cle, val)
        if "overlay_theme" not in lu:  # config 1.x : on ne touche pas à un overlay personnalisé
            perso = lu.get("color", DEFAUT["color"]) != DEFAUT["color"] or lu.get("font", "Consolas") != "Consolas"
            self["overlay_theme"] = not perso
            if perso and "overlay_style" not in lu:
                self["overlay_style"] = "chiffre"

    def enregistrer(self):
        try:
            ecrire_json(self.chemin, dict(self), indent=2)
        except Exception:
            journaliser()

    def reinitialiser(self):
        self.update({k: v for k, v in DEFAUT.items() if k not in A_GARDER})


def valider(cle, val):
    """Ramène une valeur lue à quelque chose d'utilisable (type, bornes, choix possibles)."""
    defaut = DEFAUT[cle]
    if isinstance(defaut, bool):
        return val if isinstance(val, bool) else defaut
    if isinstance(defaut, (int, float)):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return defaut
        val = type(defaut)(val)
        if cle in BORNES:
            val = max(BORNES[cle][0], min(BORNES[cle][1], val))
        return val
    if not isinstance(val, str) or (cle in CHOIX and val not in CHOIX[cle]):
        return defaut
    return val


cfg = Config()
