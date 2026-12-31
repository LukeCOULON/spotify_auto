# spotify_auto by coulon luke

[English version](README.en.md)

Compagnon Spotify pour **Linux et Windows**. Son menu dans la zone de notification permet de lancer la lecture, mettre en pause, passer au morceau suivant ou redémarrer Spotify.

Le programme tente de détecter les publicités uniquement lorsqu'un marqueur explicite apparaît dans les métadonnées. Toutes les publicités ne sont donc pas nécessairement détectées.

## Organisation du code

- `spotify_auto.pyw` reste le point d'entrée principal.
- `core.py` contient le runtime, les processus, la détection des publicités, le média, la zone de notification et le cycle de vie.
- `cli.py` fournit les commandes de contrôle et le menu interactif des processus.
- `config.py` gère la configuration persistante.
- `updater.py` gère les mises à jour depuis GitHub.
- `setup.py` contient les installateurs Linux et Windows.
- `uninstall.py` désinstalle spotify_auto et retire ses raccourcis.
- `gui.py` fournit l'interface graphique de gestion des instances, des paramètres et des journaux.

## Interface graphique

Après l'installation des dépendances :

```bash
.venv/bin/python gui.py
```

Au lancement, `gui.py` vérifie et crée aussi automatiquement le `.venv`, installe les dépendances Python manquantes, puis relance l'interface avec cet environnement.

L'installation Linux crée une application « spotify_auto » dans le menu des applications qui lance `gui.py`. Sous Windows, les raccourcis Bureau et démarrage utilisent également l'interface graphique.

Lors de l'arrêt de spotify_auto, toutes les instances Spotify ouvertes sont également fermées.

L'icône `Spotify_icon-icons.com_66783.png` est utilisée pour la barre système et les raccourcis de bureau.
L'interface graphique utilise également ce PNG comme icône de fenêtre et de barre des tâches.
Elle propose notamment une vue « Lancement » pour démarrer, arrêter, redémarrer spotify_auto et consulter la dernière sortie de commande.
La page « Paramètres » regroupe les réglages par catégories et donne accès aux commandes, aux mises à jour, au diagnostic, au dossier du projet, à la réinitialisation et à la désinstallation.

## Prérequis

- Spotify installé pour votre utilisateur.
- Python 3.10 ou plus récent pour une installation depuis les sources.
- Une connexion Internet pendant l'installation des dépendances.
- Une session graphique avec zone de notification.
- Sous Linux : prise en charge MPRIS et `playerctl`.

## Installation Linux

L'installateur prend en charge Arch/CachyOS et Debian/Ubuntu.

```bash
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
python3 setup.py
```

Le script crée `.venv`, installe les dépendances système nécessaires ainsi que celles de `requirements-linux.txt` (qui doit contenir `filelock>=3.12` en plus de `psutil`, `pystray` et `Pillow`), ajoute **spotify_auto by coulon luke** au menu des applications et configure son démarrage à l'ouverture de session.

Pour installer sans démarrer immédiatement le compagnon :

```bash
python3 setup.py --no-launch
```

Après l'installation, lancez-le depuis le menu des applications ou avec :

```bash
spotify_auto start
```

Pour consulter son état ou l'arrêter :

```bash
spotify_auto status
spotify_auto stop
```

Pour diagnostiquer l'installation (dépendances, fichiers, raccourcis et configuration) :

```bash
spotify_auto debug
```

Le diagnostic est local ; il ne transmet aucune donnée. Il tente automatiquement de réparer les dépendances manquantes et les raccourcis. Sous Linux, il peut demander l'autorisation d'installer des paquets système. Il ne modifie pas une configuration invalide et ne réactive pas un démarrage automatique désactivé. Il renvoie le code `1` si une erreur persiste.

Pour afficher ou modifier les paramètres configurables :

```bash
spotify_auto config
```

Sans autre argument, `config` ouvre un menu interactif dans le terminal. Pour une
modification directe depuis un script ou la ligne de commande :

```bash
spotify_auto config ad_confirmation_time 6
spotify_auto config --reset ad_confirmation_time
```

`ad_confirmation_time` contrôle notamment combien de secondes une publicité doit être
confirmée avant que Spotify Auto n'envoie l'action prévue.

## Mise à jour

Le programme peut récupérer les mises à jour depuis la branche suivie du dépôt GitHub
et les appliquer en avance rapide :

```bash
spotify_auto update --check
spotify_auto update
```

La vérification automatique est activée par défaut et peut être désactivée depuis
`spotify_auto config` (`auto_update`). Une mise à jour n'est pas appliquée lorsqu'il
existe des modifications locales suivies, lorsque l'historique local a divergé ou
lorsque GitHub est inaccessible.

La commande est installée dans `~/.local/bin`. Ce répertoire doit être présent dans votre `PATH`.

Le raccourci est enregistré dans `~/.local/share/applications/spotify-auto.desktop` (ou sous `$XDG_DATA_HOME/applications`) et le démarrage automatique dans `~/.config/autostart/spotify-auto.desktop` (ou sous `$XDG_CONFIG_HOME/autostart`).

## Installation Windows 10/11

1. Installez Python 3.10 ou plus récent depuis [python.org](https://www.python.org/downloads/). Pendant l'installation, activez l'option permettant d'ajouter Python au `PATH`.
2. Téléchargez le dépôt ou clonez-le :

```powershell
git clone https://github.com/LukeCOULON/spotify_auto.git
cd spotify_auto
```

3. Lancez l'installateur :

```powershell
py -3 setup.py
```

L'installateur crée `.venv`, installe les dépendances Windows (dont les composants WinRT), crée un raccourci sur le Bureau et configure le démarrage automatique à l'ouverture de session. Il lance ensuite le compagnon en arrière-plan.

Pour installer sans lancer le compagnon immédiatement :

```powershell
py -3 setup.py --no-launch
```

Pour ne pas configurer le démarrage automatique :

```powershell
py -3 setup.py --no-autostart
```

Les deux options peuvent être combinées :

```powershell
py -3 setup.py --no-launch --no-autostart
```

L'installateur crée un raccourci dans le menu Démarrer et sur le Bureau. Vous pouvez lancer **spotify auto - by ARLU** depuis l'un ou l'autre ; l'icône verte apparaît dans la zone de notification.

Pour diagnostiquer une installation Windows :

```powershell
.venv\Scripts\python.exe cli.py debug
```

### Installation Windows sans installateur

Il est également possible d'installer et de lancer le projet manuellement :

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install psutil filelock pystray Pillow customtkinter winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
.venv\Scripts\pythonw.exe spotify_auto.pyw
```

## Menu de gestion des processus

Le menu interactif permet d'afficher les processus Spotify et Spotify Auto, leurs PID et leur mémoire, puis de démarrer, arrêter ou redémarrer le compagnon.

Sous Linux :

```bash
.venv/bin/python cli.py process-menu
```

Sous Windows :

```powershell
.venv\Scripts\python.exe cli.py process-menu
```

Le menu nécessite `psutil`, installé automatiquement par les installateurs ci-dessus. Le module `filelock`, également installé, sert à empêcher plusieurs instances du compagnon de fonctionner simultanément.

**Attention :** Spotify utilise plusieurs processus pour une seule application (interface, audio, GPU, etc.). Ne fermez pas ses processus secondaires au hasard : cela peut perturber la lecture.

## Fonctionnement

- Quitter le compagnon ne ferme pas Spotify.
- Le statut et les informations du morceau dépendent des métadonnées fournies par Spotify.
- Sous Linux, le contrôle média utilise MPRIS via `playerctl`.
- Sous Windows, le contrôle média utilise Windows Media Session via WinRT. L’icône et la surveillance démarrent sans attendre la session; les commandes média deviennent disponibles lorsque Spotify la publie.
- Le compagnon reste accessible depuis la zone de notification, sans terminal ouvert.

## Journaux

- Linux : `~/.local/share/auto-spotify/auto_spotify.log`
- Windows : `%LOCALAPPDATA%\AutoSpotify\auto_spotify.log`
- Les erreurs et avertissements : `auto_spotify_errors.txt` dans le même dossier. Les erreurs de l'interface sont également affichées dans la page « Journaux ».

## Déplacement ou suppression du dépôt

Les raccourcis pointent vers le dossier du projet. Si vous déplacez le dépôt, relancez l'installateur correspondant depuis son nouvel emplacement afin de recréer les raccourcis.

Pour désactiver le démarrage automatique sous Windows, supprimez `spotify auto - by ARLU.lnk` du dossier `shell:startup`.

## Désinstallation

```bash
python3 uninstall.py
```

Sous Windows :

```powershell
py -3 uninstall.py
```
