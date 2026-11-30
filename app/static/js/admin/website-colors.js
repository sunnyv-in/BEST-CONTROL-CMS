document.querySelectorAll("[data-color-for]").forEach(picker=>{
  const field=document.getElementById(picker.dataset.colorFor);
  const theme=document.getElementById("theme");
  if(!field)return;
  if(/^#[0-9a-f]{6}$/i.test(field.value))picker.value=field.value;
  picker.addEventListener("input",()=>{field.value=picker.value;if(theme)theme.value="custom";});
  field.addEventListener("input",()=>{if(/^#[0-9a-f]{6}$/i.test(field.value)){picker.value=field.value;if(theme)theme.value="custom";}});
});
