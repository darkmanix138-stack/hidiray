/* High-Detail Interactive 3D Canvas Background Engine — 9 Unique 3D Scenes (1 per Theme) */
(function () {
  class Background3D {
    constructor() {
      this.canvas = null;
      this.ctx = null;
      this.theme = "dark";
      this.w = 0;
      this.h = 0;
      this.t = 0;
      this.mx = 0;
      this.my = 0;
      this.tx = 0;
      this.ty = 0;
      this.raf = null;
      this.liteMode = false;
      this.focused = true;
      this._lastFrame = 0;
      this._initGeometry();
    }

    _initGeometry() {
      // 1. Detailed Geodesic Sphere + Satellite Arcs for 'dark'
      this.globePts = [];
      const latSteps = 10;
      const lonSteps = 18;
      for (let i = 1; i < latSteps; i++) {
        const phi = (Math.PI * i) / latSteps;
        for (let j = 0; j < lonSteps; j++) {
          const theta = (Math.PI * 2 * j) / lonSteps;
          this.globePts.push({
            x: Math.sin(phi) * Math.cos(theta),
            y: Math.cos(phi),
            z: Math.sin(phi) * Math.sin(theta),
            lat: i,
            lon: j,
            beacon: (i * 7 + j * 13) % 19 === 0,
          });
        }
      }
      this.globeLonSteps = lonSteps;
      this.globeLatSteps = latSteps;

      // 2. Floating 3D polyhedra / crystals / cubes
      this.shapes = Array.from({ length: 12 }, (_, idx) => ({
        x: (Math.random() - 0.5) * 1050,
        y: (Math.random() - 0.5) * 600,
        z: 140 + Math.random() * 620,
        size: 22 + Math.random() * 44,
        rx: Math.random() * Math.PI * 2,
        ry: Math.random() * Math.PI * 2,
        vx: (Math.random() - 0.5) * 0.009,
        vy: (Math.random() - 0.5) * 0.011,
        phase: Math.random() * Math.PI * 2,
        kind: idx % 3,
      }));

      // 3. 3D Starfield / Embers / Bubbles / Snowflakes
      this.particles = Array.from({ length: 115 }, (_, idx) => ({
        x: (Math.random() - 0.5) * 1500,
        y: (Math.random() - 0.5) * 950,
        z: 40 + Math.random() * 980,
        r: 0.9 + Math.random() * 2.5,
        hue: Math.random(),
        speed: 0.5 + Math.random() * 1.6,
        phase: idx * 0.37,
      }));

      // 4. 3D Logarithmic Spiral Galaxy Stars for 'galaxy'
      this.galaxyStars = Array.from({ length: 200 }, (_, i) => {
        const arm = i % 4;
        const dist = Math.pow(Math.random(), 0.72) * 460;
        const twist = dist * 0.0135 + (arm * Math.PI) / 2;
        const scatter = (Math.random() - 0.5) * (24 + dist * 0.22);
        return {
          x: Math.cos(twist) * dist + scatter,
          y: (Math.random() - 0.5) * (18 + dist * 0.08),
          z: Math.sin(twist) * dist + (Math.random() - 0.5) * (24 + dist * 0.22),
          size: 0.9 + Math.random() * 2.3,
          colorPick: i % 3,
          twinkle: Math.random() * Math.PI * 2,
        };
      });

      // 5. 3D Matrix Cyber Rain Streams for 'matrix'
      this.matrixStreams = Array.from({ length: 42 }, () => ({
        x: (Math.random() - 0.5) * 1300,
        y: (Math.random() - 0.5) * 800,
        z: 60 + Math.random() * 840,
        len: 45 + Math.random() * 110,
        speed: 2.2 + Math.random() * 3.8,
        bright: Math.random() > 0.65,
      }));

      // 6. 3D Living Symbiote Tendrils for 'venom'
      this.venomTendrils = Array.from({ length: 12 }, (_, i) => ({
        angle: (i / 12) * Math.PI * 2 + (Math.random() - 0.5) * 0.25,
        phase: Math.random() * Math.PI * 2,
        speed: 0.75 + Math.random() * 0.85,
        reach: 0.34 + Math.random() * 0.28,
        thickness: 5.5 + Math.random() * 7.5,
        crimson: i % 3 === 0,
      }));
    }

    mount(canvasEl) {
      this.canvas = canvasEl;
      this.ctx = canvasEl.getContext("2d", { alpha: true, desynchronized: true });
      this._resize();
      window.addEventListener("resize", () => this._resize(), { passive: true });
      window.addEventListener("mousemove", (e) => {
        if (!this.w || !this.h || this.liteMode) return;
        this.tx = (e.clientX / this.w - 0.5) * 2;
        this.ty = (e.clientY / this.h - 0.5) * 2;
      }, { passive: true });
      window.addEventListener("focus", () => { this.focused = true; }, { passive: true });
      window.addEventListener("blur", () => { this.focused = false; }, { passive: true });
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) this.stop();
        else if (!this.liteMode) this.start();
      });
      this.start();
    }

    setTheme(theme) {
      this.theme = theme || "dark";
      if (this.liteMode && this.ctx) this._render();
    }

    setLiteMode(enabled) {
      this.liteMode = Boolean(enabled);
      if (this.liteMode) {
        this.stop();
        if (this.ctx) this._render(); // Render 1 crisp static 3D frame -> 0% ongoing CPU/GPU!
      } else if (!document.hidden) {
        this.start();
      }
    }

    _resize() {
      if (!this.canvas) return;
      // Cap DPR to 1.0 for ambient 3D background: cuts shaded pixels by up to 75% on HiDPI displays
      const dpr = 1;
      this.w = window.innerWidth;
      this.h = window.innerHeight;
      this.canvas.width = Math.floor(this.w * dpr);
      this.canvas.height = Math.floor(this.h * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (this.liteMode && this.ctx) this._render();
    }

    start() {
      if (this.raf || this.liteMode) return;
      this._lastFrame = 0;
      const tick = (now) => {
        this.raf = requestAnimationFrame(tick);
        if (document.hidden || this.liteMode) return;
        // Adaptive FPS: 24 FPS focused (silky ambient motion), 5 FPS unfocused -> >60% CPU/GPU savings
        const minInterval = this.focused ? 41 : 200;
        if (this._lastFrame && (now - this._lastFrame) < minInterval) return;
        const dtScale = this._lastFrame ? Math.min(2.5, (now - this._lastFrame) / 16.67) : 1;
        this._lastFrame = now;
        this.t += 0.0095 * dtScale;
        this.mx += (this.tx - this.mx) * 0.06;
        this.my += (this.ty - this.my) * 0.06;
        this._render();
      };
      this.raf = requestAnimationFrame(tick);
    }

    stop() {
      if (this.raf) {
        cancelAnimationFrame(this.raf);
        this.raf = null;
      }
    }

    _rot3D(x, y, z, ax, ay) {
      const cy = Math.cos(ay), sy = Math.sin(ay);
      const x1 = x * cy - z * sy;
      const z1 = x * sy + z * cy;
      const cx = Math.cos(ax), sx = Math.sin(ax);
      const y2 = y * cx - z1 * sx;
      const z2 = y * sx + z1 * cx;
      return [x1, y2, z2];
    }

    _proj(x, y, z, fov = 540, cx = this.w * 0.5, cy = this.h * 0.5) {
      const d = fov / Math.max(35, z + fov);
      return [cx + x * d, cy + y * d, d];
    }

    _drawPoly(ctx, shape, type, strokeColor, faceFill, dotColor) {
      const s = shape.size;
      let verts, edges, faces;
      if (type === "octa") {
        verts = [[0,-s,0],[s,0,0],[0,0,s],[-s,0,0],[0,0,-s],[0,s,0]];
        edges = [[0,1],[0,2],[0,3],[0,4],[5,1],[5,2],[5,3],[5,4],[1,2],[2,3],[3,4],[4,1]];
        faces = [[0,1,2],[0,2,3],[5,2,1],[5,3,2]];
      } else if (type === "pyramid") {
        const h = s * 0.85;
        verts = [[0,-s,0],[-h,h*0.7,-h],[h,h*0.7,-h],[h,h*0.7,h],[-h,h*0.7,h]];
        edges = [[0,1],[0,2],[0,3],[0,4],[1,2],[2,3],[3,4],[4,1]];
        faces = [[0,1,2],[0,2,3],[0,3,4]];
      } else {
        const h = s * 0.68;
        verts = [
          [-h,-h,-h],[h,-h,-h],[h,h,-h],[-h,h,-h],
          [-h,-h,h],[h,-h,h],[h,h,h],[-h,h,h],
        ];
        edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
        faces = [[4,5,6,7],[0,1,5,4]];
      }

      const ax = shape.rx + this.t * (0.35 + shape.vx * 22) + this.my * 0.4;
      const ay = shape.ry + this.t * (0.45 + shape.vy * 22) + this.mx * 0.4;
      const floatY = Math.sin(this.t * 1.15 + shape.phase) * 26;

      const pts = verts.map(([vx, vy, vz]) => {
        const [rx, ry, rz] = this._rot3D(vx, vy, vz, ax, ay);
        return this._proj(rx + shape.x - this.mx * 45, ry + shape.y + floatY - this.my * 30, rz + shape.z);
      });

      if (faceFill) {
        ctx.fillStyle = faceFill;
        for (const f of faces) {
          ctx.beginPath();
          f.forEach((vi, k) => (k === 0 ? ctx.moveTo(pts[vi][0], pts[vi][1]) : ctx.lineTo(pts[vi][0], pts[vi][1])));
          ctx.closePath();
          ctx.fill();
        }
      }

      ctx.beginPath();
      for (const [a, b] of edges) {
        ctx.moveTo(pts[a][0], pts[a][1]);
        ctx.lineTo(pts[b][0], pts[b][1]);
      }
      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 1.15;
      ctx.stroke();

      if (dotColor) {
        ctx.fillStyle = dotColor;
        for (const p of pts) {
          ctx.beginPath();
          ctx.arc(p[0], p[1], Math.max(1.2, 2.5 * p[2]), 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    _render() {
      const ctx = this.ctx;
      if (!ctx || !this.w || !this.h) return;
      ctx.clearRect(0, 0, this.w, this.h);

      switch (this.theme) {
        case "cyber_neon": this._sceneCyberNeon(ctx); break;
        case "volcanic":
        case "sunset":
        case "sunset_vpn": this._sceneVolcanic(ctx);  break;
        case "venom":      this._sceneVenom(ctx);     break;
        case "midnight":   this._sceneMidnight(ctx);  break;
        case "neon":       this._sceneNeon(ctx);      break;
        case "cloud":      this._sceneCloud(ctx);     break;
        case "emerald":    this._sceneEmerald(ctx);   break;
        case "galaxy":     this._sceneGalaxy(ctx);    break;
        case "amoled":     this._sceneAmoled(ctx);    break;
        default:           this._sceneMidnight(ctx);  break;
      }
    }

    /* 1. DARK (Obsidian Globe 3D): High-Detail Geodesic Globe + Beacons + Orbiting Satellites */
    _sceneDark(ctx) {
      const cx = this.w * 0.43;
      const cy = this.h * 0.52;
      const radius = Math.min(this.w, this.h) * 0.44;
      const ay = this.t * 0.25 + this.mx * 0.45;
      const ax = 0.28 + this.my * 0.35;

      // Ambient planetary core aura
      const aura = ctx.createRadialGradient(cx, cy, radius * 0.15, cx, cy, radius * 1.45);
      aura.addColorStop(0, "rgba(16, 185, 129, 0.18)");
      aura.addColorStop(0.55, "rgba(6, 182, 212, 0.08)");
      aura.addColorStop(1, "transparent");
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, this.w, this.h);

      // Ambient background stars
      for (const s of this.particles.slice(0, 65)) {
        const [px, py, sc] = this._proj(s.x - this.mx * 35, s.y - this.my * 25, s.z + 250, 520, cx, cy);
        const tw = 0.2 + 0.25 * Math.sin(this.t * 2 + s.phase);
        ctx.fillStyle = `rgba(167, 243, 208, ${(tw * sc).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(0.8, s.r * sc), 0, Math.PI * 2);
        ctx.fill();
      }

      const projected = this.globePts.map((pt) => {
        const [rx, ry, rz] = this._rot3D(pt.x * radius, pt.y * radius, pt.z * radius, ax, ay);
        const [px, py, sc] = this._proj(rx, ry, rz + 240, 700, cx, cy);
        return { px, py, rz, sc, lat: pt.lat, lon: pt.lon, beacon: pt.beacon };
      });

      const cols = this.globeLonSteps;
      for (let i = 0; i < projected.length; i++) {
        const a = projected[i];
        const front = Math.max(0, (radius - a.rz) / (radius * 2));
        const depthAlpha = 0.04 + front * 0.36;
        const nextLon = projected[i - a.lon + ((a.lon + 1) % cols)];
        if (nextLon) {
          ctx.strokeStyle = `rgba(16, 185, 129, ${depthAlpha.toFixed(3)})`;
          ctx.lineWidth = front > 0.55 ? 1.25 : 0.8;
          ctx.beginPath();
          ctx.moveTo(a.px, a.py);
          ctx.lineTo(nextLon.px, nextLon.py);
          ctx.stroke();
        }
        if (i + cols < projected.length) {
          const nextLat = projected[i + cols];
          ctx.strokeStyle = `rgba(6, 182, 212, ${(depthAlpha * 0.82).toFixed(3)})`;
          ctx.lineWidth = front > 0.55 ? 1.15 : 0.75;
          ctx.beginPath();
          ctx.moveTo(a.px, a.py);
          ctx.lineTo(nextLat.px, nextLat.py);
          ctx.stroke();
        }
        if (front > 0.45) {
          if (a.beacon) {
            const pulse = 2.6 + Math.sin(this.t * 4 + i) * 1.4;
            ctx.fillStyle = "rgba(52, 211, 153, 0.85)";
            ctx.beginPath();
            ctx.arc(a.px, a.py, pulse * a.sc, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "rgba(34, 211, 238, 0.4)";
            ctx.beginPath();
            ctx.arc(a.px, a.py, (pulse + 4.5) * a.sc, 0, Math.PI * 2);
            ctx.stroke();
          } else {
            ctx.fillStyle = `rgba(110, 231, 183, ${(depthAlpha * 1.4).toFixed(3)})`;
            ctx.beginPath();
            ctx.arc(a.px, a.py, 1.5 * a.sc, 0, Math.PI * 2);
            ctx.fill();
          }
        }
      }

      // Three tilted 3D orbital rings with moving glowing data-packet satellites
      for (let ring = 0; ring < 3; ring++) {
        const tilt = ring === 0 ? 0.52 : ring === 1 ? -0.62 : 0.15;
        const rr = radius * (1.18 + ring * 0.15);
        const speedDir = ring % 2 === 0 ? 1 : -1;
        ctx.beginPath();
        for (let k = 0; k <= 72; k++) {
          const ang = (k / 72) * Math.PI * 2;
          const [rx, ry, rz] = this._rot3D(Math.cos(ang) * rr, Math.sin(ang) * rr * 0.22, Math.sin(ang) * rr, tilt + ax * 0.5, ay * 0.8 * speedDir + ring);
          const [px, py] = this._proj(rx, ry, rz + 240, 700, cx, cy);
          if (k === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = ring === 0 ? "rgba(16, 185, 129, 0.28)" : ring === 1 ? "rgba(6, 182, 212, 0.24)" : "rgba(99, 102, 241, 0.18)";
        ctx.lineWidth = 1.25;
        ctx.stroke();

        // Moving satellite orb on each ring
        const satAng = this.t * (0.9 + ring * 0.35) * speedDir + ring * 2.1;
        const [sx, sy, sz] = this._rot3D(Math.cos(satAng) * rr, Math.sin(satAng) * rr * 0.22, Math.sin(satAng) * rr, tilt + ax * 0.5, ay * 0.8 * speedDir + ring);
        const [spx, spy, ssc] = this._proj(sx, sy, sz + 240, 700, cx, cy);
        ctx.fillStyle = ring === 1 ? "#22d3ee" : "#34d399";
        ctx.beginPath();
        ctx.arc(spx, spy, 3.6 * ssc, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 2. CYBER (Midnight Neon): Synthwave Sun + Perspective Floor & Ceiling Grid + Neon Polyhedra */
    _sceneCyber(ctx) {
      const horizonY = this.h * 0.47 - this.my * 26;
      const cx = this.w * 0.45 - this.mx * 45;

      // Glowing Retro Synthwave Horizon Sun with horizontal scanlines
      const sunR = Math.min(this.w, this.h) * 0.19;
      const sunGrad = ctx.createRadialGradient(cx, horizonY - sunR * 0.2, 8, cx, horizonY, sunR * 2.6);
      sunGrad.addColorStop(0, "rgba(232, 121, 249, 0.36)");
      sunGrad.addColorStop(0.35, "rgba(168, 85, 247, 0.2)");
      sunGrad.addColorStop(0.65, "rgba(34, 211, 238, 0.08)");
      sunGrad.addColorStop(1, "transparent");
      ctx.fillStyle = sunGrad;
      ctx.fillRect(0, 0, this.w, this.h);

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, horizonY - sunR * 0.15, sunR, Math.PI, 0);
      ctx.closePath();
      const disc = ctx.createLinearGradient(cx, horizonY - sunR * 1.15, cx, horizonY);
      disc.addColorStop(0, "rgba(34, 211, 238, 0.32)");
      disc.addColorStop(0.55, "rgba(168, 85, 247, 0.28)");
      disc.addColorStop(1, "rgba(244, 63, 94, 0.22)");
      ctx.fillStyle = disc;
      ctx.fill();
      ctx.restore();

      // Moving infinite 3D perspective floor grid
      const scroll = (this.t * 58) % 55;
      for (let z = 55 - scroll; z < 980; z += 55) {
        const depth = Math.max(0.03, 1 - z / 980);
        const p1 = this._proj(-1300, 195, z, 420, cx, horizonY);
        const p2 = this._proj(1300, 195, z, 420, cx, horizonY);
        ctx.strokeStyle = `rgba(34, 211, 238, ${(depth * 0.38).toFixed(3)})`;
        ctx.lineWidth = 0.8 + depth * 1.1;
        ctx.beginPath();
        ctx.moveTo(p1[0], p1[1]);
        ctx.lineTo(p2[0], p2[1]);
        ctx.stroke();
      }
      for (let x = -1100; x <= 1100; x += 80) {
        const pNear = this._proj(x, 195, 18, 420, cx, horizonY);
        const pFar = this._proj(x, 195, 980, 420, cx, horizonY);
        ctx.strokeStyle = "rgba(168, 85, 247, 0.28)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(pNear[0], pNear[1]);
        ctx.lineTo(pFar[0], pFar[1]);
        ctx.stroke();
      }

      // Floating shaded neon 3D octahedrons & pyramids
      for (let i = 0; i < 10; i++) {
        const isCyan = i % 2 === 0;
        this._drawPoly(
          ctx,
          this.shapes[i],
          i % 3 === 0 ? "pyramid" : "octa",
          isCyan ? "rgba(34, 211, 238, 0.45)" : "rgba(192, 132, 252, 0.42)",
          isCyan ? "rgba(34, 211, 238, 0.06)" : "rgba(168, 85, 247, 0.07)",
          isCyan ? "rgba(34, 211, 238, 0.85)" : "rgba(232, 121, 249, 0.8)"
        );
      }
    }

    /* 3. MATRIX (Matrix Digital 3D): 3D Hexagonal Cyber Tunnel + Cascading Neon Digital Trails */
    _sceneMatrix(ctx) {
      const cx = this.w * 0.44 - this.mx * 40;
      const cy = this.h * 0.5 - this.my * 28;

      const glow = ctx.createRadialGradient(cx, cy, 20, cx, cy, Math.max(this.w, this.h) * 0.55);
      glow.addColorStop(0, "rgba(34, 197, 94, 0.16)");
      glow.addColorStop(1, "transparent");
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, this.w, this.h);

      // 3D Concentric Hexagonal Cyber Tunnel moving toward camera
      for (let r = 0; r < 8; r++) {
        const z = ((r * 130 - this.t * 85) % 1040 + 1040) % 1040 + 40;
        const alpha = Math.max(0.03, (1 - z / 1080) * 0.42);
        const rad = 260;
        const rot = this.t * 0.18 * (r % 2 ? 1 : -1) + r * 0.25;
        ctx.beginPath();
        for (let k = 0; k <= 6; k++) {
          const ang = (k / 6) * Math.PI * 2 + rot;
          const [rx, ry, rz] = this._rot3D(Math.cos(ang) * rad, Math.sin(ang) * rad, 0, this.my * 0.2, this.mx * 0.2);
          const [px, py] = this._proj(rx, ry, rz + z, 480, cx, cy);
          if (k === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = `rgba(34, 197, 94, ${alpha.toFixed(3)})`;
        ctx.lineWidth = 1.3;
        ctx.stroke();
      }

      // 3D Depth-Sorted Falling Digital Light Streams
      for (const st of this.matrixStreams) {
        st.y += st.speed;
        if (st.y - st.len > 480) {
          st.y = -480;
          st.x = (Math.random() - 0.5) * 1300;
        }
        const [hx, hy, sc] = this._proj(st.x - this.mx * 40, st.y, st.z, 500, cx, cy);
        const [tx, ty] = this._proj(st.x - this.mx * 40, st.y - st.len, st.z, 500, cx, cy);
        const alpha = Math.min(0.75, sc * (st.bright ? 0.85 : 0.45));
        const grad = ctx.createLinearGradient(tx, ty, hx, hy);
        grad.addColorStop(0, "rgba(34, 197, 94, 0)");
        grad.addColorStop(0.75, `rgba(34, 197, 94, ${(alpha * 0.65).toFixed(2)})`);
        grad.addColorStop(1, `rgba(187, 247, 208, ${alpha.toFixed(2)})`);
        ctx.strokeStyle = grad;
        ctx.lineWidth = Math.max(1, sc * 2.4);
        ctx.beginPath();
        ctx.moveTo(tx, ty);
        ctx.lineTo(hx, hy);
        ctx.stroke();

        ctx.fillStyle = `rgba(220, 252, 231, ${alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(hx, hy, Math.max(1.2, sc * 2.2), 0, Math.PI * 2);
        ctx.fill();
      }

      // Floating 3D wireframe cubes
      for (let i = 0; i < 6; i++) {
        this._drawPoly(ctx, this.shapes[i], "cube", "rgba(74, 222, 128, 0.3)", "rgba(34, 197, 94, 0.04)", "rgba(187, 247, 208, 0.7)");
      }
    }

    /* 4. GALAXY (Cosmic Nebula 3D): Rotating 3D Logarithmic Spiral Galaxy + Nebula Core + Rings */
    _sceneGalaxy(ctx) {
      const cx = this.w * 0.44;
      const cy = this.h * 0.5;
      const ay = this.t * 0.22 + this.mx * 0.45;
      const ax = 0.62 + this.my * 0.32;

      // Multi-layered cosmic nebula core glow
      const neb = ctx.createRadialGradient(cx, cy, 8, cx, cy, Math.min(this.w, this.h) * 0.56);
      neb.addColorStop(0, "rgba(244, 114, 182, 0.34)");
      neb.addColorStop(0.28, "rgba(129, 140, 248, 0.22)");
      neb.addColorStop(0.62, "rgba(56, 189, 248, 0.09)");
      neb.addColorStop(1, "transparent");
      ctx.fillStyle = neb;
      ctx.fillRect(0, 0, this.w, this.h);

      const palette = [
        [165, 180, 252], // Indigo starlight
        [244, 114, 182], // Rose nebula
        [103, 232, 249], // Cyan starlight
      ];

      for (const st of this.galaxyStars) {
        const [rx, ry, rz] = this._rot3D(st.x, st.y, st.z, ax, ay);
        const [px, py, sc] = this._proj(rx, ry, rz + 280, 620, cx, cy);
        const tw = 0.55 + 0.45 * Math.sin(this.t * 3 + st.twinkle);
        const alpha = Math.min(0.92, sc * tw * 0.85);
        const [r, g, b] = palette[st.colorPick];
        ctx.fillStyle = `rgba(${r},${g},${b},${alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(0.9, st.size * sc * 1.35), 0, Math.PI * 2);
        ctx.fill();
      }

      // Rotating 3D tilted planetary rings around galactic core
      for (let ring = 0; ring < 2; ring++) {
        const rr = 140 + ring * 90;
        ctx.beginPath();
        for (let k = 0; k <= 72; k++) {
          const ang = (k / 72) * Math.PI * 2;
          const [rx, ry, rz] = this._rot3D(Math.cos(ang) * rr, 0, Math.sin(ang) * rr, ax + (ring ? 0.3 : -0.15), ay * (ring ? -0.7 : 1.2));
          const [px, py] = this._proj(rx, ry, rz + 280, 620, cx, cy);
          if (k === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = ring === 0 ? "rgba(244, 114, 182, 0.25)" : "rgba(129, 140, 248, 0.22)";
        ctx.lineWidth = 1.3;
        ctx.stroke();
      }
    }

    /* 5. OCEAN (Deep Abyssal Ocean 3D): Volumetric Light Rays + Bioluminescent 3D Wave Mesh + Bubbles */
    _sceneOcean(ctx) {
      const cx = this.w * 0.45;
      const cy = this.h * 0.56;

      // Underwater volumetric sun-shafts from top surface
      ctx.save();
      for (let i = 0; i < 4; i++) {
        const rx = this.w * (0.18 + i * 0.22) + Math.sin(this.t * 0.5 + i) * 35 - this.mx * 20;
        const grad = ctx.createLinearGradient(rx, 0, rx - 90, this.h * 0.85);
        grad.addColorStop(0, "rgba(34, 211, 238, 0.14)");
        grad.addColorStop(0.55, "rgba(14, 165, 233, 0.05)");
        grad.addColorStop(1, "transparent");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(rx - 30, 0);
        ctx.lineTo(rx + 60, 0);
        ctx.lineTo(rx - 40, this.h * 0.9);
        ctx.lineTo(rx - 170, this.h * 0.9);
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();

      // 3D Bioluminescent Underwater Caustic Wave Mesh
      const rows = 13;
      const cols = 20;
      const grid = [];
      for (let r = 0; r < rows; r++) {
        const rowPts = [];
        const z = 70 + r * 62;
        for (let c = 0; c <= cols; c++) {
          const x = (c / cols - 0.5) * 1400;
          const y = 135 + Math.sin(c * 0.45 + this.t * 1.2 + r * 0.5) * 32 + Math.cos(r * 0.55 - this.t * 0.9 + c * 0.25) * 22;
          rowPts.push(this._proj(x - this.mx * 45, y - this.my * 25, z, 520, cx, cy));
        }
        grid.push(rowPts);
      }
      for (let r = 0; r < rows; r++) {
        const alpha = Math.max(0.05, (1 - r / rows) * 0.36);
        ctx.strokeStyle = `rgba(6, 182, 212, ${alpha.toFixed(3)})`;
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        grid[r].forEach((p, c) => (c === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        ctx.stroke();

        if (r + 1 < rows) {
          ctx.strokeStyle = `rgba(56, 189, 248, ${(alpha * 0.55).toFixed(3)})`;
          ctx.lineWidth = 0.85;
          for (let c = 0; c <= cols; c += 2) {
            ctx.beginPath();
            ctx.moveTo(grid[r][c][0], grid[r][c][1]);
            ctx.lineTo(grid[r + 1][c][0], grid[r + 1][c][1]);
            ctx.stroke();
          }
        }
      }

      // Rising 3D translucent bubbles with specular highlights
      for (const b of this.particles.slice(0, 65)) {
        b.y -= 0.45 * b.speed;
        if (b.y < -480) b.y = 480;
        const wobble = Math.sin(this.t * 1.8 + b.phase) * 18;
        const [px, py, sc] = this._proj(b.x + wobble - this.mx * 30, b.y, b.z, 520, cx, this.h * 0.5);
        const rad = Math.max(1.5, b.r * sc * 3.1);
        ctx.strokeStyle = `rgba(125, 211, 252, ${(sc * 0.55).toFixed(2)})`;
        ctx.fillStyle = `rgba(34, 211, 238, ${(sc * 0.14).toFixed(2)})`;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.arc(px, py, rad, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
    }

    /* 6. NORD (Nordic Aurora 3D): Flowing Translucent 3D Aurora Curtains + Shaded Ice Crystals + Snow */
    _sceneNord(ctx) {
      const cx = this.w * 0.45;
      const cy = this.h * 0.34;

      // Multi-curtain 3D Northern Lights with vertical shimmer fill
      const colors = [
        ["rgba(56, 189, 248, 0.24)", "rgba(56, 189, 248, 0)"],
        ["rgba(94, 234, 212, 0.22)", "rgba(94, 234, 212, 0)"],
        ["rgba(129, 161, 193, 0.18)", "rgba(129, 161, 193, 0)"],
      ];
      for (let r = 0; r < 3; r++) {
        const topPts = [];
        const botPts = [];
        for (let i = 0; i <= 42; i++) {
          const u = (i / 42 - 0.5) * 1300;
          const wy = Math.sin(i * 0.26 + this.t * 1.05 + r * 1.4) * 55 + (r - 1) * 46;
          const wz = 160 + Math.cos(i * 0.22 + this.t * 0.75 + r) * 150;
          topPts.push(this._proj(u - this.mx * 40, wy - 70 - this.my * 22, wz, 520, cx, cy));
          botPts.push(this._proj(u - this.mx * 40, wy + 75 - this.my * 22, wz, 520, cx, cy));
        }
        ctx.beginPath();
        topPts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        for (let idx = botPts.length - 1; idx >= 0; idx--) ctx.lineTo(botPts[idx][0], botPts[idx][1]);
        ctx.closePath();
        const g = ctx.createLinearGradient(0, cy - 120, 0, cy + 160);
        g.addColorStop(0, colors[r][1]);
        g.addColorStop(0.45, colors[r][0]);
        g.addColorStop(1, colors[r][1]);
        ctx.fillStyle = g;
        ctx.fill();

        ctx.beginPath();
        topPts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        ctx.strokeStyle = colors[r][0];
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      // Floating 3D ice crystals
      for (let i = 0; i < 10; i++) {
        this._drawPoly(
          ctx,
          this.shapes[i],
          i % 2 ? "octa" : "cube",
          "rgba(186, 230, 253, 0.34)",
          "rgba(136, 192, 208, 0.06)",
          "rgba(224, 242, 254, 0.65)"
        );
      }

      // Soft drifting 3D snow depth flakes
      for (const s of this.particles.slice(0, 70)) {
        s.y += 0.35 * s.speed;
        if (s.y > 480) s.y = -480;
        const [px, py, sc] = this._proj(s.x + Math.sin(this.t + s.phase) * 20 - this.mx * 25, s.y, s.z, 520, cx, this.h * 0.5);
        ctx.fillStyle = `rgba(236, 239, 244, ${(sc * 0.5).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(0.8, s.r * sc * 1.4), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 7. SUNSET (Sunset Horizon 3D): Glowing Solar Disc + Dual-Axis 3D Terrain Mesh + Rising Bokeh Embers */
    _sceneSunset(ctx) {
      const cx = this.w * 0.45 - this.mx * 35;
      const cy = this.h * 0.56 - this.my * 20;

      // Warm atmospheric sunset halo & sun sphere
      const sunY = this.h * 0.36 - this.my * 18;
      const sunG = ctx.createRadialGradient(cx, sunY, 12, cx, sunY, Math.min(this.w, this.h) * 0.46);
      sunG.addColorStop(0, "rgba(251, 146, 60, 0.35)");
      sunG.addColorStop(0.35, "rgba(244, 63, 94, 0.18)");
      sunG.addColorStop(0.7, "rgba(190, 24, 93, 0.06)");
      sunG.addColorStop(1, "transparent");
      ctx.fillStyle = sunG;
      ctx.fillRect(0, 0, this.w, this.h);

      // Dual-axis 3D undulating mountain/wave terrain mesh
      const rows = 13;
      const cols = 20;
      const mesh = [];
      for (let r = 0; r < rows; r++) {
        const z = 75 + r * 64;
        const row = [];
        for (let c = 0; c <= cols; c++) {
          const x = (c / cols - 0.5) * 1450;
          const y = 120 + Math.sin(c * 0.48 + this.t * 1.2 + r * 0.55) * 38 + Math.cos(r * 0.65 - this.t * 0.9) * 24;
          row.push(this._proj(x - this.mx * 45, y - this.my * 22, z, 500, cx, cy));
        }
        mesh.push(row);
      }
      for (let r = 0; r < rows; r++) {
        const alpha = Math.max(0.05, (1 - r / rows) * 0.42);
        ctx.strokeStyle = r % 2 === 0 ? `rgba(249, 115, 22, ${alpha.toFixed(3)})` : `rgba(244, 63, 94, ${(alpha * 0.92).toFixed(3)})`;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        mesh[r].forEach((p, c) => (c === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        ctx.stroke();

        if (r + 1 < rows) {
          ctx.strokeStyle = `rgba(251, 146, 60, ${(alpha * 0.48).toFixed(3)})`;
          ctx.lineWidth = 0.8;
          for (let c = 0; c <= cols; c += 2) {
            ctx.beginPath();
            ctx.moveTo(mesh[r][c][0], mesh[r][c][1]);
            ctx.lineTo(mesh[r + 1][c][0], mesh[r + 1][c][1]);
            ctx.stroke();
          }
        }
      }

      // Rising glowing ember orbs
      for (const s of this.particles.slice(0, 80)) {
        s.y -= 0.6 * s.speed;
        if (s.y < -480) s.y = 480;
        const [px, py, sc] = this._proj(s.x + Math.sin(this.t + s.phase) * 16 - this.mx * 28, s.y, s.z, 520, cx, this.h * 0.5);
        const rad = Math.max(1.2, s.r * sc * 2.2);
        ctx.fillStyle = s.hue > 0.45 ? `rgba(251, 146, 60, ${(sc * 0.65).toFixed(2)})` : `rgba(251, 113, 133, ${(sc * 0.6).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, rad, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 8. AMOLED (OLED Hyperspace 3D): Deep-Space Warp Tunnel + Hexagonal Warp Gates */
    _sceneAmoled(ctx) {
      const cx = this.w * 0.45 - this.mx * 45;
      const cy = this.h * 0.5 - this.my * 30;

      for (const s of this.particles) {
        s.z -= 2.8 * s.speed;
        if (s.z < 20) {
          s.z = 980;
          s.x = (Math.random() - 0.5) * 1500;
          s.y = (Math.random() - 0.5) * 950;
        }
        const [px, py, sc] = this._proj(s.x, s.y, s.z, 420, cx, cy);
        const [px2, py2] = this._proj(s.x, s.y, s.z + 32, 420, cx, cy);
        const alpha = Math.min(0.8, (1 - s.z / 980) * 0.85);
        ctx.strokeStyle = s.hue > 0.5 ? `rgba(52, 211, 153, ${alpha.toFixed(3)})` : `rgba(56, 189, 248, ${alpha.toFixed(3)})`;
        ctx.lineWidth = Math.max(0.85, sc * 1.9);
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px2, py2);
        ctx.stroke();
      }

      // Concentric rotating 3D portal gates (alternating circle + octagon)
      for (let r = 0; r < 6; r++) {
        const z = ((r * 170 - this.t * 95) % 1020 + 1020) % 1020 + 50;
        const alpha = Math.max(0.03, (1 - z / 1070) * 0.34);
        const rad = 240;
        const segs = r % 2 === 0 ? 48 : 8;
        ctx.beginPath();
        for (let k = 0; k <= segs; k++) {
          const ang = (k / segs) * Math.PI * 2 + this.t * (r % 2 ? 0.35 : -0.25);
          const [rx, ry, rz] = this._rot3D(Math.cos(ang) * rad, Math.sin(ang) * rad, 0, this.my * 0.28, this.mx * 0.28);
          const [px, py] = this._proj(rx, ry, rz + z, 460, cx, cy);
          if (k === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = r % 2 === 0 ? `rgba(52, 211, 153, ${alpha.toFixed(3)})` : `rgba(56, 189, 248, ${(alpha * 0.85).toFixed(3)})`;
        ctx.lineWidth = 1.3;
        ctx.stroke();
      }
    }

    /* 9. LIGHT (Crystal Light 3D): Shaded Glass 3D Prisms + Geometric Constellation */
    _sceneLight(ctx) {
      const pts = [];
      for (let i = 0; i < this.shapes.length; i++) {
        const sh = this.shapes[i];
        const isEm = i % 2 === 0;
        this._drawPoly(
          ctx,
          sh,
          i % 3 === 0 ? "octa" : i % 3 === 1 ? "cube" : "pyramid",
          isEm ? "rgba(16, 185, 129, 0.32)" : "rgba(99, 102, 241, 0.28)",
          isEm ? "rgba(16, 185, 129, 0.06)" : "rgba(99, 102, 241, 0.05)",
          isEm ? "rgba(16, 185, 129, 0.58)" : "rgba(99, 102, 241, 0.52)"
        );
        const floatY = Math.sin(this.t * 1.15 + sh.phase) * 26;
        pts.push(this._proj(sh.x - this.mx * 45, sh.y + floatY - this.my * 30, sh.z));
      }
      ctx.strokeStyle = "rgba(15, 23, 42, 0.075)";
      ctx.lineWidth = 1;
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const dx = pts[i][0] - pts[j][0];
          const dy = pts[i][1] - pts[j][1];
          if (dx * dx + dy * dy < 90000) {
            ctx.beginPath();
            ctx.moveTo(pts[i][0], pts[i][1]);
            ctx.lineTo(pts[j][0], pts[j][1]);
            ctx.stroke();
          }
        }
      }
    }

    /* 10. VENOM (Symbiote 3D): Writhing 3D Liquid Tendrils + Morphing Bio-Core + Iconic Glowing Eyes */
    _sceneVenom(ctx) {
      const cx = this.w * 0.44;
      const cy = this.h * 0.50;
      const minDim = Math.min(this.w, this.h);

      // Pulsing dark crimson-violet organic abyss mist
      const pulse = 0.85 + 0.15 * Math.sin(this.t * 1.8);
      const mist = ctx.createRadialGradient(cx, cy, 12, cx, cy, minDim * 0.72);
      mist.addColorStop(0, `rgba(225, 29, 72, ${(0.22 * pulse).toFixed(3)})`);
      mist.addColorStop(0.38, `rgba(126, 34, 206, ${(0.14 * pulse).toFixed(3)})`);
      mist.addColorStop(0.75, "rgba(15, 10, 22, 0.08)");
      mist.addColorStop(1, "transparent");
      ctx.fillStyle = mist;
      ctx.fillRect(0, 0, this.w, this.h);

      // Iconic subtle jagged white Venom Eyes emerging in background depth
      ctx.save();
      const blinkWave = Math.sin(this.t * 0.55);
      const eyeOpen = blinkWave > -0.92 ? 1 : Math.max(0.18, (blinkWave + 1) / 0.08);
      const eyeCx = cx - this.mx * 24;
      const eyeCy = cy - minDim * 0.14 - this.my * 16;
      const eyeScale = minDim * 0.0021;
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(eyeCx + side * 66 * eyeScale * 1.1, eyeCy);
        ctx.scale(side * eyeScale, eyeScale * eyeOpen);
        ctx.beginPath();
        // Jagged organic symbiote eye silhouette
        ctx.moveTo(-22, 20);
        ctx.bezierCurveTo(-18, -14, 18, -32, 54, -42);
        ctx.bezierCurveTo(38, -8, 36, 16, 18, 28);
        ctx.bezierCurveTo(4, 34, -12, 32, -22, 20);
        ctx.closePath();
        ctx.shadowColor = "rgba(255, 255, 255, 0.55)";
        ctx.shadowBlur = 18;
        ctx.fillStyle = "rgba(248, 250, 252, 0.22)";
        ctx.fill();
        ctx.lineWidth = 2.2;
        ctx.strokeStyle = "rgba(244, 63, 94, 0.38)";
        ctx.stroke();
        ctx.restore();
      }
      ctx.restore();

      // Morphing 3D Liquid Symbiote Bio-Core (spiking deforming geodesic sphere)
      const baseR = minDim * 0.27;
      const ay = this.t * 0.34 + this.mx * 0.55;
      const ax = 0.35 + this.my * 0.4;
      const cols = this.globeLonSteps;
      const projected = this.globePts.map((pt) => {
        const spike =
          1 +
          0.16 * Math.sin(pt.lat * 2.1 + this.t * 2.6) * Math.cos(pt.lon * 1.6 - this.t * 1.9) +
          0.1 * Math.sin(pt.lon * 3.0 + this.t * 3.1);
        const r = baseR * spike;
        const [rx, ry, rz] = this._rot3D(pt.x * r, pt.y * r, pt.z * r, ax, ay);
        const [px, py, sc] = this._proj(rx, ry, rz + 250, 620, cx, cy);
        return { px, py, rz, sc, lat: pt.lat, lon: pt.lon, spike };
      });
      for (let i = 0; i < projected.length; i++) {
        const a = projected[i];
        const front = Math.max(0, (baseR - a.rz) / (baseR * 2));
        const nextLon = projected[i - a.lon + ((a.lon + 1) % cols)];
        if (nextLon) {
          ctx.strokeStyle =
            a.spike > 1.12
              ? `rgba(248, 250, 252, ${(0.08 + front * 0.34).toFixed(3)})`
              : `rgba(244, 63, 94, ${(0.05 + front * 0.28).toFixed(3)})`;
          ctx.lineWidth = front > 0.55 ? 1.5 : 0.85;
          ctx.beginPath();
          ctx.moveTo(a.px, a.py);
          ctx.lineTo(nextLon.px, nextLon.py);
          ctx.stroke();
        }
        if (i + cols < projected.length) {
          const nextLat = projected[i + cols];
          ctx.strokeStyle = `rgba(168, 85, 247, ${(0.04 + front * 0.22).toFixed(3)})`;
          ctx.lineWidth = 0.9;
          ctx.beginPath();
          ctx.moveTo(a.px, a.py);
          ctx.lineTo(nextLat.px, nextLat.py);
          ctx.stroke();
        }
      }

      // 14 Writhing 3D Liquid Symbiote Tendrils reaching across the screen edges
      const edgeR = Math.hypot(this.w, this.h) * 0.56;
      for (const td of this.venomTendrils) {
        const ang = td.angle + Math.sin(this.t * 0.45 + td.phase) * 0.12;
        const startX = cx + Math.cos(ang) * edgeR;
        const startY = cy + Math.sin(ang) * edgeR;
        const targetX = cx + this.mx * 75 + Math.cos(ang + Math.sin(this.t * td.speed + td.phase) * 0.3) * (minDim * (0.52 - td.reach));
        const targetY = cy + this.my * 55 + Math.sin(ang + Math.cos(this.t * td.speed + td.phase) * 0.3) * (minDim * (0.52 - td.reach));

        const segs = 12;
        const pts = [];
        for (let s = 0; s <= segs; s++) {
          const u = s / segs;
          const wave = Math.sin(u * 5.2 - this.t * (2.2 * td.speed) + td.phase) * (28 * Math.sin(u * Math.PI));
          const perpX = -Math.sin(ang);
          const perpY = Math.cos(ang);
          const bx = startX + (targetX - startX) * u + perpX * wave;
          const by = startY + (targetY - startY) * u + perpY * wave;
          pts.push([bx, by]);
        }

        // Glossy obsidian body
        ctx.lineCap = "round";
        ctx.beginPath();
        pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        ctx.strokeStyle = "rgba(8, 6, 12, 0.78)";
        ctx.lineWidth = td.thickness;
        ctx.stroke();

        // Crimson or violet glowing bio-vein
        ctx.beginPath();
        pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
        ctx.strokeStyle = td.crimson ? "rgba(244, 63, 94, 0.42)" : "rgba(168, 85, 247, 0.34)";
        ctx.lineWidth = Math.max(1.5, td.thickness * 0.34);
        ctx.stroke();

        // Sharp liquid-chrome white specular highlight along edge
        ctx.beginPath();
        pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p[0] - 1.5, p[1] - 1.5) : ctx.lineTo(p[0] - 1.5, p[1] - 1.5)));
        ctx.strokeStyle = "rgba(248, 250, 252, 0.24)";
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }

      // Drifting 3D crimson & white symbiote spores
      for (const s of this.particles.slice(0, 75)) {
        s.z -= 1.2 * s.speed;
        if (s.z < 40) s.z = 950;
        const [px, py, sc] = this._proj(s.x - this.mx * 55, s.y - this.my * 40, s.z, 520, cx, cy);
        const isWhite = s.hue > 0.62;
        ctx.fillStyle = isWhite
          ? `rgba(248, 250, 252, ${(sc * 0.65).toFixed(2)})`
          : `rgba(244, 63, 94, ${(sc * 0.72).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(1, s.r * sc * 1.45), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 11. MIDNIGHT SHIELD (#0B1020 / #3B82F6 / #6366F1): 3D Cobalt Shield Dome + Radar Rings */
    _sceneMidnight(ctx) {
      const cx = this.w * 0.5 + this.mx * 36;
      const cy = this.h * 0.5 + this.my * 24;
      const R = Math.min(this.w, this.h) * 0.36;

      const glow = ctx.createRadialGradient(cx, cy, R * 0.08, cx, cy, R * 1.65);
      glow.addColorStop(0, "rgba(59, 130, 246, 0.22)");
      glow.addColorStop(0.5, "rgba(99, 102, 241, 0.11)");
      glow.addColorStop(1, "transparent");
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, this.w, this.h);

      // 3 Tilted rotating shield rings
      for (let r = 0; r < 3; r++) {
        const ringR = R * (0.65 + r * 0.28);
        const ax = 0.55 + r * 0.48 + this.my * 0.3;
        const ay = this.t * (0.28 + r * 0.12) * (r % 2 ? -1 : 1) + this.mx * 0.4;
        const steps = 42;
        ctx.beginPath();
        for (let i = 0; i <= steps; i++) {
          const a = (i / steps) * Math.PI * 2;
          const [rx, ry, rz] = this._rot3D(Math.cos(a) * ringR, Math.sin(a) * ringR, 0, ax, ay);
          const [px, py] = this._proj(rx, ry, rz + 180, 560, cx, cy);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = r === 1 ? "rgba(99, 102, 241, 0.34)" : "rgba(59, 130, 246, 0.32)";
        ctx.lineWidth = r === 0 ? 1.8 : 1.15;
        ctx.stroke();
      }

      // Floating cobalt polyhedra
      for (const sh of this.shapes.slice(0, 8)) {
        this._drawPoly(ctx, sh, sh.kind === 0 ? "octa" : "cube", "rgba(96, 165, 250, 0.34)", "rgba(59, 130, 246, 0.07)", "rgba(147, 197, 253, 0.5)");
      }

      // Crisp royal-blue starfield
      for (const s of this.particles.slice(0, 65)) {
        const [px, py, sc] = this._proj(s.x - this.mx * 35, s.y - this.my * 25, s.z + 200, 520, cx, cy);
        const tw = 0.25 + 0.3 * Math.sin(this.t * 2.1 + s.phase);
        ctx.fillStyle = s.hue > 0.5
          ? `rgba(96, 165, 250, ${(tw * sc).toFixed(2)})`
          : `rgba(129, 140, 248, ${(tw * sc).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(0.9, s.r * sc), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 12. NEON TUNNEL (#0A0A0F / #A855F7 / #06B6D4): 3D Infinite Perspective Neon Tunnel */
    _sceneNeon(ctx) {
      const cx = this.w * 0.5 + this.mx * 65;
      const cy = this.h * 0.5 + this.my * 45;
      const maxR = Math.min(this.w, this.h) * 0.44;

      const core = ctx.createRadialGradient(cx, cy, 10, cx, cy, maxR * 1.45);
      core.addColorStop(0, "rgba(168, 85, 247, 0.24)");
      core.addColorStop(0.5, "rgba(6, 182, 212, 0.12)");
      core.addColorStop(1, "transparent");
      ctx.fillStyle = core;
      ctx.fillRect(0, 0, this.w, this.h);

      // 14 rushing perspective octagonal tunnel gates
      const ringCount = 14;
      const sides = 8;
      for (let k = 0; k < ringCount; k++) {
        const z = ((k * 75 - (this.t * 95)) % (ringCount * 75) + ringCount * 75) % (ringCount * 75) + 45;
        const depth = 1 - z / (ringCount * 75 + 45);
        const rot = this.t * 0.22 + k * 0.11;
        ctx.beginPath();
        for (let s = 0; s <= sides; s++) {
          const a = (s / sides) * Math.PI * 2 + rot;
          const [px, py] = this._proj(Math.cos(a) * maxR, Math.sin(a) * maxR, z, 420, cx, cy);
          if (s === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = k % 2 === 0
          ? `rgba(168, 85, 247, ${(0.08 + depth * 0.46).toFixed(3)})`
          : `rgba(6, 182, 212, ${(0.08 + depth * 0.44).toFixed(3)})`;
        ctx.lineWidth = 0.9 + depth * 1.6;
        ctx.stroke();
      }

      // High-speed neon warp particles flying out of tunnel
      for (const s of this.particles.slice(0, 70)) {
        s.z -= 2.4 * s.speed;
        if (s.z < 35) s.z = 920;
        const [px, py, sc] = this._proj(s.x * 0.75, s.y * 0.75, s.z, 460, cx, cy);
        ctx.fillStyle = s.hue > 0.5
          ? `rgba(168, 85, 247, ${(sc * 0.72).toFixed(2)})`
          : `rgba(34, 211, 238, ${(sc * 0.72).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(1, s.r * sc * 1.3), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 13. CLEAN CLOUD (#F8FAFC / #2563EB / #0EA5E9): Airy Light 3D Sky Orbs & Breezy Ribbons */
    _sceneCloud(ctx) {
      const cx = this.w * 0.5;
      const cy = this.h * 0.5;

      // Soft azure ambient light clouds
      for (let i = 0; i < 4; i++) {
        const ox = this.w * (0.2 + i * 0.22) + Math.sin(this.t * 0.35 + i * 1.7) * 55 - this.mx * 24;
        const oy = this.h * (0.24 + (i % 2) * 0.48) + Math.cos(this.t * 0.3 + i * 1.3) * 35 - this.my * 18;
        const rad = Math.min(this.w, this.h) * (0.28 + (i % 2) * 0.08);
        const g = ctx.createRadialGradient(ox, oy, 8, ox, oy, rad);
        g.addColorStop(0, i % 2 === 0 ? "rgba(37, 99, 235, 0.11)" : "rgba(14, 165, 233, 0.12)");
        g.addColorStop(1, "transparent");
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, this.w, this.h);
      }

      // Soft floating translucent cobalt wireframe crystals
      for (const sh of this.shapes.slice(0, 9)) {
        this._drawPoly(ctx, sh, "octa", "rgba(37, 99, 235, 0.22)", "rgba(14, 165, 233, 0.06)", "rgba(37, 99, 235, 0.35)");
      }

      // Gentle flowing sky-blue horizon curves
      for (let w = 0; w < 3; w++) {
        ctx.beginPath();
        const baseY = this.h * (0.68 + w * 0.1);
        for (let x = 0; x <= this.w; x += 28) {
          const y = baseY + Math.sin(x * 0.0055 + this.t * 0.8 + w * 1.4) * 18 + this.my * 12;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = w === 1 ? "rgba(14, 165, 233, 0.22)" : "rgba(37, 99, 235, 0.16)";
        ctx.lineWidth = 1.4;
        ctx.stroke();
      }
    }

    /* 14. EMERALD GUARD (#0C1512 / #10B981 / #34D399): 3D Emerald Shield Hex Grid & Jade Prisms */
    _sceneEmerald(ctx) {
      const cx = this.w * 0.5 + this.mx * 32;
      const cy = this.h * 0.5 + this.my * 22;
      const R = Math.min(this.w, this.h) * 0.38;

      const aura = ctx.createRadialGradient(cx, cy, R * 0.1, cx, cy, R * 1.55);
      aura.addColorStop(0, "rgba(16, 185, 129, 0.21)");
      aura.addColorStop(0.55, "rgba(5, 150, 105, 0.09)");
      aura.addColorStop(1, "transparent");
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, this.w, this.h);

      // Rotating 3D nested emerald shield hexagons
      for (let layer = 0; layer < 4; layer++) {
        const rad = R * (0.42 + layer * 0.22);
        const rot = this.t * (0.24 - layer * 0.04) * (layer % 2 ? -1 : 1);
        const tilt = 0.4 + this.my * 0.28;
        ctx.beginPath();
        for (let i = 0; i <= 6; i++) {
          const a = (i / 6) * Math.PI * 2 + rot;
          const [rx, ry, rz] = this._rot3D(Math.cos(a) * rad, Math.sin(a) * rad, layer * 24 - 36, tilt, this.mx * 0.35);
          const [px, py] = this._proj(rx, ry, rz + 180, 560, cx, cy);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = layer % 2 === 0 ? "rgba(16, 185, 129, 0.38)" : "rgba(52, 211, 153, 0.28)";
        ctx.lineWidth = layer === 0 ? 1.8 : 1.15;
        ctx.stroke();
      }

      for (const sh of this.shapes.slice(0, 9)) {
        this._drawPoly(ctx, sh, "pyramid", "rgba(52, 211, 153, 0.34)", "rgba(16, 185, 129, 0.08)", "rgba(209, 250, 229, 0.5)");
      }
    }

    /* 15. CYBER NEON (#0D0F14 / #19F5C2 / #F43F8E / #8B5CF6): Dual Neon Oscilloscope Waves + Cyber Grid */
    _sceneCyberNeon(ctx) {
      const cx = this.w * 0.5 + this.mx * 34;
      const cy = this.h * 0.48 + this.my * 22;

      // Ambient mint-cyan & neon-pink corner glows
      const g1 = ctx.createRadialGradient(this.w * 0.22, this.h * 0.24, 15, this.w * 0.22, this.h * 0.24, Math.min(this.w, this.h) * 0.58);
      g1.addColorStop(0, "rgba(25, 245, 194, 0.2)");
      g1.addColorStop(1, "transparent");
      ctx.fillStyle = g1;
      ctx.fillRect(0, 0, this.w, this.h);

      const g2 = ctx.createRadialGradient(this.w * 0.8, this.h * 0.72, 15, this.w * 0.8, this.h * 0.72, Math.min(this.w, this.h) * 0.54);
      g2.addColorStop(0, "rgba(244, 63, 142, 0.18)");
      g2.addColorStop(1, "transparent");
      ctx.fillStyle = g2;
      ctx.fillRect(0, 0, this.w, this.h);

      // Perspective cyber matrix floor lines
      for (let r = 0; r < 8; r++) {
        const z = 80 + r * 92 - ((this.t * 42) % 92);
        const alpha = Math.max(0.05, 0.26 - r * 0.028);
        ctx.beginPath();
        for (let x = -720; x <= 720; x += 90) {
          const [px, py] = this._proj(x - this.mx * 45, 210, z, 460, cx, cy);
          if (x === -720) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = r % 2 === 0 ? `rgba(25, 245, 194, ${alpha.toFixed(2)})` : `rgba(139, 92, 246, ${alpha.toFixed(2)})`;
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }

      // Dual neon-mint & hot-pink flowing analytics ribbons
      const waves = [
        { color: "rgba(25, 245, 194, 0.52)", glow: "rgba(25, 245, 194, 0.18)", freq: 0.0085, spd: 1.5, amp: 52, off: 0 },
        { color: "rgba(244, 63, 142, 0.48)", glow: "rgba(244, 63, 142, 0.16)", freq: 0.0072, spd: -1.25, amp: 44, off: 1.8 },
        { color: "rgba(139, 92, 246, 0.36)", glow: "rgba(139, 92, 246, 0.12)", freq: 0.011, spd: 0.9, amp: 28, off: 3.1 },
      ];
      for (const wv of waves) {
        ctx.beginPath();
        for (let x = 0; x <= this.w; x += 22) {
          const y = cy + Math.sin(x * wv.freq + this.t * wv.spd + wv.off) * wv.amp + Math.cos(x * 0.004 - this.t * 0.8) * 18;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = wv.glow;
        ctx.lineWidth = 8;
        ctx.stroke();
        ctx.strokeStyle = wv.color;
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      // Floating glowing data sparks
      for (const s of this.particles.slice(0, 62)) {
        const [px, py, sc] = this._proj(s.x - this.mx * 40, s.y - this.my * 28, ((s.z - this.t * 36 * s.speed) % 860 + 860) % 860 + 60, 520, cx, cy);
        ctx.fillStyle = s.hue < 0.45
          ? `rgba(25, 245, 194, ${(sc * 0.72).toFixed(2)})`
          : s.hue < 0.8
          ? `rgba(244, 63, 142, ${(sc * 0.68).toFixed(2)})`
          : `rgba(139, 92, 246, ${(sc * 0.65).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(1, s.r * sc * 1.2), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    /* 16. VOLCANIC AMBER (#0F0E11 / #F59E0B / #EA580C / #D97706): Molten Hex Caldera + Rising Amber Embers */
    _sceneVolcanic(ctx) {
      const cx = this.w * 0.5 + this.mx * 30;
      const cy = this.h * 0.5 + this.my * 22;
      const R = Math.min(this.w, this.h) * 0.36;

      // Deep molten amber-gold core glow
      const magma = ctx.createRadialGradient(cx, cy * 1.15, R * 0.08, cx, cy * 1.15, R * 1.9);
      magma.addColorStop(0, "rgba(245, 158, 11, 0.28)");
      magma.addColorStop(0.45, "rgba(234, 88, 12, 0.14)");
      magma.addColorStop(1, "transparent");
      ctx.fillStyle = magma;
      ctx.fillRect(0, 0, this.w, this.h);

      // Rotating 3D obsidian-amber hexagonal caldera rings
      for (let layer = 0; layer < 4; layer++) {
        const rad = R * (0.42 + layer * 0.24);
        const rot = this.t * (0.18 - layer * 0.03) * (layer % 2 ? -1 : 1);
        const tilt = 0.52 + this.my * 0.25;
        ctx.beginPath();
        for (let i = 0; i <= 6; i++) {
          const a = (i / 6) * Math.PI * 2 + rot;
          const [rx, ry, rz] = this._rot3D(Math.cos(a) * rad, Math.sin(a) * rad, layer * 28 - 40, tilt, this.mx * 0.32);
          const [px, py] = this._proj(rx, ry, rz + 200, 560, cx, cy);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = layer % 2 === 0 ? "rgba(245, 158, 11, 0.38)" : "rgba(234, 88, 12, 0.28)";
        ctx.lineWidth = layer === 0 ? 1.8 : 1.15;
        ctx.stroke();
      }

      // Floating obsidian-gold geometric shards
      for (const sh of this.shapes.slice(0, 8)) {
        this._drawPoly(ctx, sh, "octa", "rgba(245, 158, 11, 0.3)", "rgba(217, 119, 6, 0.07)", "rgba(253, 248, 243, 0.5)");
      }

      // Rising glowing volcanic embers
      for (const s of this.particles.slice(0, 75)) {
        const yOff = ((s.y - this.t * 34 * s.speed + 480) % 960) - 480;
        const [px, py, sc] = this._proj(s.x - this.mx * 40, yOff, s.z + 150, 520, cx, cy);
        ctx.fillStyle = s.hue > 0.45
          ? `rgba(245, 158, 11, ${(sc * 0.78).toFixed(2)})`
          : `rgba(234, 88, 12, ${(sc * 0.72).toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(px, py, Math.max(1, s.r * sc * 1.3), 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  window.BG3D = new Background3D();
})();
