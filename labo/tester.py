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
try:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows : évite les erreurs d'affichage quand on redirige la sortie
except Exception:
    pass
ap = argparse.ArgumentParser()
ap.add_argument("fichier")
ap.add_argument("--modele", default="modele-calibre")
ap.add_argument("--brut", action="store_true", help="affiche chaque mot avec son étiquette")
ap.add_argument("--texte", action="store_true", help="affiche seulement le texte extrait du PDF")
a = ap.parse_args()


def lire(f):
    if f.lower().endswith(".pdf"):
        return lire_pdf(f)
    return open(f, encoding="utf-8").read()


def lire_pdf(f):
    """Lit un PDF colonne par colonne : repère la « gouttière » verticale vide entre une colonne latérale et la colonne principale."""
    import pdfplumber
    pages = []
    with pdfplumber.open(f) as pdf:
        for page in pdf.pages:
            mots_p = page.extract_words(use_text_flow=False, keep_blank_chars=False, extra_attrs=["size"])
            if not mots_p: continue
            W = float(page.width)
            libre, runs, debut = [], [], None
            for x in range(int(W * .12), int(W * .6)):
                vide = not any(m["x0"] - 1 < x < m["x1"] + 1 for m in mots_p)
                if vide and debut is None: debut = x
                if not vide and debut is not None: runs.append((debut, x)); debut = None
            if debut is not None: runs.append((debut, int(W * .6)))
            colonnes = [mots_p]
            if runs:
                a_, b_ = max(runs, key=lambda r: r[1] - r[0])
                cut = (a_ + b_) / 2
                g = [m for m in mots_p if m["x1"] <= cut]; d = [m for m in mots_p if m["x0"] >= cut]
                if b_ - a_ >= 8 and len(g) >= 15 and len(d) >= 15:
                    # la colonne qui contient le plus gros texte (le nom) passe en premier
                    colonnes = sorted([g, d], key=lambda c: -max(m["size"] for m in c))
            for col in colonnes:
                col = sorted(col, key=lambda m: (round(m["top"]), m["x0"]))
                lignes, cour, haut = [], [], None
                for m in col:
                    if haut is not None and abs(m["top"] - haut) > 3:
                        lignes.append(" ".join(w["text"] for w in sorted(cour, key=lambda w: w["x0"]))); cour = []
                    if not cour: haut = m["top"]
                    cour.append(m)
                if cour: lignes.append(" ".join(w["text"] for w in sorted(cour, key=lambda w: w["x0"])))
                pages.append("\n".join(lignes))
    return "\n".join(pages)


def recoller_titres(texte):
    """Titres en lettres espacées (« E X P É R I E N C E », « Q UALITÉS ») : on recolle les lettres."""
    out = []
    for l in texte.splitlines():
        t = l.strip(); m = t.split()
        if len(m) >= 2 and len(t) <= 45 and t == t.upper() and any(c.isalpha() for c in t):
            moy = len("".join(m)) / len(m)
            if moy <= 3.5 or (len(m) == 2 and len(m[0]) == 1):
                l = "".join(m)
        out.append(l)
    return "\n".join(out)


def mots(texte):
    out = []
    for ligne in texte.splitlines():
        if ligne.strip():
            out += ligne.split() + [RETOUR]
    return out


TEXTE = recoller_titres(lire(a.fichier))
if a.texte:
    print(TEXTE); sys.exit()
W = mots(TEXTE)
tok = AutoTokenizer.from_pretrained(a.modele)
mod = AutoModelForTokenClassification.from_pretrained(a.modele).eval()

# Découpe en fenêtres de 180 mots pour les longs CV
etiq = []
for i in range(0, len(W), 180):
    part = W[i:i + 180]  # ~180 mots tiennent dans les 512 sous-mots du modèle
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
LIENS_DATES = {"–", "-", "—", "à", "au", "/", ">", "->", "jusqu'à"}
morceaux, cour = [], None
for w, l in zip(W, etiq):
    if w == RETOUR: continue          # un retour à la ligne ne coupe pas un morceau : la suite peut être en I-
    if l == "O":
        # « 01/2019 – 07/2025 » : on garde le tiret pour fusionner début et fin
        # le séparateur peut être un tiret, « à », ou un symbole dessiné par la police (flèche…) : on le remplace par « – »
        if cour and cour[0] == "DATES" and (w.lower() in LIENS_DATES or not any(c.isalnum() for c in w)):
            cour[1].append("–" if w.lower() not in ("à", "au", "jusqu'à") else w); continue
        cour = None; continue
    t, e = l.split("-", 1)
    if e == "DATES" and cour and cour[0] == "DATES":
        cour[1].append(w); continue
    if t == "B" or not cour or cour[0] != e:
        cour = [e, [w]]; morceaux.append(cour)
    else:
        cour[1].append(w)
for m in morceaux:   # retire un tiret resté seul à la fin
    while m[0] == "DATES" and len(m[1]) > 1 and (m[1][-1].lower() in LIENS_DATES or not any(c.isalnum() for c in m[1][-1])): m[1].pop()
morceaux = [(e, " ".join(m)) for e, m in morceaux]

# La rubrique en cours corrige les confusions : sous « Compétences », une « mission » est une compétence
import re, unicodedata
def rubrique(titre):
    t = unicodedata.normalize("NFD", titre.lower()).encode("ascii", "ignore").decode().replace(" ", "")
    for k, mots_cles in (("comp", ("competence", "savoir", "atout", "qualite", "outil", "point")), ("exp", ("experience", "parcoursprof", "emploi")),
                         ("form", ("formation", "diplome", "etude", "academique")), ("lang", ("langue",)), ("int", ("interet", "loisir", "passion", "activite")),
                         ("contact", ("contact", "coordonnee", "information")), ("prof", ("profil", "propos", "objectif", "presentation"))):
        if any(m in t for m in mots_cles): return k
    return None
section, corriges, vu_poste = None, [], False
for e, m in morceaux:
    if e == "POSTE": vu_poste = True
    if e == "MISSION" and not vu_poste and section != "exp": e = "RESUME"
    if e == "SECTION": section = rubrique(m) or section
    elif section == "comp" and e in ("MISSION", "INTERET", "RESUME"): e = "COMPETENCE"
    elif section == "int" and e in ("COMPETENCE", "MISSION"): e = "INTERET"
    elif section == "lang" and e in ("COMPETENCE", "INTERET"): e = "LANGUE"
    corriges.append((e, m))
# Une compétence ou une mission coupée sur deux lignes (« Prises » + « de sang… ») : on recolle la suite
recolles = []
for e, m in corriges:
    if (recolles and e in ("COMPETENCE", "MISSION", "INTERET") and recolles[-1][0] == e
            and (m[:1].islower() or m.split()[0].lower() in ("et", "de", "des", "du", "d'", "en", "avec", "ou"))):
        recolles[-1] = (e, recolles[-1][1] + " " + m)
    else:
        recolles.append((e, m))
morceaux = recolles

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
