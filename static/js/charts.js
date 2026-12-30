"use strict";
// Graphiques : la configuration est fournie par Flask dans l'attribut data-chart.
Chart.defaults.font.family = '"Segoe UI", system-ui, sans-serif';
Chart.defaults.color = "#66758f";

function drawChart(canvas) {
  if (canvas.dataset.drawn || !canvas.offsetParent) return;   // onglet masqué : dessiné plus tard
  const config = JSON.parse(canvas.dataset.chart);
  config.options = Object.assign({ responsive: true, maintainAspectRatio: false }, config.options);
  new Chart(canvas, config);
  canvas.dataset.drawn = "1";
}
const drawVisible = () => document.querySelectorAll("canvas[data-chart]").forEach(drawChart);
drawVisible();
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
