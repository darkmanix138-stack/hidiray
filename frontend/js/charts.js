/* Real-Time Dual-Curve Canvas Traffic Speed Chart (Theme-Aware!) */
window.TrafficChart = class TrafficChart {
  constructor(maxPoints = 50) {
    this.maxPoints = maxPoints;
    this.down = new Array(maxPoints).fill(0);
    this.up = new Array(maxPoints).fill(0);
    this.canvas = null;
  }

  attach(canvasEl) {
    this.canvas = canvasEl;
    this.draw();
  }

  push(downBps, upBps) {
    this.down.push(Math.max(0, Number(downBps) || 0));
    this.up.push(Math.max(0, Number(upBps) || 0));
    if (this.down.length > this.maxPoints) this.down.shift();
    if (this.up.length > this.maxPoints) this.up.shift();
    this.draw();
  }

  reset() {
    this.down.fill(0);
    this.up.fill(0);
    this.draw();
  }

  _hexToRgba(hex, alpha) {
    const h = (hex || "#10b981").trim().replace("#", "");
    if (h.length === 6) {
      const r = parseInt(h.slice(0, 2), 16);
      const g = parseInt(h.slice(2, 4), 16);
      const b = parseInt(h.slice(4, 6), 16);
      return `rgba(${r},${g},${b},${alpha})`;
    }
    return `rgba(16,185,129,${alpha})`;
  }

  draw() {
    const canvas = this.canvas;
    if (!canvas || !canvas.isConnected) return;
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const cs = getComputedStyle(document.documentElement);
    const downColor = cs.getPropertyValue("--pop-down").trim() || "#38bdf8";
    const upColor = cs.getPropertyValue("--pop-up").trim() || "#f43f5e";

    const dpr = window.devicePixelRatio || 1;
    const w = Math.floor(rect.width);
    const h = Math.floor(rect.height);
    if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
      canvas.width = w * dpr;
      canvas.height = h * dpr;
    }

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const padTop = 8;
    const padBottom = 6;
    const plotH = h - padTop - padBottom;
    const maxVal = Math.max(8192, ...this.down, ...this.up) * 1.18;

    ctx.strokeStyle = "rgba(148, 163, 184, 0.08)";
    ctx.lineWidth = 1;
    for (let i = 1; i <= 2; i++) {
      const y = padTop + (plotH * i) / 3;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }

    const drawSeries = (arr, stroke) => {
      const step = w / (this.maxPoints - 1);
      ctx.save();
      ctx.beginPath();
      arr.forEach((val, idx) => {
        const x = idx * step;
        const y = padTop + plotH - (val / maxVal) * plotH;
        if (idx === 0) ctx.moveTo(x, y);
        else {
          const prevX = (idx - 1) * step;
          const prevY = padTop + plotH - (arr[idx - 1] / maxVal) * plotH;
          const cx = (prevX + x) / 2;
          ctx.bezierCurveTo(cx, prevY, cx, y, x, y);
        }
      });

      ctx.strokeStyle = stroke;
      ctx.lineWidth = 2.4;
      ctx.shadowColor = this._hexToRgba(stroke, 0.55);
      ctx.shadowBlur = 8;
      ctx.stroke();
      ctx.shadowBlur = 0;

      ctx.lineTo(w, h);
      ctx.lineTo(0, h);
      ctx.closePath();
      const grad = ctx.createLinearGradient(0, padTop, 0, h);
      grad.addColorStop(0, this._hexToRgba(stroke, 0.30));
      grad.addColorStop(1, this._hexToRgba(stroke, 0.0));
      ctx.fillStyle = grad;
      ctx.fill();
      ctx.restore();
    };

    drawSeries(this.up, upColor);
    drawSeries(this.down, downColor);
  }
};
