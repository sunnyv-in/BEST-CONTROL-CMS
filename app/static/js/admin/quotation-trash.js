(() => {
  "use strict";
  const dialog = document.getElementById("quote-trash-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const forms = Array.from(document.querySelectorAll("[data-quote-trash-form]"));
  const confirm = document.getElementById("quote-trash-confirm");
  const keep = dialog.querySelector("[autofocus]");
  const purgeBox = document.getElementById("quote-purge-confirmation");
  const purgeInput = document.getElementById("quote-purge-input");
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
    const permanent = data.quotePermanent === "yes";
    purgeBox.hidden = !permanent;
    purgeInput.value = "";
    confirm.disabled = permanent;
    document.getElementById("quote-trash-title").textContent = permanent ? "Permanently delete quotation?" : "Delete quotation?";
    document.getElementById("quote-trash-description").textContent = permanent ? "This draft will be removed from the database and cannot be restored from Trash." : "This quotation will move to Trash and can be restored later.";
    confirm.textContent = permanent ? "Delete permanently" : "Move to Trash";
    document.getElementById("quote-trash-number").textContent = data.quoteNumber;
    document.getElementById("quote-trash-customer").textContent = data.quoteCustomer;
    document.getElementById("quote-trash-total").textContent = data.quoteTotal;
    document.getElementById("quote-trash-status").textContent = data.quoteStatus;
    const dirty = document.getElementById("quote-save-state")?.classList.contains("unsaved");
    document.getElementById("quote-trash-warning").textContent =
      permanent ? "This action cannot be undone. The saved draft and its pricing will be deleted. The original enquiry, communications and reference-number safeguard remain." : (data.quoteStatus === "draft"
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
  purgeInput.addEventListener("input", () => {
    if (selected?.dataset.quotePermanent === "yes") confirm.disabled = purgeInput.value !== selected.dataset.quoteNumber;
  });
  confirm.addEventListener("click", () => {
    if (!selected || submitting) return;
    if (selected.dataset.quotePermanent === "yes") {
      if (purgeInput.value !== selected.dataset.quoteNumber) return;
      selected.elements.confirmation.value = purgeInput.value;
    }
    approved = true;
    selected.requestSubmit();
    if (!submitting) approved = false;
  });
})();
