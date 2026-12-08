// Native details handles the mobile navigation. Only enhance the gallery.
const galleryMain = document.getElementById("product-gallery-main");
if (galleryMain) {
  const thumbs = document.querySelectorAll("[data-gallery-src]");
  thumbs.forEach((button) => {
    button.addEventListener("click", () => {
      galleryMain.src = button.dataset.gallerySrc;
      galleryMain.alt = button.dataset.galleryAlt;
      thumbs.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
    });
  });
}
const mobileNav = document.querySelector(".nav-mobile");
if (mobileNav) {
  document.addEventListener("pointerdown", (event) => {
    if (mobileNav.open && !mobileNav.contains(event.target)) mobileNav.open = false;
  });
  document.addEventListener("focusin", (event) => {
    if (mobileNav.open && !mobileNav.contains(event.target)) mobileNav.open = false;
  });
  mobileNav.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      mobileNav.open = false;
      mobileNav.querySelector("summary").focus();
    }
  });
  mobileNav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => { mobileNav.open = false; });
  });
}

/* Direction-aware floating public navigation. */
(() => {
  const header = document.querySelector(".site-header");
  if (!header) return;
  const readY = () => Math.max(0, window.scrollY || 0);
  let lastY = readY(), movement = 0, direction = 0, scheduled = false;
  const show = () => header.classList.remove("is-scroll-hidden");
  function update() {
    scheduled = false;
    const y = readY(), delta = y - lastY;
    lastY = y;
    if (y <= header.offsetHeight || mobileNav?.open || header.contains(document.activeElement)) {
      movement = 0; direction = 0; show(); return;
    }
    if (!delta) return;
    const nextDirection = Math.sign(delta);
    if (nextDirection !== direction) movement = 0;
    direction = nextDirection;
    movement += Math.abs(delta);
    if (movement < (direction < 0 ? 6 : 12)) return;
    header.classList.toggle("is-scroll-hidden", direction > 0);
    movement = 0;
  }
  window.addEventListener("scroll", () => {
    if (!scheduled) { scheduled = true; window.requestAnimationFrame(update); }
  }, { passive: true });
  header.addEventListener("focusin", show);
  mobileNav?.addEventListener("toggle", () => {
    if (mobileNav.open) show();
    lastY = readY(); movement = 0;
  });
  window.addEventListener("pageshow", () => {
    lastY = readY(); movement = 0; show();
  });
  update();
})();
