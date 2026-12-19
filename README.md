# Comparateur CSV (Android)

Application Android permettant de comparer deux fichiers `.csv` (ancien fichier de référence vs nouveau fichier) à partir d'une colonne clé commune, de visualiser clairement les différences et d'exporter le rapport au format CSV.

---

## Fonctionnalités

* **Comparaison intelligente par colonne clé** : sélection automatique des colonnes communes entre les deux fichiers.
* **Code couleur lisible sur fond sombre** :
  * **Vert** : ligne ajoutée dans le nouveau fichier (`Ajouté`).
  * **Rouge** : ligne absente du nouveau fichier (`Supprimé`).
  * **Orange** : cellule modifiée (`Modifié`, affichée sous la forme `ancienne_valeur -> nouvelle_valeur`).
* **Détection automatique du format CSV** :
  * Encodages supportés : `UTF-8`, `UTF-8-SIG`, `CP1252`, `Latin-1`.
  * Séparateurs détectés automatiquement : `;`, `,`, tabulation, `|`.
* **Ergonomie mobile et tablette** :
  * Explorateur de fichiers intégré pointant par défaut vers `/storage/emulated/0/Download`.
  * Rotation libre Portrait / Paysage (`orientation = all` / `fullSensor`).
  * Défilement tactile fluide et barres de défilement élargies.
* **Export direct** : génère le fichier `differences.csv` (encodé en UTF-8 avec BOM pour Excel) dans le dossier `Download` du téléphone ou de la tablette.

---

## Structure du dépôt

| Fichier / Dossier | Rôle |
| :--- | :--- |
| `main_kivy.py` | **Version universelle (recommandée)** développée avec **Kivy** (compatible 32 bits et 64 bits). |
| `buildozer.spec` | Configuration de compilation Android pour la version universelle (`arm64-v8a` + `armeabi-v7a`). |
| `main.py` | **Variante 64 bits** développée avec **PySide6 (Qt6)**. |
| `icon.png` | *(Optionnel)* Icône carrée PNG de l'application (`512 × 512`). Une icône par défaut est générée automatiquement si ce fichier est absent. |
| `.github/workflows/build-apk-32bit.yml` | Workflow GitHub Actions compilant l'APK universel Kivy (`arm64-v8a` + `armeabi-v7a`). |
| `.github/workflows/build-apk.yml` | Workflow GitHub Actions compilant l'APK PySide6 64 bits (`arm64-v8a`). |

---

## Technologies et prérequis de compilation

La compilation est entièrement automatisée sur **GitHub Actions** (`ubuntu-latest`) sans installation locale requise :

### Version universelle (`main_kivy.py` — 32 bits et 64 bits)
* **Framework** : Python 3.11 + **Kivy 2.3.0** (`SDL2`) + modules standards (`csv`, `io`, `os`).
* **Outils Android** : Buildozer, `python-for-android` (`release-2024.01.21`), Cython `0.29.36`, Android SDK 35 (`build-tools;35.0.0`), **Android NDK r25b (`25.2.9519653`)**.
* **Compatibilité** : Android 7.0 à 15+ (`minapi = 24`, `api = 35`), appareils **32 bits (`armeabi-v7a`, ex. Samsung Galaxy Tab A SM-T510)** et **64 bits (`arm64-v8a`)**.

### Variante Qt 64 bits (`main.py`)
* **Framework** : Python 3.12 + **PySide6 6.12.0** (`Qt6 Widgets`).
* **Outils Android** : `pyside6-android-deploy`, Android SDK 35, **Android NDK r28c (`28.2.13676358`)**, `apktool` (injection des permissions et de l'icône).
* **Compatibilité** : Android 9.0 à 15+ (`minSdk = 28`, `targetSdk = 35`), processeurs **64 bits (`arm64-v8a`)** uniquement.

---

## Comment compiler une nouvelle version de l'APK

1. Modifiez `main_kivy.py` (ou `main.py`) sur GitHub et validez vos changements (**Commit changes**).
2. Ouvrez l'onglet **Actions** du dépôt.
3. Sélectionnez le workflow souhaité (**Compiler APK 32 bits (Galaxy Tab A SM-T510)** pour l'APK universel, ou **Compiler APK Android (PySide6)** pour la variante 64 bits).
4. Cliquez sur **Run workflow** > **Run workflow**.
5. Une fois le build terminé (environ **3 à 5 minutes** grâce au cache Buildozer), descendez dans la section **Artifacts** tout en bas de la page de synthèse et téléchargez l'archive `.zip`.

---

## Installation et permissions sur Android

1. Décompressez l'archive `.zip` téléchargée pour extraire le fichier `.apk`.
2. **Désinstallez toute version précédente** de l'application sur l'appareil (la clé de signature debug étant régénérée à chaque compilation).
3. Installez le nouvel `.apk` en autorisant l'installation depuis cette source si Android le demande.
4. **Autorisation d'accès aux fichiers (Android 11 à 15)** :
   * Au premier accès au dossier `Download`, accordez la permission de stockage demandée ou ouvrez **Paramètres > Applications > Accès spécial aux applications > Accès à tous les fichiers** et activez **Comparateur CSV**.
