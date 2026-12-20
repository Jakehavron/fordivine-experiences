(function () {
  var IFRAME_ALLOW =
    "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";

  function fallbackThumb(img) {
    if (!img || img.dataset.fallbackApplied === "1") return;
    var fallback = img.getAttribute("data-fallback-src");
    if (!fallback || img.src === fallback) return;
    img.dataset.fallbackApplied = "1";
    img.src = fallback;
  }

  function activate(root) {
    if (!root || root.getAttribute("data-activated") === "true") return;
    var videoId = root.getAttribute("data-video-id");
    var start = root.getAttribute("data-start") || "0";
    var title = root.getAttribute("data-title") || "YouTube video player";
    var frame = root.querySelector(".fd-youtube-facade__frame");
    if (!videoId || !frame) return;

    var iframe = document.createElement("iframe");
    iframe.src =
      "https://www.youtube-nocookie.com/embed/" +
      encodeURIComponent(videoId) +
      "?start=" +
      encodeURIComponent(start) +
      "&autoplay=1&rel=0";
    iframe.title = title;
    iframe.setAttribute("allow", IFRAME_ALLOW);
    iframe.setAttribute("allowfullscreen", "");
    iframe.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    iframe.setAttribute("loading", "eager");
    iframe.tabIndex = 0;

    frame.replaceChildren(iframe);
    root.setAttribute("data-activated", "true");
    iframe.focus();
  }

  function bind(root) {
    var button = root.querySelector(".fd-youtube-facade__play");
    var img = root.querySelector(".fd-youtube-facade__thumb");
    if (button) {
      button.addEventListener("click", function () {
        activate(root);
      });
    }
    if (img) {
      img.addEventListener("error", function () {
        fallbackThumb(img);
      });
      img.addEventListener("load", function () {
        if (img.naturalWidth > 0 && img.naturalWidth < 200) fallbackThumb(img);
      });
      if (img.complete && img.naturalWidth > 0 && img.naturalWidth < 200) {
        fallbackThumb(img);
      }
    }
  }

  function init() {
    document.querySelectorAll("[data-youtube-facade]").forEach(bind);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
