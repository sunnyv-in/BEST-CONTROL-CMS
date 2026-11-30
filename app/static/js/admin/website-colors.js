(() => {
  const theme=document.querySelector('select[name="theme"]');
  if(!theme)return;
  const pickers=[...document.querySelectorAll("[data-color-for]")];
  const valid=value=>/^#[0-9a-f]{6}$/i.test(value);
  const palettes=[...document.querySelectorAll("[data-palette]")];
  function syncPreset(){
    const chosen=palettes.find(p=>p.dataset.palette===theme.value);
    if(chosen){
      const values={accent_color:chosen.dataset.accent,navbar_color:chosen.dataset.nav,
        background_color:chosen.dataset.paper,secondary_color:"#f28b22",
        footer_color:theme.value==="forest"?"#12382e":chosen.dataset.accent};
      for(const picker of pickers){
        const field=document.getElementById(picker.dataset.colorFor);
        if(field&&valid(values[field.name]))field.value=picker.value=values[field.name];
      }
    }
  }
  pickers.forEach(picker=>{
    const field=document.getElementById(picker.dataset.colorFor);
    if(!field)return;
    if(valid(field.value))picker.value=field.value;
    picker.addEventListener("input",()=>{field.value=picker.value;theme.value="custom";});
    field.addEventListener("input",()=>{if(valid(field.value)){picker.value=field.value;theme.value="custom";}});
  });
  theme.addEventListener("change",syncPreset);
  // Do not discard saved or submitted custom values.
  if(!document.querySelector(".site-settings-admin .alert-danger"))syncPreset();
})();
