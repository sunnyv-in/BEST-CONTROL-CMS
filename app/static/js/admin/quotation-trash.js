(() => {
  "use strict";
  const dialog = document.getElementById("quote-trash-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const forms = Array.from(document.querySelectorAll("[data-quote-trash-form]"));
  const confirm = document.getElementById("quote-trash-confirm");
  const keep = dialog.querySelector("[autofocus]");
  let selected = null;
  let trigger = null;
  let approved = false;
  let submitting = false;

  function open(form, button) {
    if (dialog.open || submitting) return;
    selected = form;
    trigger = button;
    approved = false;
    confirm.disabled = false;
    const data = form.dataset;
    document.getElementById("quote-trash-number").textContent = data.quoteNumber;
    document.getElementById("quote-trash-customer").textContent = data.quoteCustomer;
    document.getElementById("quote-trash-total").textContent = data.quoteTotal;
    document.getElementById("quote-trash-status").textContent = data.quoteStatus;
    const dirty = document.getElementById("quote-save-state")?.classList.contains("unsaved");
    document.getElementById("quote-trash-warning").textContent =
      (data.quoteStatus === "draft"
        ? "The saved draft, original enquiry and revision history will be retained."
        : "This does not cancel any offer already issued to a customer. Its original status and history will be retained.")
      + (dirty ? " Unsaved edits on this page will be lost." : "");
    dialog.showModal();
    keep.focus();
  }

  forms.forEach(form => {
    const button = form.querySelector("[data-quote-trash-trigger]");
    if (!button) return;
    button.addEventListener("click", () => open(form, button));
    form.addEventListener("submit", event => {
      if (selected !== form || !approved || submitting) {
        event.preventDefault();
        if (!submitting) open(form, button);
        return;
      }
      approved = false;
      submitting = true;
      confirm.disabled = true;
    });
    button.disabled = false;
  });
  dialog.querySelectorAll("[data-quote-keep]").forEach(button =>
    button.addEventListener("click", () => { if (!submitting) dialog.close(); }));
  dialog.addEventListener("cancel", event => {
    if (submitting) event.preventDefault();
  });
  dialog.addEventListener("close", () => {
    if (!submitting) {
      approved = false;
      selected = null;
      trigger?.focus();
      trigger = null;
    }
  });
  confirm.addEventListener("click", () => {
    if (!selected || submitting) return;
    approved = true;
    selected.requestSubmit();
    if (!submitting) approved = false;
  });
})();
