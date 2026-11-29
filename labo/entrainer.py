"""
Calibre · Labo — entraînement du modèle qui découpe un CV.

Part d'un petit modèle français déjà pré-entraîné (DistilCamemBERT, ~68 M de paramètres)
et lui apprend à étiqueter chaque mot d'un CV (nom, poste, entreprise, dates, mission…).

Usage (sur ton PC, avec la carte graphique) :
  python generer_cv.py --nombre 20000
  python entrainer.py                       # environ 15 à 30 min sur une RTX 5060
  python entrainer.py --epoques 1 --max 2000   # essai rapide
"""
import argparse, json, os
import numpy as np
from datasets import load_dataset
from transformers import (AutoTokenizer, AutoModelForTokenClassification, DataCollatorForTokenClassification,
                          TrainingArguments, Trainer)
from seqeval.metrics import classification_report, f1_score

ap = argparse.ArgumentParser()
ap.add_argument("--modele", default="cmarkea/distilcamembert-base", help="modèle de départ (Hugging Face ou dossier local)")
ap.add_argument("--sortie", default="modele-calibre")
ap.add_argument("--epoques", type=float, default=3)
ap.add_argument("--lot", type=int, default=16, help="taille de lot ; baisse à 8 si la mémoire graphique sature")
ap.add_argument("--max", type=int, default=0, help="limiter le nombre de CV d'entraînement (0 = tous)")
ap.add_argument("--longueur", type=int, default=512)
ap.add_argument("--lr", type=float, default=5e-5)
a = ap.parse_args()

LABELS = json.load(open("data/labels.json"))
id2label = dict(enumerate(LABELS)); label2id = {l: i for i, l in id2label.items()}

ds = load_dataset("json", data_files={"train": "data/train.jsonl", "validation": "data/val.jsonl"})
if a.max: ds["train"] = ds["train"].select(range(min(a.max, len(ds["train"]))))

tok = AutoTokenizer.from_pretrained(a.modele)


def aligner(lot):
    """Le tokenizer coupe les mots en sous-mots : seul le premier sous-mot garde l'étiquette."""
    enc = tok(lot["tokens"], is_split_into_words=True, truncation=True, max_length=a.longueur)
    etiquettes = []
    for i, labs in enumerate(lot["labels"]):
        precedent, ligne = None, []
        for w in enc.word_ids(batch_index=i):
            if w is None or w == precedent: ligne.append(-100)
            else: ligne.append(label2id[labs[w]])
            precedent = w
        etiquettes.append(ligne)
    enc["labels"] = etiquettes
    return enc


ds = ds.map(aligner, batched=True, remove_columns=ds["train"].column_names)

modele = AutoModelForTokenClassification.from_pretrained(a.modele, num_labels=len(LABELS), id2label=id2label, label2id=label2id,
                                                         ignore_mismatched_sizes=True)


def mesures(p):
    pred, vrai = np.argmax(p.predictions, axis=-1), p.label_ids
    P = [[id2label[x] for x, y in zip(pp, vv) if y != -100] for pp, vv in zip(pred, vrai)]
    V = [[id2label[y] for x, y in zip(pp, vv) if y != -100] for pp, vv in zip(pred, vrai)]
    return {"f1": f1_score(V, P)}


import torch
gpu = torch.cuda.is_available()
print("Carte graphique :", torch.cuda.get_device_name(0) if gpu else "aucune (entraînement sur processeur, beaucoup plus lent)")

args = TrainingArguments(
    output_dir=a.sortie + "-tmp", num_train_epochs=a.epoques, learning_rate=a.lr, weight_decay=0.01,
    per_device_train_batch_size=a.lot, per_device_eval_batch_size=a.lot * 2,
    warmup_steps=int(0.06 * a.epoques * len(ds["train"]) / a.lot),
    eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True, metric_for_best_model="f1",
    save_total_limit=1, logging_steps=50, fp16=gpu, report_to=[],
)
t = Trainer(model=modele, args=args, train_dataset=ds["train"], eval_dataset=ds["validation"],
            data_collator=DataCollatorForTokenClassification(tok), compute_metrics=mesures)
t.train()

# Rapport détaillé par étiquette
p = t.predict(ds["validation"])
pred = np.argmax(p.predictions, axis=-1)
P = [[id2label[x] for x, y in zip(pp, vv) if y != -100] for pp, vv in zip(pred, p.label_ids)]
V = [[id2label[y] for x, y in zip(pp, vv) if y != -100] for pp, vv in zip(pred, p.label_ids)]
rapport = classification_report(V, P, digits=3)
print(rapport)
with open("resultats-entrainement.txt", "w", encoding="utf-8") as f:
    f.write(f"Modèle de départ : {a.modele}\nCV d'entraînement : {len(ds['train'])}\nÉpoques : {a.epoques}\n")
    f.write(f"Carte graphique : {torch.cuda.get_device_name(0) if gpu else 'aucune'}\n\n{rapport}")

t.save_model(a.sortie); tok.save_pretrained(a.sortie)
print(f"Modèle enregistré dans {a.sortie}/ — teste-le avec : python tester.py mon_cv.pdf")
