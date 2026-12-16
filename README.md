# spotify_auto by coulon luke

[English version](README.en.md)

Compagnon Spotify pour Linux et Windows. Son menu dans la zone de notification permet de lancer la lecture, mettre en pause, passer au morceau suivant ou redémarrer Spotify. Il tente aussi de passer les publicités **uniquement lorsqu’un marqueur explicite** apparaît dans les métadonnées. Toutes les publicités ne sont donc pas détectées.

## Installation Linux

Prérequis : Spotify installé pour votre utilisateur, une session de bureau avec zone de notification et prise en charge MPRIS, ainsi qu’une connexion Internet pour les dépendances. Le script prend en charge Arch/CachyOS et Debian/Ubuntu et peut demander votre mot de passe `sudo` pour installer Python ou `playerctl` si nécessaire.

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
python3 linux_setup.py
```

Le script crée `.venv`, installe les paquets Python de `requirements-linux.txt`, ajoute **spotify_auto by coulon luke** au menu des applications, puis lance le client en arrière-plan. Le client redémarre automatiquement à chaque ouverture de session, sans terminal. L’icône verte de la zone de notification donne accès aux commandes.

Pour installer sans lancer immédiatement le client :

```bash
python3 linux_setup.py --no-launch
```

Relancez ensuite **spotify_auto by coulon luke** depuis le menu des applications, ou directement avec :

```bash
spotify_auto start
```

Pour arrêter le client sans fermer Spotify :

```bash
spotify_auto stop
```

`spotify_auto status` indique si le client fonctionne. La commande est installée dans `~/.local/bin`, qui doit figurer dans votre `PATH`. `stop` arrête le client pour la session en cours ; il redémarre à la prochaine connexion.

L’entrée du menu pointe vers ce dossier. Si vous déplacez ou supprimez le dépôt, relancez `linux_setup.py` depuis son nouvel emplacement. Le raccourci est dans `~/.local/share/applications/spotify-auto.desktop` (ou sous `$XDG_DATA_HOME/applications`) et le démarrage automatique dans `~/.config/autostart/spotify-auto.desktop` (ou sous `$XDG_CONFIG_HOME/autostart`).

## Windows

Téléchargez `SpotifySkipper.exe` depuis le [dépôt GitHub](https://github.com/LukeCOULON/spotify_auto) et lancez-le. L’exécutable précompilé n’a pas besoin de Python. Pour lancer le code source, il faut Python 3.10 ou plus récent :

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install psutil pystray Pillow winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\python.exe spotify_auto.pyw
```

## Fonctionnement

- Quitter le compagnon ne ferme pas Spotify.
- Le statut et le morceau dans le menu dépendent des métadonnées fournies par Spotify.
- Le journal est dans `~/.local/share/auto-spotify/auto_spotify.log` sur Linux et `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log` sur Windows.
- Le compagnon reste accessible depuis la zone de notification, sans terminal ouvert.

## Menu de gestion des instances

Lancez `python menu.py` (ou `.venv/bin/python menu.py` sous Linux). Sous Windows, utilisez `py menu.py` ou `.venv\\Scripts\\python.exe menu.py`. Le menu affiche les processus Spotify et Spotify Auto, leur PID et leur mémoire, permet de démarrer/arrêter/redémarrer le compagnon et de fermer un processus Spotify sélectionné. Il nécessite `psutil` dans l'interpréteur qui exécute le menu (`python -m pip install psutil`). Attention : Spotify utilise plusieurs processus pour une seule application ; fermer ses processus supplémentaires peut perturber la lecture.
