// Colony health over time on the colony report.
// Reads the points written by {{ healthPoints|json_script:"health-data" }}:
// [{t: epoch ms, date: "Wed 03/12/25", score: 0-100}, ...] oldest first.
(function () {
  "use strict";

  function draw() {
    var canvas = document.getElementById("health_canvas");
    var dataEl = document.getElementById("health-data");
    if (!canvas || !dataEl || typeof Chart === "undefined") {
      return;
    }
    var points = JSON.parse(dataEl.textContent);
    if (points.length < 2) {
      return;
    }

    var ink = "#8a5a00"; // dark amber: the one series
    var muted = "#6c757d"; // axis text
    var grid = "rgba(0, 0, 0, 0.08)";
    var dayMs = 24 * 60 * 60 * 1000;
    var first = points[0].t;
    var last = points[points.length - 1].t;
    var span = last - first;

    function tickLabel(value) {
      var d = new Date(value);
      // Short spans show day and month; longer ones show month and year.
      var opts = span < 120 * dayMs ? { day: "numeric", month: "short" } : { month: "short", year: "numeric" };
      return d.toLocaleDateString(undefined, opts);
    }

    new Chart(canvas, {
      type: "line",
      data: {
        datasets: [
          {
            label: "Health",
            data: points.map(function (p) {
              return { x: p.t, y: p.score, date: p.date };
            }),
            borderColor: ink,
            backgroundColor: ink,
            borderWidth: 2,
            pointRadius: 4,
            pointHoverRadius: 6,
            pointHitRadius: 12,
            pointBorderColor: "#ffffe0",
            pointBorderWidth: 2,
            tension: 0,
            clip: false, // a 100% dot sits on the top edge
          },
        ],
      },
      options: {
        maintainAspectRatio: false,
        animation: false,
        layout: { padding: { top: 8 } },
        interaction: { mode: "nearest", axis: "x", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            displayColors: false,
            callbacks: {
              title: function (items) {
                return items[0].raw.date;
              },
              label: function (item) {
                return "Health " + item.raw.y + "%";
              },
            },
          },
        },
        scales: {
          x: {
            type: "linear",
            min: first - Math.max(span * 0.02, dayMs),
            max: last + Math.max(span * 0.02, dayMs),
            grid: { display: false },
            border: { color: muted },
            ticks: { color: muted, maxTicksLimit: 8, callback: tickLabel },
          },
          y: {
            min: 0,
            max: 100,
            grid: { color: grid },
            border: { display: false },
            ticks: {
              color: muted,
              stepSize: 25,
              callback: function (v) {
                return v + "%";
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
