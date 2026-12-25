# Dogrou

Des groupes d'applications façon Android, posés sur le bureau.

*Android-like app folders for your desktop (Windows 10/11, experimental Linux and macOS).*

## Télécharger

| Votre ordinateur | Cliquez ici | Ensuite |
|---|---|---|
| **Windows** 10 ou 11 | [**⬇ Dogrou pour Windows**](https://github.com/Koro9639/Dogrou/releases/latest/download/Dogrou-Windows.zip) | Extraire le zip, double-cliquer sur `Dogrou.exe` |
| **Linux** (expérimental) | [**⬇ Dogrou pour Linux**](https://github.com/Koro9639/Dogrou/releases/latest/download/Dogrou-Linux.tar.gz) | Extraire, puis lancer `./Dogrou` |
| **macOS** (expérimental, non testé) | [**⬇ Dogrou pour macOS**](https://github.com/Koro9639/Dogrou/releases/latest/download/Dogrou-macOS.tar.gz) | Extraire, ouvrir `Dogrou.app` |

Le programme n'est pas encore signé : votre système peut afficher un avertissement.
Sous Windows : « Informations complémentaires » puis « Exécuter quand même ».

> Les fichiers « Source code » de la page Releases ne sont pas le programme :
> utilisez les liens ci-dessus.

## Aperçu

**Créer un Dogrou** (clic droit > Nouveau)
![Menu Nouveau](images/image%201.png)

**Sur le bureau**
![Un Dogrou sur le bureau](images/image%203.png)

**Ouvert**
![Un Dogrou ouvert](images/image%204.png)

## Fonctions

- Dossier redimensionnable : de l'icône simple à 8 × 8 applications à lancer d'un clic
- Vue ouverte avec sélection multiple, recherche et glisser-déposer
- Les raccourcis rangés quittent le bureau
- Couleurs, opacité, bordure, ou thème du système
- Windows : menu « Nouveau » du bureau, icônes voisines poussées puis remises

## Utilisation

| Action | Geste |
|---|---|
| Créer un Dogrou | Clic droit sur le bureau > Nouveau > Dogrou, ou clic droit sur un Dogrou |
| Ajouter une application | Glisser son raccourci sur le Dogrou |
| Changer la taille | Tirer le coin en bas à droite |
| Ouvrir | Cliquer sur les miniatures ou le fond |
| Sortir une application | La glisser vers le bureau |
| Personnaliser | Clic droit > Personnaliser |

Sous Windows, désactivez « Affichage > Réorganiser automatiquement les icônes ».

## Ce que Dogrou modifie sur votre ordinateur

- Les raccourcis (et fichiers du bureau) déposés sont **déplacés** dans le
  répertoire `Dogrou` de votre profil. Ne le supprimez pas.
- Il démarre automatiquement avec la session.
- Sous Windows, il ajoute des entrées au menu contextuel du bureau (registre de
  l'utilisateur) et déplace les icônes qu'il recouvre.

## Désinstallation

Clic droit sur un Dogrou > **Désinstaller Dogrou** : le contenu revient sur le
bureau, les entrées ajoutées sont retirées. Supprimez ensuite le programme.

## Confidentialité

Dogrou ne collecte ni n'envoie aucune donnée. Il n'utilise pas Internet.

## Compiler depuis les sources

- Windows : `compiler_windows.bat` (Python 3.12 requis)
- macOS : `sh compiler_mac.sh`
- Les trois systèmes : GitHub Actions (`.github/workflows/compiler.yml`)

## Signature du code

Les versions ne sont pas encore signées. Auteur, relecteur et responsable des
publications : Koroman.

## Licence

[MIT](LICENSE). Dogrou utilise [PySide6 / Qt](https://doc.qt.io/qtforpython-6/),
distribué sous licence LGPL v3.
