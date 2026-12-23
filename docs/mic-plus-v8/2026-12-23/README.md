# Colombe V8 · Déclenchements du MIC+ relevés le 23 décembre 2026

La CoreZero S3 a enregistré **8 déclenchements acceptés** et 68 candidats rejetés au moment du relevé. Seuls les huit déclenchements figurent ici. Les numéros suivent la séquence commune aux deux types de captures.

Chaque WAV contient les trois secondes du MIC+ après gain, jusqu’à la décision du modèle (48 000 échantillons, mono PCM 16 bits, 16 kHz). La carte ne fournit pas d’heure civile. Les temps ci-dessous partent du même démarrage (`211905f4`).

| Extrait | Temps écoulé (h:mm:ss) | Score moyen / 256 | Trames actives / 110 | Bruit RMS | Mode bruyant |
|---|---:|---:|---:|---:|---|
| [#13](cap-00013-detected.wav) | 1:08:27 | 252,0 | 33 | 21,8 | oui |
| [#30](cap-00030-detected.wav) | 2:09:08 | 252,4 | 108 | 57,1 | oui |
| [#44](cap-00044-detected.wav) | 2:56:03 | 253,0 | 39 | 6,6 | non |
| [#57](cap-00057-detected.wav) | 4:29:15 | 252,8 | 106 | 15,1 | oui |
| [#59](cap-00059-detected.wav) | 4:38:36 | 253,6 | 85 | 7,5 | non |
| [#62](cap-00062-detected.wav) | 4:58:11 | 253,0 | 75 | 41,1 | oui |
| [#69](cap-00069-detected.wav) | 5:53:47 | 253,2 | 94 | 22,5 | oui |
| [#73](cap-00073-detected.wav) | 6:05:06 | 252,2 | 82 | 44,0 | oui |

Les huit moyennes se situent entre 252,0 et 253,6 pour un seuil de 252. Le firmware a utilisé le mode bruyant six fois sur huit. Ce mode indique le niveau de fond estimé par la carte. Il ne permet pas d’identifier la source du bruit.

**À annoter avant réentraînement.** Le type `detected` décrit la décision du firmware. Pour distinguer les commandes « Caca Colombe » des faux déclenchements, écouter les extraits et compléter la colonne `label` de [captures.csv](captures.csv) avec `yes`, `no` ou `unsure`. Elle est vide au départ. Ces huit décisions seules ne permettent pas de mesurer le taux de fausses alertes.

## Lire les métadonnées

- `sequence` et `slot` identifient la capture et son emplacement en mémoire circulaire. `boot_id` et `uptime_s` donnent la session et le temps écoulé en secondes. Le modèle V8 porte l’identifiant `9caacc5f`.
- `scores` contient 100 valeurs séparées par des espaces, de la plus ancienne à la décision, à intervalles de 30 ms. La somme des cinq dernières (`score_sum`) divisée par `window` donne `mean_score`, comparé à `cutoff`.
- `active_frames` compte les trames actives parmi les 110 dernières trames de 10 ms. Le minimum requis (`min_active`) vaut 26. `noise_rms_raw` conserve la valeur du bruit avant gain lue dans l’en-tête. `noise_rms` l’arrondit au dixième. Le bit 0 de `flags` donne `noisy_background`.
- Les huit en-têtes ont été relus sur la carte et rapprochés des huit WAV. `header_crc32` couvre les 148 premiers octets de l’en-tête et `pcm_crc32` les données audio sans l’en-tête WAV. Tous les contrôles ont réussi (`audio_ok=1`). `wav_sha256` couvre le fichier WAV entier.

## Provenance

[Image V8 avec pompe et capture des rejets](../../../firmware/prebuilt/colombe-v8-capture-pompe-et-rejets.bin) du commit `5222dbf9e9d1a1ddcbd90d5e4909838e13b9f387`. Voir le [guide de collecte](../../../tools/capture.md), le [format de l’en-tête](../../../firmware/main/capture.h) et la [logique de décision](../../../firmware/main/main.c).
