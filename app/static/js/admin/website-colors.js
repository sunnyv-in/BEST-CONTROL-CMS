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

(() => {
  const builder=document.querySelector("[data-theme-builder]");
  if(!builder)return;
  const preview=builder.querySelector("[data-theme-preview]");
  const tokens={accent_color:"accent",navbar_color:"nav",secondary_color:"secondary",background_color:"paper",footer_color:"footer"};
  function luminance(hex){
    const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
    return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;
  }
  function update(input){
    const key=input.dataset.themeColor,value=input.value;
    if(!/^#[0-9a-f]{6}$/i.test(value))return;
    preview.style.setProperty("--preview-"+tokens[key],value);
    builder.querySelector('[data-theme-value="'+key+'"]').textContent=value;
    if(key==="navbar_color")preview.style.setProperty("--preview-nav-ink",1.05/(luminance(value)+.05)>=4.5?"#fff":"#111");
  }
  builder.querySelectorAll("[data-theme-color]").forEach(input=>{update(input);input.addEventListener("input",()=>update(input));});
})();
