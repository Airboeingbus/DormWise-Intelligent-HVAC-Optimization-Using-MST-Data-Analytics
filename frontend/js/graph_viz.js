/**
 * DormWise Graph Visualizer
 * D3.js force-directed graph for MST and full hostel graph
 */

const API_BASE_GRAPH = "http://localhost:5000";

let svgEl, simulation, zoomBehavior;
const NODE_COLORS = {
  regular: "#3366cc",
  hotspot: "#cc2200",
  common: "#006622",
  corner: "#cc7700"
};

function generateDemoGraphData(hostelId) {
  const nodeCount = hostelId === "H3" ? 40 : 25;
  const floors = hostelId === "H3" ? 4 : 1;
  const nodes = Array.from({ length: nodeCount }, (_, i) => ({
    id: `${hostelId}-F${i % floors}-R${String(i + 1).padStart(3, "0")}`,
    floor: i % floors,
    base_temp: 27 + Math.random() * 6,
    thermal_load: 20 + Math.random() * 15,
    fans: 3,
    is_corner: i === 0 || i === nodeCount - 1,
    hostel: hostelId
  }));

  const edges = [];
  for (let i = 0; i < nodeCount - 1; i++) {
    edges.push({
      source: nodes[i].id,
      target: nodes[i + 1].id,
      weight: 0.5 + Math.random() * 2,
      isMST: i % 3 !== 0
    });
    if (i > 3 && Math.random() > 0.7) {
      edges.push({
        source: nodes[i].id,
        target: nodes[i - 3].id,
        weight: 1 + Math.random() * 3,
        isMST: false
      });
    }
  }
  return { nodes, edges, stats: { nodes: nodeCount, edges: edges.length } };
}

async function fetchGraphData(hostelId, mstOnly) {
  const endpoint = mstOnly
    ? `${API_BASE_GRAPH}/api/mst/${hostelId}`
    : `${API_BASE_GRAPH}/api/graph/${hostelId}`;
  try {
    const res = await fetch(endpoint);
    if (!res.ok) throw new Error();
    const raw = await res.json();

    let nodes, edges;
    if (mstOnly) {
      nodes = raw.mst_nodes || [];
      edges = (raw.mst_edges || []).map(e => ({ ...e, isMST: true }));
    } else {
      const mstRes = await fetch(`${API_BASE_GRAPH}/api/mst/${hostelId}`);
      const mstData = mstRes.ok ? await mstRes.json() : { mst_edges: [] };
      const mstSet = new Set((mstData.mst_edges || []).map(e => `${e.source}-${e.target}`));

      nodes = raw.nodes || [];
      edges = (raw.edges || []).map(e => ({
        ...e,
        isMST: mstSet.has(`${e.source}-${e.target}`) || mstSet.has(`${e.target}-${e.source}`)
      }));
    }
    return { nodes, edges };
  } catch {
    return generateDemoGraphData(hostelId);
  }
}

async function renderGraph() {
  const hostelId = document.getElementById("hostel-select")?.value || "H1";
  const mstOnly = document.getElementById("show-mst")?.checked ?? true;

  const container = document.getElementById("graph-container");
  if (!container) return;

  container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#334466;font-size:11px;">
    <span class="loading-spinner"></span>&nbsp; Building graph for ${hostelId}...
  </div>`;

  const { nodes, edges } = await fetchGraphData(hostelId, mstOnly);
  drawForceGraph(nodes, edges, container);
}

function drawForceGraph(nodes, edges, container) {
  container.innerHTML = "";
  const W = container.clientWidth || 740;
  const H = container.clientHeight || 400;

  svgEl = d3.select(container).append("svg")
    .attr("width", W).attr("height", H)
    .style("background", "linear-gradient(180deg,#f0f5ff,#e0e8f8)");

  const g = svgEl.append("g");

  zoomBehavior = d3.zoom()
    .scaleExtent([0.3, 3])
    .on("zoom", event => g.attr("transform", event.transform));
  svgEl.call(zoomBehavior);

  // Tooltip
  const tooltip = d3.select(container).append("div").attr("class", "tooltip")
    .style("display", "none");

  // Build link map for force
  const nodeMap = {};
  nodes.forEach(n => nodeMap[n.id] = n);
  const links = edges
    .filter(e => nodeMap[e.source] && nodeMap[e.target])
    .map(e => ({ ...e, source: e.source, target: e.target }));

  // Simulation
  simulation = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(links).id(d => d.id).distance(d => 30 + d.weight * 10))
    .force("charge", d3.forceManyBody().strength(-80))
    .force("center", d3.forceCenter(W / 2, H / 2))
    .force("collision", d3.forceCollide(12));

  // Draw edges
  const link = g.append("g").selectAll("line")
    .data(links).join("line")
    .attr("class", d => `graph-link${d.isMST ? " mst-edge" : ""}`)
    .attr("stroke", d => d.isMST ? "#ff6600" : "#8899cc")
    .attr("stroke-width", d => d.isMST ? 2.5 : 1)
    .attr("stroke-opacity", d => d.isMST ? 0.9 : 0.4);

  // Draw nodes
  const node = g.append("g").selectAll("g")
    .data(nodes).join("g")
    .attr("class", "graph-node")
    .call(d3.drag()
      .on("start", (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x; d.fy = d.y;
      })
      .on("drag", (event, d) => { d.fx = event.x; d.fy = event.y; })
      .on("end", (event, d) => {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null; d.fy = null;
      })
    );

  node.append("circle")
    .attr("r", d => {
      if (d.id && d.id.includes("STUDY")) return 8;
      if (d.id && d.id.includes("MESS")) return 10;
      return d.is_corner ? 7 : 5;
    })
    .attr("fill", d => {
      if (d.id && (d.id.includes("STUDY") || d.id.includes("MESS"))) return NODE_COLORS.common;
      if (d.is_corner) return NODE_COLORS.corner;
      const temp = d.base_temp || 28;
      if (temp > 31) return NODE_COLORS.hotspot;
      return NODE_COLORS.regular;
    })
    .attr("stroke", "white")
    .attr("stroke-width", 1.5)
    .on("mouseover", (event, d) => {
      tooltip.style("display", "block")
        .html(`<b>${d.id}</b><br/>
          Floor: ${d.floor ?? "—"}<br/>
          Temp: ${d.base_temp ? d.base_temp.toFixed(1) + "°C" : "—"}<br/>
          Thermal Load: ${d.thermal_load ? d.thermal_load.toFixed(1) : "—"}<br/>
          Fans: ${d.fans ?? "—"}`);
    })
    .on("mousemove", event => {
      tooltip.style("left", (event.offsetX + 10) + "px")
        .style("top", (event.offsetY - 20) + "px");
    })
    .on("mouseout", () => tooltip.style("display", "none"));

  simulation.on("tick", () => {
    link
      .attr("x1", d => d.source.x).attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
    node.attr("transform", d => `translate(${d.x},${d.y})`);
  });
}

function zoomIn() {
  if (svgEl && zoomBehavior)
    svgEl.transition().duration(300).call(zoomBehavior.scaleBy, 1.4);
}
function zoomOut() {
  if (svgEl && zoomBehavior)
    svgEl.transition().duration(300).call(zoomBehavior.scaleBy, 0.7);
}
function resetZoom() {
  if (svgEl && zoomBehavior)
    svgEl.transition().duration(400).call(zoomBehavior.transform, d3.zoomIdentity);
}

document.addEventListener("DOMContentLoaded", () => {
  setTimeout(renderGraph, 200);
  document.getElementById("hostel-select")?.addEventListener("change", renderGraph);
  document.getElementById("show-mst")?.addEventListener("change", renderGraph);
});
