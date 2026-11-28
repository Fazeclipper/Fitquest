(() => {
  const search = document.getElementById("lib-search");
  if (!search) return;
  const muscle = document.getElementById("lib-muscle");
  const equip = document.getElementById("lib-equip");
  const cat = document.getElementById("lib-cat");
  const mainOnly = document.getElementById("lib-main");
  const chips = [...document.querySelectorAll("#lib-areas .area-chip")];
  const items = [...document.querySelectorAll(".lib-item")];
  const empty = document.getElementById("lib-empty");
  const count = document.getElementById("lib-count");
  const more = document.getElementById("lib-more");
  const PAGE = 60;
  let area = "", limit = PAGE;

  const list = (s) => (s || "").split(",");

  function matches(el) {
    const q = search.value.trim().toLowerCase();
    const d = el.dataset;
    if (q && !d.name.includes(q)) return false;
    if (area && !(mainOnly.checked ? d.area === area : list(d.areas).includes(area))) return false;
    if (muscle.value && !(mainOnly.checked ? d.muscle === muscle.value : list(d.muscles).includes(muscle.value))) return false;
    if (equip.value && d.equip !== equip.value) return false;
    if (cat.value && d.cat !== cat.value) return false;
    return true;
  }

  function apply() {
    let found = 0;
    items.forEach((el) => {
      const ok = matches(el);
      if (ok) found++;
      el.classList.toggle("hidden", !ok || found > limit);
    });
    empty.classList.toggle("hidden", found > 0);
    count.textContent = `${found} exercise${found === 1 ? "" : "s"}` + (found > limit ? ` · showing ${limit}` : "");
    if (more) more.classList.toggle("hidden", found <= limit);
  }

  // Body area chips: choosing an area also narrows the muscle list to that area.
  chips.forEach((chip) => chip.addEventListener("click", () => {
    area = chip.dataset.area;
    chips.forEach((c) => c.classList.toggle("active", c === chip));
    muscle.querySelectorAll("optgroup").forEach((g) => { g.hidden = !!area && g.dataset.area !== area; });
    if (muscle.selectedOptions[0] && muscle.selectedOptions[0].parentElement.hidden) muscle.value = "";
    limit = PAGE;
    apply();
  }));

  [search, muscle, equip, cat, mainOnly].forEach((el) => el.addEventListener("input", () => { limit = PAGE; apply(); }));
  if (more) more.addEventListener("click", () => { limit += PAGE; apply(); });

  // Remember the filters while adding exercises (adding reloads the page).
  const KEY = "libFilters";
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) || "{}");
    search.value = saved.q || "";
    muscle.value = saved.m || "";
    equip.value = saved.e || "";
    cat.value = saved.c || "";
    mainOnly.checked = !!saved.main;
    const chip = chips.find((c) => c.dataset.area === (saved.a || ""));
    if (chip) chip.click(); else apply();
    window.addEventListener("beforeunload", () => sessionStorage.setItem(KEY, JSON.stringify(
      { q: search.value, m: muscle.value, e: equip.value, c: cat.value, a: area, main: mainOnly.checked })));
  } catch (e) { apply(); }

  // Reps OR time: typing in one clears the other, so it's clear which one counts.
  document.querySelectorAll(".item-form").forEach((form) => {
    const reps = form.elements.reps, secs = form.elements.duration_seconds;
    reps.addEventListener("input", () => { if (reps.value) secs.value = ""; });
    secs.addEventListener("input", () => { if (secs.value) reps.value = ""; });
  });
})();
