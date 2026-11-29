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
torch.onnx.export(
    Enveloppe(mod), (exemple["input_ids"], exemple["attention_mask"]), brut,
    input_names=["input_ids", "attention_mask"], output_names=["logits"],
    dynamic_axes={"input_ids": {0: "lot", 1: "longueur"}, "attention_mask": {0: "lot", 1: "longueur"}, "logits": {0: "lot", 1: "longueur"}},
    opset_version=17, dynamo=False,
)

from onnxruntime.quantization import quantize_dynamic, QuantType
quant = os.path.join(a.sortie, "onnx", "model_quantized.onnx")
quantize_dynamic(brut, quant, weight_type=QuantType.QInt8)
os.remove(brut)
for f in os.listdir(os.path.join(a.sortie, "onnx")):
    if f.endswith(".data"):
        os.remove(os.path.join(a.sortie, "onnx", f))

# Vérification : le modèle compressé doit donner les mêmes étiquettes que l'original
import onnxruntime as ort
s = ort.InferenceSession(quant)
lo = s.run(None, {"input_ids": exemple["input_ids"].numpy(), "attention_mask": exemple["attention_mask"].numpy()})[0]
with torch.no_grad():
    ref = mod(**exemple).logits.numpy()
print(f"Accord modèle compressé / original : {float((lo.argmax(-1) == ref.argmax(-1)).mean()):.0%}")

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
