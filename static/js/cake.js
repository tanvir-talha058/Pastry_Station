/* A cake seen from above that redraws itself as its options change.
   const cake = makeCake(element, { flavour: "coconut" }); cake.set({ message: "Shubho" }); */
(function () {
  const FLAVOURS = {
    coconut: { top: "#ffffff", rim: "#ead9b5", pipe: "#f3faf0", dot: "#bfe0bd", tint: "#d8edd6", ink: "#0e4b34" },
    creamy: { top: "#fff4f4", rim: "#f0cfc4", pipe: "#fffafa", dot: "#f2b3bf", tint: "#fbdde2", ink: "#9c0f45" },
    pandan: { top: "#a8d083", rim: "#7fae5c", pipe: "#eef8e2", dot: "#6f9f4b", tint: "#d5e8b4", ink: "#0e4b34" },
    chocolate: { top: "#5c3524", rim: "#3f2317", pipe: "#80503a", dot: "#4a2a1b", tint: "#e6d3c8", ink: "#fff6ee" },
    vanilla: { top: "#fff3c9", rim: "#ebcf8b", pipe: "#fffaf0", dot: "#f2d27a", tint: "#fbeab0", ink: "#6b4410" },
  };
  const COUNT = 24;
  const NS = "http://www.w3.org/2000/svg";
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let serial = 0;

  const style = document.createElement("style");
  style.textContent = `
.cake{display:block;width:100%;height:auto;overflow:visible;touch-action:pan-y;filter:drop-shadow(0 10px 14px rgb(59 36 24/.2))}
.cake rect,.cake path{transition:fill .5s,stroke .5s,rx .6s cubic-bezier(.3,1.3,.5,1)}
.cake .size,.cake .dab{transition:transform .6s cubic-bezier(.3,1.3,.5,1)}
.cake .pop{transform-box:fill-box;transform-origin:center}
@media(prefers-reduced-motion:reduce){.cake *{transition:none!important}}`;
  document.head.append(style);

  function node(name, attrs, parent) {
    const el = document.createElementNS(NS, name);
    for (const key in attrs) el.setAttribute(key, attrs[key]);
    if (parent) parent.append(el);
    return el;
  }

  /* A point part of the way round (0 to 1) a circle or square, starting at the right. */
  function edge(part, reach, shape) {
    if (shape !== "square") {
      return [Math.cos(part * 2 * Math.PI) * reach, Math.sin(part * 2 * Math.PI) * reach];
    }
    const along = (part * 4 + 0.5) % 4;
    const side = Math.floor(along);
    const x = reach;
    const y = (along - side) * 2 * reach - reach;
    return [[x, y], [-y, x], [-x, -y], [y, -x]][side];
  }

  /* Outline of a rosette of icing, and the swirl left by the piping nozzle. */
  function polar(steps, radius) {
    const points = [];
    for (let i = 0; i <= steps; i++) {
      const [a, r] = radius(i / steps);
      points.push(`${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`);
    }
    return "M" + points.join("L");
  }
  const ROSETTE = polar(64, (t) => [t * 2 * Math.PI, 10.8 + Math.cos(t * 16 * Math.PI) * 0.9]) + "Z";
  const SWIRL = polar(40, (t) => [t * 4.4 * Math.PI, 1 + t * 7.5]);

  function wrap(text) {
    const lines = [""];
    for (const word of text.trim().split(/\s+/)) {
      const last = lines[lines.length - 1];
      if (last && (last + " " + word).length > 10) lines.push(word);
      else lines[lines.length - 1] = (last + " " + word).trim();
    }
    return lines;
  }

  window.CAKE_FLAVOURS = FLAVOURS;
  window.makeCake = function (host, options = {}) {
    const id = "cake-slice-" + ++serial;
    let now = {};
    const svg = node("svg", { viewBox: "-120 -120 240 240", class: "cake", "aria-hidden": "true" });
    const clip = node("clipPath", { id }, node("defs", {}, svg));
    node("path", { d: "M0 0 L-58 -140 L58 -140 Z" }, clip);
    const size = node("g", { class: "size" }, svg);
    const spin = node("g", {}, size);
    const body = node("g", {}, spin);
    const layer = (half) => node("rect", { x: -half, y: -half, width: half * 2, height: half * 2 }, body);
    const board = layer(106);
    const rim = layer(98);
    const top = layer(93);
    board.style.fill = "#fff";
    const glow = layer(93);
    const shade = node("radialGradient", { id: id + "-light", cx: "32%", cy: "26%", r: "80%" }, svg.firstChild);
    for (const [offset, color, opacity] of [[0, "#fff", 0.2], [0.45, "#fff", 0], [1, "#3b2418", 0.14]]) {
      node("stop", { offset, "stop-color": color, "stop-opacity": opacity }, shade);
    }
    glow.style.fill = `url(#${id}-light)`;
    const flakes = node("g", { "stroke-width": 1.6, "stroke-linecap": "round" }, body);
    for (let i = 0; i < 46; i++) {
      const a = i * 2.4;
      const r = 22 + ((i * 37) % 46);
      const dx = (Math.cos(i * 5) * 5).toFixed(1);
      const dy = (Math.sin(i * 5) * 5).toFixed(1);
      node("path", { d: `M${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}l${dx} ${dy}` }, flakes);
    }
    const dabs = Array.from({ length: COUNT }, () => {
      const at = node("g", { class: "dab" }, body);
      const pop = node("g", { class: "pop" }, at);
      node("circle", { cy: 2.5, r: 10.5, fill: "#3b2418", opacity: 0.16 }, pop);
      const big = node("path", { d: ROSETTE }, pop);
      const small = node("path", { d: SWIRL, fill: "none", "stroke-width": 1.8, "stroke-linecap": "round" }, pop);
      return { at, pop, big, small };
    });
    const candles = node("g", {}, body);
    const label = node("g", { "text-anchor": "middle" }, body);
    const topper = node("g", { transform: "translate(0 -46)" }, body);
    node("path", { d: "M0-14 4-5 14-4 6 2.5 9 13 0 7-9 13-6 2.5-14-4-4-5Z", fill: "#e8b021" }, topper);
    host.replaceChildren(svg);

    /* Icing is piped on, one dab at a time. */
    function pipe() {
      if (still.matches) return;
      dabs.forEach(({ pop }, i) =>
        pop.animate(
          [{ transform: "scale(0)" }, { transform: "scale(1.2)", offset: 0.7 }, { transform: "scale(1)" }],
          { duration: 380, delay: i * 28, easing: "ease-out", fill: "backwards" },
        ),
      );
    }

    function write(c) {
      label.replaceChildren();
      if (!now.message.trim() || now.slice) return;
      const lines = wrap(now.message);
      const longest = Math.max(6, ...lines.map((line) => line.length));
      const px = Math.min(26, 190 / longest, (now.topper ? 70 : 100) / lines.length);
      lines.forEach((line, i) => {
        const text = node("text", {
          y: (i - (lines.length - 1) / 2) * px * 1.15 + px * 0.35 + (now.topper ? 14 : 0),
          "font-size": px, "font-weight": 700, "font-family": '"Baloo Da 2", sans-serif',
          fill: c.ink, stroke: c.top, "stroke-width": 5, "stroke-linejoin": "round", "paint-order": "stroke",
        }, label);
        text.textContent = line;
      });
    }

    function light() {
      candles.replaceChildren();
      if (now.slice) return;
      for (let i = 0; i < now.candles; i++) {
        const [cx, cy] = edge(i / now.candles + 0.25, 60, "round");
        node("circle", { cx, cy, r: 5, fill: "#c4185a" }, candles);
        node("circle", { cx, cy, r: 2.4, fill: "#ffd34d" }, candles);
      }
    }

    const api = {
      set(change) {
        const was = now;
        now = {
          flavour: "coconut", shape: "round", scale: 1, message: "", candles: 0, topper: false, slice: false,
          ...was, ...change,
        };
        const c = FLAVOURS[now.flavour];
        const square = now.shape === "square";
        for (const [el, half, corner] of [[board, 106, 18], [rim, 98, 14], [top, 93, 11], [glow, 93, 11]]) {
          el.style.rx = (square ? corner : half) + "px";
        }
        rim.style.fill = c.rim;
        top.style.fill = c.top;
        flakes.setAttribute("stroke", c.dot);
        dabs.forEach((dab, i) => {
          const [x, y] = edge(i / COUNT, 80, now.shape);
          dab.at.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;
          dab.big.style.fill = c.pipe;
          dab.small.style.stroke = c.dot;
        });
        size.style.transform = now.slice ? "translateY(66px) scale(1.25)" : `scale(${now.scale})`;
        if (now.slice) body.setAttribute("clip-path", `url(#${id})`);
        else body.removeAttribute("clip-path");
        topper.style.display = now.topper && !now.slice ? "" : "none";
        write(c);
        if (was.candles !== now.candles || was.slice !== now.slice) light();
        if (was.flavour !== now.flavour) pipe();
        return api;
      },
    };

    /* Drag to turn. The cake swings back upright so its message stays readable. */
    if (options.drag) {
      let angle = 0;
      let from = null;
      const turn = () => (spin.style.transform = `rotate(${angle}deg)`);
      const pointer = (e) => {
        const box = svg.getBoundingClientRect();
        const y = e.clientY - box.top - box.height / 2;
        return (Math.atan2(y, e.clientX - box.left - box.width / 2) * 180) / Math.PI;
      };
      svg.style.cursor = "grab";
      svg.addEventListener("pointerdown", (e) => {
        from = pointer(e);
        spin.style.transition = "none";
        svg.setPointerCapture(e.pointerId);
      });
      svg.addEventListener("pointermove", (e) => {
        if (from === null) return;
        const to = pointer(e);
        angle += ((to - from + 540) % 360) - 180;
        from = to;
        turn();
      });
      const release = () => {
        if (from === null) return;
        from = null;
        angle = Math.round(angle / 360) * 360;
        spin.style.transition = still.matches ? "none" : "transform 1s cubic-bezier(.3,1.4,.5,1)";
        turn();
      };
      svg.addEventListener("pointerup", release);
      svg.addEventListener("pointercancel", release);
    }
    return api.set(options);
  };
})();
