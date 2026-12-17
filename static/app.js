const $ = (selector) => document.querySelector(selector);
const toast = $("#toast");
let timer;
function hideLater() {
  clearTimeout(timer);
  timer = setTimeout(() => toast.replaceChildren(), 4500);
}
function notify(text) {
  const message = document.createElement("div");
  message.textContent = text;
  toast.replaceChildren(message);
  hideLater();
}
hideLater();

document.querySelectorAll("form.quick").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (!response.ok) throw new Error();
      const result = await response.json();
      $("#count").hidden = false;
      $("#count").textContent = result.count;
      notify(result.text);
    } catch {
      notify("Не удалось добавить блюдо. Обновите меню.");
    } finally {
      button.disabled = false;
    }
  });
});
const checkout = $("#checkout");
if (checkout) {
  const dialog = $("dialog");
  const { method: fulfillment, kind, address } = checkout.elements;
  function totals() {
    const pickup = fulfillment.value === "pickup";
    $("#address").hidden = pickup;
    address.required = !pickup;
    $("#fee").textContent = (pickup ? 0 : $("#fee").dataset.fee) + " ₽";
    const price = $(".sum").dataset[pickup ? "base" : "total"];
    document
      .querySelectorAll(".sum")
      .forEach((s) => (s.textContent = price + " ₽"));
  }
  totals();
  checkout.addEventListener("change", totals);
  checkout.addEventListener("submit", (event) => {
    if (kind.value === "online" && event.submitter?.name !== "payment") {
      event.preventDefault();
      dialog.showModal();
    }
  });
  $("#close").onclick = () => dialog.close();
}
$("#photo")?.addEventListener("change", (event) => {
  const file = event.target.files[0];
  if (file) $(".food img").src = URL.createObjectURL(file);
});
$("#changeaddr")?.addEventListener("click", () => $("#homeaddr").select());
$('button[value="cancel"]')?.addEventListener("click", (event) => {
  if (!confirm("Отменить заказ?")) event.preventDefault();
});
if ($("[data-refresh]")) {
  setInterval(() => {
    if (
      !document.hidden &&
      document.activeElement === document.body &&
      !$("textarea")?.value &&
      !$(".toolbar")
    )
      location.reload();
  }, 30000);
}
