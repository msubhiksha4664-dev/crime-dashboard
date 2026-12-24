Chart.defaults.color = "white";
const names = ["State", "District", "Year", "Crime_Type"];
const charts = {};
const el = id => document.getElementById(id);
let total = 0;
function makeChart(id, type, data, area) {
  if (charts[id]) charts[id].destroy();
  Chart.defaults.color = "#17134a";
  Chart.defaults.borderColor = "#e4e0ff";
  charts[id] = new Chart(el(id), {
    type: type,
        options: { aspectRatio: 1.3 },
    data: {
      labels: Object.keys(data),
      datasets: [{
        label: "Cases",
        data: Object.values(data),
        backgroundColor: area ? "rgba(79,70,229,0.2)"
          : ["#0ea5e9", "#9333ea", "#fb7185", "#14b8a6", "#6366f1", "#f59e0b", "#ec4899", "#64748b"],
        borderColor: "#4f46e5",
        fill: !!area
      }]
    }
  });
}

function fill(name, values) {
  el(name).innerHTML = "";
  el(name).add(new Option("All " + name.replace("_", " "), ""));
  values.forEach(v => el(name).add(new Option(v, v)));
}

function showTable(id, items) {
  const table = el(id);
  table.innerHTML = "";
  if (!items.length) return;
  [Object.keys(items[0]), ...items.map(Object.values)].forEach(values => {
    const row = table.insertRow();
    values.forEach(v => row.insertCell().textContent = v);
  });
}

function query() {
  const q = new URLSearchParams();
  names.forEach(n => q.set(n, el(n).value));
  q.set("search", el("search").value);
  return q;
}

function showRate() {
  const people = Number(el("population").value);
  el("rate").textContent = people > 0 ? (total / people * 100000).toFixed(2) : "-";
}

function update() {
  fetch("/api/data?" + query()).then(r => r.json()).then(d => {
    total = d.total;
    ["total", "solved", "pending", "top", "trend"].forEach(k => el(k).textContent = d[k]);
    showRate();
    makeChart("typeChart", "bar", d.types);
    makeChart("yearChart", "line", d.years);
    makeChart("statusChart", "doughnut", d.status);
    makeChart("monthChart", "line", d.months, true);
    makeChart("genderChart", "pie", d.gender);
    makeChart("ageChart", "bar", d.ages);
    makeChart("stateChart", "bar", d.states);
    makeChart("districtChart", "bar", d.districts);
        Chart.defaults.borderColor = "#44539f";
    Chart.defaults.backdropColor = "transparent";
    makeChart("pendingChart", "radar", d.pending_types, true);
    showTable("recordTable", d.records);
  });
}

function loadOptions() {
  fetch("/api/options").then(r => r.json()).then(o => {
    names.forEach(n => fill(n, o[n]));
    update();
  });
}

names.forEach(n => el(n).addEventListener("change", () => {
  if (n !== "State") return update();
  fetch("/api/options?State=" + encodeURIComponent(el("State").value))
    .then(r => r.json())
    .then(o => { fill("District", o.District); update(); });
}));

el("search").addEventListener("change", update);
el("population").addEventListener("input", showRate);
el("reportButton").addEventListener("click", () => location.href = "/report?" + query());

el("uploadButton").addEventListener("click", () => {
  const form = new FormData();
  form.append("file", el("file").files[0]);
  fetch("/upload", { method: "POST", body: form }).then(r => r.json()).then(result => {
    el("message").textContent = result.error || result.message;
    if (result.error) return;
    showTable("preview", result.preview);
    loadOptions();
  });
});

loadOptions();