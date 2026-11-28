(() => {
  const form = document.getElementById("assess-form");
  if (!form) return;
  const out = document.getElementById("live-calc");
  const manualBox = document.getElementById("manual-kcal");
  const ACTIVITY = { sedentary: 1.2, light: 1.375, moderate: 1.55, active: 1.725, very_active: 1.9 };
  const GOAL = { lose_fat: [-0.2, 2.0], build_muscle: [0.1, 1.8], maintain: [0, 1.6] };
  // Last values, so the preview works even if the trainer only types a new weight.
  const last = JSON.parse(form.dataset.last || "{}");

  const num = (name) => parseFloat(form.elements[name].value) || last[name] || null;
  const radio = (name) => (form.querySelector(`input[name="${name}"]:checked`) || {}).value;

  function bmiCategory(b) {
    return b < 18.5 ? "Underweight" : b < 25 ? "Healthy weight" : b < 30 ? "Overweight" : "Obese";
  }

  function update() {
    const manual = radio("calorie_mode") === "manual";
    manualBox.classList.toggle("hidden", !manual);
    const w = num("weight_kg"), h = num("height_cm"), age = num("age");
    const gender = radio("gender"), goal = radio("goal") || "maintain";
    const parts = [];
    if (w && h) {
      const b = Math.round((w / (h / 100) ** 2) * 10) / 10;
      parts.push(`<div><span class="muted small">BMI</span><b>${b}</b><span class="small">${bmiCategory(b)}</span></div>`);
    }
    if (w && h && age && gender) {
      const bmr = Math.round(10 * w + 6.25 * h - 5 * age + (gender === "male" ? 5 : -161));
      const tdeeExact = bmr * ACTIVITY[form.elements.activity.value];
      const tdee = Math.round(tdeeExact);
      const floor = gender === "male" ? 1500 : 1200;
      const target = Math.round(Math.max(floor, tdeeExact * (1 + GOAL[goal][0])) / 10) * 10;
      const protein = Math.round(w * GOAL[goal][1]);
      parts.push(`<div><span class="muted small">BMR</span><b>${bmr}</b><span class="small">kcal at rest</span></div>`);
      parts.push(`<div><span class="muted small">Maintenance</span><b>${tdee}</b><span class="small">kcal/day</span></div>`);
      parts.push(`<div class="hl"><span class="muted small">${manual ? "Calculated (for reference)" : "Recommended"}</span><b>${target}</b><span class="small">kcal/day · ${protein} g protein</span></div>`);
    }
    out.innerHTML = parts.length ? `<div class="calc-grid">${parts.join("")}</div>`
      : "Fill in gender, age, height and weight to see BMI and calories.";
  }

  form.addEventListener("input", update);
  form.addEventListener("change", update);
  update();
})();
