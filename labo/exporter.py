"""
Calibre · Labo — convertit le modèle pour qu'il tourne dans le navigateur (Transformers.js).

Produit web/ avec model_quantized.onnx (8 bits, ~4 fois plus léger) et les fichiers du tokenizer.

Usage :
  python exporter.py --modele modele-calibre
"""
import argparse, os, shutil, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--modele", default="modele-calibre")
ap.add_argument("--sortie", default="web")
a = ap.parse_args()

os.makedirs(f"{a.sortie}/onnx", exist_ok=True)
subprocess.run([sys.executable, "-m", "optimum.exporters.onnx", "--model", a.modele,
                "--task", "token-classification", a.sortie + "/tmp"], check=True)

from onnxruntime.quantization import quantize_dynamic, QuantType
quantize_dynamic(f"{a.sortie}/tmp/model.onnx", f"{a.sortie}/onnx/model_quantized.onnx", weight_type=QuantType.QInt8)
# config + tokenizer : on les reprend directement du modèle entraîné
for dossier in (f"{a.sortie}/tmp", a.modele):
    for f in os.listdir(dossier):
        if f.endswith((".json", ".model", ".txt")) and not f.startswith(("training_args", "trainer_state")):
            shutil.copy(f"{dossier}/{f}", f"{a.sortie}/{f}")
shutil.rmtree(f"{a.sortie}/tmp")
taille = os.path.getsize(f"{a.sortie}/onnx/model_quantized.onnx") / 1e6
print(f"Modèle web prêt dans {a.sortie}/ ({taille:.0f} Mo). Envoie-le à Claude pour l'intégrer à Calibre.")
