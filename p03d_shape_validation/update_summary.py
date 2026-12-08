import os, json, csv

BASE_DIR = '/mnt/d/vlsipak/research_paces_p0_rigorous/p03d_shape_validation'
CASES = [
    {'shape': 'shape2', 'k_length': 32, 'output_steps': 8, 'precision': 8, 'reuse_level': 4, 'pressure': 'full'},
    {'shape': 'shape2', 'k_length': 32, 'output_steps': 8, 'precision': 8, 'reuse_level': 8, 'pressure': 'full'},
    {'shape': 'shape2', 'k_length': 32, 'output_steps': 8, 'precision': 4, 'reuse_level': 4, 'pressure': 'full'},
    {'shape': 'shape2', 'k_length': 32, 'output_steps': 8, 'precision': 4, 'reuse_level': 8, 'pressure': 'full'},
    {'shape': 'shape3', 'k_length': 128, 'output_steps': 2, 'precision': 8, 'reuse_level': 4, 'pressure': 'full'},
    {'shape': 'shape3', 'k_length': 128, 'output_steps': 2, 'precision': 8, 'reuse_level': 8, 'pressure': 'full'},
    {'shape': 'shape3', 'k_length': 128, 'output_steps': 2, 'precision': 4, 'reuse_level': 4, 'pressure': 'full'},
    {'shape': 'shape3', 'k_length': 128, 'output_steps': 2, 'precision': 4, 'reuse_level': 8, 'pressure': 'full'},
]

results = []
for c in CASES:
    tag = f"{c['shape']}_int{c['precision']}_r{c['reuse_level']}_{c['pressure']}"
    events_csv = os.path.join(BASE_DIR, f'events_{tag}.csv')
    ev_data = {}
    if os.path.exists(events_csv):
        with open(events_csv, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                ev_data = row
                break
                
    sim_log = os.path.join(BASE_DIR, f'sim_{tag}.log')
    oracle_pass = False
    with open(sim_log, 'r') as f:
        log_txt = f.read()
        if '0xC0DEC0DE' in log_txt and 'ORACLE VERIFICATION: PASS' in log_txt:
            oracle_pass = True
            
    custom_dots = int(ev_data.get('roi_custom_int8', 0)) if c['precision'] == 8 else int(ev_data.get('roi_custom_int4', 0))
    
    res_entry = {
        'tag': tag,
        'shape': c['shape'],
        'k_length': c['k_length'],
        'output_steps': c['output_steps'],
        'precision': f"INT{c['precision']}",
        'reuse_level': c['reuse_level'],
        'pressure': c['pressure'].upper(),
        'packing_invocations': int(ev_data.get('captured_packing_invocations', 0)),
        'roi_cycles': int(ev_data.get('roi_cycles', 0)),
        'total_cycles': int(ev_data.get('total_cycles', 0)),
        'roi_mem_tx': int(ev_data.get('roi_total_mem_tx', 0)),
        'roi_insn_fetches': int(ev_data.get('roi_insn_fetches', 0)),
        'roi_dmem_reads': int(ev_data.get('roi_dmem_reads', 0)),
        'roi_dmem_writes': int(ev_data.get('roi_dmem_writes', 0)),
        'roi_custom_dots': custom_dots,
        'checksum': int(ev_data.get('checksum', 0)),
        'oracle_status_code': ev_data.get('oracle_status_code', ''),
        'oracle_pass': oracle_pass
    }
    results.append(res_entry)

summary_csv = os.path.join(BASE_DIR, 'p03d_rtl_sweep_summary.csv')
with open(summary_csv, 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

print(f'Updated {summary_csv}')
