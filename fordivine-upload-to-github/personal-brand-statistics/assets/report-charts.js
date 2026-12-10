(() => {
  const figs = document.querySelectorAll("[data-animate]");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce || !("IntersectionObserver" in window)) {
    figs.forEach((fig) => fig.classList.add("is-in"));
  } else {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-in");
        io.unobserve(entry.target);
      });
    }, { threshold: 0.35 });
    figs.forEach((fig) => io.observe(fig));
  }

  const tip = document.querySelector(".fd-tip");
  let openEl = null;
  function place(el) {
    if (!tip) return;
    const text = el.getAttribute("data-tip");
    if (!text) return;
    tip.textContent = text;
    tip.hidden = false;
    const r = el.getBoundingClientRect();
    const tw = tip.offsetWidth;
    const th = tip.offsetHeight;
    let left = r.left + r.width / 2 - tw / 2;
    let top = r.top - th - 8;
    left = Math.max(8, Math.min(left, window.innerWidth - tw - 8));
    if (top < 8) top = Math.min(r.bottom + 8, window.innerHeight - th - 8);
    tip.style.left = left + "px";
    tip.style.top = top + "px";
  }
  function hide() {
    if (!tip) return;
    tip.hidden = true;
    openEl = null;
  }
  document.querySelectorAll("[data-tip]").forEach((el) => {
    el.addEventListener("pointerenter", () => place(el));
    el.addEventListener("focus", () => place(el));
    el.addEventListener("pointerleave", hide);
    el.addEventListener("blur", hide);
    el.addEventListener("click", (event) => {
      event.stopPropagation();
      if (openEl === el) hide();
      else {
        openEl = el;
        place(el);
      }
    });
  });
  document.addEventListener("click", (event) => {
    if (!openEl) return;
    if (event.target.closest && event.target.closest("[data-tip], .fd-tip")) return;
    hide();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") hide();
  });
  window.addEventListener("scroll", () => { if (openEl) place(openEl); }, { passive: true });

  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      const area = button.parentElement.querySelector("textarea");
      const text = area ? area.value : "";
      try {
        await navigator.clipboard.writeText(text);
      } catch (error) {
        if (area) {
          area.select();
          document.execCommand("copy");
        }
      }
      button.textContent = "Copied";
      window.setTimeout(() => { button.textContent = "Copy embed code"; }, 2000);
    });
  });
})();
