(() => {
  const root=document.querySelector("[data-showcase]");
  if(root){
    const slides=[...root.querySelectorAll("[data-slide]")], thumbs=[...root.querySelectorAll("[data-thumb]")];
    if(slides.length>1){
      let index=0,timer,paused=window.matchMedia("(prefers-reduced-motion: reduce)").matches,hover=false,focused=false;
      const delay=Math.max(3,Math.min(15,Number(root.dataset.interval)||5))*1000;
      const pause=root.querySelector("[data-pause]");
      function show(i){index=(i+slides.length)%slides.length;slides.forEach((s,n)=>s.hidden=n!==index);thumbs.forEach((s,n)=>s.setAttribute("aria-pressed",String(n===index)));}
      function schedule(){clearInterval(timer);if(!paused&&!hover&&!focused&&!document.hidden)timer=setInterval(()=>show(index+1),delay);}
      function state(){pause.textContent=paused?"▶":"Ⅱ";pause.setAttribute("aria-label",paused?"Play rotation":"Pause rotation");schedule();}
      function manual(i){show(i);schedule();}
      root.querySelectorAll("[data-carousel-controls]").forEach(e=>e.hidden=false);
      root.querySelector("[data-prev]").addEventListener("click",()=>manual(index-1));
      root.querySelector("[data-next]").addEventListener("click",()=>manual(index+1));
      thumbs.forEach((button,i)=>button.addEventListener("click",()=>manual(i)));
      pause.addEventListener("click",()=>{paused=!paused;state();});
      root.addEventListener("pointerenter",event=>{if(event.pointerType==="mouse"){hover=true;schedule();}});root.addEventListener("pointerleave",event=>{if(event.pointerType==="mouse"){hover=false;schedule();}});
      root.addEventListener("focusin",event=>{focused=event.target.matches(":focus-visible");schedule();});root.addEventListener("focusout",event=>{if(!root.contains(event.relatedTarget)){focused=false;schedule();}});
      document.addEventListener("visibilitychange",schedule);
      show(0);state();
    }
  }
  const reviews=document.querySelector("[data-testimonials]");
  if(reviews){
    const items=[...reviews.querySelectorAll("[data-testimonial]")];
    if(items.length>1){
      let index=0;const controls=reviews.querySelector(".industrial-testimonial-controls");controls.hidden=false;
      function show(i){index=(i+items.length)%items.length;items.forEach((item,n)=>item.hidden=n!==index);reviews.querySelector("[data-testimonial-count]").textContent=(index+1)+" / "+items.length;}
      reviews.querySelector("[data-testimonial-prev]").addEventListener("click",()=>show(index-1));
      reviews.querySelector("[data-testimonial-next]").addEventListener("click",()=>show(index+1));show(0);
    }
  }
})();
