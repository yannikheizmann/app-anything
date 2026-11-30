(() => {
  "use strict";

  const SCENES = [
    { id: "title", ms: 4200, menu: "", clock: "" },
    { id: "before", ms: 7600, menu: "Terminal", clock: "" },
    { id: "pack", ms: 5800, menu: "Finder", clock: "" },
    { id: "kuma", ms: 5200, menu: "Uptime Kuma", clock: "9:00", app: "kuma" },
    { id: "excal", ms: 5600, menu: "Excalidraw", clock: "9:15", app: "excal" },
    { id: "vik", ms: 5200, menu: "Vikunja", clock: "11:00", app: "vik" },
    { id: "jup", ms: 5400, menu: "JupyterLab", clock: "14:00", app: "jup" },
    { id: "memos", ms: 6000, menu: "Memos", clock: "16:00", app: "memos" },
    { id: "after", ms: 4800, menu: "Finder", clock: "16:00" },
    { id: "tag", ms: 4800, menu: "", clock: "" },
    { id: "proof", ms: 7400, menu: "", clock: "" },
    { id: "end", ms: 5600, menu: "", clock: "" },
  ];
  const MEMO = "Monday: monitors green, pipeline sketched, sprint planned, churn notebook saved in ~/notebooks.";
  const MEMO_START = 1200;
  const MEMO_CHAR = 38;

  const params = new URLSearchParams(location.search);
  const loop = params.has("loop");
  const stage = document.getElementById("stage");
  const clock = document.getElementById("clock");
  const clockWrap = clock.parentElement;
  const menuApp = document.getElementById("menu-app");
  const typing = document.getElementById("typing");
  const playButton = document.getElementById("play");
  const progress = document.getElementById("progress");
  const scenes = new Map([...document.querySelectorAll(".scene")].map((el) => [el.dataset.id, el]));
  const dockApps = new Map([...document.querySelectorAll(".dock__app")].map((el) => [el.dataset.app, el]));

  if (params.has("clean")) document.body.classList.add("is-clean");

  const bars = SCENES.map((scene, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.style.setProperty("--dur", String(scene.ms));
    button.setAttribute("aria-label", `Scene ${index + 1}: ${scene.id}`);
    button.append(document.createElement("i"));
    button.addEventListener("click", () => go(index));
    progress.append(button);
    return button.firstChild;
  });

  let index = 0;
  let elapsed = 0;
  let playing = true;
  let last = performance.now();

  function fit() {
    const scale = Math.min(innerWidth / 1920, innerHeight / 1080);
    stage.style.setProperty("--scale", String(scale));
  }

  function restartAnimation(element, className) {
    element.classList.remove(className);
    void element.offsetWidth;
    element.classList.add(className);
  }

  function go(next) {
    index = Math.max(0, Math.min(SCENES.length - 1, next));
    elapsed = 0;
    const scene = SCENES[index];
    stage.dataset.scene = scene.id;
    for (const [id, el] of scenes) el.classList.toggle("is-on", id === scene.id);

    const opened = new Set(SCENES.slice(0, index + 1).filter((s) => s.app).map((s) => s.app));
    for (const [app, el] of dockApps) {
      el.classList.toggle("is-running", opened.has(app));
      el.classList.remove("is-launch");
    }
    if (scene.app) restartAnimation(dockApps.get(scene.app), "is-launch");

    menuApp.textContent = scene.menu || "Finder";
    if (clock.textContent !== scene.clock) {
      clock.textContent = scene.clock;
      restartAnimation(clockWrap, "tick");
    }
    typing.textContent = "";
    paint();
  }

  function paint() {
    bars.forEach((bar, i) => {
      const value = i < index ? 1 : i > index ? 0 : Math.min(1, elapsed / SCENES[index].ms);
      bar.style.setProperty("--p", String(value));
    });
    if (SCENES[index].id === "memos") {
      const count = Math.max(0, Math.floor((elapsed - MEMO_START) / MEMO_CHAR));
      const text = MEMO.slice(0, count);
      if (typing.textContent !== text) typing.textContent = text;
    }
  }

  function setPlaying(value) {
    playing = value;
    stage.classList.toggle("is-paused", !playing);
    playButton.textContent = playing ? "❚❚" : "▶";
    playButton.setAttribute("aria-label", playing ? "Pause" : "Play");
    last = performance.now();
  }

  function frame(now) {
    const dt = now - last;
    last = now;
    if (playing) {
      elapsed += dt;
      if (elapsed >= SCENES[index].ms) {
        if (index < SCENES.length - 1) go(index + 1);
        else if (loop) go(0);
        else {
          elapsed = SCENES[index].ms;
          setPlaying(false);
          playButton.textContent = "↻";
          playButton.setAttribute("aria-label", "Replay");
        }
      }
      paint();
    }
    requestAnimationFrame(frame);
  }

  function toggle() {
    const atEnd = index === SCENES.length - 1 && elapsed >= SCENES[index].ms;
    if (atEnd) {
      go(0);
      setPlaying(true);
    } else {
      setPlaying(!playing);
    }
  }

  playButton.addEventListener("click", toggle);
  document.getElementById("restart").addEventListener("click", () => {
    go(0);
    setPlaying(true);
  });

  addEventListener("keydown", (event) => {
    if (event.key === " ") {
      event.preventDefault();
      toggle();
    } else if (event.key === "ArrowRight") go(index + 1);
    else if (event.key === "ArrowLeft") go(index - 1);
    else if (event.key === "r") {
      go(0);
      setPlaying(true);
    } else if (event.key === "h") document.body.classList.toggle("is-clean");
  });

  let idleTimer;
  function wake() {
    document.body.classList.remove("is-idle");
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      if (playing) document.body.classList.add("is-idle");
    }, 2500);
  }
  addEventListener("mousemove", wake);
  addEventListener("touchstart", wake, { passive: true });

  addEventListener("resize", fit);
  fit();
  const start = SCENES.findIndex((scene) => scene.id === params.get("scene"));
  go(start < 0 ? 0 : start);
  wake();
  requestAnimationFrame(frame);
})();
