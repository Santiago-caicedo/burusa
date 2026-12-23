(function () {
  "use strict";
  var money = function (n) { return "$" + Math.round(n).toLocaleString("es-CO"); };

  // Menú en móvil
  var toggle = document.querySelector("[data-menu]");
  if (toggle) toggle.addEventListener("click", function () {
    var open = document.querySelector(".side").classList.toggle("open");
    toggle.setAttribute("aria-expanded", open);
  });

  // El menú de la cuenta se cierra al hacer clic fuera o con Escape
  var account = document.querySelector(".account-menu");
  if (account) {
    document.addEventListener("click", function (e) { if (!account.contains(e.target)) account.open = false; });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && account.open) { account.open = false; account.querySelector("summary").focus(); }
    });
  }

  // Confirmación y protección contra doble clic
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) { e.preventDefault(); return; }
    if (form.method === "post") setTimeout(function () {
      form.querySelectorAll("button:not([type=button])").forEach(function (b) { b.disabled = true; });
    });
  });
  // Al volver con el botón Atrás los formularios quedan habilitados.
  window.addEventListener("pageshow", function (e) {
    if (e.persisted) document.querySelectorAll("button[disabled]").forEach(function (b) { b.disabled = false; });
  });

  // Líneas dinámicas (pedidos, compras, recetas, empaques)
  document.querySelectorAll("[data-lines]").forEach(function (box) {
    var list = box.querySelector(".lines");
    var total = box.querySelector("[name$=TOTAL_FORMS]");
    var template = box.querySelector("template");

    function setup(line) { filterPresentations(line); }

    box.querySelector("[data-add]").addEventListener("click", function () {
      var holder = document.createElement("div");
      holder.innerHTML = template.innerHTML.replace(/__prefix__/g, total.value);
      total.value = +total.value + 1;
      var line = holder.firstElementChild;
      list.appendChild(line);
      setup(line);
      line.querySelector("select").focus();
      recalc();
    });

    list.addEventListener("click", function (e) {
      if (!e.target.closest(".line-x")) return;
      var line = e.target.closest(".line");
      // La primera línea se vacía; las demás se marcan para que el servidor las ignore.
      if (list.querySelectorAll(".line:not([hidden])").length === 1) {
        line.querySelectorAll("select, input:not([type=hidden])").forEach(function (el) { el.value = ""; });
      } else {
        line.querySelector("[name$=DELETE]").value = "on";
        line.hidden = true;
        line.querySelectorAll("[required]").forEach(function (el) { el.required = false; });
      }
      recalc();
    });

    list.querySelectorAll(".line").forEach(setup);
  });

  // Compras: mostrar solo las presentaciones del artículo elegido
  function filterPresentations(line) {
    var item = line.querySelector("[name$=-item]"), unit = line.querySelector("[name$=-presentation]");
    if (!item || !unit) return;
    var all = Array.from(unit.options);
    function apply() {
      var chosen = unit.value;
      unit.replaceChildren.apply(unit, all.filter(function (o) { return !o.value || o.dataset.item === item.value; }));
      unit.value = chosen;
      if (unit.selectedIndex < 0) unit.selectedIndex = 0;
    }
    item.addEventListener("change", apply);
    apply();
  }

  // Totales en pantalla. El servidor siempre los vuelve a calcular.
  function recalc() {
    var out = document.querySelector("[data-order-total]");
    var sum = 0, count = 0;
    document.querySelectorAll(".line:not([hidden])").forEach(function (line) {
      var flavor = line.querySelector("[name$=-flavor]"), quantity = line.querySelector("[name$=-quantity]");
      var value = line.querySelector("[name$=-total]");
      if (flavor && flavor.selectedOptions[0]) {
        sum += (+flavor.selectedOptions[0].dataset.price || 0) * (+quantity.value || 0);
        if (flavor.value) count += +quantity.value || 0;
      } else if (value) sum += +value.value || 0;
    });
    var purchase = document.querySelector("[data-purchase-total]");
    if (purchase) purchase.textContent = money(sum);
    if (!out) return;
    var form = out.closest("form") || document;
    var pickup = form.querySelector("[name=mode]").value === "recogida";
    form.querySelectorAll("[data-delivery-only]").forEach(function (el) { el.hidden = pickup; });
    form.querySelectorAll("[data-new-customer]").forEach(function (el) { el.hidden = !!form.querySelector("[name=customer]").value; });
    var fee = pickup ? 0 : +form.querySelector("[name=delivery_fee]").value || 0;
    var discount = +form.querySelector("[name=discount]").value || 0;
    form.querySelector("[data-order-count]").textContent = count;
    form.querySelector("[data-order-sub]").textContent = money(sum);
    form.querySelector("[data-order-discount]").textContent = "−" + money(discount);
    form.querySelector("[data-order-fee]").textContent = money(fee);
    out.textContent = money(sum - discount + fee);
  }
  document.addEventListener("input", recalc);
  document.addEventListener("change", recalc);
  recalc();
})();
