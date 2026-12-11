// The staff screens: the order board and the sales chart.
(() => {
  const $ = (id) => document.getElementById(id);
  const lang = document.documentElement.lang;
  const csrf = () => JSON.parse(document.body.getAttribute("hx-headers"))["X-CSRFToken"];

  const board = $("board");
  if (board) {
    const { pulse, undo, yes, sure, failed, offline, live } = board.dataset;
    const drawer = $("drawer"), toast = $("toast"), title = document.title;
    let dragging = null, busy = false, loud = localStorage.getItem("ops-sound") === "on", audio, timer;

    const say = (text, action, run) => {
      const [span, button] = toast.children;
      span.textContent = text;
      button.textContent = action || "";
      button.hidden = !action;
      button.onclick = () => { toast.hidden = true; run(); };
      toast.hidden = false;
      clearTimeout(timer);
      timer = setTimeout(() => (toast.hidden = true), 8000);
    };
    const tickets = () => new Set([...document.querySelectorAll(".ticket")].map((t) => t.id));
    const refresh = () => htmx.ajax("GET", location.href, { target: "#board", swap: "innerHTML" });

    const move = async (url, status) => {
      if (busy) return;
      busy = true;
      try {
        const reply = await fetch(url, {
          method: "POST", headers: { "X-CSRFToken": csrf() }, body: new URLSearchParams({ status }),
        });
        if (reply.redirected) return location.reload();
        const said = await reply.json();
        await refresh();
        if (reply.ok) say(said.message, said.undo && undo, () => move(url, said.undo));
        else say(said.error);
      } catch {
        say(failed);
        refresh();
      } finally {
        busy = false;
      }
    };
    // The steps that cannot be taken back are asked about first.
    const ask = (url, status, number, label, final) => {
      if (drawer.open) drawer.close();
      if (final) say(`${number}: ${label}? ${sure}`, yes, () => move(url, status));
      else move(url, status);
    };

    document.addEventListener("click", (e) => {
      const button = e.target.closest("button[data-status]");
      if (button) {
        const { move: url, number } = button.closest("[data-move]").dataset;
        ask(url, button.dataset.status, number, button.textContent, "final" in button.dataset);
      } else if (e.target.closest("[data-close]") || e.target === drawer) drawer.close();
      else if (e.target.closest("[data-print]")) window.print();
    });
    document.addEventListener("htmx:afterSwap", (e) => {
      if (e.detail.target === drawer && !drawer.open) drawer.showModal();
    });

    board.addEventListener("dragstart", (e) => {
      dragging = e.target.closest(".ticket");
      if (!dragging) return;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", dragging.dataset.number);
      const to = dragging.dataset.to.trim().split(" ");
      for (const lane of board.querySelectorAll(".lane")) lane.classList.toggle("can-drop", to.includes(lane.dataset.status));
      dragging.classList.add("is-dragging");
    });
    board.addEventListener("dragover", (e) => {
      const lane = e.target.closest(".lane.can-drop");
      for (const l of board.querySelectorAll(".lane")) l.classList.toggle("is-over", l === lane);
      if (lane) e.preventDefault();
    });
    board.addEventListener("drop", (e) => {
      const lane = e.target.closest(".lane.can-drop");
      if (!lane || !dragging) return;
      e.preventDefault();
      const { status } = lane.dataset;
      ask(dragging.dataset.move, status, dragging.dataset.number, lane.querySelector("h2").firstChild.textContent.trim(), status === "completed");
    });
    board.addEventListener("dragend", () => {
      dragging?.classList.remove("is-dragging");
      dragging = null;
      for (const lane of board.querySelectorAll(".lane")) lane.classList.remove("can-drop", "is-over");
    });

    const chime = () => {
      audio ||= new AudioContext();
      audio.resume();
      [660, 880].forEach((pitch, n) => {
        const at = audio.currentTime + n * 0.18, tone = audio.createOscillator(), volume = audio.createGain();
        tone.frequency.value = pitch;
        volume.gain.setValueAtTime(0.2, at);
        volume.gain.exponentialRampToValueAtTime(0.001, at + 0.4);
        tone.connect(volume).connect(audio.destination);
        tone.start(at);
        tone.stop(at + 0.4);
      });
    };
    const sound = $("sound");
    sound.setAttribute("aria-pressed", loud);
    sound.addEventListener("click", () => {
      loud = !loud;
      localStorage.setItem("ops-sound", loud ? "on" : "off");
      sound.setAttribute("aria-pressed", loud);
      if (loud) chime();
    });

    let unseen = 0;
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) { unseen = 0; document.title = title; }
    });
    const check = async () => {
      try {
        const reply = await fetch(pulse);
        if (reply.redirected || reply.status === 403) return location.reload();
        const { version } = await reply.json();
        if ($("live").classList.contains("is-off")) {
          $("live").textContent = live;
          $("live").classList.remove("is-off");
        }
        if (String(version) !== $("board-version").dataset.version && !dragging && !busy) {
          const before = tickets(), url = location.href;
          await refresh();
          const fresh = [...document.querySelectorAll(".lane:first-child .ticket")].filter((t) => !before.has(t.id));
          if (fresh.length && url === location.href) {
            fresh.forEach((t) => t.classList.add("is-new"));
            say(`${board.dataset.new}: ${fresh.map((t) => t.dataset.number).join(", ")}`);
            if (loud) chime();
            if (document.hidden) document.title = `(${(unseen += fresh.length)}) ${title}`;
          }
        }
      } catch {
        $("live").textContent = offline;
        $("live").classList.add("is-off");
      }
      setTimeout(check, 8000);
    };
    setTimeout(check, 8000);
  }

  const chart = $("chart");
  if (chart) {
    const rows = JSON.parse($("chart-data").textContent);
    const number = new Intl.NumberFormat("en");
    const day = (iso) => new Date(`${iso}T00:00`).toLocaleDateString(lang, { day: "numeric", month: "short" });
    const write = (metric, value) => (metric === "sales" ? "৳" : "") + number.format(value);
    let metric = "sales", at = -1;
    const draw = () => {
      const most = Math.max(...rows.map((r) => +r[metric]), 1);
      const unit = 10 ** Math.floor(Math.log10(most));
      let top = [1, 2, 4, 5, 10].find((n) => n * unit >= most) * unit;
      if (metric === "orders") top = Math.max(2, top + (top % 2));
      const every = Math.ceil(rows.length / 6);
      chart.innerHTML =
        [1, 0.5].map((part) => `<span class="rule" style="bottom:calc(1.75rem + (100% - 4.25rem) * ${part})">${write(metric, top * part)}</span>`).join("") +
        `<div class="columns">${rows.map((r, n) => `<div><i style="height:${(+r[metric] / top) * 100}%"></i>${n % every ? "" : `<span>${day(r.date)}</span>`}</div>`).join("")}</div><p class="tip" hidden></p>`;
    };
    const show = (n) => {
      at = Math.max(-1, Math.min(rows.length - 1, n));
      const columns = chart.querySelectorAll(".columns > div"), tip = chart.querySelector(".tip");
      columns.forEach((c, k) => c.classList.toggle("is-at", k === at));
      tip.hidden = at < 0;
      if (at < 0) return;
      const r = rows[at], box = columns[at].getBoundingClientRect();
      const mid = box.left + box.width / 2 - chart.getBoundingClientRect().left;
      tip.innerHTML = `<b>${day(r.date)}</b><br>${chart.dataset.sales}: ${write("sales", r.sales)}<br>${chart.dataset.orders}: ${number.format(r.orders)}`;
      tip.style.left = `${Math.max(0, Math.min(chart.clientWidth - tip.offsetWidth, mid - tip.offsetWidth / 2))}px`;
    };
    chart.addEventListener("pointermove", (e) => {
      const box = chart.querySelector(".columns").getBoundingClientRect();
      const n = Math.floor(((e.clientX - box.left) / box.width) * rows.length);
      show(n < 0 || n >= rows.length ? -1 : n);
    });
    chart.addEventListener("pointerleave", () => show(-1));
    chart.addEventListener("blur", () => show(-1));
    chart.addEventListener("keydown", (e) => {
      const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!step) return;
      e.preventDefault();
      show(Math.max(0, at + step));
    });
    for (const button of document.querySelectorAll("[data-metric]"))
      button.addEventListener("click", () => {
        metric = button.dataset.metric;
        document.querySelectorAll("[data-metric]").forEach((b) => b.setAttribute("aria-pressed", b === button));
        draw();
      });
    draw();
  }
})();
