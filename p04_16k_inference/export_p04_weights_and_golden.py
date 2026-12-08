#!/usr/bin/env python3
"""
Gate P0.4: Export Integer Parameters, Golden Test Vectors, and Manifest
for 16 KiB Single-Sample TinyFaultNet-1D Inference Engine.
"""
import os
import sys
import json
import hashlib
import numpy as np

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous"
P04_DIR = os.path.join(BASE_DIR, "p04_16k_inference")
os.makedirs(P04_DIR, exist_ok=True)

sys.path.insert(0, BASE_DIR)
from cwru_loader_v2 import load_dataset_p0
from tinyfaultnet_p0_quant import TinyFaultNet1D_P0, conv1d_forward_float, relu

def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()

def pack_int4_array(arr):
    # Pack 2 signed 4-bit values per byte (nibbles: low = even, high = odd)
    flat = arr.flatten().astype(np.int8)
    assert len(flat) % 2 == 0
    packed = np.zeros(len(flat) // 2, dtype=np.uint8)
    for i in range(len(packed)):
        lo = int(flat[2 * i]) & 0x0F
        hi = int(flat[2 * i + 1]) & 0x0F
        packed[i] = lo | (hi << 4)
    return packed

def pack_int2_array(arr):
    # Pack 4 signed 2-bit values per byte (bits: 1:0 = 0, 3:2 = 1, 5:4 = 2, 7:6 = 3)
    flat = arr.flatten().astype(np.int8)
    assert len(flat) % 4 == 0
    packed = np.zeros(len(flat) // 4, dtype=np.uint8)
    for i in range(len(packed)):
        b0 = int(flat[4 * i + 0]) & 0x03
        b1 = int(flat[4 * i + 1]) & 0x03
        b2 = int(flat[4 * i + 2]) & 0x03
        b3 = int(flat[4 * i + 3]) & 0x03
        packed[i] = b0 | (b1 << 2) | (b2 << 4) | (b3 << 6)
    return packed

def main():
    print("================================================================================")
    print("GATE P0.4: EXPORTING INTEGER WEIGHTS & GOLDEN VECTORS (16 KiB BUDGET)")
    print("================================================================================")
    
    # 1. Load CWRU data and calibrate model
    (X_train, y_train), (X_cal, y_cal), (X_test, y_test), (X_ood, y_ood), d_manifest = load_dataset_p0(
        manifest_out=os.path.join(P04_DIR, "p04_dataset_manifest.json")
    )
    model = TinyFaultNet1D_P0(seed=42)
    model.train_epochs(X_train, y_train, X_cal, y_cal, epochs=5, lr=0.005, batch_size=32)
    model.calibrate_scales(X_cal)
    
    # Select 4 representative test windows from held-out in-distribution test set (one for each class)
    sample_indices = []
    for cls in range(4):
        idx = np.where(y_test == cls)[0][0]
        sample_indices.append(idx)
        print(f"  Class {cls} test sample: index {idx} in X_test_id")
        
    test_samples_raw = X_test[sample_indices] # shape: [4, 1, 1024]
    
    # 2. Extract Quantization Parameters and Golden Predictions
    POLICIES = {
        "mixed1": {"conv1": 8, "conv2": 4, "conv3": 4, "fc": 8},
        "int8":   {"conv1": 8, "conv2": 8, "conv3": 8, "fc": 8},
        "int4":   {"conv1": 4, "conv2": 4, "conv3": 4, "fc": 4},
        "int2":   {"conv1": 2, "conv2": 2, "conv3": 2, "fc": 2}
    }
    
    def get_qparams(bits, max_val, is_signed=True):
        if is_signed:
            qmax = (1 << (bits - 1)) - 1
            qmin = -(1 << (bits - 1))
        else:
            qmax = (1 << (bits - 1)) - 1
            qmin = 0
        scale = max_val / qmax if max_val > 0 else 1.0
        return scale, qmin, qmax

    manifest = {"policies": {}, "samples": []}
    
    # Record sample info
    for s_idx, real_idx in enumerate(sample_indices):
        true_label = int(y_test[real_idx])
        manifest["samples"].append({
            "sample_index": s_idx,
            "source_test_index": int(real_idx),
            "true_label": true_label,
            "raw_sha256": sha256_bytes(test_samples_raw[s_idx].tobytes())
        })

    for p_name, pol in POLICIES.items():
        print(f"\n--- Processing Policy: {p_name} ({pol}) ---")
        
        # Compute weight scales and quantized arrays
        s_w1, qmin_w1, qmax_w1 = get_qparams(pol['conv1'], np.max(np.abs(model.w_c1)), is_signed=True)
        s_w2, qmin_w2, qmax_w2 = get_qparams(pol['conv2'], np.max(np.abs(model.w_c2)), is_signed=True)
        s_w3, qmin_w3, qmax_w3 = get_qparams(pol['conv3'], np.max(np.abs(model.w_c3)), is_signed=True)
        s_wfc, qmin_wfc, qmax_wfc = get_qparams(pol['fc'], np.max(np.abs(model.w_fc)), is_signed=True)

        w1_q = np.clip(np.round(model.w_c1 / s_w1), qmin_w1, qmax_w1).astype(np.int8)
        w2_q = np.clip(np.round(model.w_c2 / s_w2), qmin_w2, qmax_w2).astype(np.int8)
        w3_q = np.clip(np.round(model.w_c3 / s_w3), qmin_w3, qmax_w3).astype(np.int8)
        wfc_q = np.clip(np.round(model.w_fc / s_wfc), qmin_wfc, qmax_wfc).astype(np.int8)

        # Activation scales from frozen calibration
        s_in, qmin_in, qmax_in = get_qparams(8, model.cal_scales["max_in"], is_signed=True)
        s_a1, qmin_a1, qmax_a1 = get_qparams(pol['conv1'], model.cal_scales["max_c1"], is_signed=False)
        s_a2, qmin_a2, qmax_a2 = get_qparams(pol['conv2'], model.cal_scales["max_c2"], is_signed=False)
        s_a3, qmin_a3, qmax_a3 = get_qparams(pol['conv3'], model.cal_scales["max_c3"], is_signed=False)

        # Compute scaling multipliers and shifts for integer fixed-point arithmetic:
        # acc * (s_x * s_w / s_y) = (acc * mult) >> shift
        def compute_fixed_multiplier(scale_float, target_shift=16):
            mult = int(np.round(scale_float * (1 << target_shift)))
            return mult, target_shift

        m_conv1, shift_conv1 = compute_fixed_multiplier((s_in * s_w1) / s_a1, 16)
        m_conv2, shift_conv2 = compute_fixed_multiplier((s_a1 * s_w2) / s_a2, 16)
        m_conv3, shift_conv3 = compute_fixed_multiplier((s_a2 * s_w3) / s_a3, 16)
        m_fc,    shift_fc    = compute_fixed_multiplier((s_a3 * s_wfc), 16)

        # Packing weights for C
        if pol['conv1'] == 8:
            w1_packed = w1_q.flatten().astype(np.uint8)
        elif pol['conv1'] == 4:
            w1_packed = pack_int4_array(w1_q)
        else:
            w1_packed = pack_int2_array(w1_q)

        if pol['conv2'] == 8:
            w2_packed = w2_q.flatten().astype(np.uint8)
        elif pol['conv2'] == 4:
            w2_packed = pack_int4_array(w2_q)
        else:
            w2_packed = pack_int2_array(w2_q)

        if pol['conv3'] == 8:
            w3_packed = w3_q.flatten().astype(np.uint8)
        elif pol['conv3'] == 4:
            w3_packed = pack_int4_array(w3_q)
        else:
            w3_packed = pack_int2_array(w3_q)

        if pol['fc'] == 8:
            wfc_packed = wfc_q.flatten().astype(np.uint8)
        elif pol['fc'] == 4:
            wfc_packed = pack_int4_array(wfc_q)
        else:
            wfc_packed = pack_int2_array(wfc_q)

        total_weight_bytes = len(w1_packed) + len(w2_packed) + len(w3_packed) + len(wfc_packed)
        bias_bytes = (16 + 32 + 64 + 4) * 2 # 16-bit biases
        total_param_bytes = total_weight_bytes + bias_bytes
        
        # Memory breakdown
        buf_a_bytes = 2048 # [16, 128] int8
        buf_b_bytes = 1024 # [32, 32] int8
        ping_pong_bytes = buf_a_bytes + buf_b_bytes
        stack_bytes = 1536
        desc_bytes = 256
        sram_resident_total = total_param_bytes + ping_pong_bytes + stack_bytes + desc_bytes
        fits_16k_sram = sram_resident_total <= 16384

        print(f"  Weights: {total_weight_bytes} B | Biases: {bias_bytes} B | Params: {total_param_bytes} B")
        print(f"  Ping-Pong Buffers: {ping_pong_bytes} B | Stack: {stack_bytes} B | SRAM Total: {sram_resident_total} B (Fits 16K: {fits_16k_sram})")

        # Run integer forward pass on the 4 test samples to generate golden vectors
        golden_runs = []
        for s_idx, real_idx in enumerate(sample_indices):
            raw_sample = test_samples_raw[s_idx:s_idx+1] # [1, 1, 1024]
            true_label = int(y_test[real_idx])
            
            # Layer 1
            x_int = np.clip(np.round(raw_sample / s_in), qmin_in, qmax_in).astype(np.int32)
            w1_int = w1_q.astype(np.int32)
            
            # Convolution 1
            out1_acc = np.zeros((16, 128), dtype=np.int32)
            pad_x = np.pad(x_int[0, 0], (28, 28), mode='constant', constant_values=0)
            for f in range(16):
                w_f = w1_int[f, 0] # 64 taps
                for t in range(128):
                    patch = pad_x[t*8 : t*8 + 64]
                    out1_acc[f, t] = np.sum(patch * w_f)
            
            # Scale and ReLU
            act1_int = np.maximum(0, (out1_acc * m_conv1) >> shift_conv1)
            act1_int = np.clip(act1_int, qmin_a1, qmax_a1).astype(np.int32)

            # Convolution 2: [32, 16, 16], stride 4, padding 6
            out2_acc = np.zeros((32, 32), dtype=np.int32)
            pad_act1 = np.pad(act1_int, ((0, 0), (6, 6)), mode='constant', constant_values=0)
            w2_int = w2_q.astype(np.int32)
            for f in range(32):
                for t in range(32):
                    acc = 0
                    for c in range(16):
                        patch = pad_act1[c, t*4 : t*4 + 16]
                        acc += np.sum(patch * w2_int[f, c])
                    out2_acc[f, t] = acc
                    
            act2_int = np.maximum(0, (out2_acc * m_conv2) >> shift_conv2)
            act2_int = np.clip(act2_int, qmin_a2, qmax_a2).astype(np.int32)

            # Convolution 3: [64, 32, 3], stride 2, padding 1
            out3_acc = np.zeros((64, 16), dtype=np.int32)
            pad_act2 = np.pad(act2_int, ((0, 0), (1, 1)), mode='constant', constant_values=0)
            w3_int = w3_q.astype(np.int32)
            for f in range(64):
                for t in range(16):
                    acc = 0
                    for c in range(32):
                        patch = pad_act2[c, t*2 : t*2 + 3]
                        acc += np.sum(patch * w3_int[f, c])
                    out3_acc[f, t] = acc
                    
            act3_int = np.maximum(0, (out3_acc * m_conv3) >> shift_conv3)
            act3_int = np.clip(act3_int, qmin_a3, qmax_a3).astype(np.int32)

            # Global Average Pooling (GAP) across 16 time steps
            gap_int = np.sum(act3_int, axis=1) >> 4 # shape [64]

            # FC Layer: [4, 64]
            wfc_int = wfc_q.astype(np.int32)
            fc_acc = np.dot(wfc_int, gap_int) # shape [4]
            pred_class = int(np.argmax(fc_acc))
            
            correct = (pred_class == true_label)
            print(f"    Sample {s_idx} (True: {true_label}) -> Pred: {pred_class} (Correct: {correct}) | Logits: {list(fc_acc)}")
            
            golden_runs.append({
                "sample_index": s_idx,
                "true_label": true_label,
                "pred_class": pred_class,
                "correct": correct,
                "conv1_checksum": int(np.sum(act1_int)),
                "conv2_checksum": int(np.sum(act2_int)),
                "conv3_checksum": int(np.sum(act3_int)),
                "gap_checksum": int(np.sum(gap_int)),
                "logits": [int(v) for v in fc_acc]
            })

        manifest["policies"][p_name] = {
            "bitwidths": pol,
            "total_weight_bytes": total_weight_bytes,
            "bias_bytes": bias_bytes,
            "total_param_bytes": total_param_bytes,
            "ping_pong_bytes": ping_pong_bytes,
            "stack_bytes": stack_bytes,
            "sram_resident_total": sram_resident_total,
            "fits_16k_sram": fits_16k_sram,
            "m_conv1": m_conv1, "shift_conv1": shift_conv1,
            "m_conv2": m_conv2, "shift_conv2": shift_conv2,
            "m_conv3": m_conv3, "shift_conv3": shift_conv3,
            "m_fc": m_fc,       "shift_fc": shift_fc,
            "golden_runs": golden_runs
        }

        # Write C header for this policy
        c_header_path = os.path.join(P04_DIR, f"weights_{p_name}.h")
        with open(c_header_path, "w") as fp:
            fp.write(f"// Auto-generated weights and parameters for {p_name}\n")
            fp.write(f"#ifndef WEIGHTS_{p_name.upper()}_H\n#define WEIGHTS_{p_name.upper()}_H\n\n")
            fp.write(f"#include <stdint.h>\n\n")
            fp.write(f"#define M_CONV1 {m_conv1}\n#define SHIFT_CONV1 {shift_conv1}\n")
            fp.write(f"#define M_CONV2 {m_conv2}\n#define SHIFT_CONV2 {shift_conv2}\n")
            fp.write(f"#define M_CONV3 {m_conv3}\n#define SHIFT_CONV3 {shift_conv3}\n")
            fp.write(f"#define M_FC {m_fc}\n#define SHIFT_FC {shift_fc}\n\n")
            
            fp.write(f"#define QMAX_A1 {qmax_a1}\n")
            fp.write(f"#define QMAX_A2 {qmax_a2}\n")
            fp.write(f"#define QMAX_A3 {qmax_a3}\n\n")
            
            fp.write(f"// Conv1 weights: {len(w1_packed)} bytes\n")
            fp.write(f"const uint8_t w_conv1[{len(w1_packed)}] = {{\n  " + ", ".join(f"0x{b:02x}" for b in w1_packed) + "\n};\n\n")
            
            fp.write(f"// Conv2 weights: {len(w2_packed)} bytes\n")
            fp.write(f"const uint8_t w_conv2[{len(w2_packed)}] = {{\n  " + ", ".join(f"0x{b:02x}" for b in w2_packed) + "\n};\n\n")
            
            fp.write(f"// Conv3 weights: {len(w3_packed)} bytes\n")
            fp.write(f"const uint8_t w_conv3[{len(w3_packed)}] = {{\n  " + ", ".join(f"0x{b:02x}" for b in w3_packed) + "\n};\n\n")
            
            fp.write(f"// FC weights: {len(wfc_packed)} bytes\n")
            fp.write(f"const uint8_t w_fc[{len(wfc_packed)}] = {{\n  " + ", ".join(f"0x{b:02x}" for b in wfc_packed) + "\n};\n\n")
            fp.write(f"#endif // WEIGHTS_{p_name.upper()}_H\n")
        print(f"  Wrote {c_header_path}")

    # Write test samples header
    test_samples_h = os.path.join(P04_DIR, "test_samples.h")
    with open(test_samples_h, "w") as fp:
        fp.write("// Auto-generated test samples (4 windows: classes 0, 1, 2, 3)\n")
        fp.write("#ifndef TEST_SAMPLES_H\n#define TEST_SAMPLES_H\n\n#include <stdint.h>\n\n")
        fp.write(f"#define NUM_TEST_SAMPLES 4\n#define SAMPLE_LEN 1024\n\n")
        
        # Scale input into int8
        s_in, qmin_in, qmax_in = get_qparams(8, model.cal_scales["max_in"], is_signed=True)
        samples_int8 = np.clip(np.round(test_samples_raw / s_in), qmin_in, qmax_in).astype(np.int8)
        
        fp.write("const int8_t test_inputs[4][1024] = {\n")
        for s in range(4):
            fp.write("  {\n    " + ", ".join(f"{int(v)}" for v in samples_int8[s, 0]) + "\n  }" + ("," if s < 3 else "") + "\n")
        fp.write("};\n\n")
        fp.write(f"const int expected_labels[4] = {{ 0, 1, 2, 3 }};\n\n")
        fp.write("#endif // TEST_SAMPLES_H\n")
    print(f"Wrote {test_samples_h}")

    # Write manifest JSON
    manifest_path = os.path.join(P04_DIR, "p04_weights_manifest.json")
    with open(manifest_path, "w") as fp:
        json.dump(manifest, fp, indent=2)
    print(f"Wrote manifest to {manifest_path}")
    print("\n================================================================================")
    print("ALL INTEGER PARAMETERS AND GOLDEN VECTOR HEADERS EXPORTED SUCCESSFULLY!")
    print("================================================================================")

if __name__ == "__main__":
    main()
