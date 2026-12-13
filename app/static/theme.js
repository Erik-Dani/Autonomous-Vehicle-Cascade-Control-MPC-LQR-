/* Light/dark theme selector. The choice is remembered in this browser only;
   without a stored choice the page follows the system preference. */
(function () {
  var root = document.documentElement;
  function stored() { try { return localStorage.getItem("theme"); } catch (e) { return null; } }
  function system() { return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
  function apply(theme) {
    root.setAttribute("data-theme", theme);
    var b = document.getElementById("theme-toggle");
    if (b) {
      b.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      // texts come from the page (data-light / data-dark), already in its language
      b.setAttribute("aria-label", (theme === "dark" ? b.dataset.light : b.dataset.dark) || b.getAttribute("aria-label"));
      b.title = b.getAttribute("aria-label");
    }
  }
  apply(stored() || system());
  document.addEventListener("DOMContentLoaded", function () {
    apply(root.getAttribute("data-theme"));
    // reduced motion: stop the drawings and the preview videos of the home page
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) {
      document.querySelectorAll("svg").forEach(function (s) { if (s.pauseAnimations) s.pauseAnimations(); });
      document.querySelectorAll("video[autoplay]").forEach(function (v) { v.removeAttribute("autoplay"); v.pause(); });
    }
    var b = document.getElementById("theme-toggle");
    if (!b) return;
    b.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      apply(next);
      try { localStorage.setItem("theme", next); } catch (e) { /* private mode: not remembered */ }
    });
  });
  if (window.matchMedia) {
    var mq = matchMedia("(prefers-color-scheme: dark)");
    var follow = function (e) { if (!stored()) apply(e.matches ? "dark" : "light"); };
    if (mq.addEventListener) mq.addEventListener("change", follow);
  }
})();
