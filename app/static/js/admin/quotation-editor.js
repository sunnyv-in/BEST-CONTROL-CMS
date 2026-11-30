(() => {
  "use strict";
  const form = document.getElementById("quote-draft-form");
  if (!form) return;
  const rows = document.getElementById("quote-rows");
  const add = document.getElementById("add-quote-row");
  const help = document.getElementById("quote-tax-help");
  const status = document.getElementById("quote-preview-status");
  // Integer paise and basis points; half-up rounding matches server Decimal.
  const rounded = (n, d) => (n + d / 2n) / d;
  function scaled(value, max) {
    const match = /^(\d+)(?:\.(\d{0,2}))?$/.exec(value.trim());
    if (!match) throw Error("Enter valid numbers with up to two decimal places.");
    const result = BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0"));
    if (result > max) throw Error("A numeric value exceeds its limit.");
    return result;
  }
  function money(value) {
    return "₹" + (value / 100n).toLocaleString("en-IN") + "." + (value % 100n).toString().padStart(2, "0");
  }
  function refresh() {
    const mode = form.querySelector('input[name="tax_mode"]:checked')?.value;
    help.textContent = mode === "none"
      ? "No GST will be charged. Stored GST rates are retained but not applied. Select Intra-state or Inter-state to edit rates."
      : mode === "intra" ? "GST is split equally into CGST and SGST." : "The full GST rate is applied as IGST.";
    const totals = {subtotal:0n,discount_total:0n,taxable_total:0n,cgst:0n,sgst:0n,igst:0n,total:0n};
    const items = Array.from(rows.children);
    items.forEach((row,index) => {
      row.querySelector(".quote-item-number").textContent = "Item " + String(index+1).padStart(2,"0");
      row.querySelector(".remove-quote-row").disabled = items.length <= 1;
      row.querySelector('[name="gst"]').readOnly = mode === "none";
    });
    add.disabled = items.length >= 30;
    try {
      if (!mode) throw Error("Choose tax treatment.");
      for (const row of items) {
        const val = name => row.querySelector('[name="'+name+'"]').value;
        if (!/^\d+$/.test(val("quantity"))) throw Error("Quantity must be a whole number.");
        const qty = BigInt(val("quantity"));
        if (qty < 1n || qty > 1000000n) throw Error("Quantity is out of range.");
        const price = scaled(val("unit_price"),10000000000n);
        const discount = scaled(val("discount"),10000n);
        const rate = scaled(val("gst"),10000n);
        const gross = qty * price;
        const reduction = rounded(gross * discount,10000n);
        const taxable = gross - reduction;
        const c = mode==="intra" ? rounded(taxable*rate,20000n) : 0n;
        const i = mode==="inter" ? rounded(taxable*rate,10000n) : 0n;
        const total = taxable+c+c+i;
        totals.subtotal+=gross; totals.discount_total+=reduction; totals.taxable_total+=taxable;
        totals.cgst+=c; totals.sgst+=c; totals.igst+=i; totals.total+=total;
        row.querySelector("[data-line-total]").textContent=money(total);
      }
      for (const [key,value] of Object.entries(totals)) form.querySelector('[data-total="'+key+'"]').textContent=money(value);
      status.textContent = "Preview only — save to confirm the official quotation totals.";
    } catch (error) {
      form.querySelectorAll("[data-total],[data-line-total]").forEach(el=>el.textContent="—");
      status.textContent = error.message;
    }
  }
  add.addEventListener("click",()=>{
    if (rows.children.length>=30) return;
    const row=rows.firstElementChild.cloneNode(true);
    row.querySelectorAll("input,textarea").forEach(input=>input.value=input.name==="quantity"?"1":input.type==="number"?"0":"");
    rows.append(row); refresh(); row.querySelector("textarea").focus();
  });
  rows.addEventListener("click",event=>{
    const button=event.target.closest(".remove-quote-row");
    if(button && rows.children.length>1){button.closest(".quote-item").remove();refresh();}
  });
  form.addEventListener("input",refresh);
  form.addEventListener("change",refresh);
  let dirty=false;
  form.addEventListener("input",()=>dirty=true);
  form.addEventListener("change",()=>dirty=true);
  rows.addEventListener("click",event=>{if(event.target.closest(".remove-quote-row"))dirty=true;});
  add.addEventListener("click",()=>dirty=true);
  form.addEventListener("submit",()=>dirty=false);
  document.querySelectorAll('button[value="issue"],a[href$="/pdf"]').forEach(el=>{
    el.addEventListener("click",event=>{if(dirty){event.preventDefault();event.stopImmediatePropagation();alert("Save your quotation draft before issuing or downloading the PDF.");}},true);
  });
  refresh();
})();
