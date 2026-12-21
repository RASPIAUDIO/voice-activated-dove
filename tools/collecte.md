# Collecte MIC+ pour Caca Colombe

[English recording and training guide with audio examples](../docs/record-and-train.md)

Sur ce PC, ouvre une fenêtre PowerShell dans le dépôt et lance `python tools/collect_mic.py`. Le script utilise Python 3, Tkinter et `pyserial` (`python -m pip install pyserial` si nécessaire). Ferme le moniteur série avant de démarrer une séance.

- **Séance guidée** affiche le compte à rebours. Prononce une seule fois « Caca Colombe » quand l’invite apparaît, puis attends la suivante. Change le nombre de phrases et renseigne éventuellement le contexte dans **Note**.
- **Bruit ambiant** enregistre le flux pendant la durée choisie, 20 secondes par défaut. Laisse la pièce produire ses bruits habituels pendant cette prise et réserve la phrase de commande à la séance guidée. Le bouton **Arrêter** termine plus tôt et conserve ce qui a été reçu.

Pour le premier essai, lance une prise de 20 secondes avec la note `robinet ouvert`, puis ferme le robinet à la fin du compte à rebours. Une deuxième prise `robinet fermé` donne un point de comparaison. En terminal, la durée et les notes se règlent de la même façon.

```powershell
python tools/collect_mic.py --port COM15 --mode ambient --seconds 20 --note "robinet ouvert"
python tools/collect_mic.py --port COM15 --mode ambient --seconds 20 --note "robinet fermé"
```

Les séances sont dans `captures/`. `audio.wav` contient le PCM mono à 16 kHz après le choix du canal et le gain du micrologiciel. `scores.csv` relie les scores et les déclenchements aux positions dans le WAV. Le JSON indique le seuil, l’identifiant du modèle, les pertes de trames et les étiquettes. En bruit ambiant, chaque détection produit un extrait commençant jusqu’à 2 s avant le déclenchement et se terminant jusqu’à 600 ms après. Ces extraits portent l’étiquette `negative_candidate`. En séance guidée, les phrases portent l’étiquette `prompted_positive`.

Le firmware de collecte conserve le classifieur pendant les enregistrements et garde la sortie de pompe basse. La réponse vocale est coupée pour éviter qu’elle entre dans les prises. Le bip au démarrage reste actif. La capture USB démarre à la demande du script et s’arrête après quelques secondes si la liaison se coupe.

Le CSV indique aussi le passage de la porte d’activité en mode bruit de fond élevé. Les [essais au robinet](../docs/mic-plus-essais.md) donnent les conditions de passage, les seuils et les WAV d’origine.

Pour reconstruire avec ESP-IDF 5.5.3, dans `firmware/`, utilise le modèle V5 ou V8 de la [préversion de collecte](../docs/micplus-v8.md). L’exemple ci-dessous utilise le V5. Le nom de fichier du modèle doit rester `wake.tflite`, conformément au symbole incorporé par ESP-IDF.

```powershell
$v5 = (Resolve-Path build-voice/v5/wake.tflite).Path.Replace('\','/')
idf.py -B build-voice -D IDF_TARGET=esp32s3 -D CMAKE_C_FLAGS=-DDOVE_ONE_WIRE=1 -D CMAKE_CXX_FLAGS=-DDOVE_ONE_WIRE=1 -D "DOVE_MODEL_PATH=$v5" -D DOVE_COLLECTION=ON -D DOVE_ENABLE_PUMP=OFF build
```

## Construire le modèle pour la 4090

Étiquette le contexte de chaque séance, par exemple `machine à laver, robinet ouvert` ou `machine à laver, robinet fermé`. Les prises de bruit alimentent le simulateur avec le signal réellement reçu par le MIC+. Le script découpe le bruit continu en fenêtres et utilise les déclenchements complets comme négatifs difficiles. Il mélange aussi les phrases d’entraînement avec les bruits d’entraînement à plusieurs rapports signal/bruit. Il laisse les séances de validation et de test en conditions réelles.

Dans les commandes suivantes, chaque dossier est une séance entière. Fournis des séances de bruit et de phrases dans chacun des trois groupes. Écoute les extraits `phrase-*` et les déclenchements ambiants dont l’étiquette est douteuse avant de les inclure dans les données.

```bash
cd training
python prepare_mic.py --train ../captures/<séance-train-1> ../captures/<séance-train-2> \
  --val ../captures/<séance-val-1> ../captures/<séance-val-2> \
  --test ../captures/<séance-test-1> ../captures/<séance-test-2> --out clips-mic
python train.py --data clips-mic --out run-mic --feature-cache clips-mic/frontend.npz --cutoff 248
```

Le cache évite de recalculer la préparation audio et les caractéristiques CPU à chaque essai d’entraînement sur le même corpus. Le réglage `--cutoff 248` mesure les croisements de seuil hors carte. Le CSV de collecte contient les déclenchements réels du V5 avec la porte d’activité du firmware, qui servent de référence pour une comparaison au lavabo. L’installation TensorFlow et la vérification de la disponibilité de la 4090 se font sur la machine d’entraînement. [Environnement d’entraînement](../training/README.md#2-make-a-clean-environment)
