(function () {
  const stage = document.getElementById("stage");
  const form = document.getElementById("flavours");
  // The browser may restore an earlier choice on reload, so read it rather than assume.
  const chosen = () => new FormData(form).get("flavour");
  const tint = () => (stage.style.backgroundColor = CAKE_FLAVOURS[chosen()].tint);
  const cake = makeCake(document.getElementById("cake"), { flavour: chosen(), drag: true });
  tint();
  form.addEventListener("change", () => {
    cake.set({ flavour: chosen() });
    tint();
  });
})();
