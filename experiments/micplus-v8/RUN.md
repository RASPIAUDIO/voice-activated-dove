# Rejouer et réentraîner localement

Décompresser [MICplus-simulations.zip](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/MICplus-simulations.zip) et [MICplus-training.zip](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/MICplus-training.zip) dans le même dossier. Le dossier v6 regroupe les trois expériences. Les FLAC sont facultatifs pour les calculs, puisque les entrées numériques vérifiées sont fournies. Consulter NOTICE.md avant tout partage.

## Rejeu sur PC

WSL Linux x86-64, Python 3.12. Exécuter depuis la racine décompressée. Dans les scripts, le cache temporaire est attendu sous /dev/shm/colombe6/data. Utiliser une session vierge. Le paquet installé dans la session d'origine utilisait TensorFlow 2.19.1, Keras 3.10.0, NumPy 2.0.2 et pymicro-features 2.0.2.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r v6/packages.txt
export STORE="$PWD/store"
export PYTHONPATH="$PWD/kw/framework"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
mkdir -p /dev/shm/colombe6/data
cp cache/*.npz /dev/shm/colombe6/data/
cd v6
unset DOVE_WINDOW
for m in v5 v6 v7 v8; do python eval6.py "$m"; done
python replay.py v5 v6 v7 v8
python continuous.py v5 v6 v7 v8
export DOVE_WINDOW=7
python eval6.py v6s
python replay.py v6s
python continuous.py v6s
unset DOVE_WINDOW
python summary.py
```

Le modèle v6s utilise exactement le même TFLite que v6 avec sept scores. summary.csv récapitule chaque réglage. Les fichiers replay.json sont prioritaires pour le comptage des événements. Les CSV trials mesurent les fenêtres en gardant les coupures historiques du V5. Ils peuvent donc interrompre trop tôt l'écoute des autres modèles. Dans replay.json chaque événement indique le numéro d'essai, le bloc de 10 ms, la moyenne des scores puis le nombre de trames actives. Un numéro d'essai nul signale un événement en dehors des fenêtres. La phase 0 correspond au journal. Les phases 1 et 2 décalent l'inférence de 10 et 20 ms.

## Réentraînement sur GPU

Installer les bibliothèques CUDA compatibles avec TensorFlow 2.19.1 selon la machine. Vérifier que TensorFlow voit le GPU. Les trois scripts repartent des poids V5 et remplacent les sorties correspondantes dans le dossier décompressé. Exécuter dans une copie. Les calculs GPU et la conversion peuvent varier légèrement selon les versions.

```bash
python train6.py
python train7.py
python train8.py
```

Les négatifs difficiles du V8 sont déjà dans le cache. Pour recalculer ce cache, télécharger les trois fichiers Parquet fr_fr à la révision indiquée dans NOTICE, dans /dev/shm/colombe6/data avec les noms full.parquet pour train, validation.parquet et test.parquet. Comparer les empreintes avec fleurs-sha256.txt. Exécuter mix8.py puis mine8.py avec les poids du V7. Pour recréer le flux continu et le test sans eau, utiliser noise6.py puis continuous.py prep v5 v6 v7 v8.

Les scripts make6.py, extra7.py et archive.py décrivent la génération initiale. La régénération à partir des voix originales suppose aussi les bibliothèques originales de WAV V5 aux chemins des manifestes. Le jeu FLAC et les matrices NPZ suffisent pour réutiliser les données générées sans ces originaux.

## Carte

La compilation locale est destinée uniquement à la collecte, avec sortie pompe désactivée et réponse audio coupée. Le numéro de port est propre à chaque machine. Ne pas utiliser un binaire d'essai comme version de distribution. Pour un nouveau rejeu, utiliser le [protocole de la branche terrain](https://github.com/RASPIAUDIO/voice-activated-dove/blob/de1a23a46e31290ffe44ce5ddfe4a0fc2db3cc5c/docs/mic-plus-essais.md). Les archives n'exécutent aucun flash.
