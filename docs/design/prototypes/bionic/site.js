// Progressive enhancement only: every page reads completely without this file.
{
  const root = document.documentElement;

  // Reading theme: a per-reader preference, kept in localStorage when allowed.
  const toggle = document.querySelector("[data-theme-toggle]");
  if (toggle) {
    let saved = null;
    try { saved = localStorage.getItem("bwl-reading-theme"); } catch (e) {}
    const isPrototypeFixed = /essay-(dark|light)\.html$/.test(location.pathname);
    if (saved && !isPrototypeFixed) root.dataset.theme = saved;
    const sync = () => toggle.setAttribute("aria-pressed", String(root.dataset.theme === "light"));
    sync();
    toggle.addEventListener("click", () => {
      root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
      sync();
      try { localStorage.setItem("bwl-reading-theme", root.dataset.theme); } catch (e) {}
    });
  }

  // Catalogue filter: buttons with aria-pressed, result count announced politely.
  const filters = document.querySelectorAll(".filters button");
  const status = document.getElementById("filter-status");
  filters.forEach((btn) => btn.addEventListener("click", () => {
    const kind = btn.dataset.kind;
    filters.forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
    let shown = 0;
    document.querySelectorAll(".cat-item").forEach((li) => {
      const on = kind === "all" || li.dataset.kind === kind;
      li.hidden = !on;
      if (on) shown += 1;
    });
    if (status) status.textContent = `${shown} ${shown === 1 ? "work" : "works"} shown`;
  }));

  // Ideas map: tracing a concept lights its real edges and works, in the map
  // and in the index, on hover and on keyboard focus alike.
  const map = document.querySelector(".map svg");
  if (map) {
    const trace = (slug) => {
      map.classList.toggle("tracing", Boolean(slug));
      const works = new Set();
      map.querySelectorAll(".edges line").forEach((l) => {
        const on = l.dataset.concept === slug;
        l.classList.toggle("on", on);
        if (on) works.add(l.dataset.work);
      });
      map.querySelectorAll(".node").forEach((n) => {
        n.classList.toggle("on", n.dataset.concept === slug || works.has(n.dataset.work));
      });
      document.querySelectorAll(".idx-item").forEach((i) => i.classList.toggle("on", i.dataset.concept === slug));
    };
    document.querySelectorAll("[data-concept]").forEach((el) => {
      if (el.tagName === "line") return;
      ["mouseenter", "focusin"].forEach((ev) => el.addEventListener(ev, () => trace(el.dataset.concept)));
      ["mouseleave", "focusout"].forEach((ev) => el.addEventListener(ev, () => trace(null)));
    });
  }
}
