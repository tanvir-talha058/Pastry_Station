(function () {
  const $ = (id) => document.getElementById(id);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cakes = import(document.currentScript.dataset.cake3d);
  const pictures = JSON.parse($("cake-pictures").textContent);

  /* A 3D cake in place of the picture in `host`. Can be changed before it has loaded. */
  function liveCake(host, options, ready) {
    let state = options;
    let cake = null;
    const picture = host.querySelector("img");
    cakes
      .then((module) => module.makeCake(host, state))
      .then((made) => {
        cake = made.set(state);
        if (ready) ready();
      })
      .catch(() => {});
    return {
      get live() {
        return Boolean(cake);
      },
      set(change) {
        state = { ...state, ...change };
        if (cake) return cake.set(change);
        if (!picture) return;
        const name = state.flavour + (state.slice ? "-slice" : "");
        picture.src = pictures[name];
      },
    };
  }

  for (const el of document.querySelectorAll("[data-live]")) {
    const { live, slice, message = "" } = el.dataset;
    liveCake(el, { flavour: live, slice: slice !== undefined, message, drag: true });
  }

  // The + and - buttons beside a quantity. A basket line is saved once the tapping stops.
  for (const stepper of document.querySelectorAll("[data-stepper]")) {
    const input = stepper.querySelector("input");
    let saving;
    stepper.addEventListener("click", (e) => {
      const button = e.target.closest("[data-step]");
      if (!button) return;
      const was = input.value;
      if (button.dataset.step === "1") input.stepUp();
      else input.stepDown();
      if (input.value === was) return;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      clearTimeout(saving);
      saving = setTimeout(() => input.dispatchEvent(new Event("change", { bubbles: true })), 450);
    });
  }

  const flavours = $("flavours");
  if (flavours) {
    // The browser may restore an earlier choice on reload, so read it rather than assume.
    const chosen = () => flavours.querySelector("[name=flavour]:checked");
    const name = $("flavour-name");
    // As large as its column allows, whatever the length of the name.
    const fit = () => {
      name.style.fontSize = "100px";
      const range = document.createRange();
      range.selectNodeContents(name);
      const room = name.closest("h1").clientWidth;
      name.style.fontSize = Math.min((room / range.getBoundingClientRect().width) * 100, innerHeight * 0.17, 120) + "px";
    };
    const cake = liveCake($("cake"), { flavour: chosen().value, slice: $("cut").checked, drag: true });
    // Scrolls the row only, never the page.
    const reveal = () => {
      const tile = chosen().closest("label");
      const row = tile.parentElement;
      row.scrollTo({ left: tile.offsetLeft - (row.clientWidth - tile.offsetWidth) / 2, behavior: still ? "auto" : "smooth" });
    };
    const sprinkles = {
      strawberry: ["#d8124f", "#f7a1ba", "#fff"], chocolate: ["#5a2d16", "#b98252", "#f3e2d0"], mango: ["#f29a1f", "#ffd27a", "#fff"],
      blueberry: ["#7d74c9", "#b9b3ee", "#fff"], pandan: ["#6fae4e", "#bfe0a3", "#fff"], velvet: ["#a51d2d", "#e06a76", "#fff"],
    };
    // A new flavour: its sprinkles fly out, the cake lands, the price rolls to its new value.
    const celebrate = (value, price) => {
      const art = document.querySelector(".h-art");
      const colours = sprinkles[value] || sprinkles[Object.keys(sprinkles).find((k) => value.includes(k))] || ["#e8527f", "#f7c873", "#fff"];
      const reach = art.clientWidth * 0.26;
      for (const old of art.querySelectorAll(".h-bit")) old.remove();
      for (let i = 0; i < 26; i++) {
        const bit = document.createElement("span");
        bit.className = "h-bit";
        bit.style.background = colours[i % colours.length];
        art.append(bit);
        const angle = (i / 26) * Math.PI * 2;
        const far = reach * (0.7 + Math.random() * 0.6);
        const x = Math.cos(angle) * far;
        const y = Math.sin(angle) * far * 0.6;
        const spin = Math.random() * 720 - 360;
        bit.animate(
          [
            { transform: "translate(0, 0) scale(.3)", opacity: 1 },
            { transform: `translate(${x}px, ${y - 30}px) rotate(${spin}deg)`, opacity: 1, offset: 0.55, easing: "ease-in" },
            { transform: `translate(${x * 1.1}px, ${y + 90}px) rotate(${spin * 1.4}deg)`, opacity: 0 },
          ],
          { duration: 1000 + Math.random() * 500, easing: "cubic-bezier(.1,.8,.3,1)" },
        ).onfinish = () => bit.remove();
      }
      for (const el of [$("art"), $("cake")]) {
        el.animate([{ transform: "translateY(-9%)" }, { transform: "translateY(0) scale(1.02, .97)", offset: 0.6 }, { transform: "none" }], { duration: 480, easing: "ease-out" });
      }
      const label = $("hero-price");
      const to = Number(price.replace(/\D/g, ""));
      const from = Number(label.textContent.replace(/\D/g, ""));
      const began = performance.now();
      const roll = (now) => {
        if (chosen().dataset.price !== price) return;
        const t = Math.min(1, Math.max(0, (now - began) / 450));
        label.textContent = "৳" + (t < 1 ? Math.round(from + (to - from) * t).toLocaleString("en-IN") : price);
        if (t < 1) requestAnimationFrame(roll);
      };
      requestAnimationFrame(roll);
    };
    if (!still) {
      const hero = document.querySelector(".h-hero");
      const pause = $("pause");
      const off = () => document.body.classList.contains("motion-off");
      pause.hidden = false;
      pause.addEventListener("click", () => {
        const now = document.body.classList.toggle("motion-off");
        pause.textContent = now ? pause.dataset.on : pause.dataset.off;
        hero.style.setProperty("--mx", 0);
        hero.style.setProperty("--my", 0);
      });
      hero.addEventListener("pointermove", (e) => {
        if (e.pointerType === "touch" || off()) return;
        const box = hero.getBoundingClientRect();
        hero.style.setProperty("--mx", (((e.clientX - box.left) / box.width) * 2 - 1).toFixed(3));
        hero.style.setProperty("--my", (((e.clientY - box.top) / box.height) * 2 - 1).toFixed(3));
      });
      // Cake and design cards lean towards the pointer.
      for (const card of document.querySelectorAll(".home .card")) {
        const photo = card.querySelector(".card-photo");
        card.addEventListener("pointermove", (e) => {
          if (e.pointerType === "touch" || off()) return;
          const box = card.getBoundingClientRect();
          photo.style.setProperty("--tilt-y", (((e.clientX - box.left) / box.width - 0.5) * 14).toFixed(1) + "deg");
          photo.style.setProperty("--tilt-x", ((0.5 - (e.clientY - box.top) / box.height) * 12).toFixed(1) + "deg");
        });
        card.addEventListener("pointerleave", () => {
          photo.style.removeProperty("--tilt-y");
          photo.style.removeProperty("--tilt-x");
        });
      }
    }
    const show = () => {
      const { value, dataset } = chosen();
      cake.set({ flavour: value, slice: $("cut").checked });
      document.body.dataset.look = value;
      const changed = name.textContent !== dataset.name;
      name.textContent = dataset.name;
      fit();
      if (changed && !still) celebrate(value, dataset.price);
      else $("hero-price").textContent = "৳" + dataset.price;
      $("hero-size").textContent = dataset.size;
      for (const link of document.querySelectorAll("[data-order]")) link.href = dataset.url;
      // Strawberry has a photo. The rest are in 3D.
      const photo = value === "strawberry";
      $("art").hidden = !photo;
      $("berries").hidden = !photo;
      $("cake").hidden = photo;
      document.querySelector(".h-cut").hidden = photo;
      if (changed) reveal();
      if (changed && !still) {
        name.animate(
          [{ transform: "translateY(35%) scaleY(.6)", opacity: 0 }, { transform: "none", opacity: 1 }],
          { duration: 520, easing: "cubic-bezier(.2,1.3,.4,1)" },
        );
      }
    };
    show();
    reveal();
    flavours.addEventListener("change", show);
    for (const arrow of flavours.querySelectorAll("[data-flavour-step]")) {
      arrow.addEventListener("click", () => {
        const all = [...flavours.querySelectorAll("[name=flavour]")];
        all[(all.indexOf(chosen()) + Number(arrow.dataset.flavourStep) + all.length) % all.length].checked = true;
        show();
      });
    }
    $("cut").addEventListener("change", show);
    addEventListener("resize", fit);
    document.fonts.ready.then(fit);
  }

  const kitchen = $("kitchen");
  if (kitchen) {
    const data = JSON.parse($("kitchen-data").textContent);
    const [design, message, bar] = [$("k-design"), $("k-message"), kitchen.querySelector(".k-bar")];
    const cakeNow = () => kitchen.querySelector("[name=k-cake]:checked");
    const designNow = () => data.designs.find((d) => String(d.id) === design.value);
    const none = design.options[0];
    const taka = (n) => "৳" + n.toLocaleString("en-IN");
    let baker = null;

    // Only the designs that can go on this cake.
    const list = () => {
      const was = design.value;
      const fits = data.designs.filter((d) => d.cakes.some((c) => c.look === cakeNow().value));
      design.replaceChildren(none, ...fits.map((d) => new Option(d.name + (d.price ? " (+" + taka(d.price) + ")" : ""), d.id)));
      design.value = fits.some((d) => String(d.id) === was) ? was : "";
    };
    const wish = () => {
      const picked = designNow();
      return { flavour: cakeNow().value, decoration: picked ? picked.decoration : "", colour: picked ? picked.colour : "", message: message.value };
    };
    const update = () => {
      const look = cakeNow().value;
      const picked = designNow();
      const base = picked ? picked.cakes.find((c) => c.look === look) : data.cakes[look];
      $("k-name").textContent = cakeNow().dataset.name;
      $("k-price").textContent = taka(base.price + (picked ? picked.price : 0));
      $("k-order").href = data.cakes[look].url + (picked ? "?design=" + picked.id : "");
      if (baker) baker.set(wish());
    };
    const pauseLabel = () => {
      const { on, off } = $("k-pause").dataset;
      $("k-pause").textContent = baker.playing ? off : on;
    };
    const step = (name, all) => {
      const order = ["stack", "ice", "pipe", "design", "write"];
      const at = order.indexOf(name === "drip" ? "ice" : name);
      for (const button of bar.querySelectorAll("[data-step-to]")) {
        const mine = button.dataset.stepTo;
        button.parentElement.hidden = !all.includes(mine);
        button.dataset.state = name === "done" || order.indexOf(mine) < at ? "done" : order.indexOf(mine) === at ? "now" : "";
      }
      const done = name === "done";
      $("k-pause").hidden = $("k-skip").hidden = done || still;
      $("k-again").hidden = !done || still;
      pauseLabelSoon();
    };
    const pauseLabelSoon = () => baker && pauseLabel();

    list();
    update();
    kitchen.addEventListener("change", (e) => {
      if (e.target.name === "k-cake") list();
      if (e.target !== message) update();
    });
    let typing;
    message.addEventListener("input", () => {
      clearTimeout(typing);
      typing = setTimeout(update, 600);
    });
    $("k-form").addEventListener("submit", (e) => e.preventDefault());
    $("k-order").addEventListener("click", () => {
      try {
        sessionStorage.setItem("design-draft", JSON.stringify({ design: design.value, message: message.value, colour: "" }));
      } catch {
        // Without storage the customer types the message again on the next page.
      }
    });
    $("k-pause").addEventListener("click", () => {
      baker.play(!baker.playing);
      pauseLabel();
    });
    $("k-skip").addEventListener("click", () => baker.skip());
    $("k-again").addEventListener("click", () => baker.again());
    for (const button of bar.querySelectorAll("[data-step-to]")) {
      button.addEventListener("click", () => {
        baker.jump(button.dataset.stepTo);
        pauseLabel();
      });
    }
    // The cake picked at the top of the page is the one on the counter.
    if (flavours) {
      const match = () => {
        const tile = flavours.querySelector("[name=flavour]:checked");
        const same = kitchen.querySelector(`[name=k-cake][value="${tile.value}"]`);
        if (!same || same.checked) return;
        same.checked = true;
        list();
        update();
      };
      for (const link of document.querySelectorAll('a[href="#kitchen"]')) {
        link.addEventListener("click", (e) => {
          e.preventDefault();
          match();
          kitchen.scrollIntoView({ behavior: still ? "auto" : "smooth" });
          if (baker) baker.again();
        });
      }
    }
    // Fetch the baker when the customer gets near, and start once in view.
    const address = document.currentScript.dataset.baker;
    const near = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        near.disconnect();
        import(address)
          .then((module) => module.openKitchen($("baker"), { onStep: step }))
          .then((made) => {
            baker = made;
            baker.set(wish());
            bar.hidden = false;
            if (still) return baker.skip();
            baker.play(false);
            const seen = new IntersectionObserver(
              ([it]) => {
                if (!it.isIntersecting) return;
                seen.disconnect();
                baker.start();
                pauseLabel();
              },
              { threshold: 0.45 },
            );
            seen.observe($("baker"));
          })
          .catch((error) => console.warn("The baker could not start.", error));
      },
      { rootMargin: "600px" },
    );
    near.observe(kitchen);
  }

  const builder = $("builder");
  if (builder) {
    const cake = liveCake($("cake"), { flavour: builder.dataset.look, drag: true }, () => show());
    const photo = $("photo");
    const own = $("own-photo");
    if (own) {
      const preview = $("own-preview");
      own.addEventListener("change", () => {
        const file = own.files[0];
        const big = file && file.size > 8 * 1024 * 1024;
        own.setCustomValidity(big ? own.dataset.big : "");
        if (big) own.reportValidity();
        URL.revokeObjectURL(preview.src);
        if (file) preview.src = URL.createObjectURL(file);
        preview.hidden = $("own-clear").hidden = !file;
        show();
      });
      $("own-clear").addEventListener("click", () => {
        own.value = "";
        own.dispatchEvent(new Event("change"));
        own.focus();
      });
    }
    let shown = null;
    let frame;
    const count = (to) => {
      cancelAnimationFrame(frame);
      const from = shown === null || still ? to : shown;
      const began = performance.now();
      const step = (now) => {
        const t = Math.min(1, Math.max(0, (now - began) / 350));
        shown = Math.round(from + (to - from) * (1 - (1 - t) ** 3));
        $("price").textContent = "৳" + shown.toLocaleString("en-US");
        if (t < 1) frame = requestAnimationFrame(step);
      };
      step(began + (from === to ? 350 : 0));
    };
    const extras = () => {
      let sum = 0;
      for (const input of builder.querySelectorAll("[data-options]:not([disabled]) [data-price]")) {
        const used = input.type === "text" ? input.value.trim() : input.checked;
        if (used) sum += Number(input.dataset.price);
      }
      return sum;
    };
    const show = () => {
      const size = builder.querySelector("[name=variant]:checked");
      const slice = Boolean(size.dataset.slice);
      // Designs too big for this size cannot be picked.
      for (const input of builder.querySelectorAll("[name=design][data-min]")) {
        input.disabled = !slice && Number(input.dataset.min) > Number(size.dataset.pounds);
        if (input.disabled && input.checked) builder.querySelector("[name=design][value='']").checked = true;
      }
      const picked = builder.querySelector("[name=design]:checked");
      const design = !slice && picked && picked.value ? picked : null;
      $("message-field").hidden = slice;
      if ($("photo-field")) $("photo-field").hidden = slice;
      if ($("designs")) $("designs").hidden = slice;
      for (const set of builder.querySelectorAll("[data-options]")) {
        const on = Boolean(design) && set.dataset.options === design.value;
        set.hidden = !on;
        set.disabled = !on;
      }
      if (design && photo.getAttribute("src") !== design.dataset.image) {
        photo.src = design.dataset.image;
        photo.alt = design.dataset.name;
        if (!still) {
          photo.animate(
            [{ opacity: 0, transform: "scale(.92)" }, { opacity: 1, transform: "none" }],
            { duration: 350, easing: "ease-out" },
          );
        }
      }
      // Designs the 3D cake can wear go on it. The rest are shown as a photo.
      const worn = design ? design.dataset.decoration : "";
      const flat = Boolean(design) && !(worn && cake.live);
      photo.hidden = !flat;
      $("cake").hidden = flat;
      const swatch = builder.querySelector("[data-options]:not([disabled]) [data-colour^='#']:checked");
      const colour = swatch ? swatch.dataset.colour : design ? design.dataset.colour : "";
      cake.set({ slice, message: slice ? "" : $("message").value, decoration: worn, colour });
      const each = Number(size.dataset.price) + (design ? Number(design.dataset.price) : 0) + extras();
      const photoExtra = !slice && own && own.files.length ? Number(own.dataset.price) : 0;
      count((each + photoExtra) * Math.max(1, Number($("quantity").value) || 1));
    };
    // What was tried out in the design gallery carries over.
    try {
      const draft = JSON.parse(sessionStorage.getItem("design-draft"));
      sessionStorage.removeItem("design-draft");
      const picked = builder.querySelector("[name=design]:checked");
      if (draft && picked && picked.value === String(draft.design)) {
        $("message").value = draft.message;
        const option = builder.querySelector(`[data-options="${picked.value}"] [value="${draft.colour}"]`);
        if (option) option.checked = true;
      }
    } catch {
      // The gallery's choices are only a convenience.
    }
    show();
    builder.addEventListener("input", show);
    addEventListener("pageshow", show);
  }

  const viewer = $("viewer");
  if (viewer) {
    const stage = viewer.querySelector(".viewer-stage");
    const photo = $("viewer-photo");
    let cake = null;
    let design = null;
    const picked = (name) => viewer.querySelector(`[name=${name}]:checked`);
    const option = (name, value, label, first) => {
      const pill = $("viewer-pill").content.cloneNode(true);
      const input = pill.querySelector("input");
      Object.assign(input, { name, value, checked: first });
      pill.querySelector("span").textContent = label;
      return pill;
    };
    const show = () => {
      if (!design) return;
      const base = design.cakes[picked("viewer-cake").value];
      const chosen = picked("viewer-colour");
      const colour = chosen ? design.colours[chosen.value] : null;
      stage.dataset.look = base.look;
      const live = Boolean(design.decoration && cake && cake.live);
      photo.hidden = live;
      $("viewer-cake").hidden = !live && !design.decoration;
      viewer.querySelector(".turn-hint").hidden = !live;
      $("viewer-write").hidden = !design.decoration;
      if (cake) {
        cake.set({ flavour: base.look, decoration: design.decoration, colour: colour ? colour.colour : design.colour, message: $("viewer-message").value });
      }
      const sum = base.price + design.price + (colour ? colour.price : 0);
      $("viewer-price").textContent = "৳" + sum.toLocaleString("en-US");
      $("viewer-go").href = `${base.url}?design=${design.id}`;
    };
    const open = (data) => {
      design = data;
      $("viewer-name").textContent = data.name;
      $("viewer-about").textContent = data.description;
      $("viewer-about").hidden = !data.description;
      photo.src = data.photo;
      photo.alt = data.name;
      $("viewer-message").value = "";
      $("viewer-cakes").replaceChildren(...data.cakes.map((c, i) => option("viewer-cake", i, c.name, i === 0)));
      $("viewer-colour").hidden = !data.colours.length;
      $("viewer-colours").replaceChildren(
        ...data.colours.map((c, i) => {
          const label = document.createElement("label");
          const input = document.createElement("input");
          Object.assign(input, { type: "radio", name: "viewer-colour", value: i, checked: i === 0, className: "sr-only" });
          input.setAttribute("aria-label", c.name);
          const dot = document.createElement("span");
          dot.className = "swatch";
          dot.title = c.name;
          dot.style.background = c.colour;
          label.className = "relative";
          label.append(input, dot);
          return label;
        }),
      );
      viewer.showModal();
      viewer.querySelector(".viewer-panel").scrollTop = 0;
      if (!cake && data.decoration) {
        cake = liveCake($("viewer-cake"), { flavour: data.cakes[0].look, decoration: data.decoration, colour: data.colour, drag: true }, () => show());
      }
      show();
    };
    document.addEventListener("click", (e) => {
      const card = e.target.closest("[data-design]");
      if (card && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
        e.preventDefault();
        open(JSON.parse(card.dataset.design));
      } else if (e.target === viewer) viewer.close();
    });
    viewer.addEventListener("input", show);
    // Enter in the message box should not close the preview.
    $("viewer-message").addEventListener("keydown", (e) => e.key === "Enter" && e.preventDefault());
    $("viewer-go").addEventListener("click", () => {
      const chosen = picked("viewer-colour");
      const draft = { design: design.id, message: $("viewer-message").value, colour: chosen ? design.colours[chosen.value].id : "" };
      try {
        sessionStorage.setItem("design-draft", JSON.stringify(draft));
      } catch {
        // Without storage the customer picks again on the next page.
      }
    });
  }

  const checkout = $("checkout");
  if (checkout) {
    const [place, division, district] = [$("id_place"), $("division"), $("district")];
    const groups = [...place.querySelectorAll("optgroup")];
    const districts = [...district.options].slice(1);

    /* Keep only the items that match. */
    const narrow = (select, items, keep) => {
      const was = select.value;
      const kept = items.filter(keep);
      select.replaceChildren(select.options[0], ...kept);
      select.value = was;
      if (select.selectedIndex < 0) select.value = "";
      select.disabled = !kept.length;
    };
    /* Choose for the customer when only one is open. */
    const only = (select) => {
      const open = [...select.options].filter((option) => option.value && !option.disabled);
      if (!select.value && open.length === 1) select.value = open[0].value;
    };
    const refresh = () => {
      const was = place.value;
      only(division);
      narrow(district, districts, (option) => option.dataset.division === division.value);
      only(district);
      narrow(place, groups, (group) => group.dataset.district === district.value);
      if (place.value !== was) place.dispatchEvent(new Event("change", { bubbles: true }));
    };
    const start = place.selectedOptions[0] && place.selectedOptions[0].closest("optgroup");
    const home = start && districts.find((option) => option.value === start.dataset.district);
    if (home) {
      division.value = home.dataset.division;
      district.value = home.value;
    }
    $("narrow").hidden = false;
    refresh();
    division.addEventListener("change", refresh);
    district.addEventListener("change", refresh);

    const show = () => ($("address-field").hidden = place.value.startsWith("pickup:"));
    show();
    place.addEventListener("change", show);
    const button = checkout.querySelector(".button");
    checkout.addEventListener("submit", () => (button.disabled = true));
    addEventListener("pageshow", () => (button.disabled = false));
    // Every field sits beside its own error, which goes once the field is edited.
    checkout.addEventListener("input", (e) => {
      const box = e.target.closest("#slots") || e.target;
      for (let el = box.nextElementSibling; el && el.matches(".error"); el = box.nextElementSibling) el.remove();
    });
    const error = checkout.querySelector(".error");
    if (error) error.scrollIntoView({ block: "center" });
  }
})();
