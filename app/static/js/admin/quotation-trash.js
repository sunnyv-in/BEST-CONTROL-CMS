(() => {
  "use strict";
  const dialog = document.getElementById("quote-trash-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const confirm = document.getElementById("quote-trash-confirm");
  const keep = dialog.querySelector("[autofocus]");
  const purgeBox = document.getElementById("quote-purge-confirmation");
  const purgeInput = document.getElementById("quote-purge-input");
  const recipient = document.getElementById("quote-action-recipient");
  const get = id => document.getElementById(id);
  const dirty = () => get("quote-save-state")?.classList.contains("unsaved");
  const actions = {
    issue: ["Issue quotation?", "The saved draft will become an official issued quotation.", "Issue quotation", "Keep editing", "Commercial details will be locked. Create a revision to make changes. This action does not send an email.", "file-earmark-check", false],
    send: ["Send quotation by email?", "The saved quotation PDF will be attached to a branded email.", "Send email", "Cancel", "Check the recipient and amount before sending. An email cannot be recalled from this panel.", "send", false],
    accepted: ["Mark quotation accepted?", "Record the customer's acceptance of this offer.", "Mark accepted", "Cancel", "Only confirm if the customer has actually accepted. This records a status; it does not place an order or send an email.", "check-circle", false],
    rejected: ["Mark quotation rejected?", "Record the customer's rejection of this offer.", "Mark rejected", "Cancel", "The quotation history is retained. This action does not notify the customer.", "x-circle", true],
    expired: ["Mark quotation expired?", "Record that the quotation's validity period has ended.", "Mark expired", "Cancel", "The server will check the validity date. This action does not notify the customer.", "clock-history", false],
    revision: ["Create quotation revision?", "Create a new editable draft from the saved quotation.", "Create revision", "Cancel", "The original quotation and its commercial details remain unchanged. The revision gets a new reference.", "files", false],
    restore: ["Restore quotation?", "Move this quotation back to the active list.", "Restore quotation", "Keep in Trash", "Its original status, price and revision history will be retained.", "arrow-counterclockwise", false],
    trash: ["Delete quotation?", "This quotation will move to Trash and can be restored later.", "Move to Trash", "Keep quotation", "", "trash3", true],
    purge: ["Permanently delete quotation?", "This draft will be removed from the database and cannot be restored from Trash.", "Delete permanently", "Keep quotation", "This action cannot be undone. The saved draft and pricing will be deleted. The original enquiry, communications and reference-number safeguard remain.", "trash3", true]
  };
  let selected = null, trigger = null, action = null, approved = false, submitting = false;
  function open(form, button, key) {
    if (dialog.open || submitting || !actions[key] || button.disabled || (key === "issue" && dirty())) return;
    selected = form; trigger = button; action = key; approved = false;
    const data = form.dataset;
    const [title, description, label, cancel, warning, icon, danger] = actions[key];
    const permanent = key === "purge";
    purgeBox.hidden = !permanent; purgeInput.value = "";
    confirm.disabled = permanent;
    get("quote-trash-title").textContent = title;
    get("quote-trash-description").textContent = description;
    confirm.textContent = label; keep.textContent = cancel;
    confirm.classList.toggle("btn-danger", danger);
    confirm.classList.toggle("btn-primary", !danger);
    dialog.classList.toggle("quote-dialog-positive", !danger);
    dialog.querySelector(".quote-dialog-icon i").className = "bi bi-" + icon;
    get("quote-trash-number").textContent = data.quoteNumber;
    get("quote-trash-customer").textContent = data.quoteCustomer;
    get("quote-trash-total").textContent = data.quoteTotal;
    get("quote-trash-status").textContent = data.quoteStatus;
    recipient.hidden = key !== "send";
    get("quote-recipient-value").textContent = key === "send" ? (data.quoteEmail || "No email recorded") : "";
    if (key === "send" && !data.quoteEmail) confirm.disabled = true;
    get("quote-trash-warning").textContent = (key === "trash" ? (data.quoteStatus === "draft"
      ? "The saved draft, original enquiry and revision history will be retained."
      : "This does not cancel any offer already issued to a customer. Its original status and history will be retained.") : warning)
      + (dirty() && key === "trash" ? " Unsaved edits on this page will be lost." : "");
    dialog.showModal(); keep.focus();
  }
  const forms = document.querySelectorAll("[data-quote-trash-form], [data-quote-action-form]");
  forms.forEach(form => {
    const trash = form.querySelector("[data-quote-trash-trigger]");
    if (trash) {
      trash.disabled = false;
      trash.addEventListener("click", () => open(form, trash, form.dataset.quotePermanent === "yes" ? "purge" : "trash"));
    }
    form.querySelectorAll("[data-quote-action]").forEach(button => {
      if (!button.hasAttribute("data-quote-unavailable")) button.disabled = false;
    });
    form.addEventListener("submit", event => {
      const button = event.submitter || trash;
      const key = trash ? (form.dataset.quotePermanent === "yes" ? "purge" : "trash") : button?.dataset.quoteAction;
      if (selected !== form || !approved || submitting || button !== trigger || key !== action || button?.disabled || (key === "issue" && dirty())) {
        event.preventDefault();
        if (!submitting && button) open(form, button, key);
        return;
      }
      approved = false; submitting = true; confirm.disabled = true;
    });
  });
  dialog.querySelectorAll("[data-quote-keep]").forEach(button =>
    button.addEventListener("click", () => { if (!submitting) dialog.close(); }));
  dialog.addEventListener("cancel", event => { if (submitting) event.preventDefault(); });
  dialog.addEventListener("close", () => {
    if (!submitting) { approved = false; selected = null; action = null; trigger?.focus(); trigger = null; }
  });
  purgeInput.addEventListener("input", () => {
    if (action === "purge") confirm.disabled = purgeInput.value !== selected.dataset.quoteNumber;
  });
  confirm.addEventListener("click", () => {
    if (!selected || submitting || confirm.disabled || trigger.disabled || (action === "issue" && dirty())) return;
    if (action === "purge") {
      if (purgeInput.value !== selected.dataset.quoteNumber) return;
      selected.elements.confirmation.value = purgeInput.value;
    }
    approved = true;
    // Preserve the original submitter's name/action value for the server.
    if (trigger.type === "submit") selected.requestSubmit(trigger);
    else selected.requestSubmit();
    if (!submitting) approved = false;
  });
})();
