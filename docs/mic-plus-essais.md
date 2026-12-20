# Essais acoustiques Caca Colombe sur MIC+

La CoreZero S3 reçoit l’audio du MIC+ à 16 kHz. Les WAV publiés sont des prises micro mono PCM16 ou les stimuli du rejeu, regroupés par séance. Les journaux CSV relient chaque bloc de 10 ms à son score et à l’activité mesurée. Les essais utilisent le modèle vocal V5 présent sur la carte, identifié par le préfixe `2b036da1`, avec un seuil de `248/256` sur cinq scores et la commande de pompe désactivée.

[Essais V8, firmware de collecte et téléchargement des modèles](micplus-v8.md) · Le script de rejeu actuel identifie automatiquement le V5 et le V8 au seuil de 248/256.

## Problème à résoudre

En usage réel, des déclenchements intempestifs ont été signalés. Remonter le seuil de reconnaissance rend aussi la commande plus difficile à prononcer avec succès. L’objectif est de conserver la sensibilité du V5 tout en identifiant ce qui bloque ou accepte chaque déclenchement dans la salle de bain.

Le firmware combine deux mesures indépendantes. Le V5 attribue un score à la phrase. La porte d’activité demande aussi que 26 des 110 derniers blocs dépassent un seuil d’énergie calculé à partir du bruit ambiant. L’eau courante peut relever ce seuil d’énergie au point de bloquer une phrase très bien reconnue. Elle peut aussi masquer le contenu vocal au point que le score du V5 lui-même chute. Les enregistrements et les journaux permettent de distinguer ces deux cas.

## Avant l’adaptation

| Essai | Conditions | Résultat | Enregistrements |
| --- | --- | --- | --- |
| Bruit ambiant | Machine à laver en marche, robinet fermé | 20,01 s, aucun déclenchement | [WAV](mic-plus-essais/01-machine-robinet-ferme/audio.wav), [séance](mic-plus-essais/01-machine-robinet-ferme/session.json) |
| Bruit ambiant | Robinet ouvert | 20,02 s, aucun déclenchement | [WAV](mic-plus-essais/02-robinet-ouvert/audio.wav), [séance](mic-plus-essais/02-robinet-ouvert/session.json) |
| Rejeu acoustique | Robinet fermé, machine éteinte, deux voix françaises synthétiques | 4/4 « Caca Colombe », 0/5 phrases proches | [Extraits MIC+](mic-plus-essais/03-rejeu-calme/extraits-mic.wav), [résultats](mic-plus-essais/03-rejeu-calme/rejeu.json) |
| Rejeu court | Robinet ouvert, machine éteinte, quatre stimuli repris du rejeu calme | 0/2 « Caca Colombe », 0/2 phrases proches, 19,20 s | [Extraits MIC+](mic-plus-essais/04-rejeu-robinet-avant/extraits-mic.wav), [résultats](mic-plus-essais/04-rejeu-robinet-avant/rejeu.json) |

Dans la série courte au robinet, le fichier Denise a atteint `255/256` sans déclencher. Au moment où l’inférence franchissait le seuil, seule une trame répondait à la porte d’activité, sur les 26 demandées dans la fenêtre de 110 trames. Pour le fichier Henri, le score a culminé à `44/256` avec le robinet ouvert, contre `255/256` dans la pièce calme. Les deux fichiers avaient été détectés dans la pièce calme.

## Porte d’activité adaptée

Avec un bruit de fond faible, le seuil d’activité reste le maximum de `12 RMS` et de trois fois le bruit estimé. Dans le profil à un fil, la porte passe à `1,55 × bruit` lorsque le fond lissé atteint `12 RMS`. Elle revient au réglage habituel quand le fond redescend sous `9 RMS`. Le minimum de `12 RMS`, la fenêtre de 110 trames, le minimum de 26 trames actives et le seuil du V5 à `248/256` s’appliquent dans les deux modes.

Le choix du multiplicateur s’appuie sur le rejeu PCM de la première prise au robinet. Au moment où Denise dépassait le seuil du classifieur, le nouveau calcul aurait compté environ 40 trames actives. Le WAV de collecte se trouve après le gain numérique. Cette estimation utilise le gain nominal pour retrouver le niveau avant gain, et sert à choisir le réglage pour l’essai sur carte.

Le réglage est compilé pour la CoreZero S3. Un nouveau rejeu au robinet permettra de mesurer l’effet sur le déclenchement. La collecte de voix humaines reçues par le MIC+ en présence d’eau courante permettra d’évaluer et d’améliorer le classifieur lui-même.

## Reproduire le rejeu court

Le script réutilise quatre WAV du test calme et espace les lectures selon le réarmement du V5. Il collecte le score, l’activité et l’état du mode bruit de fond élevé pendant une prise d’au plus 20 secondes. Sur le PC Windows raccordé au MIC+, depuis la racine du dépôt :

```powershell
python tools/replay_mic.py --port COM15 --short-from docs/mic-plus-essais/03-rejeu-calme/rejeu.json
```

Les prises servent à comparer ce montage et ces stimuli dans ces conditions. Le [guide de collecte](../tools/collecte.md) décrit les séances vocales réelles et le pipeline de données pour l’entraînement.
