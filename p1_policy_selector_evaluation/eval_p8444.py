import sys
from pathlib import Path
import numpy as np

P0_DIR = Path("/mnt/d/vlsipak/research_paces_p0_rigorous")
sys.path.append(str(P0_DIR))
from cwru_loader_v2 import load_dataset_p0
from tinyfaultnet_p0_quant import TinyFaultNet1D_P0

(X_train, y_train), (X_cal, y_cal), (X_test_in, y_test_in), (X_test_ood, y_test_ood), _ = load_dataset_p0()

model = TinyFaultNet1D_P0(seed=42)
model.train_epochs(X_train, y_train, X_cal, y_cal, epochs=5, lr=0.005, batch_size=32)
model.calibrate_scales(X_cal)

for pol_name, pol in [
    ("P_8_4_4_4", {"conv1": 8, "conv2": 4, "conv3": 4, "fc": 4}),
    ("P_8_4_4_8 (Mixed-1)", {"conv1": 8, "conv2": 4, "conv3": 4, "fc": 8}),
    ("P_4_4_4_4 (INT4)", {"conv1": 4, "conv2": 4, "conv3": 4, "fc": 4}),
    ("P_8_8_8_8 (INT8)", {"conv1": 8, "conv2": 8, "conv3": 8, "fc": 8}),
]:
    acc_in, preds_in = model.evaluate_policy(X_test_in, y_test_in, policy=pol)
    acc_ood, preds_ood = model.evaluate_policy(X_test_ood, y_test_ood, policy=pol)
    print(f"{pol_name:<20} | In-Dist: {acc_in:.2f}% | OOD (0 HP): {acc_ood:.2f}%")
