// Layout check for the science deck. Open index.html?check (slide mode) or index.html?page&check (one-page mode).
// Slide mode, per slide: text outside the safe area or in the footer, fonts below 24 px (SVG text scaled to stage
// units), overlapping text, text over figures, near-touching text blocks, labels that wrap, hidden overflow,
// elements leaving the slide, broken images, and inside SVGs: overlapping texts, text leaving the SVG, chart text
// over marks, crossing diagram wires, wires through boxes, wires crossing text and diagram text leaving its box.
// One-page mode: horizontal page overflow, elements wider than the viewport, overlapping text per section,
// HTML fonts below 17 px, overlapping SVG texts, broken images.
window.addEventListener("load", function () {
  "use strict";
  var TOL = 1;
  var stage = document.getElementById("stage");
  var deck = window.TRUSTFILL_DECK;
  var problems = [];
  var PAGE = deck.isPage();

  function scale() { return PAGE ? 1 : stage.getBoundingClientRect().width / 1920; }
  function local(r) {
    if (PAGE) return { l: r.left, t: r.top, r: r.right, b: r.bottom };
    var o = stage.getBoundingClientRect(), s = scale();
    return { l: (r.left - o.left) / s, t: (r.top - o.top) / s, r: (r.right - o.left) / s, b: (r.bottom - o.top) / s };
  }
  function visible(el) {
    var box = local(el.getBoundingClientRect());
    for (var p = el.parentElement; p && p !== stage; p = p.parentElement) {
      var cs = getComputedStyle(p);
      if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
      var c = local(p.getBoundingClientRect());
      box = { l: Math.max(box.l, c.l), t: Math.max(box.t, c.t), r: Math.min(box.r, c.r), b: Math.min(box.b, c.b) };
    }
    return box;
  }
  function overlap(a, b, tol) {
    tol = tol === undefined ? TOL : tol;
    return Math.min(a.r, b.r) - Math.max(a.l, b.l) > tol && Math.min(a.b, b.b) - Math.max(a.t, b.t) > tol;
  }
  function inside(a, b, pad) {
    pad = pad || 0;
    return a.l >= b.l + pad - TOL && a.r <= b.r - pad + TOL && a.t >= b.t + pad - TOL && a.b <= b.b - pad + TOL;
  }
  function label(el) {
    var t = (el.textContent || el.getAttribute("class") || el.tagName).trim().replace(/\s+/g, " ");
    return t.length > 50 ? t.slice(0, 47) + "…" : t;
  }
  function textRuns(root) {
    var runs = [], walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null), n;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue.trim()) continue;
      var el = n.parentElement;
      if (el.closest("svg") || el.closest("details:not([open]) > :not(summary)")) continue;
      var range = document.createRange(); range.selectNodeContents(n);
      Array.prototype.forEach.call(range.getClientRects(), function (r) {
        if (r.width > 0 && r.height > 0) runs.push({ el: el, node: n, box: local(r) });
      });
    }
    return runs;
  }
  function segments(path) {
    var d = path.getAttribute("d"), re = /([MHVL])\s*([-\d.]+)(?:[,\s]+([-\d.]+))?/g, m, x = 0, y = 0, out = [];
    while ((m = re.exec(d))) {
      var c = m[1], a = parseFloat(m[2]), b = parseFloat(m[3]), nx = x, ny = y;
      if (c === "M") { x = a; y = b; continue; }
      if (c === "H") nx = a; else if (c === "V") ny = a; else { nx = a; ny = b; }
      out.push({ x1: x, y1: y, x2: nx, y2: ny }); x = nx; y = ny;
    }
    return out;
  }
  function properCross(p, q) {
    var h = p.y1 === p.y2 ? p : q.y1 === q.y2 ? q : null;
    var v = p.x1 === p.x2 ? p : q.x1 === q.x2 ? q : null;
    if (!h || !v || h === v) {
      if (p.y1 === p.y2 && q.y1 === q.y2 && p.y1 === q.y1)
        return Math.min(Math.max(p.x1, p.x2), Math.max(q.x1, q.x2)) - Math.max(Math.min(p.x1, p.x2), Math.min(q.x1, q.x2)) > TOL;
      if (p.x1 === p.x2 && q.x1 === q.x2 && p.x1 === q.x1)
        return Math.min(Math.max(p.y1, p.y2), Math.max(q.y1, q.y2)) - Math.max(Math.min(p.y1, p.y2), Math.min(q.y1, q.y2)) > TOL;
      return false;
    }
    var hx0 = Math.min(h.x1, h.x2), hx1 = Math.max(h.x1, h.x2), vy0 = Math.min(v.y1, v.y2), vy1 = Math.max(v.y1, v.y2);
    return v.x1 > hx0 + TOL && v.x1 < hx1 - TOL && h.y1 > vy0 + TOL && h.y1 < vy1 - TOL;
  }
  function segThroughRect(s, r) {
    var x0 = Math.min(s.x1, s.x2), x1 = Math.max(s.x1, s.x2), y0 = Math.min(s.y1, s.y2), y1 = Math.max(s.y1, s.y2);
    var ix = Math.min(x1, r.x + r.w) - Math.max(x0, r.x), iy = Math.min(y1, r.y + r.h) - Math.max(y0, r.y);
    if (s.y1 === s.y2) return s.y1 > r.y + TOL && s.y1 < r.y + r.h - TOL && ix > TOL;
    return s.x1 > r.x + TOL && s.x1 < r.x + r.w - TOL && iy > TOL;
  }
  // SVG text boxes in user units, effective font size in output pixels (stage units in slide mode)
  function svgUnit(svg) {
    var vb = svg.viewBox.baseVal, w = local(svg.getBoundingClientRect());
    return vb && vb.width ? (w.r - w.l) / vb.width : 1;
  }

  function checkSvgs(root, tag, minFont) {
    root.querySelectorAll("svg.chart, svg.diagram, svg.px").forEach(function (svg) {
      if (!svg.getBoundingClientRect().width) return;
      var unit = svgUnit(svg), vb = svg.viewBox.baseVal, id = svg.id || svg.getAttribute("class");
      var texts = Array.prototype.slice.call(svg.querySelectorAll("text"));
      var tb = texts.map(function (t) { var b = t.getBBox(); return { el: t, l: b.x, t: b.y, r: b.x + b.width, b: b.y + b.height }; });
      tb.forEach(function (t) {
        var fs = parseFloat(getComputedStyle(t.el).fontSize) * unit;
        if (fs < minFont - 0.01) problems.push(tag + ": SVG font " + fs.toFixed(1) + "px in " + id + ": " + label(t.el));
        if (t.l < -TOL || t.r > vb.width + TOL || t.t < -TOL || t.b > vb.height + TOL) problems.push(tag + ": SVG text leaves " + id + ": " + label(t.el));
      });
      for (var x = 0; x < tb.length; x++) for (var y = x + 1; y < tb.length; y++)
        if (overlap(tb[x], tb[y], 0.5)) problems.push(tag + ": SVG texts overlap in " + id + ": " + label(tb[x].el) + " / " + label(tb[y].el));
      if (svg.classList.contains("chart")) {
        // chart text must not sit on a data mark, unless the text belongs to that mark's group (cell/segment labels)
        var marks = Array.prototype.slice.call(svg.querySelectorAll(".mk"));
        tb.forEach(function (t) {
          marks.forEach(function (mk) {
            if (mk.parentNode === t.el.parentNode) return;
            var b = mk.getBBox(), mb = { l: b.x, t: b.y, r: b.x + b.width, b: b.y + b.height };
            if (overlap(t, mb, 1)) problems.push(tag + ": chart text over a mark in " + id + ": " + label(t.el));
          });
        });
      }
      if (!svg.classList.contains("diagram")) return;
      var wires = Array.prototype.slice.call(svg.querySelectorAll("path.wire")), segs = [];
      wires.forEach(function (w, k) { segments(w).forEach(function (s) { s.w = k; segs.push(s); }); });
      for (var p = 0; p < segs.length; p++) for (var q = p + 1; q < segs.length; q++) {
        if (segs[p].w === segs[q].w) continue;
        if (properCross(segs[p], segs[q])) problems.push(tag + ": wires cross: " + wires[segs[p].w].getAttribute("d") + " × " + wires[segs[q].w].getAttribute("d"));
      }
      var rects = Array.prototype.map.call(svg.querySelectorAll("rect"), function (r) {
        return { el: r, x: +r.getAttribute("x"), y: +r.getAttribute("y"), w: +r.getAttribute("width"), h: +r.getAttribute("height") };
      });
      segs.forEach(function (s) { rects.forEach(function (r) { if (segThroughRect(s, r)) problems.push(tag + ": wire runs through a box: " + wires[s.w].getAttribute("d")); }); });
      tb.forEach(function (t) {
        var cx = (t.l + t.r) / 2, cy = (t.t + t.b) / 2;
        var host = rects.filter(function (r) { return cx > r.x && cx < r.x + r.w && cy > r.y && cy < r.y + r.h; })[0];
        if (host && !inside(t, { l: host.x, t: host.y, r: host.x + host.w, b: host.y + host.h }, 10))
          problems.push(tag + ": SVG text not inside its box with 10px padding: " + label(t.el));
        rects.forEach(function (r) { if (r !== host && overlap(t, { l: r.x, t: r.y, r: r.x + r.w, b: r.y + r.h })) problems.push(tag + ": SVG text overlaps another box: " + label(t.el)); });
        segs.forEach(function (s) {
          var sb = { l: Math.min(s.x1, s.x2) - 2, r: Math.max(s.x1, s.x2) + 2, t: Math.min(s.y1, s.y2) - 2, b: Math.max(s.y1, s.y2) + 2 };
          if (overlap(t, sb)) problems.push(tag + ": wire crosses text: " + label(t.el));
        });
      });
    });
  }

  function textChecks(runs, tag, minFont, area, contentBottom) {
    runs.forEach(function (r) {
      if (area && !inside(r.box, area, 40)) problems.push(tag + ": text outside safe area: " + label(r.el));
      if (contentBottom !== undefined && !r.el.closest(".footer") && r.box.b > contentBottom + TOL) problems.push(tag + ": text runs into footer: " + label(r.el));
      var fs = parseFloat(getComputedStyle(r.el).fontSize);
      if (fs < minFont - 0.01) problems.push(tag + ": font " + fs.toFixed(1) + "px < " + minFont + ": " + label(r.el));
    });
    for (var a = 0; a < runs.length; a++) for (var b = a + 1; b < runs.length; b++) {
      if (runs[a].node === runs[b].node) continue;
      if (overlap(runs[a].box, runs[b].box)) problems.push(tag + ": text overlaps: \"" + label(runs[a].el) + "\" / \"" + label(runs[b].el) + "\"");
    }
  }

  function checkSlide(i) {
    deck.show(i);
    var slide = document.querySelectorAll(".slide")[i];
    var tag = "slide " + (i + 1) + " (" + slide.getAttribute("data-title") + ")";
    var footer = slide.querySelector(".footer");
    var contentBottom = footer ? local(footer.getBoundingClientRect()).t : 1080;
    var runs = textRuns(slide);
    textChecks(runs, tag, 24, { l: 0, t: 0, r: 1920, b: 1080 }, contentBottom);
    function block(el) { while (el && getComputedStyle(el).display === "inline") el = el.parentElement; return el; }
    for (var c = 0; c < runs.length; c++) for (var d = c + 1; d < runs.length; d++) {
      var A = runs[c], B = runs[d];
      if (block(A.el) === block(B.el)) continue;
      var vov = Math.min(A.box.b, B.box.b) - Math.max(A.box.t, B.box.t);
      if (vov < 0.5 * Math.min(A.box.b - A.box.t, B.box.b - B.box.t)) continue;
      var gap = Math.max(A.box.l, B.box.l) - Math.min(A.box.r, B.box.r);
      if (gap >= 0 && gap < 14) problems.push(tag + ": text blocks nearly touch (" + gap.toFixed(0) + "px): \"" + label(A.el) + "\" / \"" + label(B.el) + "\"");
    }
    slide.querySelectorAll(".footer .src, .legend span, .chart-title, .stat .num, .imgcell .nm, .folds .rh, .counts .rh, table.t td.m, .toc-item .tt, h1, .kicker").forEach(function (el) {
      var range = document.createRange(); range.selectNodeContents(el);
      var rs = Array.prototype.filter.call(range.getClientRects(), function (r) { return r.width > 0 && r.height > 0; }).sort(function (a, b) { return a.top - b.top; });
      var lines = 0, bottom = -Infinity;
      rs.forEach(function (r) { if (r.top >= bottom - 2) { lines++; bottom = r.bottom; } else bottom = Math.max(bottom, r.bottom); });
      if (lines > 1) problems.push(tag + ": label wraps onto " + lines + " lines: " + label(el));
    });
    slide.querySelectorAll("figure, img, svg").forEach(function (f) {
      var fb = visible(f);
      runs.forEach(function (r) { if (!f.contains(r.el) && overlap(r.box, fb)) problems.push(tag + ": text over figure: " + label(r.el)); });
    });
    // figures must not overlap each other
    var figs = Array.prototype.slice.call(slide.querySelectorAll("svg.chart, svg.diagram, svg.px, figure, .strip"));
    for (var x = 0; x < figs.length; x++) for (var y = x + 1; y < figs.length; y++) {
      if (figs[x].contains(figs[y]) || figs[y].contains(figs[x])) continue;
      if (overlap(visible(figs[x]), visible(figs[y]))) problems.push(tag + ": figures overlap: " + (figs[x].id || figs[x].tagName) + " / " + (figs[y].id || figs[y].tagName));
    }
    slide.querySelectorAll("*").forEach(function (el) {
      if (el.closest("svg") || el.tagName === "IMG") return;
      var cs = getComputedStyle(el);
      if (cs.display === "none") return;
      if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0 && cs.overflowX !== "visible" && !el.classList.contains("strip"))
        problems.push(tag + ": horizontal overflow hidden in " + label(el));
      if (el.scrollHeight > el.clientHeight + 2 && el.clientHeight > 0 && cs.overflowY !== "visible" && !el.classList.contains("strip"))
        problems.push(tag + ": vertical overflow hidden in " + label(el));
      var box = local(el.getBoundingClientRect());
      if (box.r - box.l > 0 && (box.r > 1920 - 40 + TOL || box.l < 40 - TOL || box.b > 1080 + TOL) && !el.classList.contains("slide") && !el.classList.contains("footer"))
        problems.push(tag + ": element leaves the safe area: " + label(el));
    });
    slide.querySelectorAll("img").forEach(function (img) {
      if (!img.complete || img.naturalWidth === 0) problems.push(tag + ": image did not load: " + img.getAttribute("src"));
    });
    checkSvgs(slide, tag, 24);
  }

  function checkPage() {
    var W = document.documentElement.clientWidth;
    if (document.documentElement.scrollWidth > W + 1) problems.push("page: horizontal overflow, scrollWidth " + document.documentElement.scrollWidth + " > " + W);
    document.querySelectorAll("#stage *, #pagenav *").forEach(function (el) {
      if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") return;
      var r = el.getBoundingClientRect();
      if (r.width > 0 && (r.right > W + 1 || r.left < -1)) problems.push("page: element exceeds viewport width: " + label(el));
    });
    document.querySelectorAll(".slide").forEach(function (slide, i) {
      var tag = "page section " + (i + 1) + " (" + slide.getAttribute("data-title") + ")";
      var runs = textRuns(slide);
      textChecks(runs, tag, 17);
      slide.querySelectorAll("figure, img, svg").forEach(function (f) {
        var fb = visible(f);
        runs.forEach(function (r) { if (!f.contains(r.el) && overlap(r.box, fb)) problems.push(tag + ": text over figure: " + label(r.el)); });
      });
      slide.querySelectorAll("img").forEach(function (img) {
        if (!img.complete || img.naturalWidth === 0) problems.push(tag + ": image did not load: " + img.getAttribute("src"));
      });
      checkSvgs(slide, tag, 12);
    });
  }

  if (PAGE) checkPage();
  else { for (var i = 0; i < deck.count; i++) checkSlide(i); deck.show(0); }
  var pre = document.createElement("pre");
  pre.id = "check-report";
  pre.textContent = JSON.stringify({ mode: PAGE ? "page" : "slides", window: [window.innerWidth, window.innerHeight], slides: deck.count, problems: problems }, null, 1);
  pre.style.cssText = "position:fixed;left:0;top:0;z-index:99;background:#fff;color:#000;font:14px monospace;max-height:100vh;overflow:auto;padding:8px";
  document.body.appendChild(pre);
  document.title = "CHECK " + (problems.length ? "FAIL " + problems.length : "OK");
});
