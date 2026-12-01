(() => {
  "use strict";

  const revealer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("is-in");
        revealer.unobserve(entry.target);
      }
    },
    { threshold: 0.12, rootMargin: "0px 0px -6% 0px" },
  );

  for (const element of document.querySelectorAll("[data-reveal]")) revealer.observe(element);

  const links = new Map(
    [...document.querySelectorAll(".bar__links a")].map((link) => [link.getAttribute("href").slice(1), link]),
  );
  const tracker = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        for (const [id, link] of links) link.classList.toggle("is-current", id === entry.target.id);
      }
    },
    { rootMargin: "-45% 0px -50% 0px" },
  );

  for (const id of links.keys()) {
    const section = document.getElementById(id);
    if (section) tracker.observe(section);
  }
})();
