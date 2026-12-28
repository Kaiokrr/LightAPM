<div align="center">

<img src="app/assets/lightapm_tile.png" alt="Logo lightAPM" width="96">

# lightAPM

**Ton APM en direct par-dessus tes jeux, et tes stats par jeu, session après session.**

![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-a855f7?style=flat-square)
![Version](https://img.shields.io/badge/version-2.3.0-a855f7?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B-2a2140?style=flat-square)
![Gratuit](https://img.shields.io/badge/prix-gratuit-2a2140?style=flat-square)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-2a2140?style=flat-square)](LICENSE)

### [Télécharger lightAPM](https://github.com/Kaiokrr/LightAPM/releases/latest/download/lightAPM.zip)

<sub>Décompresse le ZIP, double-clique sur <code>lightAPM.exe</code>. C'est tout.</sub>

<sub><a href="README.md">English</a> · <b>Français</b></sub>

</div>

<br>

<div align="center">

<img src="docs/animation.fr.webp" alt="Les sept thèmes animés, avec leur overlay par-dessus un décor de jeu" width="720">

</div>

<br>

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/live.fr.png" alt="En direct : ton APM, ta courbe, ta partie"><br><sub><b>En direct</b> · ton APM, ta courbe, ta partie</sub></td>
    <td align="center" width="33%"><img src="docs/game.fr.png" alt="Mes jeux : chaque partie, minute par minute"><br><sub><b>Mes jeux</b> · chaque partie, minute par minute</sub></td>
    <td align="center" width="33%"><img src="docs/overlay.fr.png" alt="Réglages : aperçu de l'overlay en direct"><br><sub><b>Réglages</b> · aperçu de l'overlay en direct</sub></td>
  </tr>
</table>

## Ce que fait lightAPM

| | |
| --- | --- |
| **Seulement tes jeux** | Steam, Epic, Riot, Xbox, GOG, Ubisoft, EA, émulateurs : le jeu ouvert est reconnu tout seul. Navigateurs, Discord, captures d'écran et lanceurs sont ignorés, même en plein écran. |
| **Overlay dessiné pour ton thème** | Cinq formats : chiffre, pastille, anneau, tracé, tableau. Place-le où tu veux sur l'écran : verrouillé, les clics le traversent. Il se cache sur le bureau et revient en jeu. |
| **Vivant, jamais gênant** | 60 images par seconde, et chaque clic s'affiche tout de suite. Les décors s'arrêtent quand tu joues, et tout peut se couper. |
| **Stats par jeu** | Moyenne, peak et low de chaque partie, ta progression au fil des parties, et chaque partie minute par minute. |
| **7 thèmes** | Pas juste une couleur : police, formes, graphiques, décor et même le logo changent. En sombre ou en clair, sans redémarrer. |
| **Pause AFK** | Tu lâches le clavier ? L'APM se fige. Tu reprends ? Il repart exactement où il en était. |
| **Résumé de fin de partie** | Une petite carte avec ta moyenne, ton peak et ton low. |
| **Tes données chez toi** | Tout reste sur ton PC. Export CSV en un clic. |
| **Installation en un clic** | `lightAPM.exe` installe tout ce qu'il faut au premier lancement. |
| **Mises à jour** | L'app te prévient toute seule quand une nouvelle version sort, jamais en pleine partie. Rien ne s'installe sans ton accord. |

## Installation

1. **[Télécharge le ZIP](https://github.com/Kaiokrr/LightAPM/releases/latest/download/lightAPM.zip)** et décompresse-le où tu veux (par exemple dans `Documents`).
2. Double-clique sur **`lightAPM.exe`**.
3. Suis l'assistant : langue, thème, ce qui compte comme une action, démarrage. Trois écrans.

Au premier lancement, `lightAPM.exe` vérifie que Python est installé. S'il manque, il télécharge l'installeur
officiel de python.org, le vérifie et l'installe pour toi (avec ton accord, sans droits administrateur).
Il installe ensuite les composants nécessaires. Ça prend une ou deux minutes et n'arrive qu'une fois.

> [!NOTE]
> Windows peut afficher **« Windows a protégé votre ordinateur »** : l'exe n'est pas signé (un certificat
> coûte cher pour un projet gratuit). Clique sur **Informations complémentaires**, puis **Exécuter quand même**.
> Le code du lanceur est lisible dans [`launcher/launcher.py`](launcher/launcher.py).

Avec Git : `git clone https://github.com/Kaiokrr/LightAPM.git`

## Comment un jeu est reconnu

Dans l'ordre : ton choix, les programmes connus, tes bibliothèques (Steam, Epic, GOG, Ubisoft, EA, Riot, Xbox), la liste
de la Game Bar de Windows, puis les fichiers laissés par un moteur de jeu à côté du programme (Unity, Unreal, Godot…).

**Être en plein écran ne suffit pas**, sinon un outil de capture ou un lecteur vidéo passerait pour un jeu. Si un programme
inconnu reste en plein écran, lightAPM te pose la question une seule fois. Un oubli ? Ajoute ton jeu dans
**Réglages › Détection**.

## Comment sont calculées les stats

- **APM en direct** : tes actions des 60 dernières secondes (réglable), ramenées à une minute.
- **Une action** : une touche pressée, un clic ou un cran de molette (chacun peut être désactivé). Maintenir une touche
  compte une fois. Tu peux aussi ignorer les macros.
- **Moyenne** : toutes tes actions divisées par ton temps de jeu réel, pauses AFK exclues.
- **Peak** et **low** : ta meilleure et ta pire minute complète.
- **Une partie** se termine quand tu fermes le jeu, ou que tu le quittes plus de 5 minutes (réglable). Les parties de moins
  d'une minute sont oubliées (réglable).

## 7 thèmes

<img src="docs/themes.fr.png" alt="Six des sept thèmes : Givre, Arcade, Terminal, Cockpit, Sakura et Encre">

Nébuleuse, Givre, Arcade, Terminal, Cockpit, Sakura et Encre, chacun en sombre et en clair, dans **Réglages › Apparence**.
Dans Cockpit, l'aiguille suit vraiment ton APM.

<img src="docs/logos.png" alt="Le logo dans chacun des sept thèmes" width="560">

Le logo suit aussi, dans la fenêtre, la barre des tâches et à côté de l'horloge.

## L'overlay

<img src="docs/formats.fr.png" alt="Les cinq formats d'overlay dans chacun des sept thèmes">

Choisis le format, la taille et l'opacité dans **Réglages › Overlay**, avec un aperçu dans un décor de jeu. Sur la pastille et
l'anneau, la jauge est pleine quand tu atteins ta meilleure minute sur ce jeu. Quand tu la bats, l'overlay s'illumine.
Il suit ton thème, en sombre comme en clair ; tu peux aussi choisir sa couleur et sa police.

## Raccourcis

| Touche | Action |
| :---: | --- |
| <kbd>F8</kbd> | Verrouiller / déverrouiller l'overlay. Déverrouillé, glisse-le où tu veux : sa position est gardée. |
| <kbd>F9</kbd> | Afficher / masquer l'overlay |

Modifiables dans **Réglages › Raccourcis**, où tu peux aussi en ajouter pour mettre en pause et pour dire « c'est un jeu ».

## Questions fréquentes

<details>
<summary><b>Est-ce que lightAPM enregistre ce que je tape ?</b></summary>
<br>
Non. Il compte les actions, il ne garde pas les touches. Tout reste sur ton PC, dans le dossier <code>data/</code>.
La seule connexion à Internet sert à vérifier s'il existe une nouvelle version (désactivable dans <b>Réglages › Mises à jour</b>).
</details>

<details>
<summary><b>Est-ce que ça peut poser problème avec un anti-cheat ?</b></summary>
<br>
lightAPM ne touche pas au jeu : il ne lit ni ne modifie sa mémoire et n'injecte rien. Il écoute le clavier et la
souris au niveau de Windows et demande le nom du programme au premier plan, comme le Gestionnaire des tâches. Aucun
anti-triche ne peut toutefois être garanti à 100 %.
</details>

<details>
<summary><b>Où sont mes stats ? Comment repartir de zéro ?</b></summary>
<br>
Dans <code>data/stats.json</code> (et tes réglages dans <code>data/config.json</code>), à côté de l'exe.
Une copie de secours est faite chaque jour.
Pour effacer un seul jeu : ouvre-le dans <b>Mes jeux</b>, tout en bas. Pour tout effacer : <b>Réglages › Données</b>.
</details>

<details>
<summary><b>Un jeu n'est pas détecté, ou une appli l'est à tort</b></summary>
<br>
Jeu manquant : ouvre-le, puis <b>Réglages › Détection › Ajouter un jeu ouvert</b>. Appli en trop : ouvre-la dans
<b>Mes jeux</b>, puis <b>Pas un jeu</b>. Pour corriger ça chez tout le monde, la liste est dans
<a href="app/detection/listes.py"><code>app/detection/listes.py</code></a>.
</details>

<details>
<summary><b>Comment désinstaller ?</b></summary>
<br>
Si tu as activé <b>Lancer avec Windows</b>, désactive-le d'abord dans <b>Réglages › Application</b>. Ensuite, supprime simplement le dossier.
</details>

<details>
<summary><b>Pour les développeurs</b></summary>
<br>

```
lightAPM.exe          lanceur : installe ce qu'il faut et démarre l'app
app/lightapm.py       point d'entrée, et installation des mises à jour
app/noyau/            réglages, comptage, sessions, statistiques
app/detection/        fenêtre au premier plan, bibliothèques de jeux, classement jeu / pas jeu
app/interface/        fenêtre, overlay, thèmes et décors (scene.py : toute la fenêtre en une seule image)
app/assets/           logo, icônes et polices (licence OFL)
tests/                tests automatiques : python -m unittest
outils/publier.py     prépare une nouvelle version
launcher/             code source du lanceur + build.bat pour le compiler
version.json          dernière version publiée, lue par l'app
data/                 réglages et stats de l'utilisateur (créé au lancement, ignoré par Git)
```

**Lancer depuis le code**

```
pip install -r requirements.txt
pythonw app/lightapm.py
```

**Recompiler le lanceur** : `pip install pyinstaller`, puis `launcher\build.bat`.

**Publier une mise à jour**

1. Augmente `VERSION` dans `app/noyau/__init__.py` et `app/lightapm.py`, et ajoute les nouveautés dans `app/noyau/nouveautes.py`.
2. Lance `python outils/publier.py` : il lance les tests et écrit `version.json` avec l'empreinte de chaque fichier.
3. Pousse sur `main`.

Au démarrage suivant, ou dans les 4 heures si elle est déjà ouverte, l'app propose la mise à jour, télécharge les fichiers modifiés, vérifie leurs empreintes, puis
redémarre et affiche « Quoi de neuf ». Si quelque chose manque, rien n'est remplacé.
</details>

<br>

<div align="center">
<sub>Fait par <a href="https://github.com/Kaiokrr">Kaiokrr</a> · Code sous <a href="LICENSE">licence MIT</a> : libre de l'utiliser, le modifier et le partager</sub>
</div>
