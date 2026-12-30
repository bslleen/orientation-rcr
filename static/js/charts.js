"use strict";
// Graphiques : la configuration est fournie par Flask dans l'attribut data-chart.
Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
Chart.defaults.font.size = 13;
Chart.defaults.color = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim();
Chart.defaults.borderColor = "#e3eaf6";
Chart.defaults.plugins.legend.labels.boxWidth = 14;
Chart.defaults.plugins.legend.labels.boxHeight = 14;
Chart.defaults.scales.radialLinear.pointLabels.font = { size: 13 };
if (matchMedia("(prefers-reduced-motion: reduce)").matches) Chart.defaults.animation = false;

function drawChart(canvas) {
  if (canvas.dataset.drawn || !canvas.offsetParent) return;   // onglet masqué : dessiné plus tard
  const config = JSON.parse(canvas.dataset.chart);
  config.options = Object.assign({ responsive: true, maintainAspectRatio: false }, config.options);
  if (config.type === "line") {     // légende remplie de la couleur de la courbe
    config.data.datasets.forEach(set => { set.backgroundColor = set.backgroundColor || set.borderColor; });
  }
  if (config.type === "radar" && canvas.parentElement.clientWidth < 480) {   // téléphone : libellés sur plusieurs lignes
    config.options.layout = { padding: { left: 14, right: 14 } };
    config.options.scales.r.pointLabels = { font: { size: 12 }, callback: text => text.replace(/^Intérêt pour (l'|le |la )/, "Intérêt ")
      .replace("Intérêt Génie logiciel", "Intérêt GL").replace("Intérêt Cybersécurité", "Intérêt Cyber").split(" ") };
  }
  const categories = config.type === "bar" && config.options.indexAxis !== "y";
  if (categories && canvas.parentElement.clientWidth < 480) {   // téléphone : noms sur deux lignes, sans rotation
    const scales = Object.assign({}, config.options.scales);
    scales.x = { ticks: { maxRotation: 0, callback(value) { return this.getLabelForValue(value).split(" "); } } };
    config.options.scales = scales;
  }
  new Chart(canvas, config);
  canvas.dataset.drawn = "1";
}
const drawVisible = () => document.querySelectorAll("canvas[data-chart]").forEach(drawChart);
// La police est chargée avant de dessiner : le texte du graphique ne change pas ensuite.
Promise.race([document.fonts.load("13px Inter"), new Promise(done => setTimeout(done, 1500))]).then(drawVisible, drawVisible);
document.addEventListener("shown.bs.tab", drawVisible);

// Confirmation avant suppression.
document.querySelectorAll("form[data-confirm]").forEach(form =>
  form.addEventListener("submit", event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  }));

// Case « Non évaluée » : désactive le champ correspondant.
document.querySelectorAll(".unknown-toggle").forEach(box => {
  const input = document.getElementById(box.dataset.target);
  const sync = () => { input.disabled = box.checked; };
  box.addEventListener("change", sync);
  sync();
});
