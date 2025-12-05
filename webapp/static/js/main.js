async function fetchJSON(u, params) {
  if (params) {
    const qs = Object.keys(params).map(k=>encodeURIComponent(k)+"="+encodeURIComponent(params[k])).join("&");
    u = u + "?" + qs;
  }
  const r = await fetch(u);
  return r.ok ? await r.json() : null;
}

document.getElementById("searchBtn").onclick = async () => {
  const q = document.getElementById("searchBox").value;
  const data = await fetchJSON("/api/search", {q: q});
  document.getElementById("searchOut").textContent = JSON.stringify(data, null, 2);
};

document.getElementById("draftBtn").onclick = async () => {
  const rad = document.getElementById("radInput").value;
  const dir = document.getElementById("dirInput").value;
  const data = await fetchJSON("/api/draft", {radiant: rad, dire: dir});
  document.getElementById("draftOut").textContent = JSON.stringify(data, null, 2);
};

document.getElementById("liveBtn").onclick = async () => {
  const tr = document.getElementById("teamR").value;
  const td = document.getElementById("teamD").value;
  const net = document.getElementById("net").value;
  const mc = document.getElementById("mc").value;
  const rad = document.getElementById("radInput").value;
  const dir = document.getElementById("dirInput").value;
  const data = await fetchJSON("/api/live_analysis", {team_r:tr, team_d:td, networth: net, mc: mc, radiant: rad, dire: dir});
  document.getElementById("liveOut").textContent = JSON.stringify(data, null, 2);
};

async function loadTopTeams() {
  const data = await fetchJSON("/api/top_teams");
  if (!data) return;
  const labels = data.slice(0,20).map(x => "T"+x.team_id);
  const vals = data.slice(0,20).map(x => x.score);
  const ctx = document.getElementById("topTeamsChart").getContext("2d");
  new Chart(ctx, {type:'bar', data:{labels:labels, datasets:[{label:'team score', data:vals}]}, options:{}});
}
loadTopTeams();