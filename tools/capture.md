# Capture des déclenchements en flash

[Projet](../README.md) · [Collecte USB](collecte.md) · [Distributeur V8](../docs/v8-dispenser.md)

Avec `DOVE_CAPTURE=ON`, la colombe garde les trois secondes de micro qui précèdent chaque déclenchement. Elle fonctionne sans PC. Les clips servent à savoir ce qui la déclenche réellement, puis à réentraîner le modèle.

**Elle enregistre du son dans la pièce où elle est installée.** Prévenir les personnes concernées. Les clips restent dans la carte jusqu'au relevé par USB.

## Ce qui est enregistré

| Élément | Détail |
|---|---|
| Audio | 3 s, 16 kHz, PCM16 mono, après gain, se terminant au déclenchement |
| Scores | Les 100 dernières sorties du modèle, une toutes les 30 ms |
| Contexte | Score moyen, seuil, trames actives, bruit de fond, modèle, durée depuis le démarrage |
| Capacité | 128 clips dans la partition `capture` de 12 Mo. Le plus ancien est remplacé ensuite. |

La carte n'a pas d'horloge. Chaque clip porte un numéro croissant, un identifiant de démarrage et le nombre de secondes écoulées depuis ce démarrage.

Avec `DOVE_CAPTURE_NEAR=ON`, les candidats montés à 220/256 ou plus sans déclencher sont aussi gardés, avec le type `rejected`. Près d'une télévision, ils peuvent remplir la partition rapidement.

## Compiler et flasher

Depuis `firmware`, dans un terminal ESP-IDF 5.5.3, avec un dossier de build neuf. Débrancher le moteur avant de flasher.

~~~sh
python prepare_reply.py
idf.py -B build-capture -D IDF_TARGET=esp32s3 -D DOVE_V8_DISPENSER=ON -D DOVE_CAPTURE=ON -D DOVE_ENABLE_PUMP=ON build
idf.py -B build-capture -p PORT flash
~~~

La table de partitions change. Il faut la flasher avec l'application, ce que fait `idf.py flash`. Au démarrage, le journal doit afficher `capture: ready` et `capture=1`. Après un déclenchement, il affiche `SAVED #n`.

## Flasher sans compiler

`firmware/prebuilt` contient deux images complètes (bootloader, table de partitions, application), à écrire à l'adresse 0. Elles n'ont pas encore été essayées sur une carte.

| Fichier | Pompe | Candidats rejetés |
|---|---|---|
| `colombe-v8-capture-essai-sans-pompe.bin` | désactivée | enregistrés |
| `colombe-v8-capture-service.bin` | activée | non enregistrés |
| `colombe-v8-capture-pompe-et-rejets.bin` | activée | enregistrés |

Les trois images enregistrent chaque déclenchement accepté.

Débrancher le moteur avant de flasher. Depuis la racine du dépôt :

~~~powershell
python -m esptool --chip esp32s3 --port PORT write_flash 0x0 firmware/prebuilt/colombe-v8-capture-essai-sans-pompe.bin
~~~

## Relever les clips

Fermer tout moniteur série. Depuis la racine du dépôt :

~~~powershell
python -m pip install esptool
python tools/dump_captures.py --port PORT
~~~

Le dossier `captures/flash-DATE-HEURE` contient un WAV par clip et `captures.csv`. Écouter chaque clip et remplir la colonne `label` avec `yes`, `no` ou `unsure`. Ajouter `--erase` pour vider la partition après un relevé réussi.

## Limites

L'écriture d'un clip dure quelques secondes et suspend brièvement le code à chaque accès flash. Pour un déclenchement accepté, elle a lieu pendant la réponse vocale, micro coupé. La réponse peut présenter de courtes coupures. Pour un candidat rejeté, la colombe peut manquer une commande prononcée pendant l'écriture. Un candidat qui arrive pendant une écriture n'est pas enregistré.
