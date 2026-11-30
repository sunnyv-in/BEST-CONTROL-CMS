(() => {
  const token=document.getElementById("invitation-token");
  if(token && /^#[A-Za-z0-9_-]{43}$/.test(location.hash)){
    token.value=location.hash.slice(1);
    history.replaceState(null,"",location.pathname);
  }
  const button=document.getElementById("copy-link");
  if(button)button.addEventListener("click",async()=>{
    const field=document.getElementById("share-link");
    try{await navigator.clipboard.writeText(field.value);document.getElementById("copy-result").textContent="Link copied.";}
    catch{field.select();document.getElementById("copy-result").textContent="Select and copy the link manually.";}
  });
})();
