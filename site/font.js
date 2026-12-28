// クラロワ風フォント(お試し)。お試しページで選んだ人だけ、この端末で切り替わる。
// localStorage "supaken.font": "cr" = 見出しだけ / "cr-edge" = 見出し+フチと影 / "cr-all" = 本文も+フチと影 / なし = いつもの
(function () {
  var mode = "";
  try { mode = localStorage.getItem("supaken.font") || ""; } catch (e) {}
  if (mode !== "cr" && mode !== "cr-edge" && mode !== "cr-all") return;
  function add(href) {
    var l = document.createElement("link");
    l.rel = "stylesheet"; l.href = href;
    document.head.appendChild(l);
  }
  document.documentElement.classList.add("crfont");
  // この script は各ページの </head> の直前にあるので、Google Fonts の指定より後ろに入る(後ろが優先)
  add("/crfont.css?v=1");
  if (mode === "cr-all") add("/crfont-all.css?v=1");
  if (mode === "cr-edge" || mode === "cr-all") {
    document.documentElement.classList.add("crfont-edge");
    add("/crfont-edge.css?v=1");
  }
})();
