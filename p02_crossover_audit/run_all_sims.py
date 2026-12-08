#!/usr/bin/env python3
import subprocess
import sys
import os

os.chdir("/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit")

kernels = ["single", "reuse"]
precisions = [8, 4, 2]
pressures = ["full", "p4"]

print("==========================================================================")
print("GATE P0.2: CONV1 CROSSOVER SIMULATION (SINGLE-FILTER VS 16-FILTER REUSE)")
print("Workload: Exactly 4,096 MACs per configuration | 100% Output Verification")
print("==========================================================================")

all_passed = True
results = []

for kernel in kernels:
    for prec in precisions:
        for pressure in pressures:
            tag = f"conv1_{kernel}_int{prec}_{pressure}"
            fw_hex = f"build_fw/fw_{tag}.hex"
            events_csv = f"events_{tag}.csv"
            log_file = f"sim_{tag}.log"
            
            cmd = [
                "vvp", "sim_p02_pipeline",
                f"+firmware={fw_hex}",
                f"+events={events_csv}"
            ]
            
            print(f"--- Simulating {tag} ---", flush=True)
            with open(log_file, "w") as out_f:
                ret = subprocess.run(cmd, stdout=out_f, stderr=subprocess.STDOUT)
            
            with open(log_file, "r") as f:
                content = f.read()
                
            passed = "ORACLE VERIFICATION: PASS" in content
            roi_cycles = None
            roi_custom = None
            roi_stack = None
            
            for line in content.splitlines():
                if "ROI Marked Cycles" in line:
                    roi_cycles = line.strip()
                if "ROI Custom 2/4/8" in line:
                    roi_custom = line.strip()
                if "ROI Stack Loads/Stores" in line:
                    roi_stack = line.strip()
                    
            if passed:
                print(f"Result: PASS (Oracle matched all outputs)")
                if roi_cycles: print(f"  {roi_cycles}")
                if roi_custom: print(f"  {roi_custom}")
                if roi_stack:  print(f"  {roi_stack}")
            else:
                print(f"Result: FAIL!")
                all_passed = False
                for line in content.splitlines()[-20:]:
                    print("  " + line)
                    
print("==========================================================================")
if all_passed:
    print("ALL 12 P0.2 SIMULATIONS FINISHED WITH 100% VERIFIED ORACLE PASS!")
else:
    print("SOME SIMULATIONS FAILED!")
    sys.exit(1)
