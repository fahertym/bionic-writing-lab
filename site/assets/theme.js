(() => {
  const root = document.documentElement;
  const key = "bwl-reading-theme";

  try {
    if (localStorage.getItem(key) === "light") root.dataset.theme = "light";
  } catch {
    // A blocked storage setting still allows a theme change for this page.
  }

  document.addEventListener("DOMContentLoaded", () => {
    const control = document.getElementById("reader-theme");
    const update = () => {
      control.setAttribute("aria-pressed", String(root.dataset.theme === "light"));
    };
    control.hidden = false;
    update();
    control.addEventListener("click", () => {
      const theme = root.dataset.theme === "light" ? "dark" : "light";
      root.dataset.theme = theme;
      update();
      try {
        localStorage.setItem(key, theme);
      } catch {
        // The selection remains active until navigation.
      }
    });

    for (const button of document.querySelectorAll("[data-print]")) {
      button.hidden = false;
      button.addEventListener("click", () => window.print());
    }
  });
})();
