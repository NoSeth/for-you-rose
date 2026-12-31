/* Luxury Interactive Rose Gift — Cinematic Stardust Morph Experience */
(() => {
  "use strict";

  const MESSAGE = "Sana tek bir şey verebilseydim,\nkendini benim gözümden\ngörmeni sağlardım.";

  const envelopeWrap = document.getElementById("envelope-wrap");
  const envelopeEl = document.getElementById("envelope");
  const letterCard = document.getElementById("letter-card");
  const letterText = document.getElementById("letter-text");
  const letterCursor = document.getElementById("letter-cursor");
  const waxSeal = document.getElementById("wax-seal");
  const roseStage = document.getElementById("rose-stage");
  const roseTilt = document.getElementById("rose-tilt");
  const roseBloomImg = document.getElementById("rose-bloom-img");
  const ctaPill = document.getElementById("cta-pill");
  const btnSound = document.getElementById("btn-sound");
  const btnReplay = document.getElementById("btn-replay");
  const iconSoundOn = document.getElementById("icon-sound-on");
  const iconSoundOff = document.getElementById("icon-sound-off");

  const canvas = document.getElementById("stage");
  const ctx = canvas.getContext("2d", { alpha: true });

  // ------------------------------------------------------------------
  // Web Audio API dreamy harp/pad shimmer (no external audio required)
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

  function playNote(freq, startOffset, duration, gainPeak = 0.045, type = "sine") {
    const ac = ensureAudio();
    if (!ac || muted) return;
    const now = ac.currentTime + startOffset;
    const osc = ac.createOscillator();
    const g = ac.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    g.gain.setValueAtTime(0.0001, now);
    g.gain.exponentialRampToValueAtTime(gainPeak, now + 0.08);
    g.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.connect(g);
    g.connect(ac.destination);
    osc.start(now);
    osc.stop(now + duration + 0.05);
  }

  function playSealChime() {
    // Warm Dmaj9 romantic harp swell
    [293.66, 369.99, 440.0, 554.37, 659.25].forEach((f, i) => {
      playNote(f, i * 0.09, 2.8, 0.036, "sine");
      playNote(f * 2, i * 0.09 + 0.02, 1.4, 0.009, "triangle");
    });
  }

  function playBloomChord() {
    // Lush ethereal rise as the rose blooms
    [220.0, 293.66, 369.99, 440.0, 587.33, 739.99, 880.0].forEach((f, i) => {
      playNote(f, i * 0.12, 4.2, 0.028, i < 2 ? "triangle" : "sine");
    });
  }

  // ------------------------------------------------------------------
  // Canvas resize & ambient particle systems
  // ------------------------------------------------------------------
  let W = 0, H = 0, DPR = 1;
  let stars = [];
  let bokeh = [];
  let petals = [];
  let sparks = [];
  let morphParticles = [];
  let dewGlints = [];
  let bloomFlash = 0;

  function resizeCanvas() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth;
    H = window.innerHeight;
    canvas.width = Math.round(W * DPR);
    canvas.height = Math.round(H * DPR);
    canvas.style.width = `${W}px`;
    canvas.style.height = `${H}px`;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    initAmbient();
  }

  function initAmbient() {
    const starCount = Math.min(130, Math.round((W * H) / 9000));
    stars = Array.from({ length: starCount }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 1.45 + 0.35,
      a: Math.random() * 0.55 + 0.15,
      p: Math.random() * Math.PI * 2,
      s: Math.random() * 1.8 + 0.7,
      gold: Math.random() < 0.42,
    }));

    const bokehCount = Math.min(26, Math.max(12, Math.round(W / 46)));
    bokeh = Array.from({ length: bokehCount }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 2.8 + 1.0,
      vy: -(Math.random() * 14 + 5),
      vx: (Math.random() - 0.5) * 9,
      p: Math.random() * Math.PI * 2,
      gold: Math.random() < 0.68,
    }));

    const petalCount = Math.min(18, Math.max(10, Math.round(W / 62)));
    petals = Array.from({ length: petalCount }, () => makePetal(true));

    // Precompute dewdrop diamond glint anchors around the rose head
    dewGlints = [
      { nx: 0.46, ny: 0.22, p: 0.2, f: 2.3 },
      { nx: 0.55, ny: 0.25, p: 1.7, f: 2.8 },
      { nx: 0.39, ny: 0.29, p: 3.1, f: 2.1 },
      { nx: 0.60, ny: 0.31, p: 4.5, f: 2.6 },
      { nx: 0.48, ny: 0.34, p: 0.9, f: 3.1 },
      { nx: 0.52, ny: 0.18, p: 2.4, f: 2.5 },
      { nx: 0.34, ny: 0.55, p: 5.2, f: 1.9 },
      { nx: 0.66, ny: 0.59, p: 1.1, f: 2.2 },
    ];
  }

  function makePetal(randomY = false) {
    return {
      x: Math.random() * W,
      y: randomY ? Math.random() * H : -24 - Math.random() * 80,
      vx: (Math.random() - 0.5) * 26,
      vy: Math.random() * 34 + 22,
      size: Math.random() * 7 + 5.5,
      rot: Math.random() * Math.PI * 2,
      vrot: (Math.random() - 0.5) * 1.9,
      flip: Math.random() * Math.PI * 2,
      vflip: Math.random() * 1.8 + 0.9,
      hue: Math.random() < 0.55 ? "#a6102c" : "#78081e",
      alpha: Math.random() * 0.48 + 0.28,
    };
  }

  function spawnSealSparks(cx, cy) {
    sparks = [];
    for (let i = 0; i < 95; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = Math.random() * 260 + 55;
      const isGold = Math.random() < 0.46;
      sparks.push({
        x: cx,
        y: cy,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 45,
        life: Math.random() * 0.75 + 0.55,
        age: 0,
        size: Math.random() * 2.8 + 1.0,
        color: isGold ? "255, 224, 152" : "255, 86, 114",
      });
    }
  }

  // ------------------------------------------------------------------
  // Stardust vortex morph particles (letter -> studio velvet rose)
  // ------------------------------------------------------------------
  function getRoseScreenBox() {
    const rect = roseTilt.getBoundingClientRect();
    if (rect.width > 10 && rect.height > 10) return rect;
    const rw = Math.min(W * 0.8, H * 0.56, 430);
    const rh = rw * (4 / 3);
    return { left: (W - rw) * 0.5, top: (H - rh) * 0.45, width: rw, height: rh };
  }

  function spawnMorphParticles() {
    const srcPts = window.ROSE_PARTICLES || [];
    const envRect = envelopeEl.getBoundingClientRect();
    const cardRect = letterCard.getBoundingClientRect();
    const roseRect = getRoseScreenBox();

    const targetCount = Math.min(srcPts.length || 3600, W < 540 ? 4200 : 6200);
    const stride = srcPts.length > 0 ? Math.max(1, srcPts.length / targetCount) : 1;

    morphParticles = [];
    for (let i = 0; i < targetCount; i++) {
      // Half from gilded letter card, half from linen envelope
      const fromCard = i % 2 === 0 && cardRect.width > 10;
      const box = fromCard ? cardRect : envRect;
      const sx = box.left + Math.random() * box.width;
      const sy = box.top + Math.random() * box.height;

      let tx, ty, tr, tg, tb;
      if (srcPts.length > 0) {
        const pt = srcPts[Math.min(srcPts.length - 1, Math.floor(i * stride))];
        tx = roseRect.left + pt[0] * roseRect.width;
        ty = roseRect.top + pt[1] * roseRect.height;
        tr = pt[2];
        tg = pt[3];
        tb = pt[4];
      } else {
        const ang = Math.random() * Math.PI * 2;
        const rad = Math.sqrt(Math.random()) * Math.min(roseRect.width, roseRect.height) * 0.34;
        tx = roseRect.left + roseRect.width * 0.5 + Math.cos(ang) * rad;
        ty = roseRect.top + roseRect.height * 0.32 + Math.sin(ang) * rad;
        tr = 210; tg = 32; tb = 64;
      }

      const cx = (sx + tx) * 0.5;
      const cy = (sy + ty) * 0.5;
      const dx = sx - cx;
      const dy = sy - cy;
      const swirlSign = (i % 3 === 0 ? -1 : 1);
      const isGoldStart = fromCard ? Math.random() < 0.72 : Math.random() < 0.34;

      morphParticles.push({
        sx, sy,
        tx, ty,
        cx, cy,
        swirlAngle: swirlSign * (Math.random() * 2.8 + 1.6),
        swirlSpread: (Math.random() * 140 + 40) * (Math.hypot(dx, dy) / 260 + 0.35),
        delay: Math.random() * 0.24,
        dur: Math.random() * 0.55 + 1.55,
        sr: isGoldStart ? 250 : 220,
        sg: isGoldStart ? 222 : 178,
        sb: isGoldStart ? 156 : 168,
        tr, tg, tb,
        size: Math.random() * 2.0 + 0.85,
        px: sx, py: sy,
      });
    }
  }

  // ------------------------------------------------------------------
  // State machine
  // ------------------------------------------------------------------
  let state = "SEALED";
  let stateTime = 0;
  let typingTimer = null;
  let holdTimer = null;
  let timers = [];

  function clearTimers() {
    if (typingTimer) { clearInterval(typingTimer); typingTimer = null; }
    if (holdTimer) { clearTimeout(holdTimer); holdTimer = null; }
    timers.forEach((id) => clearTimeout(id));
    timers = [];
  }

  function setState(next) {
    state = next;
    stateTime = 0;
    envelopeWrap.className = `envelope-wrap state-${next.toLowerCase()}`;

    if (next === "SEALED") {
      ctaPill.textContent = "Mührü açmak için kalbe dokun";
      ctaPill.classList.remove("hidden");
      roseStage.className = "rose-stage";
      roseStage.setAttribute("aria-hidden", "true");
      letterText.textContent = "";
      letterCursor.classList.remove("hidden");
    } else if (next === "CRACKING" || next === "OPENING" || next === "TYPING") {
      ctaPill.classList.add("hidden");
    } else if (next === "HOLD_LETTER") {
      ctaPill.textContent = "Gülü Gör ✦";
      ctaPill.classList.remove("hidden");
    } else if (next === "MORPHING") {
      ctaPill.classList.add("hidden");
      roseStage.className = "rose-stage visible";
      roseStage.setAttribute("aria-hidden", "false");
    } else if (next === "BLOOMED") {
      ctaPill.textContent = "Tekrar İzle";
      ctaPill.classList.remove("hidden");
      roseStage.className = "rose-stage visible show-bloom";
    }
  }

  function startOpening() {
    if (state !== "SEALED") return;
    ensureAudio();
    playSealChime();

    const sealRect = waxSeal.getBoundingClientRect();
    spawnSealSparks(sealRect.left + sealRect.width * 0.5, sealRect.top + sealRect.height * 0.5);
    setState("CRACKING");

    timers.push(setTimeout(() => {
      setState("OPENING");
    }, 360));

    timers.push(setTimeout(() => {
      setState("TYPING");
      beginTyping();
    }, 1150));
  }

  function beginTyping() {
    let idx = 0;
    letterText.textContent = "";
    letterCursor.classList.remove("hidden");
    typingTimer = setInterval(() => {
      idx += 1;
      letterText.textContent = MESSAGE.slice(0, idx);
      if (idx >= MESSAGE.length) {
        clearInterval(typingTimer);
        typingTimer = null;
        letterCursor.classList.add("hidden");
        setState("HOLD_LETTER");
        holdTimer = setTimeout(() => {
          startMorph();
        }, 2800);
      }
    }, 52);
  }

  function startMorph() {
    if (state === "MORPHING" || state === "BLOOMED") return;
    clearTimers();
    spawnMorphParticles();
    playBloomChord();
    setState("MORPHING");
    bloomFlash = 0.0;

    timers.push(setTimeout(() => {
      if (state === "MORPHING") roseStage.classList.add("show-bud");
    }, 1350));

    timers.push(setTimeout(() => {
      if (state === "MORPHING") {
        roseStage.classList.add("show-bloom");
        bloomFlash = 0.72;
      }
    }, 2050));

    timers.push(setTimeout(() => {
      if (state === "MORPHING") setState("BLOOMED");
    }, 2750));
  }

  function replayAll() {
    clearTimers();
    sparks = [];
    morphParticles = [];
    bloomFlash = 0;
    roseTilt.style.transform = "";
    setState("SEALED");
  }

  // ------------------------------------------------------------------
  // Event listeners & 3D parallax tilt on the rose
  // ------------------------------------------------------------------
  waxSeal.addEventListener("click", startOpening);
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
    if (state !== "BLOOMED") return;
    const nx = (e.clientX / Math.max(1, W) - 0.5) * 2;
    const ny = (e.clientY / Math.max(1, H) - 0.5) * 2;
    roseTilt.style.transform = `perspective(900px) rotateY(${(nx * 7.5).toFixed(2)}deg) rotateX(${(-ny * 5.5).toFixed(2)}deg)`;
  });

  window.addEventListener("resize", resizeCanvas);

  // ------------------------------------------------------------------
  // Main render loop (smooth 60 FPS canvas)
  // ------------------------------------------------------------------
  function drawDiamond(x, y, rad, alpha, color = "255, 240, 200") {
    if (alpha <= 0.02) return;
    ctx.save();
    ctx.translate(x, y);
    ctx.fillStyle = `rgba(${color}, ${alpha.toFixed(3)})`;
    ctx.beginPath();
    ctx.moveTo(0, -rad);
    ctx.quadraticCurveTo(0, 0, rad, 0);
    ctx.quadraticCurveTo(0, 0, 0, rad);
    ctx.quadraticCurveTo(0, 0, -rad, 0);
    ctx.quadraticCurveTo(0, 0, 0, -rad);
    ctx.fill();
    ctx.restore();
  }

  let lastTs = performance.now();
  function tick(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;
    stateTime += dt;
    const t = now * 0.001;

    ctx.clearRect(0, 0, W, H);

    // 1. Twinkling distant stars
    for (let i = 0; i < stars.length; i++) {
      const s = stars[i];
      const a = s.a * (0.55 + 0.45 * Math.sin(t * s.s + s.p));
      ctx.fillStyle = s.gold
        ? `rgba(248, 222, 168, ${a.toFixed(3)})`
        : `rgba(255, 246, 248, ${a.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // 2. Drifting golden bokeh dust
    for (let i = 0; i < bokeh.length; i++) {
      const b = bokeh[i];
      b.x += b.vx * dt + Math.sin(t * 0.7 + b.p) * 5 * dt;
      b.y += b.vy * dt;
      if (b.y < -16) { b.y = H + 12; b.x = Math.random() * W; }
      const alpha = (0.14 + 0.14 * Math.sin(t * 1.6 + b.p));
      ctx.fillStyle = b.gold
        ? `rgba(232, 201, 135, ${alpha.toFixed(3)})`
        : `rgba(218, 56, 86, ${(alpha * 0.8).toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // 3. Softly drifting velvet ruby petals
    for (let i = 0; i < petals.length; i++) {
      const p = petals[i];
      p.x += (p.vx + Math.sin(t * 0.85 + p.flip) * 18) * dt;
      p.y += p.vy * dt;
      p.rot += p.vrot * dt;
      p.flip += p.vflip * dt;
      if (p.y > H + 30) {
        Object.assign(p, makePetal(false));
      }
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.scale(1, Math.max(0.28, Math.abs(Math.cos(p.flip))));
      ctx.fillStyle = p.hue;
      ctx.globalAlpha = p.alpha;
      ctx.beginPath();
      ctx.moveTo(0, -p.size);
      ctx.bezierCurveTo(p.size * 0.95, -p.size * 0.45, p.size * 0.85, p.size * 0.85, 0, p.size);
      ctx.bezierCurveTo(-p.size * 0.85, p.size * 0.85, -p.size * 0.95, -p.size * 0.45, 0, -p.size);
      ctx.fill();
      ctx.restore();
    }

    // 4. Wax seal crack spark burst
    if (sparks.length > 0) {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";
      for (let i = sparks.length - 1; i >= 0; i--) {
        const sp = sparks[i];
        sp.age += dt;
        if (sp.age >= sp.life) { sparks.splice(i, 1); continue; }
        sp.vy += 220 * dt;
        sp.x += sp.vx * dt;
        sp.y += sp.vy * dt;
        const fade = (1 - sp.age / sp.life) ** 1.5;
        ctx.fillStyle = `rgba(${sp.color}, ${(fade * 0.95).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, sp.size * (0.4 + 0.6 * fade), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    // 5. Stardust vortex morph (letter -> velvet rose)
    if (morphParticles.length > 0 && (state === "MORPHING" || stateTime < 1.2)) {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";
      let alive = 0;
      for (let i = 0; i < morphParticles.length; i++) {
        const mp = morphParticles[i];
        const localT = state === "MORPHING" ? stateTime : stateTime + 2.75;
        const u = Math.max(0, Math.min(1, (localT - mp.delay) / mp.dur));
        if (u < 1) alive++;

        // Ease in-out cubic
        const e = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
        const arc = Math.sin(e * Math.PI);
        const angle = mp.swirlAngle * arc;
        const cosA = Math.cos(angle);
        const sinA = Math.sin(angle);

        const bx = mp.sx + (mp.tx - mp.sx) * e;
        const by = mp.sy + (mp.ty - mp.sy) * e;
        const ox = (bx - mp.cx) * cosA - (by - mp.cy) * sinA + mp.cx;
        const oy = (bx - mp.cx) * sinA + (by - mp.cy) * cosA + mp.cy;
        const x = ox + Math.sin(angle * 1.3) * mp.swirlSpread * arc * 0.35;
        const y = oy - arc * 26;

        const r = Math.round(mp.sr + (mp.tr - mp.sr) * e);
        const g = Math.round(mp.sg + (mp.tg - mp.sg) * e);
        const b = Math.round(mp.sb + (mp.tb - mp.sb) * e);
        const fade = state === "BLOOMED"
          ? Math.max(0, 1 - stateTime / 1.15) * 0.55
          : (0.28 + 0.72 * Math.min(1, u * 4)) * (1 - 0.55 * Math.pow(Math.max(0, (u - 0.72) / 0.28), 1.4));

        if (fade > 0.02) {
          ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${fade.toFixed(3)})`;
          ctx.fillRect(x, y, mp.size, mp.size);
        }
        mp.px = x;
        mp.py = y;
      }
      ctx.restore();
      if (state === "BLOOMED" && stateTime >= 1.2 && alive === 0) {
        morphParticles = [];
      }
    }

    // 6. Ethereal bloom flash when rose fully opens
    if (bloomFlash > 0.01) {
      const box = getRoseScreenBox();
      const fx = box.left + box.width * 0.5;
      const fy = box.top + box.height * 0.32;
      const grad = ctx.createRadialGradient(fx, fy, 8, fx, fy, Math.max(box.width, box.height) * 0.58);
      grad.addColorStop(0, `rgba(255, 224, 180, ${(bloomFlash * 0.42).toFixed(3)})`);
      grad.addColorStop(0.45, `rgba(218, 42, 74, ${(bloomFlash * 0.26).toFixed(3)})`);
      grad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, W, H);
      bloomFlash = Math.max(0, bloomFlash - dt * 0.65);
    }

    // 7. Living diamond dewdrop glints on the bloomed velvet rose
    if (state === "BLOOMED") {
      const box = getRoseScreenBox();
      for (let i = 0; i < dewGlints.length; i++) {
        const dg = dewGlints[i];
        const peak = Math.pow(Math.max(0, Math.sin(t * dg.f + dg.p)), 6);
        if (peak > 0.08) {
          const gx = box.left + dg.nx * box.width;
          const gy = box.top + dg.ny * box.height;
          drawDiamond(gx, gy, 5 + peak * 9.5, peak * 0.92, "255, 240, 210");
        }
      }
    }

    requestAnimationFrame(tick);
  }

  resizeCanvas();
  requestAnimationFrame(tick);
})();
