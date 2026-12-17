// Layout check for the deck. Open index.html?check (or run check.py) to use it.
// Reports, per slide: text outside the slide or footer area, clipped/overflowing boxes,
// overlapping text, text over figures, fonts below the minimum, crossing diagram wires,
// wires running through diagram boxes and diagram text leaving its box.
window.addEventListener("load", function () {
  "use strict";
  var MIN_FONT = 26, TOL = 1;
  var stage = document.getElementById("stage");
  var deck = window.TRUSTFILL_DECK;
  var problems = [];

  function scale() { return stage.getBoundingClientRect().width / 1920; }
  function local(r) {
    var o = stage.getBoundingClientRect(), s = scale();
    return { l: (r.left - o.left) / s, t: (r.top - o.top) / s, r: (r.right - o.left) / s, b: (r.bottom - o.top) / s };
  }
  // Box of an element after clipping by ancestors that hide overflow.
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
  function overlap(a, b) {
    return Math.min(a.r, b.r) - Math.max(a.l, b.l) > TOL && Math.min(a.b, b.b) - Math.max(a.t, b.t) > TOL;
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
    var runs = [], walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue.trim()) continue;
      var el = n.parentElement;
      if (el.closest(".notes")) continue;
      if (el.closest("svg")) continue; // SVG text is checked separately
      var range = document.createRange(); range.selectNodeContents(n);
      Array.prototype.forEach.call(range.getClientRects(), function (r) {
        if (r.width > 0 && r.height > 0) runs.push({ el: el, node: n, box: local(r) });
      });
    }
    return runs;
  }

  // Parse simple wire paths made of M/H/V commands into segments.
  function segments(path) {
    var d = path.getAttribute("d"), re = /([MHVL])\s*([-\d.]+)(?:[,\s]+([-\d.]+))?/g, m, x = 0, y = 0, out = [];
    while ((m = re.exec(d))) {
      var c = m[1], a = parseFloat(m[2]), b = parseFloat(m[3]);
      var nx = x, ny = y;
      if (c === "M") { x = a; y = b; continue; }
      if (c === "H") nx = a; else if (c === "V") ny = a; else { nx = a; ny = b; }
      out.push({ x1: x, y1: y, x2: nx, y2: ny }); x = nx; y = ny;
    }
    return out;
  }
  function properCross(p, q) {
    // axis-aligned segments: a horizontal and a vertical crossing strictly inside both
    var h = p.y1 === p.y2 ? p : q.y1 === q.y2 ? q : null;
    var v = p.x1 === p.x2 ? p : q.x1 === q.x2 ? q : null;
    if (!h || !v || h === v) {
      if (p.y1 === p.y2 && q.y1 === q.y2 && p.y1 === q.y1) { // collinear horizontal overlap
        var o = Math.min(Math.max(p.x1, p.x2), Math.max(q.x1, q.x2)) - Math.max(Math.min(p.x1, p.x2), Math.min(q.x1, q.x2));
        return o > TOL;
      }
      if (p.x1 === p.x2 && q.x1 === q.x2 && p.x1 === q.x1) {
        var o2 = Math.min(Math.max(p.y1, p.y2), Math.max(q.y1, q.y2)) - Math.max(Math.min(p.y1, p.y2), Math.min(q.y1, q.y2));
        return o2 > TOL;
      }
      return false;
    }
    var hx0 = Math.min(h.x1, h.x2), hx1 = Math.max(h.x1, h.x2), vy0 = Math.min(v.y1, v.y2), vy1 = Math.max(v.y1, v.y2);
    return v.x1 > hx0 + TOL && v.x1 < hx1 - TOL && h.y1 > vy0 + TOL && h.y1 < vy1 - TOL;
  }
  function segThroughRect(s, r) {
    // true if the open segment interior runs through the open rectangle interior
    var x0 = Math.min(s.x1, s.x2), x1 = Math.max(s.x1, s.x2), y0 = Math.min(s.y1, s.y2), y1 = Math.max(s.y1, s.y2);
    var ix = Math.min(x1, r.x + r.w) - Math.max(x0, r.x), iy = Math.min(y1, r.y + r.h) - Math.max(y0, r.y);
    if (s.y1 === s.y2) return s.y1 > r.y + TOL && s.y1 < r.y + r.h - TOL && ix > TOL;
    return s.x1 > r.x + TOL && s.x1 < r.x + r.w - TOL && iy > TOL;
  }

  function checkSlide(i) {
    deck.show(i);
    var slide = document.querySelectorAll(".slide")[i];
    var tag = "slide " + (i + 1) + " (" + slide.getAttribute("data-title") + ")";
    var area = { l: 0, t: 0, r: 1920, b: 1080 };
    var footer = slide.querySelector(".footer");
    var contentBottom = footer ? local(footer.getBoundingClientRect()).t : 1080;
    var runs = textRuns(slide);

    runs.forEach(function (r) {
      if (!inside(r.box, area, 40)) problems.push(tag + ": text outside safe area: " + label(r.el));
      if (!r.el.closest(".footer") && r.box.b > contentBottom + TOL) problems.push(tag + ": text runs into footer: " + label(r.el));
      var fs = parseFloat(getComputedStyle(r.el).fontSize);
      if (fs < MIN_FONT - 0.01) problems.push(tag + ": font " + fs + "px < " + MIN_FONT + ": " + label(r.el));
    });
    // overlapping text runs
    for (var a = 0; a < runs.length; a++) for (var b = a + 1; b < runs.length; b++) {
      if (runs[a].node === runs[b].node) continue;
      if (overlap(runs[a].box, runs[b].box)) problems.push(tag + ": text overlaps: \"" + label(runs[a].el) + "\" / \"" + label(runs[b].el) + "\"");
    }
    // separate text blocks on the same line that nearly touch, and labels that wrap unexpectedly
    function block(el) {
      while (el && getComputedStyle(el).display === "inline") el = el.parentElement;
      return el;
    }
    for (var c = 0; c < runs.length; c++) for (var d = c + 1; d < runs.length; d++) {
      var A = runs[c], B = runs[d];
      if (block(A.el) === block(B.el)) continue;
      var vov = Math.min(A.box.b, B.box.b) - Math.max(A.box.t, B.box.t);
      if (vov < 0.5 * Math.min(A.box.b - A.box.t, B.box.b - B.box.t)) continue;
      var gap = Math.max(A.box.l, B.box.l) - Math.min(A.box.r, B.box.r);
      if (gap >= 0 && gap < 16) problems.push(tag + ": text blocks nearly touch (" + gap.toFixed(0) + "px): \"" + label(A.el) + "\" / \"" + label(B.el) + "\"");
    }
    slide.querySelectorAll(".bar-legend span, .legend .chip, .tile .name, .col-label").forEach(function (el) {
      // count visual lines: rects that do not overlap vertically with the current line start a new one
      var range = document.createRange(); range.selectNodeContents(el);
      var rs = Array.prototype.filter.call(range.getClientRects(), function (r) { return r.width > 0 && r.height > 0; })
        .sort(function (a, b) { return a.top - b.top; });
      var lines = 0, bottom = -Infinity;
      rs.forEach(function (r) { if (r.top >= bottom - 2) { lines++; bottom = r.bottom; } else bottom = Math.max(bottom, r.bottom); });
      if (lines > 1) problems.push(tag + ": label wraps onto " + lines + " lines: " + label(el));
    });
    // text over figures / images (except a placeholder's own label)
    slide.querySelectorAll(".figure, img, svg").forEach(function (f) {
      var fb = visible(f);
      runs.forEach(function (r) {
        if (f.contains(r.el)) return;
        if (overlap(r.box, fb)) problems.push(tag + ": text over figure: " + label(r.el));
      });
    });
    // clipped or overflowing boxes
    slide.querySelectorAll("*").forEach(function (el) {
      if (el.closest("svg") || el.closest(".notes") || el.tagName === "IMG") return;
      var cs = getComputedStyle(el);
      if (cs.display === "none") return;
      if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0 && cs.overflowX !== "visible" && !el.classList.contains("strip"))
        problems.push(tag + ": horizontal overflow hidden in " + label(el));
      if (el.scrollHeight > el.clientHeight + 2 && el.clientHeight > 0 && cs.overflowY !== "visible" && !el.classList.contains("strip"))
        problems.push(tag + ": vertical overflow hidden in " + label(el));
      var box = local(el.getBoundingClientRect());
      if (box.r - box.l > 0 && (box.r > 1920 + TOL || box.l < -TOL || box.b > 1080 + TOL))
        problems.push(tag + ": element leaves the slide: " + label(el));
    });
    // broken images
    slide.querySelectorAll("img").forEach(function (img) {
      if (!img.complete || img.naturalWidth === 0) problems.push(tag + ": image did not load: " + img.getAttribute("src"));
    });

    // ---- SVG diagrams ----
    slide.querySelectorAll("svg.diagram").forEach(function (svg) {
      var wires = Array.prototype.slice.call(svg.querySelectorAll("path.wire"));
      var segs = [];
      wires.forEach(function (w, k) { segments(w).forEach(function (s) { s.w = k; segs.push(s); }); });
      for (var p = 0; p < segs.length; p++) for (var q = p + 1; q < segs.length; q++) {
        if (segs[p].w === segs[q].w) continue;
        if (properCross(segs[p], segs[q])) problems.push(tag + ": wires cross: " + wires[segs[p].w].getAttribute("d") + " × " + wires[segs[q].w].getAttribute("d"));
      }
      var rects = Array.prototype.map.call(svg.querySelectorAll("rect"), function (r) {
        return { el: r, x: +r.getAttribute("x"), y: +r.getAttribute("y"), w: +r.getAttribute("width"), h: +r.getAttribute("height") };
      });
      segs.forEach(function (s) {
        rects.forEach(function (r) {
          if (segThroughRect(s, r)) problems.push(tag + ": wire runs through a box: " + wires[s.w].getAttribute("d"));
        });
      });
      var texts = Array.prototype.slice.call(svg.querySelectorAll("text"));
      var tb = texts.map(function (t) { var b = t.getBBox(); return { el: t, l: b.x, t: b.y, r: b.x + b.width, b: b.y + b.height }; });
      tb.forEach(function (t) {
        var fs = parseFloat(getComputedStyle(t.el).fontSize);
        if (fs < MIN_FONT - 0.01) problems.push(tag + ": SVG font " + fs + "px: " + label(t.el));
        if (t.l < -TOL || t.r > 1728 + TOL || t.t < -TOL || t.b > 640 + TOL) problems.push(tag + ": SVG text leaves the diagram: " + label(t.el));
        var cx = (t.l + t.r) / 2, cy = (t.t + t.b) / 2;
        var host = rects.filter(function (r) { return cx > r.x && cx < r.x + r.w && cy > r.y && cy < r.y + r.h; })[0];
        if (host && !inside(t, { l: host.x, t: host.y, r: host.x + host.w, b: host.y + host.h }, 10))
          problems.push(tag + ": SVG text not inside its box with 10px padding: " + label(t.el));
        rects.forEach(function (r) {
          if (r === host) return;
          if (overlap(t, { l: r.x, t: r.y, r: r.x + r.w, b: r.y + r.h })) problems.push(tag + ": SVG text overlaps another box: " + label(t.el));
        });
        segs.forEach(function (s) {
          var sb = { l: Math.min(s.x1, s.x2) - 2, r: Math.max(s.x1, s.x2) + 2, t: Math.min(s.y1, s.y2) - 2, b: Math.max(s.y1, s.y2) + 2 };
          if (overlap(t, sb)) problems.push(tag + ": wire crosses text: " + label(t.el));
        });
      });
      for (var x = 0; x < tb.length; x++) for (var y = x + 1; y < tb.length; y++)
        if (overlap(tb[x], tb[y])) problems.push(tag + ": SVG texts overlap: " + label(tb[x].el) + " / " + label(tb[y].el));
      // diagram must not overlap the following text block
      var svgBox = local(svg.getBoundingClientRect());
      var next = svg.nextElementSibling;
      if (next && overlap(svgBox, local(next.getBoundingClientRect()))) problems.push(tag + ": diagram overlaps " + label(next));
    });
  }

  for (var i = 0; i < deck.count; i++) checkSlide(i);
  deck.show(0);
  var pre = document.createElement("pre");
  pre.id = "check-report";
  pre.textContent = JSON.stringify({ slides: deck.count, problems: problems }, null, 1);
  pre.style.cssText = "position:fixed;left:0;top:0;z-index:9;background:#fff;color:#000;font:14px monospace;max-height:100vh;overflow:auto;padding:8px";
  document.body.appendChild(pre);
  document.title = "CHECK " + (problems.length ? "FAIL " + problems.length : "OK");
});
