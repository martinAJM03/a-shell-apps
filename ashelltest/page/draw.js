"use strict";

// Pen Test drawing page. It uses browser pointer events: Apple Pencil, finger
// and mouse all send them. Brushes change width by pressure, opacity and
// erasing. Native Pencil features (double tap, squeeze) are not available in a
// web view.

const canvas = document.getElementById("pad");
const ctx = canvas.getContext("2d");
const info = document.getElementById("info");
const penOnly = document.getElementById("penOnly");
const brushButtons = document.querySelectorAll(".brush");
const strokes = [];
let current = null;
let activeId = null;
let brushName = "pen";
let view = { w: 0, h: 0, dpr: 1 };
let layer = null;
let layerCtx = null;
let base = null;
let scratch = null;

const BRUSHES = {
  pen: {
    label: "Pen",
    alpha: 1,
    width(p, type) {
      if (type === "pen") return 1.5 + clamp01(p) * 7;
      return type === "touch" ? 4 : 2.5;
    },
  },
  marker: {
    label: "Marker",
    alpha: 0.38,
    width(p, type) {
      return 8 + (type === "pen" ? clamp01(p) * 10 : 0);
    },
  },
  pencil: {
    label: "Pencil",
    alpha: 1,
    jitter: true,
    width(p, type) {
      return type === "pen" ? 1 + clamp01(p) * 2.4 : 1.6;
    },
  },
  highlighter: {
    label: "Highlighter",
    alpha: 0.35,
    color: "#ffd60a",
    width(p, type) {
      return 18 + (type === "pen" ? clamp01(p) * 8 : 0);
    },
  },
  eraser: {
    label: "Eraser",
    alpha: 1,
    composite: "destination-out",
    width(p, type) {
      return type === "pen" ? 10 + clamp01(p) * 22 : 20;
    },
  },
};

function clamp01(value) {
  return Math.max(0, Math.min(1, Number(value) || 0));
}

function inkColor() {
  return getComputedStyle(canvas).color || "#15337f";
}

function setInfo(text) {
  info.textContent = text;
}

function selectBrush(name) {
  if (!BRUSHES[name]) return;
  brushName = name;
  for (const button of brushButtons) {
    button.setAttribute("aria-pressed", button.dataset.brush === name ? "true" : "false");
  }
  setInfo(BRUSHES[name].label + " selected. Draw with Apple Pencil or a finger.");
}

function redraw() {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.restore();
  for (const stroke of strokes) paintStroke(stroke);
}

function paintStroke(stroke) {
  if (stroke.alpha < 1) {
    if (!scratch) scratch = document.createElement("canvas");
    if (scratch.width !== canvas.width || scratch.height !== canvas.height) {
      scratch.width = canvas.width;
      scratch.height = canvas.height;
    }
    const g = scratch.getContext("2d");
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, scratch.width, scratch.height);
    g.setTransform(view.dpr, 0, 0, view.dpr, 0, 0);
    g.lineCap = "round";
    g.lineJoin = "round";
    drawPointsOn(g, stroke);
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = stroke.alpha;
    ctx.globalCompositeOperation = "source-over";
    ctx.drawImage(scratch, 0, 0);
    ctx.restore();
  } else {
    ctx.save();
    ctx.globalCompositeOperation = stroke.composite || "source-over";
    ctx.globalAlpha = 1;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    drawPointsOn(ctx, stroke);
    ctx.restore();
  }
}

function drawPoint(g, p, color) {
  g.fillStyle = color;
  g.beginPath();
  g.arc(p.x, p.y, Math.max(0.5, p.w / 2), 0, Math.PI * 2);
  g.fill();
}

function drawSegment(g, color, a, b) {
  g.strokeStyle = color;
  g.beginPath();
  g.lineWidth = Math.max(0.5, (a.w + b.w) / 2);
  g.moveTo(a.x, a.y);
  g.lineTo(b.x, b.y);
  g.stroke();
}

function drawPointsOn(g, stroke) {
  const pts = stroke.points;
  if (!pts.length) return;
  if (pts.length === 1) {
    drawPoint(g, pts[0], stroke.color);
    return;
  }
  for (let i = 1; i < pts.length; i++) drawSegment(g, stroke.color, pts[i - 1], pts[i]);
}

function resize() {
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 1 || rect.height < 1) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 3);
  const old = view;
  if (old.w === rect.width && old.h === rect.height && old.dpr === dpr &&
      canvas.width === Math.round(rect.width * dpr)) return;
  view = { w: rect.width, h: rect.height, dpr: dpr };
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (old.w > 0 && old.h > 0) {
    const sx = rect.width / old.w;
    const sy = rect.height / old.h;
    for (const stroke of strokes) {
      for (const p of stroke.points) {
        p.x *= sx;
        p.y *= sy;
      }
    }
  }
  current = null;
  activeId = null;
  redraw();
}

function tiltDeg(e) {
  if (typeof e.tiltX === "number" && typeof e.tiltY === "number") {
    const t = Math.sqrt(e.tiltX * e.tiltX + e.tiltY * e.tiltY);
    if (t > 0) return t;
  }
  if (typeof e.altitudeAngle === "number") {
    return Math.max(0, 90 - (e.altitudeAngle * 180) / Math.PI);
  }
  return 0;
}

function makePoint(clientX, clientY, type, pressure, tilt) {
  const rect = canvas.getBoundingClientRect();
  const brush = BRUSHES[brushName] || BRUSHES.pen;
  let w = brush.width(pressure, type);
  if (brush.jitter) w *= 0.7 + Math.random() * 0.6;
  return {
    x: clientX - rect.left,
    y: clientY - rect.top,
    w: Math.max(0.5, w),
    type: type,
    pressure: pressure,
    tilt: tilt,
  };
}

function pointFrom(e) {
  const type = e.pointerType || "mouse";
  const pressure = typeof e.pressure === "number" ? e.pressure : 0;
  return makePoint(e.clientX, e.clientY, type, pressure, tiltDeg(e));
}

function describe(p) {
  const pressure = typeof p.pressure === "number" ? p.pressure.toFixed(2) : "-";
  let text = p.type + " - pressure " + pressure;
  if (p.type === "pen") text += " - tilt " + Math.round(p.tilt) + "\u00b0";
  return text;
}

function beginTransparent() {
  if (!layer || !base) {
    layer = document.createElement("canvas");
    base = document.createElement("canvas");
  }
  if (layer.width !== canvas.width || layer.height !== canvas.height) {
    layer.width = canvas.width;
    layer.height = canvas.height;
    base.width = canvas.width;
    base.height = canvas.height;
  }
  const bctx = base.getContext("2d");
  bctx.setTransform(1, 0, 0, 1, 0, 0);
  bctx.clearRect(0, 0, base.width, base.height);
  bctx.drawImage(canvas, 0, 0);
  layerCtx = layer.getContext("2d");
  layerCtx.setTransform(1, 0, 0, 1, 0, 0);
  layerCtx.clearRect(0, 0, layer.width, layer.height);
  layerCtx.setTransform(view.dpr, 0, 0, view.dpr, 0, 0);
  layerCtx.lineCap = "round";
  layerCtx.lineJoin = "round";
}

function composeStroke(stroke) {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(base, 0, 0);
  ctx.globalAlpha = stroke.alpha;
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

function newStroke(p) {
  const brush = BRUSHES[brushName] || BRUSHES.pen;
  current = {
    brush: brushName,
    color: brush.color || (brush.composite === "destination-out" ? "#000000" : inkColor()),
    alpha: brush.alpha,
    composite: brush.composite || "source-over",
    points: [p],
  };
  strokes.push(current);
  if (current.alpha < 1) {
    beginTransparent();
    drawPoint(layerCtx, p, current.color);
    composeStroke(current);
  } else {
    ctx.save();
    ctx.globalCompositeOperation = current.composite;
    ctx.globalAlpha = 1;
    drawPoint(ctx, p, current.color);
    ctx.restore();
  }
}

function extendStroke(p) {
  if (!current) return;
  const prev = current.points[current.points.length - 1];
  current.points.push(p);
  if (current.alpha < 1) {
    drawSegment(layerCtx, current.color, prev, p);
  } else {
    ctx.save();
    ctx.globalCompositeOperation = current.composite;
    ctx.globalAlpha = 1;
    drawSegment(ctx, current.color, prev, p);
    ctx.restore();
  }
}

function startStroke(e) {
  if (penOnly.checked && e.pointerType !== "pen") {
    setInfo("Pen only is on. Use Apple Pencil.");
    return;
  }
  if (activeId !== null) return;
  e.preventDefault();
  activeId = e.pointerId;
  try {
    canvas.setPointerCapture(e.pointerId);
  } catch (_) {}
  const p = pointFrom(e);
  newStroke(p);
  setInfo(describe(p));
}

function moveStroke(e) {
  if (e.pointerId !== activeId || !current) return;
  e.preventDefault();
  let events = [];
  if (typeof e.getCoalescedEvents === "function") {
    try {
      events = e.getCoalescedEvents();
    } catch (_) {
      events = [];
    }
  }
  if (!events.length) events = [e];
  let last = null;
  for (const ev of events) {
    const p = pointFrom(ev);
    extendStroke(p);
    last = p;
  }
  if (current && current.alpha < 1) composeStroke(current);
  if (last) setInfo(describe(last));
}

function endStroke(e) {
  if (e.pointerId !== activeId) return;
  activeId = null;
  current = null;
  try {
    canvas.releasePointerCapture(e.pointerId);
  } catch (_) {}
}

if (window.PointerEvent) {
  canvas.addEventListener("pointerdown", startStroke);
  canvas.addEventListener("pointermove", moveStroke);
  canvas.addEventListener("pointerup", endStroke);
  canvas.addEventListener("pointercancel", endStroke);
  canvas.addEventListener("lostpointercapture", endStroke);
} else {
  // Old web views: touch only, no pen pressure or type.
  setInfo("Pointer events are not available. Drawing with touch.");
  canvas.addEventListener("touchstart", (e) => {
    if (penOnly.checked) {
      setInfo("Pen only is on. Use Apple Pencil.");
      return;
    }
    e.preventDefault();
    const t = e.changedTouches[0];
    const p = makePoint(t.clientX, t.clientY, "touch", t.force || 0, 0);
    newStroke(p);
    setInfo(describe(p));
  }, { passive: false });
  canvas.addEventListener("touchmove", (e) => {
    if (penOnly.checked || !current) return;
    e.preventDefault();
    let last = null;
    for (const t of e.changedTouches) {
      const p = makePoint(t.clientX, t.clientY, "touch", t.force || 0, 0);
      extendStroke(p);
      last = p;
    }
    if (current && current.alpha < 1) composeStroke(current);
    if (last) setInfo(describe(last));
  }, { passive: false });
  canvas.addEventListener("touchend", () => { current = null; });
  canvas.addEventListener("touchcancel", () => { current = null; });
}

for (const button of brushButtons) {
  button.addEventListener("click", () => selectBrush(button.dataset.brush));
}

document.getElementById("undo").addEventListener("click", () => {
  strokes.pop();
  current = null;
  activeId = null;
  redraw();
});

document.getElementById("clear").addEventListener("click", () => {
  strokes.length = 0;
  current = null;
  activeId = null;
  redraw();
});

resize();
if (window.ResizeObserver) new ResizeObserver(resize).observe(canvas);
window.addEventListener("resize", resize);
window.addEventListener("orientationchange", resize);
