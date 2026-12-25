# Dogrou

Des groupes d'applications façon Android, posés sur le bureau.

*Android-like app folders for your desktop (Windows 10/11, experimental Linux and macOS).*

<!-- Ajoutez ici vos captures : ![Dogrou](images/apercu.png) -->

## Fonctions

- Dossier redimensionnable : de l'icône simple à 8 × 8 applications à lancer d'un clic
- Vue ouverte avec sélection multiple, recherche et glisser-déposer
- Les raccourcis rangés quittent le bureau
- Couleurs, opacité, bordure, ou thème du système
- Windows : menu « Nouveau » du bureau, icônes voisines poussées puis remises

## Installation

Téléchargez l'archive de votre système dans la page **Releases**, extrayez-la,
puis lancez `Dogrou`. Le programme n'est pas encore signé : le système peut
afficher un avertissement.

| Système | État |
|---|---|
| Windows 10 et 11 | Principal |
| Linux | Expérimental |
| macOS | Expérimental, non testé |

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
