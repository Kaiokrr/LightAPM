"""Ce que l'écran « Quoi de neuf » affiche. La version la plus récente en premier."""

NOUVEAUTES = {
    "2.3.0": {
        "en": ["Every click shows right away: pages, settings, themes. The whole window is now drawn in one go",
               "The logo wears your theme: in the window, in the taskbar and next to the clock",
               "Smooth scrolling, sliders and resizing, up to 60 frames per second",
               "The overlay always matches your theme, in dark and in light",
               "Your mouse never waits for lightAPM any more, even a 1000\u00a0Hz gaming mouse"],
        "fr": ["Chaque clic s'affiche tout de suite : pages, réglages, thèmes. La fenêtre est maintenant dessinée d'un seul bloc",
               "Le logo s'habille comme ton thème : dans la fenêtre, la barre des tâches et à côté de l'horloge",
               "Défilement, curseurs et redimensionnement fluides, jusqu'à 60 images par seconde",
               "L'overlay est toujours assorti à ton thème, en sombre comme en clair",
               "Ta souris n'attend plus jamais lightAPM, même une souris gaming à 1000\u00a0Hz"],
    },
    "2.1.0": {
        "en": ["Redrawn overlay: 5 formats (number, badge, ring, graph, board), each made of its theme's own material",
               "Its gauge is full when you reach your best minute on this game, and it lights up when you beat it",
               "The whole app moves now: artwork, needle, graphs, pages, switches. Everything stops while you play",
               "Turn motion off in Settings: Appearance page for the app, Overlay page for the overlay",
               "lightAPM tells you when a new version is out, and never in the middle of a game"],
        "fr": ["Overlay redessiné : 5 formats (chiffre, pastille, anneau, tracé, tableau), chacun dans la matière de son thème",
               "Sa jauge est pleine quand tu atteins ta meilleure minute sur ce jeu, et il s'illumine quand tu la bats",
               "Toute l'app bouge : décors, aiguille, graphiques, pages, interrupteurs. Tout s'arrête quand tu joues",
               "Les animations se coupent dans Réglages : page Apparence pour l'app, page Overlay pour l'overlay",
               "lightAPM te prévient quand une nouvelle version sort, et jamais en pleine partie"],
    },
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
