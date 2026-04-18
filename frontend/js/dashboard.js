/**
 * DormWise Dashboard JS
 * Handles API calls, tab switching, hotspot tables, cluster display
 */

const API_BASE = "http://localhost:5000";

// ── Live clock ──────────────────────────────────────────────────────────────

function updateClock() {
  const el = document.getElementById("live-time");
  if (!el) return;
  const now = new Date();
  el.textContent = now.toLocaleTimeString("en-IN", { hour12: false }) +
    " — " + now.toLocaleDateString("en-IN", { weekday: "long", day: "2-digit", month: "short", year: "numeric" });
}
setInterval(updateClock, 1000);
updateClock();


// ── Tab switching ────────────────────────────────────────────────────────────

function showTab(tabId, clickedEl) {
  const parent = clickedEl.closest(".panel-body") || clickedEl.parentElement.parentElement;
  parent.querySelectorAll(".tab-content").forEach(t => t.classList.remove("active"));
  parent.querySelectorAll(".tab-item").forEach(t => t.classList.remove("active"));
  const target = document.getElementById(tabId);
  if (target) target.classList.add("active");
  clickedEl.classList.add("active");
}


// ── Hotspot table loader ─────────────────────────────────────────────────────

const PRIORITY_BADGE = {
  "PRIORITY": "badge-red",
  "HIGH": "badge-orange",
  "MEDIUM": "badge-yellow",
  "LOW": "badge-green"
};

function renderHotspotRows(rows, tbodyId) {
  const tbody = document.getElementById(tbodyId);
  if (!tbody) return;
  if (!rows || rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; color:#aa4400; padding:10px;">
      No data — make sure the Flask API is running (python run.py)</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map((h, i) => {
    const priority = h.recommendation.split(":")[0].trim();
    const badgeClass = PRIORITY_BADGE[priority] || "badge-blue";
    return `
      <tr>
        <td>${i + 1}</td>
        <td><b>${h.room_id}</b></td>
        <td>${h.floor}</td>
        <td><b>${(h.composite_score * 100).toFixed(1)}%</b></td>
        <td>${(h.betweenness * 100).toFixed(1)}%</td>
        <td>${(h.degree * 100).toFixed(1)}%</td>
        <td>${(h.closeness * 100).toFixed(1)}%</td>
        <td>${h.base_temp}°C</td>
        <td><span class="badge ${badgeClass}">${priority}</span></td>
        <td style="font-size:9px; color:#334466;">${h.recommendation.split(":").slice(1).join(":").trim()}</td>
      </tr>`;
  }).join("");
}

async function loadHotspots(hostelId, tbodyId) {
  try {
    const res = await fetch(`${API_BASE}/api/centrality/${hostelId}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderHotspotRows(data.top_hotspots || [], tbodyId);
  } catch (e) {
    const tbody = document.getElementById(tbodyId);
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding:10px;">
        <span class="badge badge-orange">API OFFLINE</span>
        Using demo data &mdash; run <code>python run.py</code> to enable live data.</td></tr>`;
    }
    // Load fallback demo data
    renderHotspotRows(generateDemoHotspots(hostelId), tbodyId);
  }
}

function generateDemoHotspots(hostelId) {
  const floors = hostelId === "H3" ? 4 : 1;
  const recs = ["PRIORITY: Install additional ventilation", "HIGH: Schedule frequent fan checks",
    "MEDIUM: Monitor temperature", "LOW: Standard monitoring sufficient"];
  return Array.from({ length: 8 }, (_, i) => ({
    room_id: `${hostelId}-F${Math.floor(i / 3) % floors}-R${String(i * 7 + 1).padStart(3, "0")}`,
    floor: Math.floor(i / 3) % floors,
    composite_score: 0.85 - i * 0.08,
    betweenness: 0.75 - i * 0.07,
    degree: 0.6 - i * 0.05,
    closeness: 0.65 - i * 0.06,
    base_temp: 31.5 - i * 0.4,
    recommendation: recs[Math.min(i, 3)]
  }));
}


// ── Cluster display ───────────────────────────────────────────────────────────

const STRATEGY_BADGE = {
  "MAX_VENTILATION": "badge-red",
  "HIGH_VENTILATION": "badge-orange",
  "MODERATE": "badge-yellow",
  "LOW": "badge-green"
};

function renderClusters(allData) {
  const container = document.getElementById("cluster-display");
  if (!container) return;

  let html = `<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:10px;">`;

  for (const [hostelId, data] of Object.entries(allData)) {
    if (!data || !data.cluster_stats) continue;
    html += `
      <div>
        <div style="font-weight:bold; font-family: var(--font-title); color:#002266;
          background:linear-gradient(90deg,#dde8ff,#c8d8f0); padding:5px 8px;
          border:1px solid #8899cc; border-radius:3px 3px 0 0; font-size:11px;">
          ${hostelId} — ${data.n_clusters} Thermal Zones
        </div>
        <table class="data-table" style="font-size:10px;">
          <thead><tr>
            <th>Zone</th><th>Rooms</th><th>Avg°C</th><th>Efficiency</th><th>Strategy</th>
          </tr></thead>
          <tbody>
            ${(data.cluster_stats || []).map(z => {
              const stratKey = z.regulation_strategy.split(":")[0];
              const badgeClass = STRATEGY_BADGE[stratKey] || "badge-blue";
              return `<tr>
                <td><b>${z.zone_id}</b></td>
                <td>${z.room_count}</td>
                <td>${z.avg_temp}°C</td>
                <td>
                  <div class="progress-bar-wrap" style="height:10px;">
                    <div class="progress-bar-fill ${z.cluster_efficiency > 0.7 ? 'green' : z.cluster_efficiency > 0.4 ? '' : 'red'}"
                         style="width:${z.cluster_efficiency * 100}%"></div>
                  </div>
                  <span style="font-size:9px;">${(z.cluster_efficiency * 100).toFixed(0)}%</span>
                </td>
                <td><span class="badge ${badgeClass}" style="font-size:8px;">${stratKey}</span></td>
              </tr>`;
            }).join("")}
          </tbody>
        </table>
      </div>`;
  }
  html += `</div>`;
  container.innerHTML = html;
}

async function loadAllClusters() {
  const allData = {};
  for (const hostelId of ["H1", "H2", "H3"]) {
    try {
      const res = await fetch(`${API_BASE}/api/clusters/${hostelId}`);
      if (res.ok) allData[hostelId] = await res.json();
      else throw new Error();
    } catch {
      allData[hostelId] = generateDemoClusters(hostelId);
    }
  }
  renderClusters(allData);
}

function generateDemoClusters(hostelId) {
  const n = hostelId === "H3" ? 4 : 3;
  const strategies = ["MAX_VENTILATION: Run all fans", "HIGH_VENTILATION: Run fans 80%",
    "MODERATE: Fan scheduling", "LOW: Natural ventilation"];
  return {
    hostel: hostelId,
    n_clusters: n,
    cluster_stats: Array.from({ length: n }, (_, i) => ({
      zone_id: `Zone_${i + 1}`,
      room_count: Math.floor(30 - i * 5),
      avg_temp: 31.5 - i * 0.8,
      max_temp: 33 - i * 0.5,
      min_temp: 28 - i * 0.3,
      cluster_efficiency: 0.45 + i * 0.15,
      total_fans: 40 - i * 8,
      regulation_strategy: strategies[i]
    }))
  };
}


// ── Init ─────────────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
  loadHotspots("H1", "h1-hotspot-rows");
  loadHotspots("H2", "h2-hotspot-rows");
  loadHotspots("H3", "h3-hotspot-rows");
  loadAllClusters();
});
