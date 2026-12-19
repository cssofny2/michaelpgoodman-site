/* ElevateAI catalog search/filter/sort — progressive enhancement, hub only. */
(function () {
  var grid = document.querySelector(".ea-catalog");
  if (!grid) return;
  var cards = Array.prototype.slice.call(grid.querySelectorAll("li[data-track]"));
  var search = document.getElementById("ea-search");
  var sort = document.getElementById("ea-sort");
  var count = document.getElementById("ea-count");
  var pills = Array.prototype.slice.call(grid.querySelectorAll(".ea-pills button"));
  var track = "All";
  function apply() {
    var q = (search.value || "").trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (c) {
      var ok = (track === "All" || c.dataset.track === track) &&
        (!q || c.textContent.toLowerCase().indexOf(q) !== -1);
      c.hidden = !ok;
      if (ok) shown++;
    });
    grid.querySelectorAll("[data-ea-group]").forEach(function (g) {
      var any = Array.prototype.some.call(g.querySelectorAll("li[data-track]"), function (c) { return !c.hidden; });
      g.hidden = !any;
    });
    count.textContent = "Showing " + shown + " of " + cards.length + " specialty courses";
  }
  pills.forEach(function (b) {
    b.addEventListener("click", function () {
      track = b.dataset.track;
      pills.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      apply();
    });
  });
  search.addEventListener("input", apply);
  sort.addEventListener("change", function () {
    grid.querySelectorAll("ul").forEach(function (ul) {
      var items = Array.prototype.slice.call(ul.children);
      items.sort(function (a, b) {
        return sort.value === "title"
          ? a.textContent.trim().localeCompare(b.textContent.trim())
          : Number(a.dataset.idx) - Number(b.dataset.idx);
      });
      items.forEach(function (i) { ul.appendChild(i); });
    });
  });
  apply();
})();
