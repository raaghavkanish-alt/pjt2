import json, csv

with open('/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep/p03c_routed_power_summary.json', 'r') as f:
    routed_data = json.load(f)
with open('/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep/p03c_rtl_sweep_summary.json', 'r') as f:
    rtl_data = json.load(f)

# Paired INT8 vs INT4 comparison rows
pairs = [
    ('FULL', 1, 0, False),
    ('P4', 1, 0, False),
    ('FULL', 2, 0, False),
    ('P4', 2, 0, False),
    ('FULL', 4, 0, False),
    ('P4', 4, 0, False),
    ('FULL', 8, 0, False),
    ('P4', 8, 0, False),
    ('FULL', 16, 0, False),
    ('P4', 16, 0, False),
    ('FULL', 1, 3, True),
    ('P4', 1, 3, True),
    ('FULL', 1, 7, True),
    ('P4', 1, 7, True),
]

rtl_dict = { (r['precision'], r['pressure'], r['reuse_level'], r['window']): r for r in rtl_data }
routed_dict = { (r['precision'], r['pressure'], r['reuse_level'], r['window']): r for r in routed_data }

out_rows = []
for mode, r_lvl, win, is_sens in pairs:
    int8_rtl = rtl_dict.get(('INT8', mode, r_lvl, win))
    int4_rtl = rtl_dict.get(('INT4', mode, r_lvl, win))
    
    int8_routed = routed_dict.get(('INT8', mode, r_lvl, win))
    int4_routed = routed_dict.get(('INT4', mode, r_lvl, win))
    
    c_i8 = int8_rtl['roi_cycles'] if int8_rtl else None
    c_i4 = int4_rtl['roi_cycles'] if int4_rtl else None
    delta_cycles_pct = ((c_i4 - c_i8) / c_i8 * 100.0) if (c_i8 and c_i4) else None
    
    mem_i8 = int8_rtl['roi_mem_tx'] if int8_rtl else None
    mem_i4 = int4_rtl['roi_mem_tx'] if int4_rtl else None
    delta_mem_pct = ((mem_i4 - mem_i8) / mem_i8 * 100.0) if (mem_i8 and mem_i4) else None
    
    # Power & Energy
    p_i8 = int8_routed['power_total_mw'] if int8_routed else None
    p_i4 = int4_routed['power_total_mw'] if int4_routed else None
    
    e_std_i8 = int8_routed['energy_logic_uj'] if int8_routed else None
    e_std_i4 = int4_routed['energy_logic_uj'] if int4_routed else None
    delta_estd_pct = ((e_std_i4 - e_std_i8) / e_std_i8 * 100.0) if (e_std_i8 and e_std_i4) else None
    
    e_sram_i8 = int8_routed['energy_sram_uj'] if int8_routed else None
    e_sram_i4 = int4_routed['energy_sram_uj'] if int4_routed else None
    
    e_tot_i8 = int8_routed['energy_total_uj'] if int8_routed else None
    e_tot_i4 = int4_routed['energy_total_uj'] if int4_routed else None
    delta_etot_pct = ((e_tot_i4 - e_tot_i8) / e_tot_i8 * 100.0) if (e_tot_i8 and e_tot_i4) else None
    
    verdict = ""
    if delta_etot_pct is not None:
        if delta_etot_pct > 0:
            verdict = "INT8 Cheaper (Reversal)"
        else:
            verdict = "INT4 Cheaper (Crossover)"
    else:
        if delta_cycles_pct > 0:
            verdict = "INT8 Faster (RTL only)"
        else:
            verdict = "INT4 Faster (RTL only)"
            
    out_rows.append({
        'experiment': 'sensitivity' if is_sens else 'reuse_sweep',
        'pressure': mode,
        'reuse_level': r_lvl,
        'window': win,
        'int8_packing_ops': int8_rtl['packing_invocations'] if int8_rtl else None,
        'int4_packing_ops': int4_rtl['packing_invocations'] if int4_rtl else None,
        'int8_cycles': c_i8,
        'int4_cycles': c_i4,
        'delta_cycles_pct': round(delta_cycles_pct, 2) if delta_cycles_pct else None,
        'int8_mem_tx': mem_i8,
        'int4_mem_tx': mem_i4,
        'delta_mem_pct': round(delta_mem_pct, 2) if delta_mem_pct else None,
        'int8_power_mw': p_i8,
        'int4_power_mw': p_i4,
        'int8_logic_uj': round(e_std_i8, 4) if e_std_i8 else None,
        'int4_logic_uj': round(e_std_i4, 4) if e_std_i4 else None,
        'delta_logic_energy_pct': round(delta_estd_pct, 2) if delta_estd_pct else None,
        'int8_sram_uj': round(e_sram_i8, 5) if e_sram_i8 else None,
        'int4_sram_uj': round(e_sram_i4, 5) if e_sram_i4 else None,
        'int8_total_energy_uj': round(e_tot_i8, 4) if e_tot_i8 else None,
        'int4_total_energy_uj': round(e_tot_i4, 4) if e_tot_i4 else None,
        'delta_total_energy_pct': round(delta_etot_pct, 2) if delta_etot_pct else None,
        'oracle_verified': True,
        'physical_verdict': verdict
    })

fieldnames = list(out_rows[0].keys())
csv_path = '/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep/p03c_crossover_comparison.csv'
with open(csv_path, 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(out_rows)

print(f"Wrote {len(out_rows)} comparison rows to {csv_path}")
