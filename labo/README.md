# Labo Calibre : notre propre mini-IA

But : un petit modèle qui **découpe un CV importé** (nom, poste, entreprise, dates, missions, diplômes, compétences…) pour remplir l'éditeur automatiquement, **gratuitement et dans le navigateur**, sans appeler d'API.

Il n'écrit pas : il reconnaît. C'est pour ça qu'il peut être petit (68 millions de paramètres, ~70 Mo une fois compressé) et tourner sur n'importe quel ordinateur ou téléphone récent.

## Comment ça marche

1. `generer_cv.py` invente des milliers de faux CV (8 secteurs, des dizaines de mises en page, de formats de dates et de titres de rubrique) et note pour chaque mot ce qu'il est. Aucune donnée réelle : pas de souci de RGPD.
2. `entrainer.py` part de **DistilCamemBERT**, un modèle qui comprend déjà le français, et lui apprend cette tâche précise.
3. `tester.py` l'essaie sur un vrai CV et affiche ce qu'il a compris, au format de l'éditeur Calibre.
4. `exporter.py` le convertit pour le navigateur (ONNX compressé en 8 bits, lu par Transformers.js).

## Installation (une fois, sur ton PC Windows)

```bash
cd labo
python -m venv .venv
.venv\Scripts\activate
# PyTorch pour les cartes RTX 50 (architecture Blackwell) : version CUDA 12.8 ou plus récente
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt
python -c "import torch; print(torch.cuda.get_device_name(0))"   # doit afficher ta RTX 5060
```

## Lancer l'expérience

```bash
python generer_cv.py --apercu 2        # regarde à quoi ressemblent les faux CV
python generer_cv.py --nombre 20000    # crée le jeu d'entraînement (quelques secondes)
python entrainer.py                    # 15 à 30 min sur la RTX 5060
python tester.py chemin\vers\un_vrai_cv.pdf
```

`entrainer.py` affiche à la fin un tableau avec un score **F1 par étiquette** (1,0 = parfait). Au-dessus de 0,90 sur les faux CV, c'est bon signe ; le vrai test, c'est `tester.py` sur de vrais CV (le tien, celui de ta sœur…).

Si la mémoire graphique sature : `python entrainer.py --lot 8`.

## Version 2 (après le premier test sur un vrai CV)

Le premier modèle avait 100 % sur les faux CV mais se trompait sur un vrai CV d'infirmière en deux colonnes. Corrections :
- faux CV en **deux colonnes** (colonne latérale contact / compétences / langues), lues dans tous les ordres possibles, comme une extraction PDF ;
- missions écrites **avec des noms** (« Réalisation de… », « Gestion de… ») ou à l'infinitif, et non plus seulement avec des verbes au passé ;
- phrases **coupées sur plusieurs lignes** (missions, profil, compétences) ;
- éléments à ignorer : CDI, CDD, durées (« 6 ans et 7 mois »), âge, permis, nationalité ;
- plus de formats de téléphone, d'adresse, de dates et de titres de rubrique ;
- `tester.py` détecte les colonnes d'un PDF et les lit l'une après l'autre (`--texte` pour voir le texte extrait).

## L'améliorer

Le modèle ne sera jamais meilleur que les faux CV qu'on lui montre. Quand `tester.py` se trompe sur un vrai CV, regarde pourquoi (mise en page inconnue, métier absent, format de date bizarre) et ajoute ce cas au générateur. C'est la boucle normale : tester → corriger les données → réentraîner.

Pistes :
- ajouter des secteurs (transport, juridique, enseignement, sport, agriculture…) ;
- imiter les CV en deux colonnes (lignes mélangées), les fautes de frappe, les CV en anglais ;
- faire écrire par Claude quelques centaines de CV très variés pour compléter les gabarits.

## L'intégrer au site

Double-clique sur `Calibre-publier-IA.bat` (après un entraînement). Il :
1. convertit `modele-calibre/` en ONNX et le compresse en 8 bits (`exporter.py`, vérifie que la version compressée donne les mêmes étiquettes) ;
2. le copie dans `ia/calibre/` à la racine du dépôt ;
3. l'envoie sur GitHub.

Sur le site, le bouton « Remplir depuis mon CV importé » apparaît dès que `ia/calibre/config.json` existe. Le modèle se télécharge une fois chez le visiteur (cache du navigateur), puis tout se passe sur son appareil : le CV n'est envoyé nulle part. Le même post-traitement que `tester.py` (dates fusionnées, rubrique en cours, lignes recollées) est fait en JavaScript, et la lecture des PDF repère aussi les deux colonnes.

Vérifié : sur le même CV, le navigateur et `tester.py` donnent 99,5 % d'étiquettes identiques (la petite différence vient de la compression 8 bits).

## Résultat du test de la chaîne

Toute la chaîne (génération → entraînement → test → export) a été vérifiée avec un modèle miniature de 2 couches entraîné 30 s sur processeur avec 600 CV : F1 global 0,67, déjà ~0,99 sur nom, e-mail, téléphone, ville et titre. Le vrai modèle (6 couches, 20 000 CV, carte graphique) doit faire nettement mieux sur les postes, dates et missions, qui sont les plus difficiles.
