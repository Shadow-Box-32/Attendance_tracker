document.querySelectorAll("form[data-confirm]").forEach(f =>
  f.addEventListener("submit", e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");

// Keep the scroll position when a form reloads the same page.
try {
  const saved = JSON.parse(sessionStorage.getItem("scroll") || "null");
  sessionStorage.removeItem("scroll");
  if (saved && saved.path === location.pathname) scrollTo(0, saved.y);
} catch (e) {}
document.addEventListener("submit", e => {
  if (e.defaultPrevented) return;
  try { sessionStorage.setItem("scroll", JSON.stringify({ path: location.pathname, y: scrollY })); } catch (err) {}
});
