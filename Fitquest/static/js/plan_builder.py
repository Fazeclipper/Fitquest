(() => {
  const search = document.getElementById("lib-search");
  const muscle = document.getElementById("lib-muscle");
  const equip = document.getElementById("lib-equip");
  const items = [...document.querySelectorAll(".lib-item")];
  const empty = document.getElementById("lib-empty");
  if (!search) return;

  function apply() {
    const q = search.value.trim().toLowerCase();
    let shown = 0;
    items.forEach((el) => {
      const ok =
        (!q || el.dataset.name.includes(q)) &&
        (!muscle.value || el.dataset.muscle === muscle.value) &&
        (!equip.value || el.dataset.equip === equip.value);
      el.classList.toggle("hidden", !ok);
      if (ok) shown++;
    });
    empty.classList.toggle("hidden", shown > 0);
  }

  [search, muscle, equip].forEach((el) => el.addEventListener("input", apply));

  // Remember where the library was scrolled, so adding an exercise
  // (which reloads the page) doesn't jump back to the top.
  const list = document.getElementById("lib-list");
  try {
    const saved = sessionStorage.getItem("libScroll");
    if (saved) list.scrollTop = +saved;
    list.addEventListener("scroll", () => sessionStorage.setItem("libScroll", list.scrollTop));
  } catch (e) { /* storage not available — that's fine */ }

  // If reps AND time are both filled, the time wins (server rule).
  // Clear the other box automatically so the trainer can see that.
  document.querySelectorAll(".item-form").forEach((form) => {
    const reps = form.elements.reps, secs = form.elements.duration_seconds;
    reps.addEventListener("input", () => { if (reps.value) secs.value = ""; });
    secs.addEventListener("input", () => { if (secs.value) reps.value = ""; });
  });
})();
