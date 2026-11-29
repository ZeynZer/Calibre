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
mod = AutoModelForTokenClassification.from_pretrained(a.modele).eval()


class Enveloppe(torch.nn.Module):
    """Ne renvoie que les logits, avec des entrées simples : plus robuste à l'export."""
    def __init__(self, m):
        super().__init__(); self.m = m

    def forward(self, input_ids, attention_mask):
        return self.m(input_ids=input_ids, attention_mask=attention_mask).logits


exemple = tok(["Camille", "Martin", "Infirmière", "diplômée", "d'État"], is_split_into_words=True, return_tensors="pt")
brut = os.path.join(a.sortie, "onnx", "model.onnx")
# Exporteur « dynamo » de PyTorch : l'ancien exporteur produit un modèle faux avec les versions récentes de transformers
n = torch.export.Dim("longueur", min=2, max=512)
programme = torch.onnx.export(
    Enveloppe(mod), (exemple["input_ids"], exemple["attention_mask"]),
    input_names=["input_ids", "attention_mask"], output_names=["logits"],
    dynamic_shapes=({1: n}, {1: n}), opset_version=18, dynamo=True,
)
programme.save(brut, external_data=False)

from onnxruntime.quantization import quantize_dynamic, QuantType
quant = os.path.join(a.sortie, "onnx", "model_quantized.onnx")
quantize_dynamic(brut, quant, weight_type=QuantType.QInt8)
os.remove(brut)
for f in os.listdir(os.path.join(a.sortie, "onnx")):
    if f.endswith(".data"):
        os.remove(os.path.join(a.sortie, "onnx", f))

# Vérification : le modèle compressé doit donner les mêmes étiquettes que l'original, sur plusieurs textes
import onnxruntime as ort
s = ort.InferenceSession(quant)
textes = [["Camille", "Martin", "Infirmière", "diplômée", "d'État"],
          "Siham Ezzine ⏎ Infirmière libérale ⏎ Exercice libéral · Béziers 01/2019 – 07/2025 ⏎ Réalisation de pansements et prélèvements sanguins ⏎ COMPÉTENCES ⏎ Rigueur ⏎ Anglais · B2".split(),
          "EXPÉRIENCES PROFESSIONNELLES ⏎ 2021 – 2023 Data Analyst , Orange ⏎ - Analysé les ventes de 12 magasins ⏎ FORMATION ⏎ Master Data Science – Université de Lyon".split()]
ok = tot = 0
for t in textes:
    e = tok(t, is_split_into_words=True, return_tensors="pt")
    lo = s.run(None, {"input_ids": e["input_ids"].numpy(), "attention_mask": e["attention_mask"].numpy()})[0]
    with torch.no_grad():
        ref = mod(**e).logits.numpy()
    ok += int((lo.argmax(-1) == ref.argmax(-1)).sum()); tot += ref.shape[1]
accord = ok / tot
print(f"Accord modèle compressé / original : {accord:.0%}")
if accord < 0.9:
    raise SystemExit("ERREUR : la conversion a abîmé le modèle, il ne faut pas le publier.")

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
