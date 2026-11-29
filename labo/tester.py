"""
Calibre · Labo — essaie le modèle sur un vrai CV (PDF ou .txt) et affiche ce qu'il a compris.

Usage :
  python tester.py mon_cv.pdf
  python tester.py mon_cv.txt --modele modele-calibre
"""
import argparse, json, sys
import torch
from transformers import AutoTokenizer, AutoModelForTokenClassification

RETOUR = "⏎"
ap = argparse.ArgumentParser()
ap.add_argument("fichier")
ap.add_argument("--modele", default="modele-calibre")
ap.add_argument("--brut", action="store_true", help="affiche chaque mot avec son étiquette")
a = ap.parse_args()


def lire(f):
    if f.lower().endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(f).pages)
    return open(f, encoding="utf-8").read()


def mots(texte):
    out = []
    for ligne in texte.splitlines():
        if ligne.strip():
            out += ligne.split() + [RETOUR]
    return out


tok = AutoTokenizer.from_pretrained(a.modele)
mod = AutoModelForTokenClassification.from_pretrained(a.modele).eval()
W = mots(lire(a.fichier))

# Découpe en fenêtres de 180 mots pour les longs CV
etiq = []
for i in range(0, len(W), 180):
    part = W[i:i + 180]
    enc = tok(part, is_split_into_words=True, truncation=True, max_length=512, return_tensors="pt")
    with torch.no_grad():
        logits = mod(**enc).logits[0]
    ids, prev = enc.word_ids(), None
    lab = ["O"] * len(part)
    for j, w in enumerate(ids):
        if w is not None and w != prev:
            lab[w] = mod.config.id2label[int(logits[j].argmax())]
        prev = w
    etiq += lab

if a.brut:
    for w, l in zip(W, etiq):
        print(f"{l:14} {w}")
    sys.exit()

# Regroupe les mots en morceaux (B- puis I-)
morceaux, cour = [], None
for w, l in zip(W, etiq):
    if w == RETOUR or l == "O":
        cour = None; continue
    t, e = l.split("-", 1)
    if t == "B" or not cour or cour[0] != e:
        cour = [e, [w]]; morceaux.append(cour)
    else:
        cour[1].append(w)
morceaux = [(e, " ".join(m)) for e, m in morceaux]

# Reconstruit un CV structuré, au format de l'éditeur Calibre
cv = {"nom": "", "titre": "", "email": "", "tel": "", "ville": "", "linkedin": "", "resume": "",
      "experiences": [], "formations": [], "competences": [], "langues": [], "interets": []}
for e, m in morceaux:
    if e == "NOM" and not cv["nom"]: cv["nom"] = m
    elif e == "TITRE" and not cv["titre"]: cv["titre"] = m
    elif e == "EMAIL": cv["email"] = m
    elif e == "TEL": cv["tel"] = m
    elif e == "VILLE" and not cv["ville"]: cv["ville"] = m
    elif e == "LIEN": cv["linkedin"] = m
    elif e == "RESUME": cv["resume"] = (cv["resume"] + " " + m).strip()
    elif e == "POSTE": cv["experiences"].append({"poste": m, "entreprise": "", "lieu": "", "dates": "", "puces": []})
    elif e in ("ENTREPRISE", "LIEU", "MISSION") and cv["experiences"]:
        x = cv["experiences"][-1]
        if e == "MISSION": x["puces"].append(m)
        elif not x[e.lower()]: x[e.lower()] = m
    elif e == "DIPLOME": cv["formations"].append({"diplome": m, "ecole": "", "dates": ""})
    elif e == "ECOLE" and cv["formations"] and not cv["formations"][-1]["ecole"]: cv["formations"][-1]["ecole"] = m
    elif e == "COMPETENCE": cv["competences"].append(m)
    elif e == "LANGUE": cv["langues"].append(m)
    elif e == "INTERET": cv["interets"].append(m)
# Dates : rattachées à l'expérience ou la formation la plus proche dans le texte
derniere = None
for e, m in morceaux:
    if e == "POSTE": derniere = ("experiences", sum(1 for x, _ in morceaux[:morceaux.index((e, m)) + 1] if x == "POSTE") - 1)
    elif e == "DIPLOME": derniere = ("formations", sum(1 for x, _ in morceaux[:morceaux.index((e, m)) + 1] if x == "DIPLOME") - 1)
    elif e == "DATES" and derniere:
        cible = cv[derniere[0]][derniere[1]]
        if not cible["dates"]: cible["dates"] = m
print(json.dumps(cv, ensure_ascii=False, indent=2))
