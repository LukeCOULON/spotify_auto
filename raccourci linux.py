
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import shlex
import re
import subprocess
import shutil

APP_DIR = Path.home() / ".local/share/applications"

CATEGORIES = {
    "Accessoires": "Utility;",
    "Développement": "Development;",
    "Éducation": "Education;",
    "Graphisme": "Graphics;",
    "Internet": "Network;",
    "Jeux": "Game;",
    "Multimédia": "AudioVideo;",
    "Bureautique": "Office;",
    "Système": "System;",
    "Autre": "Utility;"
}


def desktop_escape(value):
    return value.replace("\\", "\\\\").replace("\n", "\\n")


def actualiser_kde():
    """Reconstruit automatiquement le cache des applications KDE."""
    commandes = [
        ["kbuildsycoca6", "--noincremental"],
        ["kbuildsycoca5", "--noincremental"],
    ]

    for commande in commandes:
        executable = shutil.which(commande[0])
        if executable:
            try:
                resultat = subprocess.run(
                    commande,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if resultat.returncode == 0:
                    return True, "Cache KDE actualisé."
            except (subprocess.TimeoutExpired, OSError):
                pass

    return False, "Cache KDE non actualisé automatiquement."


def valider_fichier(fichier):
    """Vérifie le fichier desktop si l'outil est installé."""
    outil = shutil.which("desktop-file-validate")

    if not outil:
        return True, "Validation ignorée (outil absent)."

    resultat = subprocess.run(
        [outil, str(fichier)],
        capture_output=True,
        text=True
    )

    if resultat.returncode != 0:
        return False, resultat.stderr.strip()

    return True, "Fichier valide."


def ajouter_application():
    nom = nom_var.get().strip()
    commande = commande_var.get().strip()
    icone = icone_var.get().strip()
    categorie = categorie_var.get()

    if not nom or not commande:
        messagebox.showerror(
            "Erreur", "Nom et commande obligatoires."
        )
        return

    try:
        arguments = shlex.split(commande)
        if not arguments:
            raise ValueError()
    except ValueError:
        messagebox.showerror("Erreur", "Commande invalide.")
        return

    identifiant = re.sub(
        r"[^a-zA-Z0-9_-]+", "-", nom.lower()
    ).strip("-")

    if not identifiant:
        messagebox.showerror("Erreur", "Nom de fichier invalide.")
        return

    fichier = APP_DIR / f"{identifiant}.desktop"

    exec_command = " ".join(
        shlex.quote(arg) for arg in arguments
    )

    contenu = f"""[Desktop Entry]
Version=1.0
Type=Application
Name={desktop_escape(nom)}
Exec={exec_command}
Icon={desktop_escape(icone or "application-x-executable")}
Terminal={"true" if terminal_var.get() else "false"}
Categories={CATEGORIES[categorie]}
StartupNotify=true
"""

    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        fichier.write_text(contenu, encoding="utf-8")
        fichier.chmod(0o755)

        valide, message = valider_fichier(fichier)

        if not valide:
            fichier.unlink(missing_ok=True)
            messagebox.showerror(
                "Fichier desktop invalide", message
            )
            return

        succes, resultat = actualiser_kde()

        messagebox.showinfo(
            "Installation terminée",
            f"{nom} a été ajouté !\n\n"
            f"Fichier : {fichier}\n\n"
            f"{message}\n"
            f"{resultat}\n\n"
            "Ferme puis rouvre le menu Démarrer KDE."
        )

    except OSError as erreur:
        messagebox.showerror("Erreur", str(erreur))


def choisir_icone():
    chemin = filedialog.askopenfilename(
        title="Choisir une icône",
        filetypes=[
            ("Images", "*.png *.svg *.xpm"),
            ("Tous les fichiers", "*.*")
        ]
    )
    if chemin:
        icone_var.set(chemin)


def supprimer_application():
    fenetre = tk.Toplevel(root)
    fenetre.title("Supprimer une application")
    fenetre.geometry("400x300")

    liste = tk.Listbox(fenetre)
    liste.pack(fill="both", expand=True, padx=10, pady=10)

    fichiers = sorted(APP_DIR.glob("*.desktop"))

    for fichier in fichiers:
        liste.insert("end", fichier.stem)

    def supprimer():
        selection = liste.curselection()
        if not selection:
            return

        fichier = fichiers[selection[0]]

        if messagebox.askyesno(
            "Confirmation",
            f"Supprimer {fichier.stem} ?",
            parent=fenetre
        ):
            fichier.unlink(missing_ok=True)
            actualiser_kde()
            fenetre.destroy()
            messagebox.showinfo(
                "Suppression",
                "Application supprimée du lanceur KDE."
            )

    ttk.Button(
        fenetre,
        text="Supprimer",
        command=supprimer
    ).pack(pady=10)


# Interface
root = tk.Tk()
root.title("Gestionnaire de lanceur CachyOS")
root.geometry("500x430")
root.resizable(False, False)

nom_var = tk.StringVar()
commande_var = tk.StringVar()
icone_var = tk.StringVar()
categorie_var = tk.StringVar(value="Autre")
terminal_var = tk.BooleanVar(value=False)

style = ttk.Style()
style.theme_use("clam")

cadre = ttk.Frame(root, padding=20)
cadre.pack(fill="both", expand=True)

ttk.Label(
    cadre,
    text="Gestionnaire de lanceur",
    font=("Sans", 17, "bold")
).pack(pady=(0, 20))

ttk.Label(cadre, text="Nom de l'application").pack(anchor="w")
ttk.Entry(cadre, textvariable=nom_var).pack(fill="x", pady=5)

ttk.Label(cadre, text="Commande de lancement").pack(anchor="w")
ttk.Entry(cadre, textvariable=commande_var).pack(fill="x", pady=5)

ttk.Label(cadre, text="Icône").pack(anchor="w")

ligne = ttk.Frame(cadre)
ligne.pack(fill="x", pady=5)

ttk.Entry(
    ligne, textvariable=icone_var
).pack(side="left", fill="x", expand=True)

ttk.Button(
    ligne, text="Parcourir", command=choisir_icone
).pack(side="right", padx=(5, 0))

ttk.Label(cadre, text="Catégorie").pack(anchor="w")

ttk.Combobox(
    cadre,
    textvariable=categorie_var,
    values=list(CATEGORIES.keys()),
    state="readonly"
).pack(fill="x", pady=5)

ttk.Checkbutton(
    cadre,
    text="Lancer dans un terminal",
    variable=terminal_var
).pack(anchor="w", pady=8)

ttk.Button(
    cadre,
    text="Ajouter au lanceur",
    command=ajouter_application
).pack(fill="x", pady=8)

ttk.Button(
    cadre,
    text="Supprimer une application",
    command=supprimer_application
).pack(fill="x")

ttk.Label(
    cadre,
    text="CachyOS • KDE Plasma 6 • Desktop Manager",
    foreground="gray"
).pack(pady=15)

root.mainloop()
