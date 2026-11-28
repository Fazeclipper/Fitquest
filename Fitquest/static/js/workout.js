(() => {
  const W = window.WORKOUT;                 // data from Python (client.workout)
  const $ = (id) => document.getElementById(id);
  const exercises = W.exercises;
  const totalSets = exercises.reduce((n, e) => n + e.sets, 0);
  const RING = 603.2;                       // circumference of the big timer circles (2πr, r = 96)

  // ---------- The state ----------
  const state = {
    i: 0,              // which exercise (index)
    set: 1,            // which set of that exercise
    results: [],       // sets the client finished — sent to the server at the end
    combo: 0,          // sets in a row without skipping
    xp: 0,             // XP shown in the HUD (estimate)
    startedAt: null,
    reps: 0,
    sound: true,
  };
  let clockTimer = null, animTimer = null, restTimer = null, workTimer = null, wakeLock = null;

  // ---------- Helpers ----------
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const show = (id) => {
    ["screen-intro", "screen-exercise", "screen-finish", "screen-results"].forEach((s) => $(s).classList.toggle("hidden", s !== id));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const current = () => exercises[state.i];
  const elapsed = () => (state.startedAt ? Math.round((Date.now() - state.startedAt) / 1000) : 0);

  // Short "beep" using the Web Audio API (no sound files needed).
  let audio = null;
  function beep(freq = 880, ms = 150) {
    if (!state.sound) return;
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      const osc = audio.createOscillator(), gain = audio.createGain();
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.15, audio.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + ms / 1000);
      osc.connect(gain).connect(audio.destination);
      osc.start(); osc.stop(audio.currentTime + ms / 1000);
    } catch (e) { /* audio not supported */ }
  }

  // "+10 XP" floating up from where you tapped.
  function popXP(text, x, y) {
    const el = document.createElement("div");
    el.className = "xp-pop";
    el.textContent = text;
    el.style.left = (x - 30) + "px";
    el.style.top = (y - 40) + "px";
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 1200);
  }

  // Keep the phone screen awake during the workout (supported in most modern browsers).
  async function keepAwake() {
    try { wakeLock = await navigator.wakeLock?.request("screen"); } catch (e) { /* not allowed — fine */ }
  }

  // Warn before leaving the page in the middle of a workout.
  const leaveWarning = (e) => { e.preventDefault(); e.returnValue = ""; };

  // ---------- HUD (heads-up display) ----------
  function updateHud() {
    const done = state.results.length;
    $("prog").style.width = (100 * (state.setsHandled || 0) / totalSets) + "%";
    $("hud-xp").textContent = state.xp;
    $("hud-count").textContent = `${done}/${totalSets} sets`;
    $("hud-combo").classList.toggle("hidden", state.combo < 2);
    $("hud-combo-n").textContent = state.combo;
  }

  // ---------- Animation: swap the two photos ----------
  function startAnimation(ex) {
    clearInterval(animTimer);
    const box = $("anim"), a = $("img-a"), b = $("img-b"), fb = $("anim-fallback");
    box.classList.remove("flip");
    fb.classList.add("hidden");
    a.classList.remove("hidden"); b.classList.remove("hidden");
    a.onerror = () => { a.classList.add("hidden"); b.classList.add("hidden"); fb.classList.remove("hidden"); clearInterval(animTimer); };
    b.onerror = () => { b.classList.add("hidden"); clearInterval(animTimer); };
    a.src = ex.imageA || W.placeholder;
    b.src = ex.imageB || ex.imageA || W.placeholder;
    a.alt = ex.name + " – start position";
    b.alt = ex.name + " – end position";
    if (ex.imageB && ex.imageB !== ex.imageA) {
      animTimer = setInterval(() => box.classList.toggle("flip"), 900);
    }
  }

  // ---------- Show the current exercise + set ----------
  function showExercise() {
    const ex = current();
    show("screen-exercise");
    startAnimation(ex);

    $("ex-name").textContent = ex.name;
    $("ex-muscle").textContent = ex.muscle;
    $("ex-pos").textContent = `Exercise ${state.i + 1} of ${exercises.length} · Set ${state.set} of ${ex.sets}`;
    $("ex-instr").textContent = ex.instructions || "Move with control and keep good form.";
    $("coach-note").classList.toggle("hidden", !ex.notes);
    $("coach-text").textContent = ex.notes || "";

    // One dot per set: done / current / to do
    const dots = $("set-dots");
    dots.innerHTML = "";
    for (let s = 1; s <= ex.sets; s++) {
      const d = document.createElement("div");
      d.className = "set-dot" + (s < state.set ? " done" : s === state.set ? " current" : "");
      d.textContent = s < state.set ? "✓" : s;
      dots.appendChild(d);
    }

    // Weight box: only for exercises that use equipment or have a target weight.
    const usesWeight = ex.weight !== null || !["body only", "other"].includes(ex.equipment);
    $("weight-field").classList.toggle("hidden", !usesWeight);
    const last = [...state.results].reverse().find((r) => r.plan_item_id === ex.planItemId);
    $("weight").value = last && last.weight_kg !== null ? last.weight_kg : (ex.weight ?? "");

    // Reps mode or timed mode?
    const timed = !!ex.seconds;
    $("mode-reps").classList.toggle("hidden", timed);
    $("mode-time").classList.toggle("hidden", !timed);
    if (timed) {
      resetWorkTimer(ex.seconds);
    } else {
      state.reps = ex.reps;
      $("rep-count").textContent = state.reps;
      $("rep-target").textContent = ex.reps;
    }
    updateHud();
  }

  // ---------- Timed sets (planks etc.) ----------
  let workLeft = 0, workRunning = false;
  function resetWorkTimer(seconds) {
    clearInterval(workTimer);
    workLeft = seconds; workRunning = false;
    $("work-time").textContent = fmt(workLeft);
    $("work-ring").style.strokeDashoffset = 0;
    $("btn-timer").textContent = "▶ Start timer";
  }
  function toggleWorkTimer() {
    const total = current().seconds;
    if (workRunning) {
      clearInterval(workTimer); workRunning = false;
      $("btn-timer").textContent = "▶ Resume";
      return;
    }
    workRunning = true;
    $("btn-timer").textContent = "⏸ Pause";
    beep(660);
    workTimer = setInterval(() => {
      workLeft--;
      $("work-time").textContent = fmt(Math.max(workLeft, 0));
      $("work-ring").style.strokeDashoffset = RING * (1 - workLeft / total);
      if (workLeft <= 3 && workLeft > 0) beep(520, 80);
      if (workLeft <= 0) {
        clearInterval(workTimer); workRunning = false;
        beep(990, 300);
        const r = $("btn-done").getBoundingClientRect();
        completeSet(false, r.left + r.width / 2, r.top);
      }
    }, 1000);
  }

  // ---------- Finishing (or skipping) a set ----------
  function completeSet(skipped, x, y) {
    const ex = current();
    clearInterval(workTimer); workRunning = false;
    state.setsHandled = (state.setsHandled || 0) + 1;

    if (!skipped) {
      const weight = parseFloat($("weight").value);
      state.results.push({
        plan_item_id: ex.planItemId,
        set_number: state.set,
        reps_done: ex.seconds ? null : state.reps,
        // Timer never started? Count the full time. Stopped early? Count what was done.
        seconds_done: ex.seconds ? (workLeft >= ex.seconds ? ex.seconds : Math.max(1, ex.seconds - Math.max(workLeft, 0))) : null,
        weight_kg: Number.isFinite(weight) ? weight : null,
      });
      state.combo++;
      state.xp += W.xpPerSet;
      popXP(`+${W.xpPerSet} XP`, x ?? innerWidth / 2, y ?? innerHeight / 2);
      if (state.combo >= 3 && state.combo % 3 === 0) {
        setTimeout(() => popXP(`🔥 ${state.combo} in a row!`, (x ?? innerWidth / 2), (y ?? innerHeight / 2) - 50), 250);
      }
      beep(880);
    } else {
      state.combo = 0;
    }
    updateHud();

    // Where next?
    const lastSet = state.set >= ex.sets;
    const lastExercise = state.i >= exercises.length - 1;
    if (lastSet && lastExercise) return finish();

    let nextLabel, nextEx;
    if (!lastSet) {
      state.set++;
      nextEx = ex;
      nextLabel = `Next: ${ex.name} — set ${state.set} of ${ex.sets}`;
    } else {
      state.i++; state.set = 1;
      nextEx = current();
      nextLabel = `Up next: ${nextEx.name}`;
    }
    if (skipped || ex.rest === 0) showExercise();
    else startRest(ex.rest, nextLabel, nextEx);
  }

  // ---------- Rest between sets ----------
  let restLeft = 0, restTotal = 0;
  function startRest(seconds, label, nextEx) {
    clearInterval(animTimer);
    restLeft = restTotal = seconds;
    $("screen-rest").classList.remove("hidden");
    const nu = $("next-up");
    nu.innerHTML = "";
    const img = document.createElement("img");
    img.src = nextEx.imageA || W.placeholder;
    img.alt = "";
    img.onerror = () => { img.src = W.placeholder; };
    const txt = document.createElement("span");
    txt.textContent = label;
    nu.append(img, txt);
    drawRest();
    clearInterval(restTimer);
    restTimer = setInterval(() => {
      restLeft--;
      drawRest();
      if (restLeft <= 3 && restLeft > 0) beep(520, 80);
      if (restLeft <= 0) endRest();
    }, 1000);
  }
  function drawRest() {
    $("rest-time").textContent = fmt(Math.max(restLeft, 0));
    $("rest-ring").style.strokeDashoffset = RING * (1 - Math.max(restLeft, 0) / restTotal);
  }
  function endRest() {
    clearInterval(restTimer);
    $("screen-rest").classList.add("hidden");
    beep(990, 250);
    showExercise();
  }

  // ---------- End of the workout ----------
  // "All done": the client already trained without the player, so log every
  // set at its target (reps / time / weight) and jump straight to the rating screen.
  function quickAllDone() {
    state.quick = true;
    state.results = [];
    exercises.forEach((ex) => {
      for (let s = 1; s <= ex.sets; s++) {
        state.results.push({
          plan_item_id: ex.planItemId, set_number: s,
          reps_done: ex.seconds ? null : ex.reps,
          seconds_done: ex.seconds ? ex.seconds : null,
          weight_kg: ex.weight,
        });
      }
    });
    state.setsHandled = totalSets;
    finish();
  }

  function finish() {
    clearInterval(animTimer); clearInterval(restTimer); clearInterval(workTimer); clearInterval(clockTimer);
    $("screen-rest").classList.add("hidden");
    state.duration = state.quick ? W.estimatedSeconds : elapsed();
    const all = state.results.length >= totalSets;
    show("screen-finish");
    $("finish-icon").textContent = all ? "🏆" : "💪";
    $("finish-title").textContent = all ? "Workout complete!" : state.results.length ? "Good effort!" : "No sets done this time";
    $("sum-time").textContent = fmt(state.duration);
    $("sum-sets").textContent = `${state.results.length}/${totalSets}`;
    $("sum-reps").textContent = state.results.reduce((n, r) => n + (r.reps_done || 0), 0);
    if (!state.results.length) {
      $("btn-save").textContent = "Back home";
      $("btn-save").onclick = () => { window.removeEventListener("beforeunload", leaveWarning); location.href = W.homeUrl; };
    }
    if (all) FQ.confetti(1800);
  }

  let rating = null;
  $("rating").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    rating = +b.dataset.v;
    $("rating").querySelectorAll("button").forEach((x) => x.classList.toggle("sel", x === b));
  });

  async function save() {
    const btn = $("btn-save");
    btn.disabled = true;
    btn.textContent = "Saving…";
    try {
      const res = await FQ.post(W.saveUrl, {
        day: W.day,
        duration_seconds: state.duration,
        rating,
        comment: $("comment").value,
        sets: state.results,
        quick: !!state.quick,
      });
      window.removeEventListener("beforeunload", leaveWarning);
      try { wakeLock && wakeLock.release(); } catch (e) {}
      showResults(res);
    } catch (err) {
      btn.disabled = false;
      btn.textContent = "Try saving again";
      FQ.toast("Couldn't save — check your connection and try again.", "error");
    }
  }

  function showResults(res) {
    show("screen-results");
    // Count the XP up from 0 — feels rewarding.
    let n = 0;
    const step = Math.max(1, Math.round(res.xp / 40));
    const counter = setInterval(() => {
      n = Math.min(res.xp, n + step);
      $("res-xp").textContent = n;
      if (n >= res.xp) clearInterval(counter);
    }, 30);

    const lv = res.level;
    $("res-level").textContent = `Level ${lv.level} · ${lv.title}`;
    $("res-level-xp").textContent = `${lv.xp_into_level} / ${lv.xp_for_next} XP`;
    setTimeout(() => { $("res-bar").style.width = lv.percent + "%"; }, 300);

    const msgs = [];
    if (res.leveled_up) msgs.push(`🎉 LEVEL UP! You're now level ${lv.level}.`);
    if (res.completed) msgs.push("Every set done — finish bonus earned.");
    else msgs.push(`${res.sets_done} of ${res.total_sets} sets done. Your coach can see your progress.`);
    if (res.streak > 1) msgs.push(`🔥 ${res.streak}-day streak!`);
    $("res-msg").textContent = msgs.join("  ");

    const box = $("res-badges");
    res.new_badges.forEach((b) => {
      const t = document.createElement("div");
      t.className = "badge-tile earned";
      t.innerHTML = `<div class="ico"></div><div class="t"></div><div class="s">New badge!</div>`;
      t.querySelector(".ico").textContent = b.icon;
      t.querySelector(".t").textContent = b.title;
      box.appendChild(t);
    });
    FQ.confetti(res.leveled_up || res.new_badges.length ? 3500 : 2200);
  }

  // ---------- Wire up the buttons ----------
  $("btn-all-done").addEventListener("click", () => {
    if (confirm("Mark every set of this workout as done?")) quickAllDone();
  });
  // Coming from the "All done" button on the home screen / plan page.
  if (new URLSearchParams(location.search).get("quick") === "1") quickAllDone();

  $("btn-start").addEventListener("click", () => {
    state.startedAt = Date.now();
    clockTimer = setInterval(() => { $("hud-time").textContent = fmt(elapsed()); }, 1000);
    window.addEventListener("beforeunload", leaveWarning);
    keepAwake();
    beep(660);
    showExercise();
  });
  $("btn-done").addEventListener("click", (e) => completeSet(false, e.clientX || undefined, e.clientY || undefined));
  $("btn-skip").addEventListener("click", () => completeSet(true));
  $("rep-plus").addEventListener("click", () => { state.reps = Math.min(500, state.reps + 1); $("rep-count").textContent = state.reps; });
  $("rep-minus").addEventListener("click", () => { state.reps = Math.max(0, state.reps - 1); $("rep-count").textContent = state.reps; });
  $("btn-timer").addEventListener("click", toggleWorkTimer);
  $("rest-skip").addEventListener("click", endRest);
  $("rest-add").addEventListener("click", () => { restLeft += 15; restTotal += 15; drawRest(); });
  $("btn-save").addEventListener("click", save);
  $("btn-sound").addEventListener("click", (e) => { state.sound = !state.sound; e.currentTarget.textContent = state.sound ? "🔊" : "🔇"; });
  $("btn-quit").addEventListener("click", () => {
    if (confirm("End the workout now? The sets you've done still count.")) finish();
  });

  // Keyboard: Space = set done (or skip rest)
  document.addEventListener("keydown", (e) => {
    if (e.code !== "Space" || ["INPUT", "TEXTAREA", "BUTTON"].includes(document.activeElement.tagName)) return;
    if (!$("screen-rest").classList.contains("hidden")) { e.preventDefault(); endRest(); }
    else if (!$("screen-exercise").classList.contains("hidden")) { e.preventDefault(); $("btn-done").click(); }
  });
})();
