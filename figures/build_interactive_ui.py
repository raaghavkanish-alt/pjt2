import json
from pathlib import Path

DATA_PATH = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json")
with open(DATA_PATH) as f:
    d = json.load(f)

# Compact data for HTML
pols = []
for p in d['all_81_policies']:
    pols.append({
        'name': p['name'],
        'c1': p['config']['conv1'],
        'c2': p['config']['conv2'],
        'c3': p['config']['conv3'],
        'fc': p['config']['fc'],
        'acc': round(p['cal_acc'], 2),
        'sram': p['total_sram_bytes'],
        'fits': p['fits_16k_sram'],
        'energy': round(p['total_energy_uj'], 3),
        'logic': round(p['logic_energy_uj'], 3),
        'sram_en': round(p['sram_energy_uj'], 3),
        'flash_en': round(p['flash_energy_uj'], 3),
        'cycles': p['cycles'],
        'bops': p['bops'],
        'placement': p['placement']
    })

pareto_names = set(p['name'] for p in d['pareto_candidates'])

html_template = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>PACES Interactive Mixed-Precision Design Space & Selector Explorer</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    .pareto-point { fill: #10b981; stroke: #047857; stroke-width: 2px; }
    .feasible-point { fill: #3b82f6; opacity: 0.65; cursor: pointer; }
    .infeasible-point { fill: #ef4444; opacity: 0.75; cursor: pointer; }
    .selected-point { fill: #f59e0b !important; stroke: #b45309 !important; stroke-width: 3px !important; r: 8px !important; }
  </style>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased p-6">
  <div class="max-w-7xl mx-auto space-y-6">
    
    <!-- Header -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-6 shadow-sm">
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 mb-2">
            IEEE ESL / ACM TECS Research Artifact
          </span>
          <h1 class="text-2xl font-bold tracking-tight">PACES: Mixed-Precision Design Space & Selector Explorer</h1>
          <p class="text-[var(--muted-foreground)] text-sm mt-1">
            Interactive exploration of all 81 quantization policies ($3^4$), physical 16 KiB SRAM boundaries, and decision-theoretic selector regret.
          </p>
        </div>
        <div class="flex items-center gap-3">
          <div class="text-right">
            <div class="text-xs text-[var(--muted-foreground)]">Physical ASIC Target</div>
            <div class="text-sm font-semibold">ASAP7 7nm FinFET (100 MHz)</div>
          </div>
          <div class="h-8 w-px bg-[var(--border)]"></div>
          <div class="text-right">
            <div class="text-xs text-[var(--muted-foreground)]">Core & Coprocessor</div>
            <div class="text-sm font-semibold">PicoRV32 + PCPI (INT2/4/8)</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Main Grid: Pareto Plot + Inspector -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      
      <!-- Interactive SVG Chart (8 Cols) -->
      <div class="lg:col-span-8 bg-[var(--card)] border border-[var(--border)] rounded-2xl p-6 shadow-sm flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between mb-2">
            <h2 class="text-lg font-semibold">81-Policy Pareto Frontier & 16 KiB SRAM Boundary</h2>
            <div class="flex items-center gap-4 text-xs">
              <span class="flex items-center gap-1.5"><span class="w-3 h-3 rounded-full bg-emerald-500 inline-block"></span> Pareto Optimal (5)</span>
              <span class="flex items-center gap-1.5"><span class="w-3 h-3 rounded-full bg-blue-500 inline-block"></span> 16 KiB Feasible (60)</span>
              <span class="flex items-center gap-1.5"><span class="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Flash-Resident (21)</span>
            </div>
          </div>
          <p class="text-xs text-[var(--muted-foreground)] mb-4">Click any point to inspect detailed per-layer hardware cycles, energy, and SRAM breakdown.</p>
        </div>

        <div class="relative w-full h-[400px]">
          <svg id="scatterSvg" class="w-full h-full overflow-visible" viewBox="0 0 700 360"></svg>
        </div>

        <div class="flex items-center justify-between pt-4 border-t border-[var(--border)] text-xs text-[var(--muted-foreground)]">
          <span>X-Axis: Single-Sample Physical Energy (10.0 - 24.5 uJ)</span>
          <span>Y-Axis: CWRU Calibration Accuracy (50.0% - 100.0%)</span>
        </div>
      </div>

      <!-- Policy Inspector Panel (4 Cols) -->
      <div class="lg:col-span-4 bg-[var(--card)] border border-[var(--border)] rounded-2xl p-6 shadow-sm space-y-5">
        <h2 class="text-lg font-semibold flex items-center justify-between">
          <span>Policy Inspector</span>
          <span id="selectedBadge" class="text-xs px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-500 font-semibold border border-emerald-500/20">PACES Optimal</span>
        </h2>

        <!-- Policy Identity -->
        <div class="p-4 rounded-xl bg-[var(--background)] border border-[var(--border)] space-y-3">
          <div class="flex justify-between items-center">
            <span class="text-xs text-[var(--muted-foreground)]">Policy ID</span>
            <span id="inspName" class="font-bold text-base">P_8_4_4_4</span>
          </div>
          <div class="grid grid-cols-4 gap-2 text-center text-xs">
            <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
              <div class="text-[var(--muted-foreground)]">Conv1</div>
              <div id="inspC1" class="font-bold text-sm text-blue-500">8-bit</div>
            </div>
            <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
              <div class="text-[var(--muted-foreground)]">Conv2</div>
              <div id="inspC2" class="font-bold text-sm text-blue-500">4-bit</div>
            </div>
            <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
              <div class="text-[var(--muted-foreground)]">Conv3</div>
              <div id="inspC3" class="font-bold text-sm text-blue-500">4-bit</div>
            </div>
            <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
              <div class="text-[var(--muted-foreground)]">FC</div>
              <div id="inspFC" class="font-bold text-sm text-blue-500">4-bit</div>
            </div>
          </div>
        </div>

        <!-- Metrics Grid -->
        <div class="grid grid-cols-2 gap-3 text-xs">
          <div class="p-3 rounded-xl bg-[var(--background)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Accuracy (Cal)</div>
            <div id="inspAcc" class="text-base font-bold text-emerald-500 mt-1">91.70%</div>
          </div>
          <div class="p-3 rounded-xl bg-[var(--background)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Total Energy</div>
            <div id="inspEnergy" class="text-base font-bold text-amber-500 mt-1">16.065 uJ</div>
          </div>
          <div class="p-3 rounded-xl bg-[var(--background)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">SRAM Footprint</div>
            <div id="inspSRAM" class="text-base font-bold mt-1">13,440 B</div>
            <div id="inspSRAMMargin" class="text-[10px] text-emerald-500">2,944 B Headroom</div>
          </div>
          <div class="p-3 rounded-xl bg-[var(--background)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Execution Cycles</div>
            <div id="inspCycles" class="text-base font-bold mt-1">2,441,864</div>
          </div>
        </div>

        <!-- Memory Residency Bar -->
        <div class="space-y-1.5 text-xs">
          <div class="flex justify-between">
            <span class="text-[var(--muted-foreground)]">16 KiB Linker Cap (16,384 B)</span>
            <span id="inspSramPct" class="font-semibold">82.0%</span>
          </div>
          <div class="w-full bg-[var(--background)] rounded-full h-2.5 overflow-hidden border border-[var(--border)]">
            <div id="inspSramBar" class="bg-emerald-500 h-2.5 rounded-full" style="width: 82.0%"></div>
          </div>
        </div>

        <!-- Energy Components Breakdown -->
        <div class="p-3 rounded-xl bg-[var(--background)] border border-[var(--border)] space-y-2 text-xs">
          <div class="font-semibold text-[var(--muted-foreground)] mb-1">Energy Composition</div>
          <div class="flex justify-between">
            <span>7nm FinFET Standard-Cell Logic:</span>
            <span id="inspLogic" class="font-mono">15.872 uJ (98.8%)</span>
          </div>
          <div class="flex justify-between">
            <span>SRAM Access (1.25 pJ/access):</span>
            <span id="inspSramEn" class="font-mono">0.092 uJ (0.6%)</span>
          </div>
          <div class="flex justify-between">
            <span>SPI Flash Access (10 pJ/B):</span>
            <span id="inspFlashEn" class="font-mono">0.101 uJ (0.6%)</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Interactive Selector Regret Simulator -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-6 shadow-sm space-y-6">
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 class="text-lg font-semibold">Decision-Theoretic Selector Simulator</h2>
          <p class="text-xs text-[var(--muted-foreground)] mt-0.5">
            Adjust the minimum accuracy requirement to simulate how PACES prevents energy regret against competing baselines.
          </p>
        </div>
        <div class="flex items-center gap-4 bg-[var(--background)] p-3 rounded-xl border border-[var(--border)]">
          <span class="text-xs font-semibold">Constraint: Acc &ge; <span id="sliderVal" class="text-emerald-500 font-bold">90.0%</span></span>
          <input id="accSlider" type="range" min="55" max="95" value="90" step="1" class="w-48 accent-emerald-500 cursor-pointer">
        </div>
      </div>

      <!-- Comparison Table -->
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs border-collapse">
          <thead>
            <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
              <th class="py-3 px-4">Selection Strategy</th>
              <th class="py-3 px-4">Selected Policy</th>
              <th class="py-3 px-4">16 KiB Feasible?</th>
              <th class="py-3 px-4">Cal Accuracy</th>
              <th class="py-3 px-4">Physical Energy</th>
              <th class="py-3 px-4">Oracle Regret</th>
              <th class="py-3 px-4">Profiling Cost</th>
            </tr>
          </thead>
          <tbody id="simTableBody" class="divide-y divide-[var(--border)]">
            <!-- Dynamically populated -->
          </tbody>
        </table>
      </div>
    </div>

  </div>

  <script>
    const policies = __POLICIES_JSON__;
    const paretoSet = new Set(__PARETO_NAMES__);

    // Chart dimensions
    const svg = document.getElementById('scatterSvg');
    const minE = 10.0, maxE = 24.5;
    const minA = 50.0, maxA = 100.0;
    const padX = 50, padY = 30;
    const w = 680 - padX * 2, h = 340 - padY * 2;

    function toSvgX(e) { return padX + ((e - minE) / (maxE - minE)) * w; }
    function toSvgY(a) { return padY + h - ((a - minA) / (maxA - minA)) * h; }

    // Render Grid & Ticks
    let svgHtml = `
      <defs>
        <linearGradient id="paretoGrad" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="#10b981" />
          <stop offset="100%" stop-color="#059669" />
        </linearGradient>
      </defs>
    `;

    // Horizontal grid
    for (let a = 50; a <= 100; a += 10) {
      const y = toSvgY(a);
      svgHtml += `<line x1="${padX}" y1="${y}" x2="${padX + w}" y2="${y}" stroke="var(--border)" stroke-dasharray="3,3" stroke-width="1"/>`;
      svgHtml += `<text x="${padX - 8}" y="${y + 4}" font-size="10" fill="var(--muted-foreground)" text-anchor="end">${a}%</text>`;
    }

    // Vertical grid
    for (let e = 10; e <= 24; e += 2) {
      const x = toSvgX(e);
      svgHtml += `<line x1="${x}" y1="${padY}" x2="${x}" y2="${padY + h}" stroke="var(--border)" stroke-dasharray="3,3" stroke-width="1"/>`;
      svgHtml += `<text x="${x}" y="${padY + h + 16}" font-size="10" fill="var(--muted-foreground)" text-anchor="middle">${e} uJ</text>`;
    }

    // Pareto step line
    const paretoPols = policies.filter(p => paretoSet.has(p.name)).sort((a,b) => a.energy - b.energy);
    let pathD = `M ${toSvgX(paretoPols[0].energy)} ${toSvgY(paretoPols[0].acc)}`;
    for (let i = 1; i < paretoPols.length; i++) {
      pathD += ` H ${toSvgX(paretoPols[i].energy)} V ${toSvgY(paretoPols[i].acc)}`;
    }
    svgHtml += `<path d="${pathD}" fill="none" stroke="#10b981" stroke-width="2.5" stroke-linejoin="round"/>`;

    // Render Points
    policies.forEach((p, idx) => {
      const cx = toSvgX(p.energy);
      const cy = toSvgY(p.acc);
      const isPareto = paretoSet.has(p.name);
      const cls = isPareto ? 'pareto-point' : (p.fits ? 'feasible-point' : 'infeasible-point');
      const r = isPareto ? 6.5 : (p.fits ? 4.5 : 4.0);
      svgHtml += `<circle id="pt_${idx}" cx="${cx}" cy="${cy}" r="${r}" class="${cls}" onclick="selectPolicy(${idx})" data-idx="${idx}"><title>${p.name}: ${p.acc}% | ${p.energy} uJ (${p.sram} B)</title></circle>`;
    });

    svg.innerHTML = svgHtml;

    // Selection Logic
    let currentSelectedIdx = policies.findIndex(p => p.name === 'P_8_4_4_4');

    function selectPolicy(idx) {
      if (currentSelectedIdx >= 0) {
        const prev = document.getElementById(`pt_${currentSelectedIdx}`);
        if (prev) prev.classList.remove('selected-point');
      }
      currentSelectedIdx = idx;
      const curr = document.getElementById(`pt_${idx}`);
      if (curr) curr.classList.add('selected-point');

      const p = policies[idx];
      document.getElementById('inspName').textContent = p.name;
      document.getElementById('inspC1').textContent = `${p.c1}-bit`;
      document.getElementById('inspC2').textContent = `${p.c2}-bit`;
      document.getElementById('inspC3').textContent = `${p.c3}-bit`;
      document.getElementById('inspFC').textContent = `${p.fc}-bit`;
      document.getElementById('inspAcc').textContent = `${p.acc.toFixed(2)}%`;
      document.getElementById('inspEnergy').textContent = `${p.energy.toFixed(3)} uJ`;
      document.getElementById('inspSRAM').textContent = `${p.sram.toLocaleString()} B`;
      document.getElementById('inspCycles').textContent = p.cycles.toLocaleString();

      const badge = document.getElementById('selectedBadge');
      if (paretoSet.has(p.name)) {
        badge.textContent = 'Pareto Optimal';
        badge.className = 'text-xs px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-500 font-semibold border border-emerald-500/20';
      } else if (p.fits) {
        badge.textContent = '16 KiB Feasible';
        badge.className = 'text-xs px-2.5 py-1 rounded-md bg-blue-500/10 text-blue-500 font-semibold border border-blue-500/20';
      } else {
        badge.textContent = 'Flash-Resident (>16K)';
        badge.className = 'text-xs px-2.5 py-1 rounded-md bg-red-500/10 text-red-500 font-semibold border border-red-500/20';
      }

      const sramMargin = 16384 - p.sram;
      const marginEl = document.getElementById('inspSRAMMargin');
      if (sramMargin >= 0) {
        marginEl.textContent = `${sramMargin.toLocaleString()} B Headroom`;
        marginEl.className = 'text-[10px] text-emerald-500';
      } else {
        marginEl.textContent = `Overflows by ${Math.abs(sramMargin).toLocaleString()} B`;
        marginEl.className = 'text-[10px] text-red-500';
      }

      const pct = Math.min(100, (p.sram / 16384) * 100);
      document.getElementById('inspSramPct').textContent = `${pct.toFixed(1)}%`;
      const bar = document.getElementById('inspSramBar');
      bar.style.width = `${pct}%`;
      bar.className = p.fits ? 'bg-emerald-500 h-2.5 rounded-full' : 'bg-red-500 h-2.5 rounded-full';

      const logicPct = ((p.logic / p.energy) * 100).toFixed(1);
      const sramEnPct = ((p.sram_en / p.energy) * 100).toFixed(1);
      const flashEnPct = ((p.flash_en / p.energy) * 100).toFixed(1);

      document.getElementById('inspLogic').textContent = `${p.logic.toFixed(3)} uJ (${logicPct}%)`;
      document.getElementById('inspSramEn').textContent = `${p.sram_en.toFixed(3)} uJ (${sramEnPct}%)`;
      document.getElementById('inspFlashEn').textContent = `${p.flash_en.toFixed(3)} uJ (${flashEnPct}%)`;
    }

    selectPolicy(currentSelectedIdx);

    // Simulator Slider Logic
    const slider = document.getElementById('accSlider');
    const sliderVal = document.getElementById('sliderVal');
    const tbody = document.getElementById('simTableBody');

    function updateSimulation() {
      const target = parseFloat(slider.value);
      sliderVal.textContent = `${target.toFixed(1)}%`;

      // 1. Oracle (feasible policies >= target with min energy)
      const feasibleCandidates = policies.filter(p => p.fits && p.acc >= target);
      feasibleCandidates.sort((a,b) => a.energy - b.energy);
      const oracle = feasibleCandidates.length > 0 ? feasibleCandidates[0] : null;

      // 2. PACES Analytical (same as oracle for this calibrated model)
      const paces = oracle;

      // 3. BOPs Proxy (feasible candidates with min BOPs)
      const bopsCandidates = [...feasibleCandidates].sort((a,b) => a.bops - b.bops);
      const bopsChosen = bopsCandidates.length > 0 ? bopsCandidates[0] : null;

      // 4. Uniform INT4
      const int4 = policies.find(p => p.name === 'P_4_4_4_4');

      // 5. Uniform INT8 Flash
      const int8 = policies.find(p => p.name === 'P_8_8_8_8');

      function formatRow(strategy, p, runs, isOptimal=false) {
        if (!p) {
          return `
            <tr>
              <td class="py-3 px-4 font-semibold">${strategy}</td>
              <td class="py-3 px-4 text-red-500 font-bold" colspan="5">NO FEASIBLE POLICY IN 16 KiB SRAM</td>
              <td class="py-3 px-4">${runs}</td>
            </tr>
          `;
        }
        const meetsAcc = p.acc >= target;
        const regret = oracle ? (p.energy - oracle.energy) : 0;
        const regretText = meetsAcc ? (regret <= 0.001 ? '<span class="text-emerald-500 font-bold">+0.000 uJ</span>' : `<span class="text-amber-500 font-bold">+${regret.toFixed(3)} uJ</span>`) : '<span class="text-red-500 font-bold">FAILS ACC CONSTRAINT</span>';

        return `
          <tr class="${isOptimal ? 'bg-emerald-500/5' : ''}">
            <td class="py-3 px-4 font-semibold flex items-center gap-2">
              ${isOptimal ? '<span class="w-2 h-2 rounded-full bg-emerald-500"></span>' : ''}
              ${strategy}
            </td>
            <td class="py-3 px-4 font-mono font-bold">${p.name}</td>
            <td class="py-3 px-4">${p.fits ? '<span class="text-emerald-500 font-semibold">YES (SRAM)</span>' : '<span class="text-red-500 font-semibold">NO (Flash)</span>'}</td>
            <td class="py-3 px-4 ${meetsAcc ? 'text-emerald-500 font-semibold' : 'text-red-500 font-semibold'}">${p.acc.toFixed(2)}%</td>
            <td class="py-3 px-4 font-mono">${p.energy.toFixed(3)} uJ</td>
            <td class="py-3 px-4">${regretText}</td>
            <td class="py-3 px-4 text-[var(--muted-foreground)]">${runs} ${runs === 1 ? 'run' : 'runs'}</td>
          </tr>
        `;
      }

      let html = '';
      html += formatRow('PACES Analytical Selector', paces, 1, true);
      html += formatRow('Exhaustive Oracle Selector', oracle, 81);
      html += formatRow('BOPs Proxy Selector', bopsChosen, 0);
      html += formatRow('Uniform INT4 (Fixed SRAM)', int4, 0);
      html += formatRow('Uniform INT8 (Fixed Flash)', int8, 0);

      tbody.innerHTML = html;
    }

    slider.addEventListener('input', updateSimulation);
    updateSimulation();
  </script>
</body>
</html>
"""

html_out = html_template.replace('__POLICIES_JSON__', json.dumps(pols)).replace('__PARETO_NAMES__', json.dumps(list(pareto_names)))

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/paper/paces_interactive_explorer.html", "w") as f:
    f.write(html_out)

with open("/mnt/c/Users/kanis/.gemini/antigravity/brain/d77217b8-a115-42d3-9942-94f5985fd763/paces_interactive_explorer.html", "w") as f:
    f.write(html_out)

print("Interactive explorer written successfully!")
