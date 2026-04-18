/**
 * DormWise Charts JS
 * Chart.js charts for occupancy and energy forecast
 */

const API_BASE_CHARTS = "http://localhost:5000";

let occupancyChart, energyChart;

const HOURS = Array.from({ length: 24 }, (_, i) => `${String(i).padStart(2, "0")}:00`);

// Rule-based fallback occupancy
function ruleOccupancy(hostelId, hour, isWeekend) {
  const schedules = {
    H1: { cs: 8, ce: 15, ff: 0.10 },
    H2: { cs: 8, ce: 15, ff: 0.25 },
    H3: { cs: 9, ce: 13, ff: 0.65 }
  };
  const { cs, ce, ff } = schedules[hostelId] || schedules.H1;
  let rate;
  if (hour < 6) rate = 0.95;
  else if (hour < cs) rate = 0.70;
  else if (hour < ce) rate = ff + (Math.random() * 0.06 - 0.03);
  else if (hour < 21) rate = 0.80 + (Math.random() * 0.12 - 0.06);
  else rate = 0.90;
  if (isWeekend) rate = Math.min(1, rate + 0.15);
  return Math.max(0, Math.min(1, rate));
}

function generateFallbackData(day) {
  const isWeekend = ["Saturday", "Sunday"].includes(day);
  return {
    H1: HOURS.map((_, h) => ruleOccupancy("H1", h, isWeekend)),
    H2: HOURS.map((_, h) => ruleOccupancy("H2", h, isWeekend)),
    H3: HOURS.map((_, h) => ruleOccupancy("H3", h, isWeekend))
  };
}

async function fetchOccupancyData(day) {
  const results = {};
  for (const hostelId of ["H1", "H2", "H3"]) {
    try {
      const res = await fetch(`${API_BASE_CHARTS}/api/occupancy/${hostelId}?day=${day}`);
      if (!res.ok) throw new Error();
      const data = await res.json();
      results[hostelId] = data.forecast.map(f => f.occupancy_rate);
    } catch {
      results[hostelId] = null;
    }
  }
  const fallback = generateFallbackData(day);
  return {
    H1: results.H1 || fallback.H1,
    H2: results.H2 || fallback.H2,
    H3: results.H3 || fallback.H3
  };
}

const CHART_COLORS = {
  H1: { border: "#3366cc", bg: "rgba(51,102,204,0.15)" },
  H2: { border: "#009944", bg: "rgba(0,153,68,0.15)" },
  H3: { border: "#cc4400", bg: "rgba(204,68,0,0.15)" }
};

function buildOccupancyChart(data) {
  const ctx = document.getElementById("occupancy-chart");
  if (!ctx) return;

  if (occupancyChart) occupancyChart.destroy();

  occupancyChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: HOURS,
      datasets: ["H1", "H2", "H3"].map(id => ({
        label: `${id} Occupancy`,
        data: data[id],
        borderColor: CHART_COLORS[id].border,
        backgroundColor: CHART_COLORS[id].bg,
        borderWidth: 2,
        pointRadius: 2,
        tension: 0.4,
        fill: true
      }))
    },
    options: {
      responsive: true,
      plugins: {
        legend: { labels: { font: { family: "Verdana", size: 10 }, color: "#334466" } },
        tooltip: {
          callbacks: {
            label: ctx => `${ctx.dataset.label}: ${(ctx.parsed.y * 100).toFixed(0)}% occupied`
          }
        }
      },
      scales: {
        x: {
          ticks: { font: { size: 9 }, color: "#6677aa", maxRotation: 45 },
          grid: { color: "rgba(100,130,200,0.15)" }
        },
        y: {
          min: 0, max: 1,
          ticks: {
            font: { size: 9 }, color: "#6677aa",
            callback: v => `${(v * 100).toFixed(0)}%`
          },
          grid: { color: "rgba(100,130,200,0.15)" }
        }
      }
    }
  });
}

function buildEnergyChart(data) {
  const ctx = document.getElementById("energy-chart");
  if (!ctx) return;

  if (energyChart) energyChart.destroy();

  const FAN_COUNTS = { H1: 100, H2: 100, H3: 130 };
  const FAN_WATTS = 0.075; // kW per fan

  // Aggregate campus-wide per hour
  const totalKwh = HOURS.map((_, h) =>
    ["H1", "H2", "H3"].reduce((acc, id) => acc + (data[id][h] * FAN_COUNTS[id] * FAN_WATTS), 0)
  );
  const wastedKwh = HOURS.map((_, h) =>
    ["H1", "H2", "H3"].reduce((acc, id) => acc + ((1 - data[id][h]) * FAN_COUNTS[id] * FAN_WATTS), 0)
  );

  energyChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: HOURS,
      datasets: [
        {
          label: "Energy Used (kWh)",
          data: totalKwh.map(v => +v.toFixed(3)),
          backgroundColor: "rgba(51,102,204,0.7)",
          borderColor: "#3366cc",
          borderWidth: 1
        },
        {
          label: "Energy Wasted (kWh)",
          data: wastedKwh.map(v => +v.toFixed(3)),
          backgroundColor: "rgba(204,68,0,0.6)",
          borderColor: "#cc4400",
          borderWidth: 1
        }
      ]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { labels: { font: { family: "Verdana", size: 10 }, color: "#334466" } }
      },
      scales: {
        x: {
          ticks: { font: { size: 9 }, color: "#6677aa", maxRotation: 45 },
          grid: { color: "rgba(100,130,200,0.1)" },
          stacked: false
        },
        y: {
          ticks: { font: { size: 9 }, color: "#6677aa", callback: v => v.toFixed(1) + " kWh" },
          grid: { color: "rgba(100,130,200,0.15)" }
        }
      }
    }
  });
}

async function updateChart() {
  const day = document.getElementById("day-select")?.value || "Monday";
  const titleEl = document.querySelector(".chart-title");
  if (titleEl) titleEl.textContent = `Hourly Occupancy Rate — All Hostels (${day})`;

  const data = await fetchOccupancyData(day);
  buildOccupancyChart(data);
  buildEnergyChart(data);
}

document.addEventListener("DOMContentLoaded", () => {
  setTimeout(updateChart, 300);
  document.getElementById("day-select")?.addEventListener("change", updateChart);
});
