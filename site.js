// Diagram boxes and photo thumbnails switch the photo shown beside them. Without this
// script the page still shows each project's default photo and the thumbnails open the files.
document.querySelectorAll(".sys-l").forEach(function (box) {
  var views = box.querySelectorAll(".view");
  if (!views.length) return;

  function show(img, n) {
    views.forEach(function (v) {
      v.hidden = v.dataset.img !== img;
      v.querySelectorAll(".co").forEach(function (c) { c.classList.toggle("on", c.dataset.n === n); });
      v.querySelectorAll(".lg-l li").forEach(function (l) { l.classList.toggle("on", l.dataset.n === n); });
    });
    box.querySelectorAll(".nd[data-n]").forEach(function (b) { b.classList.toggle("on", b.dataset.n === n); });
    box.querySelectorAll(".strip a").forEach(function (a) { a.classList.toggle("on", a.dataset.img === img); });
  }

  box.addEventListener("click", function (ev) {
    var node = ev.target.closest("button.nd");
    if (node) show(node.dataset.img, node.dataset.n);
  });
  box.querySelectorAll(".strip a").forEach(function (a) {
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      show(a.dataset.img, null);
    });
  });
});
