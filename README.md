# Qin J36 – version personnalisée כשר

Projet pour rendre un **Qin J36** (MediaTek MT6761, Android 13) כשר, avec :

| Partie | Dossier | Rôle |
|---|---|---|
| **Gardien** | `android/` | Appli « propriétaire de l'appareil » sur le téléphone : cache les applis non autorisées et les navigateurs, bloque l'installation d'applis, le mode développeur et la réinitialisation. Code PIN = 10 minutes de maintenance. |
| **Appli PC** | `pc/` | Interface Windows (PySide6) : sceau d'état, liste des applis avec interrupteurs, recherche, glisser-déposer d'APK, installation guidée, PIN, profils. |
| **Compilation + tests** | `.github/workflows/` | À chaque modification : tests PC (Linux + Windows), tests JUnit, **Gardien réel sur émulateur Android 13**, test de l'exe compilé. Publication seulement si tout passe. |

## Tests

| Où | Quoi |
|---|---|
| `pc/tests/` | ~130 tests : ADB, Gardien (faux téléphone `qinkosher/demo.py`), profils, interface (pytest-qt) dont fluidité et grosses listes |
| `android/app/src/test/` | JUnit : PIN, liste de paquets, blocage après 5 erreurs |
| `pc/e2e/` | 16 scénarios sur émulateur : installation, web bloqué, composeur jamais caché, appli malveillante ignorée, verrouillage, PIN tapé à l'écran, reverrouillage automatique, redémarrage |

Essayer l'interface sans téléphone : `python -m qinkosher --demo` (dans `pc/`).

## Télécharger

Onglet **Releases** du dépôt → dernière version → **QinKosher-J36.zip**.
Mode d'emploi : `pc/LISEZMOI.txt` (inclus dans le zip).

## Fonctionnement

- **Liste blanche** : toute appli avec une icône qui n'est pas autorisée est cachée.
  Par défaut : téléphone, SMS, contacts, appareil photo, galerie, horloge,
  calculatrice, paramètres, WhatsApp, Waze, Gmail.
- **Aucun navigateur** : les liens dans les mails / WhatsApp ne s'ouvrent pas.
- **Verrouillé** : pas d'installation, pas de mode développeur (donc pas d'ADB),
  pas de réinitialisation depuis les paramètres, pas de mode sans échec.
- **PIN** (appli Gardien sur le téléphone) : 10 minutes pendant lesquelles le PC
  peut modifier le téléphone, puis reverrouillage automatique.
  5 erreurs = blocage 5 minutes.
- Les commandes du PC passent par `adb shell am broadcast` et sont protégées par
  la permission `android.permission.DUMP` (seul ADB l'a).

## Limites connues / à faire

- [ ] Réinitialisation par les boutons (recovery) : retire la protection →
      **intégrer le Gardien dans le firmware** (`super.img`) pour qu'il revienne seul.
- [ ] Services Google absents sur la version CN → Gmail : intégrer les services
      Google dans le firmware, ou client mail + mot de passe d'application.
- [ ] Analyse du firmware stock `MT6761_DuoQin_Qin_J36_OSv13_..._20260915`.

## ⚠ Sécurité SP Flash Tool

Toujours **Download Only**. Jamais **Format All + Download** (efface l'IMEI).
