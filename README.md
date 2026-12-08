# Spotify Skipper

[English version](README.en.md)

Petit outil Python de contrôle de Spotify sous Windows et Linux.

## Installation depuis GitHub

Clonez le dépôt puis entrez dans son dossier :

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
```

Suivez ensuite les étapes d’installation ci-dessous pour votre système.

## Prérequis

- Python 3.10 ou plus récent.
- `psutil`, `pystray` et `Pillow`.
- Sous Linux : `playerctl` et une session de bureau compatible MPRIS. Arch Linux, Debian et Ubuntu sont reconnus ; les dépendances système s’installent manuellement.
- Sous Windows : les paquets `winrt-Windows.Foundation`, `winrt-Windows.Foundation.Collections` et `winrt-Windows.Media.Control`.
- Spotify installé pour le compte utilisateur courant.

Le programme **n’installe rien automatiquement** et n’exécute pas de commandes administrateur.

## Installation

Créez un environnement virtuel dans le dossier du projet, puis installez les paquets Python adaptés à votre système :

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install psutil pystray Pillow winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\python spotify_auto.pyw
```

Sous Linux :

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install psutil pystray Pillow
# Installez playerctl avec le gestionnaire de paquets de votre distribution.
python spotify_auto.pyw
```

Sur Linux Debian/Ubuntu, `playerctl` s’installe généralement avec `sudo apt install playerctl`; sur Arch/CachyOS, avec `sudo pacman -S playerctl`. Ces commandes sont à lancer manuellement.

## Créer un exécutable Windows sans console

Depuis Windows, installez les dépendances du projet ainsi que PyInstaller, puis lancez le constructeur :

```powershell
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\python exe.py
```

Le fichier `dist/SpotifySkipper.exe` est généré en mode `--windowed` (aucune fenêtre de commande). Le constructeur prend `spotify_auto.py` s’il existe, sinon utilise le script actuel `spotify_auto.pyw`. Il doit être exécuté sous Windows pour créer un exécutable Windows.

## Comportement

- Le moniteur ne ferme pas Spotify quand on quitte l’utilitaire.
- Les actions de lancement/redémarrage sont verrouillées pour éviter les opérations simultanées depuis le moniteur et l’icône.
- Le journal est écrit dans `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log` sous Windows ou `~/.local/share/auto-spotify/auto_spotify.log` sous Linux.
- La détection d’annonce est volontairement prudente : elle utilise un marqueur explicite dans le titre ou l’identifiant média. Spotify ne fournit pas toujours un marqueur fiable.

## Tests

```bash
python -m unittest discover -s test -v
```
