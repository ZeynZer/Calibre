"""
Calibre · Labo — convertit le modèle entraîné pour qu'il tourne dans le navigateur (Transformers.js).

Utilise directement PyTorch (pas besoin d'optimum) :
  1. export ONNX du modèle ;
  2. compression en 8 bits (environ 4 fois plus léger) ;
  3. copie dans ../ia/calibre/ avec la config et le tokenizer, prêt pour le site.

Usage :
  python exporter.py                 # lit modele-calibre/, écrit ../ia/calibre/
"""
import argparse, json, os
import torch
from transformers import AutoTokenizer, AutoModelForTokenClassification

ap = argparse.ArgumentParser()
ap.add_argument("--modele", default="modele-calibre")
ap.add_argument("--sortie", default=os.path.join("..", "ia", "calibre"))
a = ap.parse_args()

os.makedirs(os.path.join(a.sortie, "onnx"), exist_ok=True)
tok = AutoTokenizer.from_pretrained(a.modele)
import onnxruntime as ort
from onnxruntime.quantization import quantize_dynamic, QuantType

TEXTES = [["Camille", "Martin", "Infirmière", "diplômée", "d'État"],
          "Siham Ezzine ⏎ Infirmière libérale ⏎ Exercice libéral · Béziers 01/2019 – 07/2025 ⏎ Réalisation de pansements et prélèvements sanguins ⏎ COMPÉTENCES ⏎ Rigueur ⏎ Anglais · B2".split(),
          "EXPÉRIENCES PROFESSIONNELLES ⏎ 2021 – 2023 Data Analyst , Orange ⏎ - Analysé les ventes de 12 magasins ⏎ FORMATION ⏎ Master Data Science – Université de Lyon".split()]
ENC = [tok(t, is_split_into_words=True, return_tensors="pt") for t in TEXTES]


class Enveloppe(torch.nn.Module):
    """Ne renvoie que les logits, avec des entrées simples : plus robuste à l'export."""
    def __init__(self, m):
        super().__init__(); self.m = m

    def forward(self, input_ids, attention_mask):
        return self.m(input_ids=input_ids, attention_mask=attention_mask).logits


def accord(chemin, ref):
    """Part des mots où le modèle ONNX donne la même étiquette que le modèle PyTorch d'origine."""
    s = ort.InferenceSession(chemin, providers=["CPUExecutionProvider"])
    ok = tot = 0
    for e, r in zip(ENC, ref):
        lo = s.run(None, {"input_ids": e["input_ids"].numpy(), "attention_mask": e["attention_mask"].numpy()})[0]
        ok += int((lo.argmax(-1) == r.argmax(-1)).sum()); tot += r.shape[1]
    return ok / tot


brut = os.path.join(a.sortie, "onnx", "model.onnx")
mod, ref, meilleur = None, None, 0
# 1. Conversion : on essaie deux réglages d'attention et on garde celui qui reproduit le modèle
for attn in ("sdpa", "eager"):
    m = AutoModelForTokenClassification.from_pretrained(a.modele, attn_implementation=attn).eval()
    with torch.no_grad():
        r = [m(**e).logits.numpy() for e in ENC]
    n = torch.export.Dim("longueur", min=2, max=512)
    programme = torch.onnx.export(Enveloppe(m), (ENC[0]["input_ids"], ENC[0]["attention_mask"]),
                                  input_names=["input_ids", "attention_mask"], output_names=["logits"],
                                  dynamic_shapes=({1: n}, {1: n}), opset_version=18, dynamo=True)
    programme.save(brut, external_data=False)
    acc = accord(brut, r)
    print(f"Conversion ({attn}) : accord avant compression {acc:.0%}")
    if acc >= 0.98:
        mod, ref = m, r; break
if mod is None:
    raise SystemExit("ERREUR : la conversion ONNX elle-même ne reproduit pas le modèle. Envoie cette fenêtre à Claude.")

# 2. Compression 8 bits : plusieurs réglages, on garde le meilleur
quant = os.path.join(a.sortie, "onnx", "model_quantized.onnx")
essai = os.path.join(a.sortie, "onnx", "essai.onnx")
REGLAGES = [("int8", dict(weight_type=QuantType.QInt8)),
            ("int8 par canal", dict(weight_type=QuantType.QInt8, per_channel=True)),
            ("uint8", dict(weight_type=QuantType.QUInt8)),
            ("int8 sans les embeddings", dict(weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul"])),
            ("int8 par canal sans les embeddings", dict(weight_type=QuantType.QInt8, per_channel=True, op_types_to_quantize=["MatMul"]))]
for nom, opts in REGLAGES:
    quantize_dynamic(brut, essai, **opts)
    acc = accord(essai, ref)
    taille = os.path.getsize(essai) / 1e6
    print(f"Compression {nom} : accord {acc:.0%} ({taille:.0f} Mo)")
    if acc > meilleur and taille < 95:   # GitHub refuse les fichiers de plus de 100 Mo
        meilleur = acc; os.replace(essai, quant)
    if meilleur >= 0.98: break
for f in os.listdir(os.path.join(a.sortie, "onnx")):
    if f != "model_quantized.onnx":
        os.remove(os.path.join(a.sortie, "onnx", f))
print(f"Accord modèle compressé / original : {meilleur:.0%}")
if meilleur < 0.9:
    raise SystemExit("ERREUR : la conversion a abîmé le modèle, il ne faut pas le publier. Envoie cette fenêtre à Claude.")

# Config et tokenizer pour Transformers.js
tok.save_pretrained(a.sortie)
cfg = mod.config.to_dict()
json.dump(cfg, open(os.path.join(a.sortie, "config.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
tc_path = os.path.join(a.sortie, "tokenizer_config.json")
tc = json.load(open(tc_path, encoding="utf-8"))
tc["tokenizer_class"] = {"camembert": "CamembertTokenizer", "bert": "BertTokenizer"}.get(cfg.get("model_type"), tc.get("tokenizer_class"))
json.dump(tc, open(tc_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for f in os.listdir(a.sortie):  # Transformers.js n'a besoin que de tokenizer.json
    if f.endswith((".model", ".bin")) or f in ("special_tokens_map.json", "added_tokens.json", "chat_template.jinja"):
        os.remove(os.path.join(a.sortie, f))
print(f"Modèle web prêt dans {os.path.abspath(a.sortie)} ({os.path.getsize(quant) / 1e6:.0f} Mo).")
