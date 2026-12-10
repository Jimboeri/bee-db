// Honey extracted each season, on the honey report.
// Reads the bars written by {{ chart|json_script:"honey-data" }}:
// [{label: "2025/26", kg: 93.5}, ...] oldest first.
(function () {
  "use strict";

  function draw() {
    var canvas = document.getElementById("honey_canvas");
    var dataEl = document.getElementById("honey-data");
    if (!canvas || !dataEl || typeof Chart === "undefined") {
      return;
    }
    var bars = JSON.parse(dataEl.textContent);
    var ink = "#8a5a00"; // dark amber: the one series
    var muted = "#6c757d"; // axis text
    var grid = "rgba(0, 0, 0, 0.08)";

    new Chart(canvas, {
      type: "bar",
      data: {
        labels: bars.map(function (b) {
          return b.label;
        }),
        datasets: [
          {
            label: "Honey",
            data: bars.map(function (b) {
              return b.kg;
            }),
            backgroundColor: ink,
            hoverBackgroundColor: "#6b4600",
            borderRadius: { topLeft: 4, topRight: 4 },
            borderSkipped: "bottom",
            maxBarThickness: 48,
          },
        ],
      },
      options: {
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            displayColors: false,
            callbacks: {
              title: function (items) {
                return "Season " + items[0].label;
              },
              label: function (item) {
                return item.raw + " kg";
              },
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            border: { color: muted },
            ticks: { color: muted },
          },
          y: {
            beginAtZero: true,
            grid: { color: grid },
            border: { display: false },
            ticks: {
              color: muted,
              callback: function (v) {
                return v + " kg";
              },
            },
          },
        },
      },
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", draw);
  } else {
    draw();
  }
})();
