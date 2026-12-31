/* Matrix Full-ASCII Living Rose & Envelope Experience — Pure Canvas 60 FPS */
(() => {
  "use strict";

  const MESSAGE = "Sana tek bir şey verebilseydim,\nkendini benim gözümden\ngörmeni sağlardım.";
  const FULL_CHARS = "0123456789@#%&*+=:;~-/\\<>?!$()[]^.,'\"abcdefghijklmnopqrstuvwxyz";
  const MATRIX_DIGITS = "0123456789@#%&*+=:;";

  const canvas = document.getElementById("stage");
  const ctx = canvas.getContext("2d");
  const roseCaption = document.getElementById("rose-caption");
  const ctaPill = document.getElementById("cta-pill");
  const btnSound = document.getElementById("btn-sound");
  const btnReplay = document.getElementById("btn-replay");
  const iconSoundOn = document.getElementById("icon-sound-on");
  const iconSoundOff = document.getElementById("icon-sound-off");

  const ASCII = window.ROSE_ASCII || {
    cols: 96,
    rows: 128,
    tiers: [".,'`", ":;-_", "~^\"!", "/\\|()[]", "<>+=?il", "17*vcrx", "2345zso", "6908$ka", "%&BWM#", "@#80&Q"],
    pairs: [],
  };
  const TIERS = ASCII.tiers;
  const COLS = ASCII.cols;
  const ROWS = ASCII.rows;

  // ------------------------------------------------------------------
  // Dreamy Web Audio ambient harp/pad shimmer (zero external files)
  // ------------------------------------------------------------------
  let audioCtx = null;
  let muted = false;

  function ensureAudio() {
    if (muted) return null;
    if (!audioCtx && (window.AudioContext || window.webkitAudioContext)) {
      const AC = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AC();
    }
    if (audioCtx && audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function playNote(freq, offset, dur, peak = 0.036, type = "sine") {
    const ac = ensureAudio();
    if (!ac || muted) return;
    const now = ac.currentTime + offset;
    const osc = ac.createOscillator();
    const g = ac.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    g.gain.setValueAtTime(0.0001, now);
    g.gain.exponentialRampToValueAtTime(peak, now + 0.07);
    g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
    osc.connect(g);
    g.connect(ac.destination);
    osc.start(now);
    osc.stop(now + dur + 0.05);
  }

  function playSealChime() {
    [293.66, 369.99, 440.0, 554.37, 659.25].forEach((f, i) => {
      playNote(f, i * 0.085, 2.5, 0.034, "sine");
      playNote(f * 2, i * 0.085 + 0.02, 1.2, 0.008, "triangle");
    });
  }

  function playBloomChord() {
    [220.0, 293.66, 369.99, 440.0, 587.33, 739.99, 880.0].forEach((f, i) => {
      playNote(f, i * 0.11, 3.8, 0.026, i < 2 ? "triangle" : "sine");
    });
  }

  // ------------------------------------------------------------------
  // Viewport sizing & geometry
  // ------------------------------------------------------------------
  let W = 0, H = 0, DPR = 1;
  let envW = 0, envH = 0, envX = 0, envY = 0;
  let roseBoxX = 0, roseBoxY = 0, roseBoxW = 0, roseBoxH = 0;
  let pointer = { x: -9999, y: -9999, active: false };

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth;
    H = window.innerHeight;
    canvas.width = Math.round(W * DPR);
    canvas.height = Math.round(H * DPR);
    canvas.style.width = `${W}px`;
    canvas.style.height = `${H}px`;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);

    envW = Math.min(W * 0.84, 460);
    envH = envW * 0.62;
    envX = (W - envW) * 0.5;
    envY = (H - envH) * 0.52;

    const maxRoseH = H * 0.72;
    const maxRoseW = W * 0.90;
    const aspect = COLS / ROWS; // 3 / 4
    if (maxRoseW / maxRoseH > aspect) {
      roseBoxH = maxRoseH;
      roseBoxW = roseBoxH * aspect;
    } else {
      roseBoxW = maxRoseW;
      roseBoxH = roseBoxW / aspect;
    }
    roseBoxX = (W - roseBoxW) * 0.5;
    roseBoxY = (H - roseBoxH) * 0.41;

    initAmbient();
  }

  // ------------------------------------------------------------------
  // Procedural Full-ASCII Envelope & 3D Ruby Heart Seal
  // ------------------------------------------------------------------
  const ENV_COLS = 58;
  const ENV_ROWS = 34;
  const envPocket = [];
  const envFlap = [];

  function pickTierChar(tier, seed) {
    const s = TIERS[Math.max(0, Math.min(TIERS.length - 1, tier))];
    return s[Math.abs(seed) % s.length];
  }

  function buildEnvelopeGrid() {
    envPocket.length = 0;
    envFlap.length = 0;
    for (let r = 0; r < ENV_ROWS; r++) {
      const v = r / (ENV_ROWS - 1);
      for (let c = 0; c < ENV_COLS; c++) {
        const u = c / (ENV_COLS - 1);
        const seed = (r * 73 + c * 37) & 0xff;
        const distL = Math.abs(v - u * 1.05);
        const distR = Math.abs(v - (1 - u) * 1.05);
        const distB = Math.abs((1 - v) - (1 - Math.abs(u - 0.5) * 2.0) * 0.56);
        const isEdge = r === 0 || r === ENV_ROWS - 1 || c === 0 || c === ENV_COLS - 1;

        // Back/left/right/bottom pocket shading
        const onBottomFold = v > 0.44 + Math.abs(u - 0.5) * 1.12;
        const onLeftFold = u < 0.5 && v > u * 0.92;
        const onRightFold = u >= 0.5 && v > (1 - u) * 0.92;
        let shade = 0.42;
        if (onBottomFold) shade = 0.64 - (v - 0.44) * 0.22;
        else if (onLeftFold) shade = 0.52 - u * 0.14;
        else if (onRightFold) shade = 0.48 - (1 - u) * 0.14;
        if (isEdge || distB < 0.032) shade = 0.92;
        else if (distL < 0.025 || distR < 0.025) shade = 0.78;

        // Subtle weave noise
        shade = Math.max(0.18, Math.min(1.0, shade + (((c + r) % 2) ? 0.06 : -0.04)));
        const tier = Math.min(9, Math.max(1, Math.round(shade * 8.2)));
        const isGoldSeam = isEdge || distB < 0.026;
        envPocket.push({
          u, v, shade, tier,
          ch: pickTierChar(tier, seed),
          phase: Math.random() * Math.PI * 2,
          gold: isGoldSeam,
        });

        // Top triangular flap
        const flapHalf = (1 - v / 0.58) * 0.5;
        if (v <= 0.58 && Math.abs(u - 0.5) <= flapHalf + 0.012) {
          const onFlapEdge = v < 0.025 || Math.abs(Math.abs(u - 0.5) - flapHalf) < 0.024;
          const fs = onFlapEdge ? 0.96 : (0.68 - v * 0.34 + (((c * 3 + r) % 3 === 0) ? 0.06 : -0.04));
          const ft = Math.min(9, Math.max(2, Math.round(fs * 8.5)));
          envFlap.push({
            u, v, shade: fs, tier: ft,
            ch: pickTierChar(ft, seed + 19),
            phase: Math.random() * Math.PI * 2,
            gold: onFlapEdge,
          });
        }
      }
    }
  }

  // Sculpted 3D Ruby ASCII Heart Seal
  const heartCells = [];
  function buildHeartSeal() {
    heartCells.length = 0;
    const hCols = 19, hRows = 16;
    for (let r = 0; r < hRows; r++) {
      const ny = 1.25 - (r / (hRows - 1)) * 2.45;
      for (let c = 0; c < hCols; c++) {
        const nx = (c / (hCols - 1)) * 2.6 - 1.3;
        // Classic implicit heart curve
        const eq = Math.pow(nx * nx + ny * ny - 1, 3) - nx * nx * Math.pow(ny, 3);
        if (eq > 0.0) continue;
        // 3D sphere-like shading + specular highlight upper-left
        const r2 = Math.min(1, nx * nx * 0.55 + ny * ny * 0.55);
        const nz = Math.sqrt(Math.max(0, 1 - r2));
        const diff = Math.max(0, nx * -0.42 + ny * 0.48 + nz * 0.78);
        const spec = Math.pow(Math.max(0, nx * -0.35 + ny * 0.45 + nz * 0.85), 14);
        const lum = Math.min(1, 0.24 + diff * 0.68 + spec * 0.75);
        const tier = Math.min(9, Math.max(2, Math.round(lum * 9)));
        // Jagged vertical split seam down the center
        const seamX = Math.sin(r * 1.4) * 0.09;
        const side = nx < seamX ? -1 : 1;
        heartCells.push({
          nx, ny, lum, tier, spec, side,
          ch: pickTierChar(tier, r * 31 + c * 17),
          phase: Math.random() * Math.PI * 2,
        });
      }
    }
  }

  buildEnvelopeGrid();
  buildHeartSeal();

  // ------------------------------------------------------------------
  // Ambient background stars, Matrix digits & crimson ASCII petals
  // ------------------------------------------------------------------
  let bgStars = [];
  let petals = [];
  let sparks = [];
  let morphCells = [];
  let roseCells = [];

  function initAmbient() {
    const sCount = Math.min(150, Math.round((W * H) / 7200));
    bgStars = Array.from({ length: sCount }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      ch: FULL_CHARS[Math.floor(Math.random() * MATRIX_DIGITS.length)],
      a: Math.random() * 0.38 + 0.08,
      p: Math.random() * Math.PI * 2,
      f: Math.random() * 1.6 + 0.6,
      sz: Math.random() < 0.7 ? 9 : 11,
      gold: Math.random() < 0.45,
    }));

    const pCount = Math.min(20, Math.max(10, Math.round(W / 54)));
    petals = Array.from({ length: pCount }, () => makePetal(true));

    // Build interactive living ASCII rose cells from blueprint
    roseCells = ASCII.pairs.map((p, idx) => {
      const [bx, by, br, bg, bb, btier, fx, fy, fr, fg, fb, ftier] = p;
      const dx = fx - COLS * 0.5;
      const dy = fy - ROWS * 0.28;
      const dist = Math.hypot(dx, dy);
      return {
        bx, by, br, bg, bb, btier,
        fx, fy, fr, fg, fb, ftier,
        ch: pickTierChar(ftier, idx * 13 + fx * 7 + fy * 3),
        budCh: pickTierChar(btier, idx * 19 + bx * 5),
        delay: Math.min(0.45, dist / (COLS * 0.75) * 0.42) * (fy < ROWS * 0.52 ? 1.0 : 0.15),
        phase: Math.random() * Math.PI * 2,
        flickerRate: Math.random() * 2.5 + 1.2,
      };
    });
  }

  function makePetal(randomY) {
    return {
      x: Math.random() * W,
      y: randomY ? Math.random() * H : -24 - Math.random() * 60,
      vx: (Math.random() - 0.5) * 26,
      vy: Math.random() * 34 + 22,
      rot: Math.random() * Math.PI * 2,
      vrot: (Math.random() - 0.5) * 1.5,
      flip: Math.random() * Math.PI * 2,
      size: Math.random() * 0.35 + 0.85,
      alpha: Math.random() * 0.55 + 0.28,
      chars: Math.random() < 0.5 ? ["8", "@", "#"] : ["%", "&", "*"],
    };
  }

  function spawnSealSparks(cx, cy) {
    sparks = [];
    for (let i = 0; i < 115; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = Math.random() * 280 + 60;
      const gold = Math.random() < 0.45;
      sparks.push({
        x: cx, y: cy,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 50,
        life: Math.random() * 0.75 + 0.55,
        age: 0,
        ch: FULL_CHARS[Math.floor(Math.random() * FULL_CHARS.length)],
        r: gold ? 255 : 255,
        g: gold ? 216 : 68,
        b: gold ? 132 : 102,
      });
    }
  }

  function spawnMorphCells() {
    morphCells = [];
    const n = roseCells.length;
    const cardW = envW * 0.90;
    const cardH = envH * 0.94;
    const cardX = envX + (envW - cardW) * 0.5;
    const cardY = envY - envH * 0.56;

    for (let i = 0; i < n; i++) {
      const rc = roseCells[i];
      const fromCard = i % 2 === 0;
      const sx = fromCard ? cardX + Math.random() * cardW : envX + Math.random() * envW;
      const sy = fromCard ? cardY + Math.random() * cardH : envY + Math.random() * envH;
      const tx = roseBoxX + (rc.bx / (COLS - 1)) * roseBoxW;
      const ty = roseBoxY + (rc.by / (ROWS - 1)) * roseBoxH;
      const gold = fromCard ? Math.random() < 0.70 : Math.random() < 0.30;

      morphCells.push({
        sx, sy, tx, ty,
        cx: (sx + tx) * 0.5,
        cy: (sy + ty) * 0.5,
        sr: gold ? 250 : 210,
        sg: gold ? 220 : 185,
        sb: gold ? 155 : 190,
        tr: rc.br, tg: rc.bg, tb: rc.bb,
        ch: rc.budCh,
        tier: rc.btier,
        swirl: (i % 3 === 0 ? -1 : 1) * (Math.random() * 2.8 + 1.4),
        spread: Math.random() * 90 + 30,
        delay: Math.random() * 0.35,
        dur: Math.random() * 0.45 + 1.55,
      });
    }
  }

  // ------------------------------------------------------------------
  // State machine
  // ------------------------------------------------------------------
  let state = "SEALED";
  let stateTime = 0;
  let typingCount = 0;
  let timers = [];

  function clearTimers() {
    timers.forEach((id) => clearTimeout(id));
    timers = [];
  }

  function setState(next) {
    state = next;
    stateTime = 0;
    if (next === "SEALED") {
      ctaPill.textContent = "Mührü açmak için kalbe dokun";
      ctaPill.classList.remove("hidden");
      roseCaption.classList.remove("visible");
      typingCount = 0;
    } else if (next === "CRACKING" || next === "OPENING" || next === "TYPING") {
      ctaPill.classList.add("hidden");
    } else if (next === "HOLD_LETTER") {
      ctaPill.textContent = "Gülü Gör ✦";
      ctaPill.classList.remove("hidden");
    } else if (next === "MORPHING" || next === "UNFURLING") {
      ctaPill.classList.add("hidden");
    } else if (next === "BLOOMED") {
      ctaPill.textContent = "Tekrar İzle";
      ctaPill.classList.remove("hidden");
      roseCaption.classList.add("visible");
    }
  }

  function startOpening() {
    if (state !== "SEALED") return;
    ensureAudio();
    playSealChime();
    spawnSealSparks(envX + envW * 0.5, envY + envH * 0.56);
    setState("CRACKING");

    timers.push(setTimeout(() => setState("OPENING"), 420));
    timers.push(setTimeout(() => setState("TYPING"), 1280));
  }

  function startMorph() {
    if (state === "MORPHING" || state === "UNFURLING" || state === "BLOOMED") return;
    clearTimers();
    spawnMorphCells();
    playBloomChord();
    setState("MORPHING");

    timers.push(setTimeout(() => {
      if (state === "MORPHING") setState("UNFURLING");
    }, 2200));

    timers.push(setTimeout(() => {
      if (state === "UNFURLING") setState("BLOOMED");
    }, 4500));
  }

  function replayAll() {
    clearTimers();
    sparks = [];
    morphCells = [];
    setState("SEALED");
  }

  // Controls & interactions
  canvas.addEventListener("click", () => {
    if (state === "SEALED") startOpening();
    else if (state === "HOLD_LETTER") startMorph();
  });
  ctaPill.addEventListener("click", () => {
    if (state === "SEALED") startOpening();
    else if (state === "HOLD_LETTER") startMorph();
    else if (state === "BLOOMED") replayAll();
  });
  btnReplay.addEventListener("click", replayAll);
  btnSound.addEventListener("click", () => {
    muted = !muted;
    iconSoundOn.hidden = muted;
    iconSoundOff.hidden = !muted;
  });

  window.addEventListener("keydown", (e) => {
    if (e.code === "Space" || e.code === "Enter") {
      if (state === "SEALED") { e.preventDefault(); startOpening(); }
      else if (state === "HOLD_LETTER") { e.preventDefault(); startMorph(); }
    } else if (e.key === "r" || e.key === "R") {
      replayAll();
    } else if (e.key === "m" || e.key === "M") {
      btnSound.click();
    }
  });

  window.addEventListener("pointermove", (e) => {
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    pointer.active = true;
  });
  window.addEventListener("pointerleave", () => { pointer.active = false; });
  window.addEventListener("resize", resize);

  // ------------------------------------------------------------------
  // Drawing helpers
  // ------------------------------------------------------------------
  function easeOutCubic(x) {
    const u = Math.max(0, Math.min(1, x));
    return 1 - Math.pow(1 - u, 3);
  }
  function easeInOutCubic(x) {
    const u = Math.max(0, Math.min(1, x));
    return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  }

  function drawRoundedRect(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawLetterCard(slideU, typedLen, t, opacity) {
    if (opacity <= 0.01) return;
    const cw = envW * 0.90;
    const ch = envH * 0.94;
    const cx = envX + (envW - cw) * 0.5;
    const cy = envY + envH * 0.06 - slideU * (envH * 0.78);

    ctx.save();
    ctx.globalAlpha = opacity;
    // Soft luminous glow around vintage cream card
    ctx.shadowColor = "rgba(244, 232, 204, 0.35)";
    ctx.shadowBlur = 24;
    const grad = ctx.createLinearGradient(cx, cy, cx, cy + ch);
    grad.addColorStop(0, "#fbf4e6");
    grad.addColorStop(1, "#e8dac0");
    ctx.fillStyle = grad;
    drawRoundedRect(cx, cy, cw, ch, 6);
    ctx.fill();
    ctx.shadowBlur = 0;

    // Double antique-gold border
    ctx.strokeStyle = "rgba(176, 134, 68, 0.65)";
    ctx.lineWidth = 1.4;
    drawRoundedRect(cx + 9, cy + 9, cw - 18, ch - 18, 3);
    ctx.stroke();
    ctx.strokeStyle = "rgba(176, 134, 68, 0.32)";
    ctx.lineWidth = 1;
    drawRoundedRect(cx + 14, cy + 14, cw - 28, ch - 28, 2);
    ctx.stroke();

    // Crisp Turkish monospace typewriter message
    const fs = Math.max(12, Math.min(18, cw * 0.043));
    ctx.font = `500 ${fs.toFixed(1)}px "JetBrains Mono", Consolas, monospace`;
    ctx.fillStyle = "#221210";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    const shown = MESSAGE.slice(0, typedLen);
    const lines = shown.split("\n");
    const lh = fs * 1.62;
    const totalH = MESSAGE.split("\n").length * lh;
    const startY = cy + (ch - totalH) * 0.5 + lh * 0.42;

    lines.forEach((ln, idx) => {
      const y = startY + idx * lh;
      ctx.fillText(ln, cx + cw * 0.5, y);
      if (idx === lines.length - 1 && typedLen < MESSAGE.length && (Math.floor(t * 3.5) % 2 === 0)) {
        const lw = ctx.measureText(ln).width;
        ctx.fillStyle = "#b8162f";
        ctx.fillRect(cx + cw * 0.5 + lw * 0.5 + 3, y - fs * 0.52, 2.5, fs * 1.04);
        ctx.fillStyle = "#221210";
      }
    });
    ctx.restore();
  }

  // ------------------------------------------------------------------
  // Main 60 FPS render loop
  // ------------------------------------------------------------------
  let lastTs = performance.now();
  function tick(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;
    stateTime += dt;
    const t = now * 0.001;

    // Auto-advance typewriter inside TYPING state
    if (state === "TYPING") {
      const nextCount = Math.min(MESSAGE.length, Math.floor(stateTime * 21));
      typingCount = nextCount;
      if (typingCount >= MESSAGE.length) {
        setState("HOLD_LETTER");
        timers.push(setTimeout(() => startMorph(), 2900));
      }
    }

    ctx.clearRect(0, 0, W, H);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    // 1. Background Matrix star-glyphs
    for (let i = 0; i < bgStars.length; i++) {
      const s = bgStars[i];
      const a = s.a * (0.5 + 0.5 * Math.sin(t * s.f + s.p));
      if (Math.random() < 0.003) s.ch = MATRIX_DIGITS[Math.floor(Math.random() * MATRIX_DIGITS.length)];
      ctx.font = `400 ${s.sz}px "JetBrains Mono", Consolas, monospace`;
      ctx.fillStyle = s.gold
        ? `rgba(232, 201, 135, ${a.toFixed(3)})`
        : `rgba(255, 198, 208, ${(a * 0.85).toFixed(3)})`;
      ctx.fillText(s.ch, s.x, s.y);
    }

    // 2. Drifting crimson ASCII petals
    ctx.font = `600 10px "JetBrains Mono", Consolas, monospace`;
    for (let i = 0; i < petals.length; i++) {
      const p = petals[i];
      p.x += (p.vx + Math.sin(t * 0.9 + p.flip) * 16) * dt;
      p.y += p.vy * dt;
      p.rot += p.vrot * dt;
      if (p.y > H + 28) Object.assign(p, makePetal(false));
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.scale(p.size, p.size * Math.max(0.45, Math.abs(Math.cos(t * 1.1 + p.flip))));
      ctx.fillStyle = `rgba(196, 22, 54, ${p.alpha.toFixed(3)})`;
      ctx.fillText(p.chars[0], 0, -5);
      ctx.fillText(p.chars[1], -5, 1);
      ctx.fillText(p.chars[2], 5, 1);
      ctx.fillText(":", 0, 7);
      ctx.restore();
    }

    // 3. Pure ASCII Envelope + 3D ASCII Wax Heart Seal + Cream Letter Card
    if (state === "SEALED" || state === "CRACKING" || state === "OPENING" || state === "TYPING" || state === "HOLD_LETTER") {
      const floatY = state === "SEALED" ? Math.sin(t * 1.6) * 6 : 0;
      const cellW = envW / (ENV_COLS - 1);
      const cellH = envH / (ENV_ROWS - 1);
      const gSize = Math.max(7.5, Math.min(11.5, cellW * 1.24));
      ctx.font = `600 ${gSize.toFixed(1)}px "JetBrains Mono", Consolas, monospace`;

      const flapU = state === "OPENING" ? easeInOutCubic(stateTime / 0.95)
        : (state === "TYPING" || state === "HOLD_LETTER") ? 1.0 : 0.0;
      const flapCos = Math.cos(flapU * Math.PI);

      // Subtle ruby halo underneath envelope
      const hgrad = ctx.createRadialGradient(envX + envW * 0.5, envY + envH * 0.5 + floatY, 10, envX + envW * 0.5, envY + envH * 0.5 + floatY, envW * 0.65);
      hgrad.addColorStop(0, "rgba(184, 22, 47, 0.18)");
      hgrad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = hgrad;
      ctx.fillRect(envX - envW * 0.3, envY - envH * 0.5, envW * 1.6, envH * 2.0);

      // Open flap rendered behind the rising letter
      if (flapCos < 0) {
        for (let i = 0; i < envFlap.length; i++) {
          const fc = envFlap[i];
          const px = envX + fc.u * envW;
          const py = envY + floatY + (fc.v * envH) * flapCos;
          const lum = fc.shade * 0.62;
          ctx.fillStyle = fc.gold
            ? `rgba(232, 200, 134, ${(lum * 0.9).toFixed(3)})`
            : `rgba(182, 178, 176, ${(lum * 0.72).toFixed(3)})`;
          ctx.fillText(fc.ch, px, py);
        }
      }

      // Rising vintage cream letter card
      if (state === "OPENING" || state === "TYPING" || state === "HOLD_LETTER") {
        const slideU = state === "OPENING" ? easeOutCubic(Math.max(0, (stateTime - 0.15) / 1.0)) : 1.0;
        const shownLen = state === "HOLD_LETTER" ? MESSAGE.length : typingCount;
        drawLetterCard(slideU, shownLen, t, 1.0);
      }

      // Shimmering woven silver/platinum ASCII envelope pocket
      for (let i = 0; i < envPocket.length; i++) {
        const ec = envPocket[i];
        // Live subtle Matrix code flicker
        if (Math.random() < 0.004) ec.ch = pickTierChar(ec.tier, Math.floor(Math.random() * 100));
        const px = envX + ec.u * envW;
        const py = envY + floatY + ec.v * envH;
        const shimmer = 0.88 + 0.12 * Math.sin(t * 2.4 + ec.phase);
        const lum = Math.min(1, ec.shade * shimmer);
        ctx.fillStyle = ec.gold
          ? `rgba(236, 204, 138, ${(lum * 0.95).toFixed(3)})`
          : `rgba(${Math.round(165 + lum * 70)}, ${Math.round(158 + lum * 68)}, ${Math.round(156 + lum * 66)}, ${(0.35 + lum * 0.58).toFixed(3)})`;
        ctx.fillText(ec.ch, px, py);
      }

      // Closed flap rendered in front of pocket
      if (flapCos >= 0) {
        for (let i = 0; i < envFlap.length; i++) {
          const fc = envFlap[i];
          if (Math.random() < 0.004) fc.ch = pickTierChar(fc.tier, Math.floor(Math.random() * 100));
          const px = envX + fc.u * envW;
          const py = envY + floatY + (fc.v * envH) * flapCos;
          const shimmer = 0.90 + 0.10 * Math.sin(t * 2.6 + fc.phase);
          const lum = Math.min(1, fc.shade * shimmer);
          ctx.fillStyle = fc.gold
            ? `rgba(240, 208, 144, ${lum.toFixed(3)})`
            : `rgba(${Math.round(176 + lum * 64)}, ${Math.round(170 + lum * 60)}, ${Math.round(168 + lum * 60)}, ${(0.45 + lum * 0.52).toFixed(3)})`;
          ctx.fillText(fc.ch, px, py);
        }
      }

      // Sculpted 3D Crimson ASCII Heart Seal (splits cleanly on tap)
      if (state === "SEALED" || state === "CRACKING") {
        const scx = envX + envW * 0.5;
        const scy = envY + floatY + envH * 0.55;
        const heartScale = envW * 0.088;
        const crackU = state === "CRACKING" ? easeOutCubic(stateTime / 0.45) : 0.0;
        const pulse = state === "SEALED" ? 0.88 + 0.16 * Math.sin(t * 2.8) : 1.0;

        // Dark backing cutout so the glowing ruby ASCII heart pops off the silver envelope
        const sg = ctx.createRadialGradient(scx, scy, 4, scx, scy, heartScale * 1.9);
        sg.addColorStop(0, `rgba(10, 1, 4, ${(0.92 * (1 - crackU)).toFixed(3)})`);
        sg.addColorStop(0.55, `rgba(140, 12, 34, ${(0.34 * (1 - crackU) * pulse).toFixed(3)})`);
        sg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = sg;
        ctx.fillRect(scx - heartScale * 2, scy - heartScale * 2, heartScale * 4, heartScale * 4);

        const hSize = Math.max(8, gSize * 1.12);
        ctx.font = `600 ${hSize.toFixed(1)}px "JetBrains Mono", Consolas, monospace`;
        for (let i = 0; i < heartCells.length; i++) {
          const hc = heartCells[i];
          if (Math.random() < 0.008) hc.ch = pickTierChar(hc.tier, Math.floor(Math.random() * 100));
          const sx = scx + hc.nx * heartScale + hc.side * crackU * envW * 0.14;
          const sy = scy - hc.ny * heartScale + crackU * 26;
          const fade = (1 - crackU) * pulse;
          if (fade <= 0.02) continue;
          const r = Math.min(255, Math.round(135 + hc.lum * 135 + hc.spec * 110));
          const g = Math.min(255, Math.round(12 + hc.lum * 38 + hc.spec * 190));
          const b = Math.min(255, Math.round(28 + hc.lum * 56 + hc.spec * 195));
          ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${Math.min(1, fade).toFixed(3)})`;
          ctx.fillText(hc.ch, sx, sy);
        }
      }
    }

    // 4. ASCII wax-seal crack sparks
    if (sparks.length > 0) {
      ctx.font = `600 11px "JetBrains Mono", Consolas, monospace`;
      for (let i = sparks.length - 1; i >= 0; i--) {
        const sp = sparks[i];
        sp.age += dt;
        if (sp.age >= sp.life) { sparks.splice(i, 1); continue; }
        sp.vy += 240 * dt;
        sp.x += sp.vx * dt;
        sp.y += sp.vy * dt;
        const fade = Math.pow(1 - sp.age / sp.life, 1.4);
        ctx.fillStyle = `rgba(${sp.r}, ${sp.g}, ${sp.b}, ${fade.toFixed(3)})`;
        ctx.fillText(sp.ch, sp.x, sp.y);
      }
    }

    // 5. Silky Matrix-ASCII vortex morph -> ASCII Rosebud
    if (state === "MORPHING") {
      const rFont = Math.max(7, Math.min(10.5, (roseBoxW / COLS) * 1.38));
      ctx.font = `600 ${rFont.toFixed(1)}px "JetBrains Mono", Consolas, monospace`;
      for (let i = 0; i < morphCells.length; i++) {
        const mc = morphCells[i];
        const u = Math.max(0, Math.min(1, (stateTime - mc.delay) / mc.dur));
        const e = easeInOutCubic(u);
        const arc = Math.sin(e * Math.PI);
        const ang = mc.swirl * arc;
        const ca = Math.cos(ang), sa = Math.sin(ang);
        const bx = mc.sx + (mc.tx - mc.sx) * e;
        const by = mc.sy + (mc.ty - mc.sy) * e;
        const ox = (bx - mc.cx) * ca - (by - mc.cy) * sa + mc.cx;
        const oy = (bx - mc.cx) * sa + (by - mc.cy) * ca + mc.cy;
        const x = ox + Math.sin(ang * 1.3) * mc.spread * arc * 0.35;
        const y = oy - arc * 26;

        if (u < 0.85 && Math.random() < 0.04) mc.ch = pickTierChar(mc.tier, Math.floor(Math.random() * 100));
        const r = Math.round(mc.sr + (mc.tr - mc.sr) * e);
        const g = Math.round(mc.sg + (mc.tg - mc.sg) * e);
        const b = Math.round(mc.sb + (mc.tb - mc.sb) * e);
        ctx.fillStyle = `rgb(${r}, ${g}, ${b})`;
        ctx.fillText(mc.ch, x, y);
      }
    }

    // 6. Living Matrix ASCII Rose (bud -> petal-by-petal bloom unfurl -> shimmer wave + cursor ripple)
    if (state === "UNFURLING" || state === "BLOOMED") {
      const floatY = Math.sin(t * 1.25) * 4.5;
      // Breathing ruby glow halo directly behind the ASCII rose head
      const gx = roseBoxX + roseBoxW * 0.5;
      const gy = roseBoxY + roseBoxH * 0.30 + floatY;
      const pulse = 0.86 + 0.14 * Math.sin(t * 1.9);
      const rg = ctx.createRadialGradient(gx, gy, 10, gx, gy, roseBoxW * 0.55);
      rg.addColorStop(0, `rgba(198, 22, 54, ${(0.22 * pulse).toFixed(3)})`);
      rg.addColorStop(0.55, `rgba(110, 10, 28, ${(0.08 * pulse).toFixed(3)})`);
      rg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = rg;
      ctx.fillRect(roseBoxX - roseBoxW * 0.25, roseBoxY - roseBoxH * 0.15, roseBoxW * 1.5, roseBoxH * 1.2);

      const rFont = Math.max(7, Math.min(10.8, (roseBoxW / COLS) * 1.42));
      ctx.font = `600 ${rFont.toFixed(1)}px "JetBrains Mono", Consolas, monospace`;

      for (let i = 0; i < roseCells.length; i++) {
        const rc = roseCells[i];
        let u = 1.0;
        if (state === "UNFURLING") {
          u = easeInOutCubic((stateTime - rc.delay) / 1.75);
        }
        const gxCol = rc.bx + (rc.fx - rc.bx) * u;
        const gyRow = rc.by + (rc.fy - rc.by) * u;
        const x = roseBoxX + (gxCol / (COLS - 1)) * roseBoxW;
        const y = roseBoxY + (gyRow / (ROWS - 1)) * roseBoxH + floatY;

        let r = rc.br + (rc.fr - rc.br) * u;
        let g = rc.bg + (rc.fg - rc.bg) * u;
        let b = rc.bb + (rc.fb - rc.bb) * u;

        // Upward Matrix shimmer wave breathing through the living code rose
        const wave = Math.sin((gyRow / ROWS) * 10.0 - t * 2.8 + rc.phase * 0.15);
        const waveBoost = wave > 0.72 ? (wave - 0.72) / 0.28 : 0.0;
        if (waveBoost > 0 || Math.random() < 0.006) {
          const tier = u > 0.5 ? rc.ftier : rc.btier;
          rc.ch = pickTierChar(tier, Math.floor(t * rc.flickerRate + i * 7));
        }

        // Interactive cursor/touch hologram ripple
        let ripple = 0;
        if (pointer.active) {
          const d = Math.hypot(x - pointer.x, y - pointer.y);
          if (d < 82) {
            ripple = Math.pow(1 - d / 82, 1.5);
            if (Math.random() < 0.35) rc.ch = MATRIX_DIGITS[Math.floor(Math.random() * MATRIX_DIGITS.length)];
          }
        }

        const boost = 1.0 + waveBoost * 0.42 + ripple * 0.85;
        r = Math.min(255, Math.round(r * boost + ripple * 115));
        g = Math.min(255, Math.round(g * boost + ripple * 82 + waveBoost * 16));
        b = Math.min(255, Math.round(b * boost + ripple * 45 + waveBoost * 12));

        ctx.fillStyle = `rgb(${r}, ${g}, ${b})`;
        ctx.fillText(rc.ch, x, y);
      }
    }

    requestAnimationFrame(tick);
  }

  resize();
  requestAnimationFrame(tick);
})();
