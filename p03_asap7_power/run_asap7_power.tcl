# OpenROAD ASAP7 Power Analysis for Gate P0.3
# Preserves routed ASAP7 FinFET database and liberty files

set orfs_dir "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"

# Liberty files (RVT FF corner, matching original baseline flow)
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib"

# Load final routed database
read_db "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.odb"

# Timing constraints and extracted RC parasitics
read_sdc "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.sdc"
read_spef "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.spef"

# Read application ROI switching activity from VCD
if {[info exists env(VCD_FILE)]} {
    set vcd_path $env(VCD_FILE)
} else {
    set vcd_path "/home/kanish/vcd_tmp/gate_conv1_reuse_int8_full.vcd"
}

puts "=========================================================="
puts "READING APPLICATION ROI VCD: $vcd_path"
puts "SCOPE: tb_p02_pipeline/dut"
puts "=========================================================="

read_vcd -scope tb_p02_pipeline/dut $vcd_path

puts "=========================================================="
puts "REPORTING PHYSICAL POWER (ASAP7 7nm FinFET)"
puts "=========================================================="

report_power
exit
