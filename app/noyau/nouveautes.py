"""Ce que l'écran « Quoi de neuf » affiche. La version la plus récente en premier."""

NOUVEAUTES = {
    "2.0.0": {
        "en": ["Only your games count now: Lightshot, Discord, browsers and launchers are ignored, even in full screen",
               "Your games are found through Steam, Epic, Riot, Xbox, GOG, Ubisoft and EA. If in doubt, lightAPM asks you",
               "7 real themes, each with its own font, shapes, charts and artwork, in dark or light, with no restart",
               "New \"Live\" page, minute-by-minute sessions, 3 overlay styles, CSV export",
               "The overlay hides on the desktop and comes back in game (Settings, Overlay)"],
        "fr": ["Seuls tes jeux comptent : Lightshot, Discord, navigateurs et lanceurs sont ignorés, même en plein écran",
               "Tes jeux sont trouvés via Steam, Epic, Riot, Xbox, GOG, Ubisoft et EA. En cas de doute, lightAPM te demande",
               "7 vrais thèmes, chacun avec sa police, ses formes, ses graphiques et son décor, en sombre ou en clair, sans redémarrer",
               "Nouvelle page « En direct », parties minute par minute, 3 styles d'overlay, export CSV",
               "L'overlay se cache sur le bureau et revient en jeu (Réglages, Overlay)"],
    },
    "1.6.1": {
        "en": ["lightAPM.exe now downloads and installs Python by itself on PCs that don't have it"],
        "fr": ["lightAPM.exe télécharge et installe maintenant Python tout seul sur les PC qui ne l'ont pas"],
    },
}


def notes(version, langue):
    n = NOUVEAUTES.get(version, {})
    return n.get(langue) or n.get("en") or []
