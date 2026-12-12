(() => {
  // Measure the in-flow header to leave room for the next section on desktop.
  const header=document.querySelector(".site-header");
  const home=document.querySelector(".industrial-home");
  if(header&&home){
    const measure=()=>home.style.setProperty("--home-header-height",header.getBoundingClientRect().height+"px");
    measure();
    if("ResizeObserver" in window)new ResizeObserver(measure).observe(header);
    else window.addEventListener("resize",measure);
  }
  const root=document.querySelector("[data-showcase]");
  if(root){
    const slides=[...root.querySelectorAll("[data-slide]")], thumbs=[...root.querySelectorAll("[data-thumb]")];
    if(slides.length>1){
      let index=0,timer,paused=window.matchMedia("(prefers-reduced-motion: reduce)").matches,hover=false,focused=false;
      const delay=Math.max(3,Math.min(15,Number(root.dataset.interval)||5))*1000;
      const pause=root.querySelector("[data-pause]");
      function show(i){index=(i+slides.length)%slides.length;slides.forEach((s,n)=>s.hidden=n!==index);thumbs.forEach((s,n)=>s.setAttribute("aria-pressed",String(n===index)));}
      function schedule(){clearInterval(timer);if(!paused&&!hover&&!focused&&!document.hidden)timer=setInterval(()=>show(index+1),delay);}
      function state(){pause.classList.toggle("is-paused",paused);pause.setAttribute("aria-label",paused?"Play rotation":"Pause rotation");schedule();}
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
  // Separate product catalogue carousel: normal page scroll stays vertical.
  const range=document.querySelector("[data-product-range]");
  if(range){
    const track=range.querySelector("[data-product-track]");
    const cards=[...track.children];
    const controls=range.querySelector("[data-range-controls]");
    const pause=range.querySelector("[data-range-pause]");
    const count=range.querySelector("[data-range-count]");
    const progress=range.querySelector("[data-range-progress]");
    const reduced=window.matchMedia("(prefers-reduced-motion: reduce)");
    const delay=Math.max(3,Math.min(15,Number(range.dataset.interval)||5))*1000;
    let timer,paused=!pause||reduced.matches,hover=false,focused=false,visible=false,raf=0;
    const maxScroll=()=>Math.max(0,track.scrollWidth-track.clientWidth);
    const canMove=()=>maxScroll()>4;
    const offsets=()=>cards.map(card=>card.offsetLeft-cards[0].offsetLeft);
    function step(direction){
      if(!canMove())return;
      const left=track.scrollLeft,max=maxScroll();
      const stops=[...new Set(offsets().map(value=>Math.min(max,value)).concat(max))];
      let target;
      if(direction>0)target=stops.find(value=>value>left+5)??0;
      else target=[...stops].reverse().find(value=>value<left-5)??max;
      track.scrollTo({left:target,behavior:reduced.matches?"auto":"smooth"});
    }
    function render(){
      const max=maxScroll(),left=track.scrollLeft;
      controls.hidden=!canMove();
      range.classList.toggle("is-enhanced",canMove());
      const bounds=track.getBoundingClientRect();
      const shown=cards.map((card,index)=>({index,rect:card.getBoundingClientRect()}))
        .filter(item=>item.rect.right>bounds.left+item.rect.width/2&&item.rect.left<bounds.right-item.rect.width/2);
      if(count)count.textContent=!canMove()?"":shown.length?(shown[0].index+1)+"–"+(shown[shown.length-1].index+1)+" of "+cards.length:cards.length+" products";
      if(progress)progress.style.width=(max>0?Math.min(100,Math.max(0,left/max*100)):100)+"%";
    }
    function schedule(){
      clearInterval(timer);
      if(canMove()&&!paused&&!hover&&!focused&&visible&&!document.hidden)timer=setInterval(()=>step(1),delay);
    }
    function state(){if(!pause)return;pause.classList.toggle("is-paused",paused);pause.setAttribute("aria-label",paused?"Play product rotation":"Pause product rotation");schedule();}
    function manual(direction){step(direction);schedule();}
    range.querySelector("[data-range-prev]").addEventListener("click",()=>manual(-1));
    range.querySelector("[data-range-next]").addEventListener("click",()=>manual(1));
    pause?.addEventListener("click",()=>{paused=!paused;state();});
    range.addEventListener("pointerenter",event=>{if(event.pointerType==="mouse"){hover=true;schedule();}});
    range.addEventListener("pointerleave",event=>{if(event.pointerType==="mouse"){hover=false;schedule();}});
    range.addEventListener("focusin",event=>{focused=event.target.matches(":focus-visible");schedule();});
    range.addEventListener("focusout",event=>{if(!range.contains(event.relatedTarget)){focused=false;schedule();}});
    track.addEventListener("scroll",()=>{if(!raf)raf=requestAnimationFrame(()=>{raf=0;render();});},{passive:true});
    if("IntersectionObserver" in window)new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;schedule();},{threshold:0.1}).observe(track);
    else visible=true;
    if("ResizeObserver" in window)new ResizeObserver(()=>{render();schedule();}).observe(track);
    else window.addEventListener("resize",()=>{render();schedule();});
    document.addEventListener("visibilitychange",schedule);
    if(reduced.addEventListener)reduced.addEventListener("change",event=>{if(event.matches){paused=true;state();}});
    render();state();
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
