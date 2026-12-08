#!/bin/bash
export PATH="/home/kanish/bin:$PATH"
echo "Starting vvp for Case 8..."
/home/kanish/bin/vvp /mnt/d/vlsipak/research_paces_p0_rigorous/p03b_routed_validation/sim_p03b_gate \
  +firmware=/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/build_fw/fw_conv1_single_int4_p4.hex \
  +events=/mnt/d/vlsipak/research_paces_p0_rigorous/p03b_routed_validation/events_conv1_single_int4_p4.csv \
  +expected_checksum=-10838 \
  +vcd=/home/kanish/vcd_p03b/gate_conv1_single_int4_p4.vcd
EXIT_CODE=$?
echo "VVP_EXIT_CODE: $EXIT_CODE"
