import os, csv, re

base = '/mnt/d/vlsipak/research_paces_p0_rigorous/p03d_shape_validation'
cases = [
    {'tag': 'shape2_int8_r4_full', 'shape': 'shape2', 'k': 32, 's': 8, 'prec': 'INT8', 'r': 4, 'exp_chk': 364},
    {'tag': 'shape2_int8_r8_full', 'shape': 'shape2', 'k': 32, 's': 8, 'prec': 'INT8', 'r': 8, 'exp_chk': 364},
    {'tag': 'shape2_int4_r4_full', 'shape': 'shape2', 'k': 32, 's': 8, 'prec': 'INT4', 'r': 4, 'exp_chk': 80},
    {'tag': 'shape2_int4_r8_full', 'shape': 'shape2', 'k': 32, 's': 8, 'prec': 'INT4', 'r': 8, 'exp_chk': 80},
]

rows = []
for c in cases:
    tag = c['tag']
    ev_csv = os.path.join(base, f'events_gate_{tag}.csv')
    pw_log = os.path.join(base, f'openroad_power_{tag}.log')
    sim_log = os.path.join(base, f'sim_gate_{tag}.log')
    
    with open(ev_csv) as f:
        ev = list(csv.DictReader(f))[0]
    
    roi_cyc = int(ev['roi_cycles'])
    tot_cyc = int(ev['total_cycles'])
    insn_f = int(ev['roi_insn_fetches'])
    dmem_r = int(ev['roi_dmem_reads'])
    dmem_w = int(ev['roi_dmem_writes'])
    mem_tx = int(ev.get('roi_total_mem_tx', insn_f + dmem_r + dmem_w))
    pack_w = int(ev.get('captured_packing_invocations', 0))
    chk = int(ev.get('checksum', 0))
    
    oracle_pass = False
    with open(sim_log) as f:
        s_txt = f.read()
        if '0xC0DEC0DE' in s_txt and 'ORACLE VERIFICATION: PASS' in s_txt:
            oracle_pass = True
            
    p_seq, p_comb, p_clk, p_leak, p_tot = 0.0, 0.0, 0.0, 0.0, 0.0
    annotated_pins = 0
    sta_2402 = False
    with open(pw_log) as f:
        for line in f:
            if 'Annotated' in line and 'pin activities' in line:
                m = re.search(r'Annotated\s+(\d+)\s+pin activities', line)
                if m: annotated_pins = int(m.group(1))
            if 'STA-2402' in line: sta_2402 = True
            if line.startswith('Sequential'):
                parts = line.split()
                if len(parts) >= 5: p_seq = float(parts[4]) * 1000.0
            elif line.startswith('Combinational'):
                parts = line.split()
                if len(parts) >= 5: p_comb = float(parts[4]) * 1000.0
            elif line.startswith('Clock'):
                parts = line.split()
                if len(parts) >= 5: p_clk = float(parts[4]) * 1000.0
            elif line.startswith('Total'):
                parts = line.split()
                if len(parts) >= 5:
                    p_tot = float(parts[4]) * 1000.0
                    p_leak = float(parts[3]) * 1000.0
                    
    t_s = roi_cyc * 10.0e-9
    e_logic_uj = (p_tot * 1e-3) * t_s * 1e6
    e_sram_uj = (mem_tx * 1.25e-12) * 1e6
    e_tot_uj = e_logic_uj + e_sram_uj
    
    rows.append({
        'tag': tag,
        'shape': c['shape'],
        'k_length': c['k'],
        'output_steps': c['s'],
        'precision': c['prec'],
        'reuse_level': c['r'],
        'packing_invocations': pack_w,
        'oracle_pass': oracle_pass,
        'checksum': chk,
        'roi_cycles': roi_cyc,
        'total_cycles': tot_cyc,
        'roi_insn_fetches': insn_f,
        'roi_dmem_reads': dmem_r,
        'roi_dmem_writes': dmem_w,
        'roi_total_mem_tx': mem_tx,
        'annotated_pins': annotated_pins,
        'sta_2402_warning': sta_2402,
        'power_seq_mw': round(p_seq, 4),
        'power_comb_mw': round(p_comb, 4),
        'power_clk_mw': round(p_clk, 4),
        'power_leak_mw': round(p_leak, 6),
        'power_total_mw': round(p_tot, 4),
        'energy_logic_uj': round(e_logic_uj, 6),
        'energy_sram_uj': round(e_sram_uj, 6),
        'energy_total_uj': round(e_tot_uj, 6)
    })

out_csv = os.path.join(base, 'p03d_routed_power_summary.csv')
with open(out_csv, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

for r in rows:
    msg = f"{r['tag']:<22} | P={r['power_total_mw']:.4f} mW | E_logic={r['energy_logic_uj']:.5f} uJ | E_sram={r['energy_sram_uj']:.5f} uJ | E_tot={r['energy_total_uj']:.5f} uJ | Pins={r['annotated_pins']} | Oracle={r['oracle_pass']}"
    print(msg)
