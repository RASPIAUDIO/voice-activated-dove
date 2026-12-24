# Colombe V8 · Relevé du 24 décembre 2026

[Les 128 extraits et leurs métadonnées](captures.csv) · [Relevé précédent](../2026-12-23/) · [Format de capture](../../../tools/capture.md)

La CoreZero S3 a conservé **12 déclenchements et 116 candidats rejetés**, du n° 87 au n° 214 inclus. Chaque fichier WAV contient trois secondes de son du MIC+ après gain, en mono PCM 16 bits à 16 kHz. Les huit déclenchements du premier relevé sont déjà archivés dans le dossier du 23 décembre.

La mémoire circulaire était pleine. Le premier relevé comptait 76 captures numérotées à partir de zéro. Les **11 captures n° 76 à 86** ont été remplacées avant cette lecture. Leur contenu et leur catégorie sont inconnus.

## Déclenchements

| WAV | Démarrage | Temps écoulé | Score moyen / 256 | Trames actives / 110 | Bruit RMS |
|---|---|---:|---:|---:|---:|
| [#88](cap-00088-detected.wav) | `cb7eb853` | 0:34:29 | 252,6 | 32 | 20,7 |
| [#100](cap-00100-detected.wav) | `6fdc2f37` | 0:01:38 | 254,0 | 110 | 29,0 |
| [#106](cap-00106-detected.wav) | `6fdc2f37` | 0:11:33 | 253,4 | 93 | 13,7 |
| [#111](cap-00111-detected.wav) | `6fdc2f37` | 0:38:43 | 252,2 | 110 | 9,1 |
| [#133](cap-00133-detected.wav) | `6fdc2f37` | 1:51:02 | 252,2 | 38 | 10,9 |
| [#143](cap-00143-detected.wav) | `6fdc2f37` | 2:24:40 | 253,6 | 87 | 14,2 |
| [#166](cap-00166-detected.wav) | `6fdc2f37` | 3:23:25 | 253,4 | 107 | 18,8 |
| [#178](cap-00178-detected.wav) | `6fdc2f37` | 3:54:19 | 254,2 | 29 | 11,2 |
| [#200](cap-00200-detected.wav) | `6fdc2f37` | 5:25:48 | 253,6 | 81 | 4,4 |
| [#201](cap-00201-detected.wav) | `6fdc2f37` | 5:26:40 | 252,6 | 60 | 10,2 |
| [#204](cap-00204-detected.wav) | `6fdc2f37` | 5:38:45 | 252,4 | 36 | 5,5 |
| [#207](cap-00207-detected.wav) | `6fdc2f37` | 6:32:14 | 252,6 | 40 | 5,3 |

## Interpréter le CSV

Le modèle V8 `9caacc5f` fournit un score toutes les 30 ms. La colonne `scores` contient les 100 derniers, du plus ancien au plus récent. La carte porte un identifiant par démarrage (`boot_id`) et compte les secondes depuis ce démarrage (`uptime_s`). La date du dossier correspond à la lecture sur le PC.

- Pour un déclenchement (`detected`), la moyenne des cinq derniers scores atteint au moins 252/256 et le firmware compte au moins 26 trames actives sur 110. Le son se termine au déclenchement.
- Pour un rejet (`rejected`), la moyenne a atteint au moins 220/256 sans déclenchement. Le firmware sauvegarde le son quand la moyenne redescend sous 120/256. Les champs `score_sum`, `mean_score` et `active_frames` décrivent le meilleur moment du candidat. Le bruit et la fin de l’historique des scores correspondent à la sauvegarde. La moyenne des cinq derniers scores peut donc différer du pic enregistré.

La colonne `label` est vide. Seule l’écoute permet d’annoter la présence de la commande « Caca Colombe » avec `yes`, `no` ou `unsure`. Un rejet peut contenir une commande manquée et un déclenchement peut être une fausse alerte.

Les contrôles CRC32 des 128 en-têtes et des 128 pistes PCM ont réussi. La colonne `wav_sha256` permet de vérifier chaque WAV complet. Voir le [détail des champs](../2026-12-23/#lire-les-métadonnées) et la [logique du firmware](../../../firmware/main/main.c).
