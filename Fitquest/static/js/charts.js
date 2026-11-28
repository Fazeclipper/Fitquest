const FQCharts = {
  colors: { lime: "#c8ff4d", violet: "#8b5cf6", cyan: "#22d3ee", pink: "#f472b6", orange: "#ff9f43" },

  setup() {
    Chart.defaults.color = "#8d95a8";
    Chart.defaults.font.family = "Inter, system-ui, sans-serif";
    Chart.defaults.borderColor = "rgba(255,255,255,0.06)";
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.maintainAspectRatio = false;
  },

  // A line that fades out underneath (gradient fill) looks more modern.
  gradient(ctx, color) {
    const g = ctx.createLinearGradient(0, 0, 0, 280);
    g.addColorStop(0, color + "55");
    g.addColorStop(1, color + "00");
    return g;
  },

  line(label, values, color, axis = "y", fill = true) {
    return {
      label, data: values, borderColor: color, borderWidth: 3, tension: 0.35,
      pointRadius: 4, pointBackgroundColor: color, spanGaps: true, yAxisID: axis,
      fill, backgroundColor: (c) => FQCharts.gradient(c.chart.ctx, color),
    };
  },

  empty(canvas, text) {
    canvas.parentElement.innerHTML = `<div class="empty"><div class="big">📈</div><p>${text}</p></div>`;
  },

  renderAll(data) {
    if (typeof Chart === "undefined") return;   // CDN not loaded (e.g. offline)
    this.setup();
    const c = this.colors;
    const has = (arr) => arr && arr.some((v) => v !== null);

    const w = document.getElementById("chart-weight");
    if (w) {
      if (!has(data.weight) && !has(data.body_fat)) this.empty(w, "No weight data yet.");
      else new Chart(w, {
        type: "line",
        data: { labels: data.dates, datasets: [
          this.line("Weight (kg)", data.weight, c.lime, "y"),
          this.line("Body fat (%)", data.body_fat, c.violet, "y1", false),
        ]},
        options: { interaction: { mode: "index", intersect: false }, scales: {
          y: { position: "left", title: { display: true, text: "kg" } },
          y1: { position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "%" } },
        }},
      });
    }

    const m = document.getElementById("chart-measure");
    if (m) {
      if (!has(data.waist) && !has(data.chest) && !has(data.arm) && !has(data.hips)) this.empty(m, "No body measurements yet.");
      else new Chart(m, {
        type: "line",
        data: { labels: data.dates, datasets: [
          this.line("Waist", data.waist, c.cyan, "y", false),
          this.line("Chest", data.chest, c.pink, "y", false),
          this.line("Hips", data.hips, c.orange, "y", false),
          this.line("Arm", data.arm, c.lime, "y", false),
        ]},
        options: { interaction: { mode: "index", intersect: false } },
      });
    }

    const comp = document.getElementById("chart-comp");
    if (comp) {
      if (!has(data.muscle) && !has(data.water)) this.empty(comp, "No muscle or water data yet.");
      else new Chart(comp, {
        type: "line",
        data: { labels: data.dates, datasets: [
          this.line("Muscle mass (kg)", data.muscle, c.violet, "y"),
          this.line("Body water (%)", data.water, c.cyan, "y1", false),
        ]},
        options: { interaction: { mode: "index", intersect: false }, scales: {
          y: { position: "left", title: { display: true, text: "kg" } },
          y1: { position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "%" } },
        }},
      });
    }

    const v = document.getElementById("chart-volume");
    if (v) {
      if (!data.session_dates.length) this.empty(v, "No workouts yet.");
      else new Chart(v, {
        data: { labels: data.session_dates, datasets: [
          { type: "bar", label: "Reps", data: data.session_reps, backgroundColor: c.violet + "aa", borderRadius: 8, yAxisID: "y" },
          { ...this.line("Volume (kg)", data.session_volume, c.lime, "y1", false), type: "line" },
        ]},
        options: { interaction: { mode: "index", intersect: false }, scales: {
          y: { position: "left", title: { display: true, text: "reps" } },
          y1: { position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "kg moved" } },
        }},
      });
    }
  },
};
