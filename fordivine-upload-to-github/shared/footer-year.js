(function () {
  var year = String(new Date().getFullYear());
  var nodes = document.querySelectorAll(".fd-year");
  for (var i = 0; i < nodes.length; i++) {
    if (nodes[i].textContent !== year) nodes[i].textContent = year;
  }
})();
