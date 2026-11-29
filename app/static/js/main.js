// Native details handles the mobile navigation. Only enhance the gallery.
const galleryMain = document.getElementById("product-gallery-main");
if (galleryMain) {
  const thumbs = document.querySelectorAll("[data-gallery-src]");
  thumbs.forEach((button) => {
    button.addEventListener("click", () => {
      galleryMain.src = button.dataset.gallerySrc;
      galleryMain.alt = button.dataset.galleryAlt;
      const zoom = document.getElementById("product-gallery-zoom");
      if (zoom) zoom.href = button.dataset.gallerySrc;
      thumbs.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
    });
  });
}
const mobileNav = document.querySelector(".nav-mobile");
if (mobileNav) {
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
