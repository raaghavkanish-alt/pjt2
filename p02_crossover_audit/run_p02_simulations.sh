#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=========================================================================="
echo "GATE P0.2: CONV1 CROSSOVER SIMULATION (SINGLE-FILTER VS 16-FILTER REUSE)"
echo "Workload: Exactly 4,096 MACs per configuration | 100% Output Verification"
echo "=========================================================================="

mkdir -p vcd_traces

for kernel in single reuse; do
    for prec in 8 4 2; do
        for pressure in full p4; do
            tag="conv1_${kernel}_int${prec}_${pressure}"
            echo "--- Simulating ${tag} ---"
            
            # Pass +vcd for key P0.3 candidates
            VCD_ARG=""
            if [ "$kernel" = "reuse" ] || [ "$pressure" = "full" ]; then
                VCD_ARG="+vcd=vcd_traces/gate_${tag}.vcd"
            fi

            vvp sim_p02_pipeline \
                "+firmware=build_fw/fw_${tag}.hex" \
                "+events=events_${tag}.csv" \
                $VCD_ARG > "sim_${tag}.log" 2>&1
                
            if grep -q "ORACLE VERIFICATION: PASS" "sim_${tag}.log"; then
                echo "Result: PASS (Oracle matched all outputs)"
                grep -E "ROI Marked Cycles|ROI Custom 2/4/8|ROI Stack Loads/Stores" "sim_${tag}.log"
            else
                echo "Result: FAIL! Check sim_${tag}.log"
                tail -n 20 "sim_${tag}.log"
                exit 1
            fi
        done
    done
done

echo "=========================================================================="
echo "All 12 P0.2 simulations finished with 100% verified ORACLE PASS status!"
echo "=========================================================================="
