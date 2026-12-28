"use strict";

// Drawing test page. It uses browser pointer events: Apple Pencil, finger and
// mouse all send them. Pen strokes use pressure for width and show tilt in the
// info bar. Native Pencil features (double tap, squeeze) are not available in
// a web view.

const canvas = document.getElementById("pad");
const ctx = canvas.getContext("2d");
const info = document.getElementById("info");
const penOnly = document.getElementById("penOnly");
const strokes = [];
let current = null;
let activeId = null;
let view = { w: 0, h: 0 };

function inkColor() {
  return getComputedStyle(canvas).color || "#15337f";
}

function setInfo(text) {
  info.textContent = text;
}

function redraw() {
  ctx.clearRect(0, 0, view.w, view.h);
  for (const stroke of strokes) drawStroke(stroke);
}

function drawStroke(stroke) {
  const pts = stroke.points;
  if (!pts.length) return;
  ctx.strokeStyle = stroke.color;
  ctx.fillStyle = stroke.color;
  if (pts.length === 1) {
    ctx.beginPath();
    ctx.arc(pts[0].x, pts[0].y, Math.max(0.5, pts[0].w / 2), 0, Math.PI * 2);
    ctx.fill();
    return;
  }
  for (let i = 1; i < pts.length; i++) drawSegment(stroke.color, pts[i - 1], pts[i]);
}

function drawSegment(color, a, b) {
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.lineWidth = Math.max(0.5, (a.w + b.w) / 2);
  ctx.moveTo(a.x, a.y);
  ctx.lineTo(b.x, b.y);
  ctx.stroke();
}

function resize() {
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 1 || rect.height < 1) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 3);
  const old = view;
  if (old.w === rect.width && old.h === rect.height && canvas.width === Math.round(rect.width * dpr)) return;
  view = { w: rect.width, h: rect.height };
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

function pointFrom(e) {
  const rect = canvas.getBoundingClientRect();
  const type = e.pointerType || "mouse";
  const pressure = typeof e.pressure === "number" ? e.pressure : 0;
  let w;
  if (type === "pen") w = 1.5 + Math.max(0, Math.min(1, pressure)) * 7;
  else if (type === "touch") w = 4;
  else w = 2.5;
  return {
    x: e.clientX - rect.left,
    y: e.clientY - rect.top,
    w: w,
    type: type,
    pressure: pressure,
    tilt: tiltDeg(e),
  };
}

function describe(p) {
  const pressure = typeof p.pressure === "number" ? p.pressure.toFixed(2) : "-";
  let text = p.type + " - pressure " + pressure;
  if (p.type === "pen") text += " - tilt " + Math.round(p.tilt) + "\u00b0";
  return text;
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
  current = { color: inkColor(), points: [p] };
  strokes.push(current);
  drawStroke(current);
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
    const prev = current.points[current.points.length - 1];
    current.points.push(p);
    drawSegment(current.color, prev, p);
    last = p;
  }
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
  const addPoint = (x, y, w) => {
    const rect = canvas.getBoundingClientRect();
    const p = { x: x - rect.left, y: y - rect.top, w: w, type: "touch", pressure: 0, tilt: 0 };
    if (!current) {
      current = { color: inkColor(), points: [p] };
      strokes.push(current);
      drawStroke(current);
    } else {
      const prev = current.points[current.points.length - 1];
      current.points.push(p);
      drawSegment(current.color, prev, p);
    }
    setInfo("touch - fallback events");
  };
  canvas.addEventListener("touchstart", (e) => {
    if (penOnly.checked) {
      setInfo("Pen only is on. Use Apple Pencil.");
      return;
    }
    e.preventDefault();
    current = null;
    const t = e.changedTouches[0];
    addPoint(t.clientX, t.clientY, t.force > 0 ? 1.5 + t.force * 4 : 4);
  }, { passive: false });
  canvas.addEventListener("touchmove", (e) => {
    if (penOnly.checked) return;
    e.preventDefault();
    for (const t of e.changedTouches) {
      addPoint(t.clientX, t.clientY, t.force > 0 ? 1.5 + t.force * 4 : 4);
    }
  }, { passive: false });
  canvas.addEventListener("touchend", () => { current = null; });
  canvas.addEventListener("touchcancel", () => { current = null; });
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
