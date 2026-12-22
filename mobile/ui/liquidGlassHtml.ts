import { buildOrbArtworkScript } from "./orbArtworkJs";

// Stage A (5-Wavelength WebGL Liquid Glass + 26 sanctuary bubbles + auth pills)
// + Stage B Phases 1-3 (Face ID Sanctuary Unlock -> 8-Orb Constellation ->
// Golden-Angle Vortex Ring -> Curved Arc Carousel handoff), ported edge-to-edge
// from solaceo_ai_liquid_glass_mental_health_companion.html.
export function buildLiquidGlassHtml(
  options: { dark?: boolean; startMode?: "login" | "companion" } = {}
): string {
  const dark = Boolean(options.dark);
  const startInCompanion = options.startMode === "companion";
  const bg = dark ? "#0B0C10" : "#F7F3EE";
  const outsideTitle = dark ? "#98928B" : "#A8A29B";
  const insideTitle = dark ? "#FAF7F3" : "#252320";
  const subColor = dark ? "#B8B2AA" : "#7C766F";
  const ringText = dark ? "#FAF7F3" : "#252320";
  const ringSub = dark ? "#B8B2AA" : "#7C766F";
  const pillGroupBg = dark ? "rgba(255,255,255,0.10)" : "rgba(255,255,255,0.84)";
  const pillGroupBorder = dark ? "rgba(255,255,255,0.18)" : "rgba(168,162,155,0.28)";
  const pillActiveBg = dark ? "#FAF7F3" : "#252320";
  const pillActiveInk = dark ? "#252320" : "#FAF7F3";
  const pillIdleInk = dark ? "#C8C1B9" : "#6E6861";

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
  <title>Solaceo — Empathetic Companion</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,300;0,6..72,400;1,6..72,300;1,6..72,400&display=swap" rel="stylesheet" />
  <style>
    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
      user-select: none;
      -webkit-user-select: none;
    }
    html, body {
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: ${bg};
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      overscroll-behavior: none;
      touch-action: none;
    }
    .viewport-screen {
      position: relative;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: ${bg};
    }
    .top-control-strip {
      position: absolute;
      top: calc(10px + env(safe-area-inset-top, 0px));
      left: 14px;
      right: 14px;
      z-index: 60;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      pointer-events: auto;
    }
    .glass-pill-group {
      display: inline-flex;
      align-items: center;
      padding: 3px;
      border-radius: 999px;
      background: ${pillGroupBg};
      border: 1px solid ${pillGroupBorder};
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      box-shadow: 0 4px 16px rgba(37, 35, 32, 0.05);
    }
    .mode-switch-btn {
      height: 26px;
      padding: 0 11px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 500;
      color: ${pillIdleInk};
      background: transparent;
      border: none;
      cursor: pointer;
      transition: all 0.22s ease;
    }
    .mode-switch-btn.active {
      background: ${pillActiveBg};
      color: ${pillActiveInk};
      box-shadow: 0 2px 8px rgba(37, 35, 32, 0.16);
    }
    .hud-action-btn {
      height: 32px;
      padding: 0 11px;
      border-radius: 999px;
      background: ${pillGroupBg};
      border: 1px solid ${pillGroupBorder};
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      color: ${dark ? "#FAF7F3" : "#4E4843"};
      font-size: 11.5px;
      font-weight: 500;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
      box-shadow: 0 4px 16px rgba(37, 35, 32, 0.05);
    }
    .hud-action-btn:active { transform: scale(0.95); }

    #preGlCanvas {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 10;
      touch-action: none;
      transition: opacity 0.45s cubic-bezier(0.22, 1, 0.36, 1);
    }
    #postCanvas {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 15;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.45s cubic-bezier(0.22, 1, 0.36, 1);
    }
    #postCanvas.active { opacity: 1; }

    #login-buttons {
      position: absolute;
      left: 24px;
      right: 24px;
      bottom: calc(24px + env(safe-area-inset-bottom, 16px));
      z-index: 45;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 11px;
      opacity: 0;
      transform: translateY(18px);
      pointer-events: none;
      transition: opacity 0.6s cubic-bezier(0.22, 1, 0.36, 1), transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
    }
    #login-buttons.visible {
      opacity: 1;
      transform: translateY(0);
      pointer-events: auto;
    }
    .login-pill {
      width: 100%;
      max-width: 344px;
      height: 52px;
      border-radius: 999px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      font-size: 15px;
      font-weight: 500;
      letter-spacing: -0.012em;
      cursor: pointer;
      touch-action: manipulation;
      transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .login-pill-google {
      background: #FFFFFF;
      color: #252320;
      border: 1px solid rgba(37, 35, 32, 0.08);
      box-shadow: 0 4px 18px rgba(37, 35, 32, 0.05);
    }
    .login-pill-apple {
      background: #1D1D1F;
      color: #FFFFFF;
      border: 1px solid rgba(255, 255, 255, 0.1);
      box-shadow: 0 6px 20px rgba(29, 29, 31, 0.18);
    }
    .login-pill:active { transform: scale(0.976); }
    .login-skip {
      margin-top: 2px;
      padding: 6px 12px;
      background: transparent;
      border: none;
      color: ${subColor};
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
    }

    .faceid-stage {
      position: absolute;
      top: 34%;
      left: 50%;
      transform: translate(-50%, -50%);
      z-index: 35;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
      pointer-events: none;
      opacity: 0;
      transition: opacity 0.4s ease, transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .faceid-stage.visible { opacity: 1; }
    .faceid-stage.dissolving {
      opacity: 0;
      transform: translate(-50%, -56%) scale(0.76);
    }
    .faceid-squircle {
      width: 66px;
      height: 66px;
      border-radius: 18px;
      background: rgba(28, 30, 34, 0.88);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      box-shadow: 0 18px 40px rgba(28, 30, 34, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.18);
      display: flex;
      align-items: center;
      justify-content: center;
      transition: transform 0.32s cubic-bezier(0.34, 1.56, 0.64, 1);
    }
    .faceid-squircle.pulse { transform: scale(1.08); }
    .faceid-caption {
      font-size: 13.5px;
      font-weight: 500;
      letter-spacing: -0.01em;
      color: ${dark ? "#B8C7DC" : "#46576B"};
      transition: color 0.3s ease;
    }

    .ring-editorial-copy {
      position: absolute;
      left: 26px;
      right: 26px;
      top: 56%;
      z-index: 28;
      text-align: center;
      pointer-events: none;
    }
    .ring-title-line {
      font-family: 'Newsreader', Georgia, serif;
      font-size: 27px;
      line-height: 1.22;
      font-weight: 300;
      color: ${ringText};
      opacity: 0;
      transform: translateY(12px);
      transition: opacity 0.6s cubic-bezier(0.22, 1, 0.36, 1), transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .ring-title-line.second { margin-top: 2px; font-style: italic; }
    .ring-sub-line {
      font-size: 13.5px;
      line-height: 1.5;
      color: ${ringSub};
      margin: 12px auto 0;
      max-width: 305px;
      opacity: 0;
      transform: translateY(12px);
      transition: opacity 0.6s cubic-bezier(0.22, 1, 0.36, 1), transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .ring-title-line.visible,
    .ring-sub-line.visible {
      opacity: 1;
      transform: translateY(0);
    }
  </style>
</head>
<body>
  <div class="viewport-screen" id="viewportScreen">
    <div class="top-control-strip">
      <button class="hud-action-btn" id="btnPause" type="button" style="visibility: hidden;">
        <span id="pausePlayIcon">
          <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor">
            <rect x="6" y="4" width="4" height="16" rx="1"/>
            <rect x="14" y="4" width="4" height="16" rx="1"/>
          </svg>
        </span>
        <span id="pausePlayLabel">Pause</span>
      </button>

      <div class="glass-pill-group" role="tablist" aria-label="Solaceo View Switcher">
        <button class="mode-switch-btn active" id="tabLoginView" type="button">Login View</button>
        <button class="mode-switch-btn" id="tabCompanion" type="button">Companion</button>
        <button class="mode-switch-btn" id="tabReplay" type="button">Replay</button>
      </div>

      <div style="width: 56px; pointer-events: none;"></div>
    </div>

    <canvas id="preGlCanvas"></canvas>

    <div id="login-buttons">
      <button class="login-pill login-pill-google" id="btnContinueGoogle" type="button">
        <svg width="18" height="18" viewBox="0 0 24 24">
          <path fill="#4285F4" d="M23.745 12.27c0-.79-.07-1.54-.19-2.27h-11.3v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/>
          <path fill="#34A853" d="M12.255 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96h-3.98v3.09C3.515 21.3 7.565 24 12.255 24z"/>
          <path fill="#FBBC05" d="M5.525 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62h-3.98a11.86 11.86 0 0 0 0 10.76l3.98-3.09z"/>
          <path fill="#EA4335" d="M12.255 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C18.205 1.19 15.495 0 12.255 0c-4.69 0-8.74 2.7-10.71 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"/>
        </svg>
        <span>Continue with Google</span>
      </button>

      <button class="login-pill login-pill-apple" id="btnContinueApple" type="button">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="#FFFFFF">
          <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09l.01-.01zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
        </svg>
        <span>Continue with Apple</span>
      </button>

      <button class="login-skip" id="btnSolaceoAccount" type="button">Use Solaceo account or research preview</button>
    </div>

    <canvas id="postCanvas"></canvas>

    <div class="faceid-stage" id="faceidStage">
      <div class="faceid-squircle" id="faceidSquircle">
        <svg width="56" height="56" viewBox="0 0 56 56">
          <circle id="faceidProgressRing" cx="28" cy="28" r="23" fill="none" stroke="#34C759" stroke-width="3"
                  stroke-linecap="round" stroke-dasharray="144.51" stroke-dashoffset="144.51" transform="rotate(-90 28 28)"/>
          <g id="faceidGlyph" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" fill="none">
            <path d="M18 14h-3a2 2 0 0 0-2 2v3"/>
            <path d="M38 14h3a2 2 0 0 1 2 2v3"/>
            <path d="M18 42h-3a2 2 0 0 1-2-2v-3"/>
            <path d="M38 42h3a2 2 0 0 0 2-2v-3"/>
            <line x1="22.5" y1="22.5" x2="22.5" y2="25.5"/>
            <line x1="33.5" y1="22.5" x2="33.5" y2="25.5"/>
            <path d="M28 22.5v5.5h-1.8"/>
            <path d="M22.5 32.5c1.5 1.8 3.4 2.6 5.5 2.6s4-.8 5.5-2.6"/>
          </g>
          <path id="faceidCheckmark" d="M19.5 28.5L25.2 34.2L37.0 22.0" fill="none" stroke="#34C759"
                stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="28" stroke-dashoffset="28"/>
        </svg>
      </div>
      <div class="faceid-caption" id="faceidCaption">Unlocking your private sanctuary...</div>
    </div>

    <div class="ring-editorial-copy">
      <div class="ring-title-line" id="ringTitleLine1">Every feeling holds a story.</div>
      <div class="ring-title-line second" id="ringTitleLine2">Every step has support.</div>
      <div class="ring-sub-line" id="ringSubLine">
        Private AI reflections &amp; anonymous peer circles, tailored to your pace.
      </div>
    </div>
  </div>

  <script>
    (function () {
      'use strict';

      var viewportScreen = document.getElementById('viewportScreen');
      var preGlCanvas = document.getElementById('preGlCanvas');
      var postCanvas = document.getElementById('postCanvas');
      var loginButtons = document.getElementById('login-buttons');
      var btnContinueGoogle = document.getElementById('btnContinueGoogle');
      var btnContinueApple = document.getElementById('btnContinueApple');
      var btnSolaceoAccount = document.getElementById('btnSolaceoAccount');
      var tabLoginView = document.getElementById('tabLoginView');
      var tabCompanion = document.getElementById('tabCompanion');
      var tabReplay = document.getElementById('tabReplay');
      var btnPause = document.getElementById('btnPause');
      var pausePlayIcon = document.getElementById('pausePlayIcon');
      var pausePlayLabel = document.getElementById('pausePlayLabel');
      var faceidStage = document.getElementById('faceidStage');
      var faceidSquircle = document.getElementById('faceidSquircle');
      var faceidProgressRing = document.getElementById('faceidProgressRing');
      var faceidGlyph = document.getElementById('faceidGlyph');
      var faceidCheckmark = document.getElementById('faceidCheckmark');
      var faceidCaption = document.getElementById('faceidCaption');
      var ringTitleLine1 = document.getElementById('ringTitleLine1');
      var ringTitleLine2 = document.getElementById('ringTitleLine2');
      var ringSubLine = document.getElementById('ringSubLine');

      ${buildOrbArtworkScript()}

      function emit(payload) {
        try {
          if (window.ReactNativeWebView && window.ReactNativeWebView.postMessage) {
            window.ReactNativeWebView.postMessage(JSON.stringify(payload));
          } else if (window.parent && window.parent !== window) {
            window.parent.postMessage(payload, '*');
          }
        } catch (e) {}
      }

      var W = 393;
      var H = 852;
      var DPR = 2;
      var currentStage = '${startInCompanion ? "post" : "pre"}';
      var selectedProvider = 'solaceo';

      function smoothstep(a, b, x) {
        var t = Math.max(0, Math.min(1, (x - a) / (b - a)));
        return t * t * (3 - 2 * t);
      }

      // --- PART 1: BEFORE-LOGIN 5-WAVELENGTH WEBGL LIQUID GLASS ---
      var sceneCanvas = document.createElement('canvas');
      var sceneCtx = sceneCanvas.getContext('2d', { alpha: false });
      var refractCanvas = document.createElement('canvas');
      var refractCtx = refractCanvas.getContext('2d', { alpha: false });

      var preTimeline = 0;
      var userDraggedLens = false;
      var bubblesSpawned = false;
      var preTextAlpha = { outsideTitle: 0, subtitle: 0, insideTitle: 1 };
      var lens = { x: 190, y: 800, vx: 0, vy: 0, tx: 190, ty: 400, r: 124, vr: 0, tr: 124, stretch: 1.0, tiltX: 0, tiltY: 0, dragging: false };

      var BUBBLE_PALETTE = [
        { emoji: '🌿', c1: '#D6FFE8', c2: '#76E8AC', c3: '#26B56D', r: 28 },
        { emoji: '🌸', c1: '#FFE0EE', c2: '#FF9AC6', c3: '#E85A97', r: 30 },
        { emoji: '🫧', c1: '#E6F9FF', c2: '#99E3FF', c3: '#45B2E8', r: 31 },
        { emoji: '☀️', c1: '#FFF5D1', c2: '#FFD066', c3: '#EB961E', r: 27 },
        { emoji: '☁️', c1: '#E0F4FF', c2: '#82D0FF', c3: '#389AE8', r: 25 },
        { emoji: '🤍', c1: '#FAF7F3', c2: '#E5DDD3', c3: '#BFB3A6', r: 26 },
        { emoji: '🌙', c1: '#E6DEFF', c2: '#A68EFF', c3: '#6B4CE0', r: 28 },
        { emoji: '✨', c1: '#FFF5D6', c2: '#FFD269', c3: '#EB9B23', r: 22 },
        { emoji: '🦋', c1: '#DCF6FF', c2: '#75D6FF', c3: '#269EE0', r: 26 },
        { emoji: '🍵', c1: '#E2FFE0', c2: '#8CE884', c3: '#42B53A', r: 25 },
        { emoji: '🍑', c1: '#FFE6D6', c2: '#FFB38E', c3: '#F27C52', r: 27 },
        { emoji: '🕊️', c1: '#F7F5FF', c2: '#DFD9F2', c3: '#B3A8D6', r: 22 },
        { emoji: '🌊', c1: '#D4FAFF', c2: '#66E0F5', c3: '#1EA3C7', r: 27 },
        { emoji: '💛', c1: '#FFF8CC', c2: '#FFE047', c3: '#F0A818', r: 24 },
        { emoji: '🌷', c1: '#FFE3EE', c2: '#FF9EC4', c3: '#E65C92', r: 25 },
        { emoji: '🧠', c1: '#F7E0FF', c2: '#D48EFF', c3: '#9A4CE0', r: 28 },
        { emoji: '🍯', c1: '#FFF2D1', c2: '#FFD073', c3: '#E69926', r: 22 },
        { emoji: '💎', c1: '#D9EEFF', c2: '#7EC4FF', c3: '#3286E8', r: 21 },
        { emoji: '🌱', c1: '#D2FFE6', c2: '#64E8A2', c3: '#1FB86A', r: 26 },
        { emoji: '🪐', c1: '#EAE0FF', c2: '#B596FF', c3: '#7C57E0', r: 25 },
        { emoji: '🍋', c1: '#FFFBE0', c2: '#FFE766', c3: '#EDB61C', r: 27 },
        { emoji: '🍀', c1: '#D6FFE3', c2: '#6EE896', c3: '#28B85A', r: 23 },
        { emoji: '🕯️', c1: '#FFE9D6', c2: '#FFBA85', c3: '#E8823A', r: 24 },
        { emoji: '💫', c1: '#FFF7D6', c2: '#FFDB70', c3: '#EBA326', r: 24 },
        { emoji: '🌻', c1: '#FFF4C2', c2: '#FFCC4D', c3: '#ED8E18', r: 26 },
        { emoji: '🫶', c1: '#FFE2D9', c2: '#FF987A', c3: '#E85B38', r: 28 }
      ];

      var bubbleSprites = [];
      var activeBubbles = [];

      function createBubbleSprite(spec) {
        var size = Math.ceil((spec.r * 2 + 16) * 2);
        var c = document.createElement('canvas');
        c.width = size;
        c.height = size;
        var ctx = c.getContext('2d');
        var cx = size * 0.5;
        var cy = size * 0.5;
        var r = spec.r * 2;

        ctx.save();
        ctx.beginPath();
        ctx.arc(cx, cy + r * 0.14, r * 0.96, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(130, 118, 108, 0.14)';
        ctx.filter = 'blur(4px)';
        ctx.fill();
        ctx.restore();

        var grad = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.34, r * 0.08, cx, cy, r);
        grad.addColorStop(0, spec.c1);
        grad.addColorStop(0.55, spec.c2);
        grad.addColorStop(0.92, spec.c3);
        grad.addColorStop(1, spec.c2);
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fillStyle = grad;
        ctx.fill();

        var rim = ctx.createRadialGradient(cx, cy + r * 0.45, r * 0.1, cx, cy, r);
        rim.addColorStop(0, 'rgba(255,255,255,0)');
        rim.addColorStop(0.72, 'rgba(255,255,255,0)');
        rim.addColorStop(1, 'rgba(255,255,255,0.58)');
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fillStyle = rim;
        ctx.fill();

        ctx.font = Math.round(r * 0.92) + 'px "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(spec.emoji, cx, cy + r * 0.06);

        ctx.save();
        ctx.beginPath();
        ctx.ellipse(cx - r * 0.30, cy - r * 0.36, r * 0.36, r * 0.20, -Math.PI * 0.24, 0, Math.PI * 2);
        var specGrad = ctx.createLinearGradient(cx - r * 0.5, cy - r * 0.6, cx, cy);
        specGrad.addColorStop(0, 'rgba(255, 255, 255, 0.86)');
        specGrad.addColorStop(1, 'rgba(255, 255, 255, 0.12)');
        ctx.fillStyle = specGrad;
        ctx.fill();

        ctx.beginPath();
        ctx.arc(cx, cy, r - 1, 0, Math.PI * 2);
        ctx.lineWidth = 2;
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)';
        ctx.stroke();
        ctx.restore();
        return c;
      }

      function spawn26Bubbles() {
        activeBubbles = [];
        bubblesSpawned = true;
        var originX = W * 0.5;
        var originY = H * 0.40;
        for (var i = 0; i < BUBBLE_PALETTE.length; i++) {
          var spec = BUBBLE_PALETTE[i];
          var wave = Math.floor(i / 5);
          var delay = wave * 0.24 + (i % 5) * 0.05;
          var angle = -Math.PI * 0.5 + (Math.random() - 0.5) * 1.45;
          var speed = 3.4 + Math.random() * 4.0;
          activeBubbles.push({
            spriteIdx: i,
            r: spec.r,
            x: originX + (Math.random() - 0.5) * 18,
            y: originY + (Math.random() - 0.5) * 14,
            vx: Math.cos(angle) * speed,
            vy: Math.sin(angle) * speed - 2.2,
            scale: 0.01,
            vScale: 0,
            delay: delay,
            age: 0,
            tx: 28 + Math.random() * (W - 56),
            ty: 92 + Math.random() * (H * 0.22),
            phase: Math.random() * Math.PI * 2,
            bobSpeed: 0.85 + Math.random() * 0.85
          });
        }
      }

      var gl = null, glProg = null, texBg = null, texRefract = null, uPre = {}, preGlReady = false;
      var PRE_VERT = 'attribute vec2 a_pos; varying vec2 v_uv; void main(){ v_uv=a_pos*0.5+0.5; v_uv.y=1.0-v_uv.y; gl_Position=vec4(a_pos,0.0,1.0); }';
      var PRE_FRAG = [
        'precision highp float;',
        'uniform sampler2D u_bgTex;',
        'uniform sampler2D u_refractTex;',
        'uniform vec2 u_res;',
        'uniform vec2 u_lensCenter;',
        'uniform float u_lensRadius;',
        'uniform float u_lensStretch;',
        'uniform vec2 u_tilt;',
        'varying vec2 v_uv;',
        'vec3 sample5Wavelength(sampler2D tex, vec2 pixel, vec2 dir, float baseOffset, float dispersion, vec2 res) {',
        '  vec2 uvR = clamp((pixel - dir * baseOffset * (1.0 + dispersion * 1.65)) / res, 0.002, 0.998);',
        '  vec2 uvY = clamp((pixel - dir * baseOffset * (1.0 + dispersion * 0.82)) / res, 0.002, 0.998);',
        '  vec2 uvG = clamp((pixel - dir * baseOffset) / res, 0.002, 0.998);',
        '  vec2 uvC = clamp((pixel - dir * baseOffset * (1.0 - dispersion * 0.85)) / res, 0.002, 0.998);',
        '  vec2 uvB = clamp((pixel - dir * baseOffset * (1.0 - dispersion * 1.72)) / res, 0.002, 0.998);',
        '  vec3 r1 = texture2D(tex, uvR).rgb;',
        '  vec3 y  = texture2D(tex, uvY).rgb;',
        '  vec3 g  = texture2D(tex, uvG).rgb;',
        '  vec3 c  = texture2D(tex, uvC).rgb;',
        '  vec3 b1 = texture2D(tex, uvB).rgb;',
        '  return vec3(r1.r * 0.62 + y.r * 0.38, y.g * 0.24 + g.g * 0.52 + c.g * 0.24, c.b * 0.38 + b1.b * 0.62);',
        '}',
        'void main() {',
        '  vec2 pixel = v_uv * u_res;',
        '  vec3 color = texture2D(u_bgTex, v_uv).rgb;',
        '  if (u_lensRadius > 2.0) {',
        '    vec2 delta = pixel - u_lensCenter;',
        '    delta.x /= max(0.85, u_lensStretch);',
        '    float dist = length(delta);',
        '    float r = dist / u_lensRadius;',
        '    vec2 sDelta = pixel - (u_lensCenter + vec2(0.0, u_lensRadius * 0.08));',
        '    float sr = length(sDelta) / u_lensRadius;',
        '    float outerShadow = smoothstep(1.20, 0.98, sr) * smoothstep(0.95, 1.02, r);',
        '    color = mix(color, color * vec3(0.92, 0.90, 0.88), outerShadow * 0.44);',
        '    if (r < 1.02) {',
        '      float rc = min(r, 0.999);',
        '      vec2 dir = dist > 0.0001 ? (delta / dist) : vec2(0.0);',
        '      float z = sqrt(max(0.0, 1.0 - rc * rc));',
        '      float baseOffset = u_lensRadius * (pow(rc, 1.35) * 0.44 + pow(rc, 4.0) * 0.58);',
        '      vec2 tiltShift = u_tilt * (1.0 - rc * rc) * 14.0;',
        '      float dispersion = mix(0.014, 0.098, pow(rc, 2.15)) * clamp(u_lensRadius / 80.0, 0.45, 1.35);',
        '      vec3 refracted = sample5Wavelength(u_refractTex, pixel + tiltShift, dir, baseOffset, dispersion, u_res);',
        '      float rimRing = smoothstep(0.68, 0.99, rc);',
        '      float ang = atan(dir.y, dir.x);',
        '      vec3 prism = 0.5 + 0.5 * cos(ang * 2.0 + vec3(0.0, 2.1, 4.2));',
        '      refracted = mix(refracted, refracted * (0.90 + 0.28 * prism), rimRing * 0.36);',
        '      vec2 pNorm = delta / u_lensRadius;',
        '      float specDot = smoothstep(0.28, 0.02, length(pNorm - vec2(-0.34, -0.36))) * 0.54;',
        '      float topCrescent = smoothstep(0.74, 0.96, rc) * smoothstep(0.25, 0.92, dot(dir, normalize(vec2(-0.42, -0.90)))) * 0.66;',
        '      float botCaustic = smoothstep(0.72, 0.95, rc) * smoothstep(0.30, 0.95, dot(dir, normalize(vec2(0.45, 0.88)))) * 0.28;',
        '      float fresnel = pow(1.0 - z, 3.2) * 0.58;',
        '      vec3 glass = refracted + vec3(1.0, 0.995, 0.985) * (fresnel + specDot + topCrescent + botCaustic);',
        '      float edgeMask = 1.0 - smoothstep(0.98, 1.015, r);',
        '      color = mix(color, glass, edgeMask);',
        '    }',
        '  }',
        '  gl_FragColor = vec4(color, 1.0);',
        '}'
      ].join('\\n');

      function initPreWebGL() {
        try {
          gl = preGlCanvas.getContext('webgl', { antialias: true, alpha: false });
          if (!gl) return;
          var vs = gl.createShader(gl.VERTEX_SHADER);
          gl.shaderSource(vs, PRE_VERT); gl.compileShader(vs);
          var fs = gl.createShader(gl.FRAGMENT_SHADER);
          gl.shaderSource(fs, PRE_FRAG); gl.compileShader(fs);
          glProg = gl.createProgram();
          gl.attachShader(glProg, vs); gl.attachShader(glProg, fs);
          gl.linkProgram(glProg); gl.useProgram(glProg);

          var vbo = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
          var aPos = gl.getAttribLocation(glProg, 'a_pos');
          gl.enableVertexAttribArray(aPos);
          gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

          uPre = {
            bgTex: gl.getUniformLocation(glProg, 'u_bgTex'),
            refractTex: gl.getUniformLocation(glProg, 'u_refractTex'),
            res: gl.getUniformLocation(glProg, 'u_res'),
            lensCenter: gl.getUniformLocation(glProg, 'u_lensCenter'),
            lensRadius: gl.getUniformLocation(glProg, 'u_lensRadius'),
            lensStretch: gl.getUniformLocation(glProg, 'u_lensStretch'),
            tilt: gl.getUniformLocation(glProg, 'u_tilt')
          };
          function makeTex() {
            var t = gl.createTexture();
            gl.bindTexture(gl.TEXTURE_2D, t);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
            return t;
          }
          texBg = makeTex(); texRefract = makeTex();
          preGlReady = true;
        } catch (err) {}
      }

      function drawPre2DBuffer(ctx, isRefractBuffer) {
        ctx.save();
        ctx.scale(DPR, DPR);
        ctx.fillStyle = '${bg}';
        ctx.fillRect(0, 0, W, H);

        var titleAlpha = isRefractBuffer ? preTextAlpha.insideTitle : preTextAlpha.outsideTitle;
        if (titleAlpha > 0.005) {
          ctx.save();
          ctx.globalAlpha = titleAlpha;
          ctx.fillStyle = isRefractBuffer ? '${insideTitle}' : '${outsideTitle}';
          ctx.textBaseline = 'middle';
          var titleY = H * 0.475;
          var fontSize = Math.max(36, Math.min(W * 0.105, 46));
          var p1 = 'Meet ', p2 = 'Solaceo.';
          ctx.font = '300 ' + fontSize + 'px "Newsreader", Georgia, serif';
          var w1 = ctx.measureText(p1).width;
          ctx.font = 'italic 400 ' + fontSize + 'px "Newsreader", Georgia, serif';
          var w2 = ctx.measureText(p2).width;
          var startX = (W - (w1 + w2)) * 0.5;
          ctx.textAlign = 'left';
          ctx.font = '300 ' + fontSize + 'px "Newsreader", Georgia, serif';
          ctx.fillText(p1, startX, titleY);
          ctx.font = 'italic 400 ' + fontSize + 'px "Newsreader", Georgia, serif';
          ctx.fillText(p2, startX + w1, titleY);
          ctx.restore();
        }

        if (preTextAlpha.subtitle > 0.005) {
          ctx.save();
          ctx.globalAlpha = preTextAlpha.subtitle;
          ctx.fillStyle = isRefractBuffer ? '${insideTitle}' : '${subColor}';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.font = '300 16.5px "Newsreader", Georgia, serif';
          ctx.fillText('Your empathetic AI companion & peer sanctuary.', W * 0.5, H * 0.475 + 44);
          ctx.restore();
        }

        for (var i = 0; i < activeBubbles.length; i++) {
          var b = activeBubbles[i];
          if (b.scale <= 0.02) continue;
          var sprite = bubbleSprites[b.spriteIdx];
          var drawSize = (b.r * 2 + 16) * b.scale;
          ctx.drawImage(sprite, b.x - drawSize * 0.5, b.y - drawSize * 0.5, drawSize, drawSize);
        }
        ctx.restore();
      }

      function updateStageA(dt, now) {
        var cdt = Math.min(dt, 0.033);
        var timeSec = now * 0.001;
        preTimeline += cdt;

        if (!userDraggedLens) {
          var t = preTimeline;
          if (t < 0.65) {
            var p = smoothstep(0.0, 0.65, t);
            lens.tx = W * 0.46; lens.ty = H * (0.98 - 0.505 * p); lens.tr = 124;
          } else if (t < 1.55) {
            var p2 = smoothstep(0.65, 1.55, t);
            lens.tx = W * (0.46 + 0.16 * p2); lens.ty = H * (0.475 + 0.014 * Math.sin(p2 * Math.PI)); lens.tr = 124 - 40 * p2;
          } else if (t < 2.60) {
            var p3 = smoothstep(1.55, 2.60, t);
            lens.tx = W * (0.62 - 0.24 * p3); lens.ty = H * (0.475 - 0.01 * Math.sin(p3 * Math.PI)); lens.tr = 84 + 28 * p3;
          } else if (t < 3.65) {
            var p4 = smoothstep(2.60, 3.65, t);
            lens.tx = W * (0.38 + 0.12 * p4); lens.ty = H * (0.475 - 0.095 * p4); lens.tr = 112 - 81 * p4;
          } else {
            lens.tx = W * 0.5; lens.ty = H * 0.38; lens.tr = 31;
          }
        }

        preTextAlpha.outsideTitle = smoothstep(3.7, 4.35, preTimeline);
        preTextAlpha.subtitle = smoothstep(4.05, 4.65, preTimeline);

        if (preTimeline >= 4.2 && !loginButtons.classList.contains('visible')) {
          loginButtons.classList.add('visible');
        }
        if (preTimeline >= 4.3 && !bubblesSpawned) {
          spawn26Bubbles();
          emit({ type: 'haptic', style: 'light' });
        }

        var stiff = lens.dragging ? 240 : 130;
        var damp = lens.dragging ? 21 : 16;
        lens.vx += ((lens.tx - lens.x) * stiff - lens.vx * damp) * cdt;
        lens.vy += ((lens.ty - lens.y) * stiff - lens.vy * damp) * cdt;
        lens.x += lens.vx * cdt; lens.y += lens.vy * cdt;
        lens.vr += ((lens.tr - lens.r) * 145 - lens.vr * 16) * cdt;
        lens.r = Math.max(4, lens.r + lens.vr * cdt);

        var speed = Math.hypot(lens.vx, lens.vy);
        lens.stretch = 1.0 + Math.min(0.14, speed * 0.00018);
        lens.tiltX = Math.max(-1, Math.min(1, lens.vx * 0.0012));
        lens.tiltY = Math.max(-1, Math.min(1, lens.vy * 0.0012));

        var maxBubbleY = H * 0.35;
        for (var i = 0; i < activeBubbles.length; i++) {
          var b = activeBubbles[i];
          b.age += cdt;
          if (b.age < b.delay) continue;
          b.vScale += ((1.0 - b.scale) * 195 - b.vScale * 14) * cdt;
          b.scale = Math.max(0.01, b.scale + b.vScale * cdt);
          var driftX = Math.cos(timeSec * b.bobSpeed * 0.72 + b.phase) * 4.2;
          var driftY = Math.sin(timeSec * b.bobSpeed + b.phase) * 5.0;
          b.vx += ((b.tx + driftX) - b.x) * 1.65 * cdt;
          b.vy += ((b.ty + driftY) - b.y) * 2.35 * cdt;
          if (lens.r > 24) {
            var dx = b.x - lens.x, dy = b.y - lens.y;
            var dist = Math.hypot(dx, dy);
            var minD = b.r + lens.r * 0.92;
            if (dist < minD && dist > 0.01) {
              var push = ((minD - dist) / minD) * (lens.dragging ? 28 : 9);
              b.vx += (dx / dist) * push * cdt * 60;
              b.vy += (dy / dist) * push * cdt * 60;
            }
          }
          b.vx *= 0.90; b.vy *= 0.90;
          b.x += b.vx; b.y += b.vy;
          var padX = b.r + 8;
          if (b.x < padX) { b.x = padX; b.vx *= -0.5; }
          if (b.x > W - padX) { b.x = W - padX; b.vx *= -0.5; }
          if (b.y < 84 + b.r * 0.5) { b.y = 84 + b.r * 0.5; b.vy *= -0.5; }
          if (b.y > maxBubbleY) { b.y = maxBubbleY; b.vy *= -0.45; }
        }

        for (var i = 0; i < activeBubbles.length; i++) {
          var a = activeBubbles[i];
          if (a.scale < 0.35) continue;
          for (var j = i + 1; j < activeBubbles.length; j++) {
            var c = activeBubbles[j];
            if (c.scale < 0.35) continue;
            var dx2 = c.x - a.x, dy2 = c.y - a.y;
            var dist2 = Math.hypot(dx2, dy2);
            var minDist = a.r + c.r + 2;
            if (dist2 < minDist && dist2 > 0.01) {
              var ov = (minDist - dist2) * 0.38;
              var nx = dx2 / dist2, ny = dy2 / dist2;
              a.x -= nx * ov; a.y -= ny * ov;
              c.x += nx * ov; c.y += ny * ov;
            }
          }
        }
      }

      function renderStageA() {
        drawPre2DBuffer(sceneCtx, false);
        drawPre2DBuffer(refractCtx, true);
        if (preGlReady && gl) {
          gl.activeTexture(gl.TEXTURE0);
          gl.bindTexture(gl.TEXTURE_2D, texBg);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, sceneCanvas);
          gl.uniform1i(uPre.bgTex, 0);
          gl.activeTexture(gl.TEXTURE1);
          gl.bindTexture(gl.TEXTURE_2D, texRefract);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, refractCanvas);
          gl.uniform1i(uPre.refractTex, 1);
          gl.uniform2f(uPre.res, preGlCanvas.width, preGlCanvas.height);
          gl.uniform2f(uPre.lensCenter, lens.x * DPR, lens.y * DPR);
          gl.uniform1f(uPre.lensRadius, lens.r * DPR);
          gl.uniform1f(uPre.lensStretch, lens.stretch);
          gl.uniform2f(uPre.tilt, lens.tiltX, lens.tiltY);
          gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        }
      }

      // --- PART 2: AFTER-LOGIN SANCTUARY UNLOCK -> 8-ORB CONSTELLATION -> VORTEX -> ARC HANDOFF ---
      var postCtx = postCanvas.getContext('2d', { alpha: false });
      var orbArtworkCanvases = [];
      var postTimeline = 0;
      var postPaused = false;
      var faceIdCompleted = false;
      var enterEmitted = false;
      var postOrbStates = COMPANION_ORBS.map(function () {
        return { x: 0, y: 0, r: 42, alpha: 0, labelAlpha: 0 };
      });

      function updateModeSwitcherUI() {
        if (currentStage === 'pre') {
          tabLoginView.classList.add('active');
          tabCompanion.classList.remove('active');
          btnPause.style.visibility = 'hidden';
        } else {
          tabLoginView.classList.remove('active');
          tabCompanion.classList.add('active');
          btnPause.style.visibility = 'visible';
        }
      }

      function updatePausePlayUI() {
        if (postPaused) {
          pausePlayLabel.textContent = 'Play';
          pausePlayIcon.innerHTML = '<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>';
        } else {
          pausePlayLabel.textContent = 'Pause';
          pausePlayIcon.innerHTML = '<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>';
        }
      }

      function startAfterLoginSequence(provider) {
        if (provider) selectedProvider = provider;
        currentStage = 'post';
        postTimeline = 0;
        postPaused = false;
        faceIdCompleted = false;
        enterEmitted = false;
        updateModeSwitcherUI();
        updatePausePlayUI();

        loginButtons.classList.remove('visible');
        preGlCanvas.style.opacity = '0';
        preGlCanvas.style.pointerEvents = 'none';
        postCanvas.classList.add('active');

        faceidStage.classList.remove('dissolving');
        faceidStage.classList.add('visible');
        faceidSquircle.classList.remove('pulse');
        faceidProgressRing.style.strokeDashoffset = '144.51';
        faceidGlyph.style.opacity = '1';
        faceidCheckmark.style.strokeDashoffset = '28';
        faceidCaption.textContent = 'Unlocking your private sanctuary...';
        faceidCaption.style.color = '${dark ? "#B8C7DC" : "#46576B"}';

        ringTitleLine1.classList.remove('visible');
        ringTitleLine2.classList.remove('visible');
        ringSubLine.classList.remove('visible');
      }

      function startBeforeLoginSequence() {
        currentStage = 'pre';
        preTimeline = 0;
        userDraggedLens = false;
        bubblesSpawned = false;
        activeBubbles = [];
        enterEmitted = false;
        preTextAlpha.outsideTitle = 0;
        preTextAlpha.subtitle = 0;
        preTextAlpha.insideTitle = 1;

        lens.x = W * 0.46; lens.y = H * 0.98; lens.vx = 0; lens.vy = 0;
        lens.tx = lens.x; lens.ty = lens.y; lens.r = 124; lens.tr = 124; lens.dragging = false;

        updateModeSwitcherUI();
        postCanvas.classList.remove('active');
        faceidStage.classList.remove('visible', 'dissolving');
        ringTitleLine1.classList.remove('visible');
        ringTitleLine2.classList.remove('visible');
        ringSubLine.classList.remove('visible');
        loginButtons.classList.remove('visible');
        preGlCanvas.style.opacity = '1';
        preGlCanvas.style.pointerEvents = 'auto';
      }

      function updateStageB(dt) {
        var cdt = Math.min(dt, 0.033);
        if (!postPaused) postTimeline += cdt;

        if (postTimeline < 1.8) {
          var ringP = smoothstep(0.22, 0.95, postTimeline);
          faceidProgressRing.style.strokeDashoffset = String(144.51 * (1 - ringP));
          if (postTimeline >= 0.92) {
            var checkP = smoothstep(0.92, 1.22, postTimeline);
            faceidGlyph.style.opacity = String(Math.max(0, 1 - checkP * 1.4));
            faceidCheckmark.style.strokeDashoffset = String(28 * (1 - checkP));
            if (!faceIdCompleted) {
              faceIdCompleted = true;
              faceidSquircle.classList.add('pulse');
              faceidCaption.textContent = 'Safe space verified';
              faceidCaption.style.color = '#248A3D';
              emit({ type: 'haptic', style: 'success' });
              setTimeout(function () { faceidSquircle.classList.remove('pulse'); }, 300);
            }
          }
          if (postTimeline >= 1.48) faceidStage.classList.add('dissolving');
        } else {
          faceidStage.classList.remove('visible');
        }

        if (postTimeline >= 4.95 && postTimeline < 6.05) {
          ringTitleLine1.classList.add('visible');
          if (postTimeline >= 5.18) ringTitleLine2.classList.add('visible');
          if (postTimeline >= 5.38) ringSubLine.classList.add('visible');
        } else {
          ringTitleLine1.classList.remove('visible');
          ringTitleLine2.classList.remove('visible');
          ringSubLine.classList.remove('visible');
        }

        var cx = W * 0.5;
        var ringCy = H * 0.34;
        var ringRadius = Math.min(W * 0.31, 124);
        var constOrbR = 42;

        for (var i = 0; i < 8; i++) {
          var orb = COMPANION_ORBS[i];
          var st = postOrbStates[i];
          var constX = W * orb.colX;
          var constY = H * orb.colY;
          var angle = -Math.PI * 0.75 + (i / 8) * Math.PI * 2;
          var ringX = cx + Math.cos(angle) * ringRadius;
          var ringY = ringCy + Math.sin(angle) * ringRadius;

          if (postTimeline < 1.75) {
            st.alpha = 0; st.labelAlpha = 0; st.x = cx; st.y = H * 0.34; st.r = constOrbR * 0.35;
          } else if (postTimeline < 4.3) {
            var stagger = 1.78 + i * 0.11;
            var p = smoothstep(stagger, stagger + 0.48, postTimeline);
            var bounce = p < 1 ? Math.sin(p * Math.PI) * 0.08 : 0;
            var floatY = Math.sin(postTimeline * 1.9 + i * 1.15) * 4.0 * p;
            var floatX = Math.cos(postTimeline * 1.4 + i * 0.9) * 2.2 * p;
            st.alpha = p;
            st.labelAlpha = smoothstep(stagger + 0.2, stagger + 0.56, postTimeline);
            st.x = cx + (constX - cx) * p + floatX;
            st.y = H * 0.34 + (constY - H * 0.34) * p + floatY;
            st.r = constOrbR * (0.42 + 0.58 * p + bounce);
          } else if (postTimeline < 6.2) {
            st.labelAlpha = Math.max(0, 1 - smoothstep(4.3, 4.55, postTimeline));
            st.alpha = 1;
            if (postTimeline < 5.05) {
              var pv = smoothstep(4.3, 5.05, postTimeline);
              var spin = pv * Math.PI * 1.45;
              var dx = constX - cx, dy = constY - ringCy;
              var shrink = 1 - pv * 0.88;
              st.x = cx + (dx * Math.cos(spin) - dy * Math.sin(spin)) * shrink;
              st.y = ringCy + (dx * Math.sin(spin) + dy * Math.cos(spin)) * shrink;
              st.r = constOrbR * (1 - pv * 0.42);
            } else {
              var pr = smoothstep(5.05, 5.65, postTimeline);
              var spin2 = (1 - pr) * -Math.PI * 0.65;
              var dx2 = ringX - cx, dy2 = ringY - ringCy;
              st.x = cx + (dx2 * Math.cos(spin2) - dy2 * Math.sin(spin2)) * pr;
              st.y = ringCy + (dx2 * Math.sin(spin2) + dy2 * Math.cos(spin2)) * pr;
              st.r = 29 * (0.55 + 0.45 * pr);
            }
          } else {
            var blend = smoothstep(6.2, 6.72, postTimeline);
            var arcPos = 1.0;
            var diff = (i - arcPos) % 8;
            if (diff > 4) diff -= 8;
            if (diff < -4) diff += 8;
            var arcX = cx + diff * (W * 0.31);
            var arcY = 148 + Math.pow(diff, 2) * 11;
            var focus = Math.max(0, 1 - Math.abs(diff));
            var arcR = 40 * (0.74 + Math.pow(focus, 1.55) * 0.42);
            var arcAlpha = Math.abs(diff) > 2.35 ? 0 : (1 - smoothstep(1.5, 2.35, Math.abs(diff)) * 0.52);
            st.x = ringX + (arcX - ringX) * blend;
            st.y = ringY + (arcY - ringY) * blend;
            st.r = 29 + (arcR - 29) * blend;
            st.alpha = (1 - blend) + arcAlpha * blend;
            st.labelAlpha = 0;
          }
        }

        if (postTimeline >= 6.72 && !enterEmitted) {
          enterEmitted = true;
          emit({ type: 'enter', provider: selectedProvider });
        }
      }

      function renderStageB() {
        var ctx = postCtx;
        ctx.save();
        ctx.scale(DPR, DPR);
        ctx.fillStyle = '${bg}';
        ctx.fillRect(0, 0, W, H);

        var auraAlpha = 1 - smoothstep(1.45, 2.15, postTimeline);
        if (auraAlpha > 0.005) {
          ctx.save();
          ctx.globalAlpha = auraAlpha;
          var pulse = 1 + Math.sin(postTimeline * 3.2) * 0.035;
          var skyAura = ctx.createRadialGradient(W * 0.5, H * 0.34, 8, W * 0.5, H * 0.34, H * 0.62 * pulse);
          skyAura.addColorStop(0.0, '#5CA4FF');
          skyAura.addColorStop(0.36, '#8BC2FF');
          skyAura.addColorStop(0.64, '#CDE5FF');
          skyAura.addColorStop(0.92, '${bg}');
          skyAura.addColorStop(1.0, '${bg}');
          ctx.fillStyle = skyAura;
          ctx.fillRect(0, 0, W, H);
          ctx.restore();
        }

        var drawOrder = [0, 1, 2, 3, 4, 5, 6, 7].sort(function (a, b) {
          return postOrbStates[a].r - postOrbStates[b].r;
        });

        for (var k = 0; k < drawOrder.length; k++) {
          var i = drawOrder[k];
          var orb = COMPANION_ORBS[i];
          var st = postOrbStates[i];
          if (st.alpha <= 0.01) continue;

          ctx.save();
          ctx.globalAlpha = st.alpha;
          var ar = orb.auraRGB[0], ag = orb.auraRGB[1], ab = orb.auraRGB[2];
          var auraR = st.r * 1.75;
          var aura = ctx.createRadialGradient(st.x, st.y + st.r * 0.12, st.r * 0.32, st.x, st.y + st.r * 0.12, auraR);
          aura.addColorStop(0, 'rgba(' + ar + ', ' + ag + ', ' + ab + ', 0.34)');
          aura.addColorStop(0.55, 'rgba(' + ar + ', ' + ag + ', ' + ab + ', 0.11)');
          aura.addColorStop(1, 'rgba(' + ar + ', ' + ag + ', ' + ab + ', 0)');
          ctx.fillStyle = aura;
          ctx.beginPath();
          ctx.arc(st.x, st.y + st.r * 0.12, auraR, 0, Math.PI * 2);
          ctx.fill();

          var art = orbArtworkCanvases[i];
          var d = st.r * 2;
          ctx.drawImage(art, st.x - st.r, st.y - st.r, d, d);

          if (st.labelAlpha > 0.02) {
            ctx.save();
            ctx.globalAlpha = st.alpha * st.labelAlpha;
            ctx.font = '500 10.5px "Inter", sans-serif';
            var textW = ctx.measureText(orb.title).width;
            var pillW = textW + 16, pillH = 20;
            var pillX = st.x - pillW * 0.5, pillY = st.y + st.r + 6;
            ctx.fillStyle = 'rgba(255, 255, 255, 0.90)';
            ctx.strokeStyle = 'rgba(168, 162, 155, 0.25)';
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.roundRect(pillX, pillY, pillW, pillH, 999);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = '#4A443E';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(orb.title, st.x, pillY + pillH * 0.5 + 0.5);
            ctx.restore();
          }
          ctx.restore();
        }
        ctx.restore();
      }

      function getLocalPointer(e) {
        var rect = viewportScreen.getBoundingClientRect();
        var cx = e.touches && e.touches.length ? e.touches[0].clientX : e.clientX;
        var cy = e.touches && e.touches.length ? e.touches[0].clientY : e.clientY;
        return { x: cx - rect.left, y: cy - rect.top };
      }

      function onPreDown(e) {
        if (currentStage !== 'pre') return;
        var p = getLocalPointer(e);
        if (p.y > H - 200) return;
        lens.dragging = true;
        userDraggedLens = true;
        lens.tx = p.x; lens.ty = p.y; lens.tr = 108;
        emit({ type: 'haptic', style: 'light' });
      }
      function onPreMove(e) {
        if (!lens.dragging || currentStage !== 'pre') return;
        var p = getLocalPointer(e);
        lens.tx = p.x;
        lens.ty = Math.min(p.y, H - 190);
      }
      function onPreUp() {
        if (!lens.dragging) return;
        lens.dragging = false;
        lens.tx = W * 0.5; lens.ty = H * 0.38; lens.tr = 31;
      }

      if (window.PointerEvent) {
        preGlCanvas.addEventListener('pointerdown', onPreDown);
        window.addEventListener('pointermove', onPreMove);
        window.addEventListener('pointerup', onPreUp);
      } else {
        preGlCanvas.addEventListener('touchstart', onPreDown, { passive: true });
        window.addEventListener('touchmove', onPreMove, { passive: true });
        window.addEventListener('touchend', onPreUp);
      }

      var lastLaunchStamp = 0;
      function triggerCompanionLaunch(provider, e) {
        if (e) e.stopPropagation();
        var now = performance.now();
        if (now - lastLaunchStamp < 320) return;
        lastLaunchStamp = now;
        emit({ type: 'haptic', style: 'light' });
        emit({ type: 'auth', provider: provider });
        startAfterLoginSequence(provider);
      }

      btnContinueGoogle.addEventListener('click', function (e) { triggerCompanionLaunch('google', e); });
      btnContinueApple.addEventListener('click', function (e) { triggerCompanionLaunch('apple', e); });
      btnSolaceoAccount.addEventListener('click', function (e) { triggerCompanionLaunch('solaceo', e); });

      tabLoginView.addEventListener('click', function (e) {
        e.stopPropagation();
        emit({ type: 'haptic', style: 'selection' });
        startBeforeLoginSequence();
      });
      tabCompanion.addEventListener('click', function (e) {
        e.stopPropagation();
        emit({ type: 'haptic', style: 'selection' });
        startAfterLoginSequence(selectedProvider);
      });
      tabReplay.addEventListener('click', function (e) {
        e.stopPropagation();
        emit({ type: 'haptic', style: 'selection' });
        if (currentStage === 'pre') startBeforeLoginSequence();
        else startAfterLoginSequence(selectedProvider);
      });
      btnPause.addEventListener('click', function (e) {
        e.stopPropagation();
        emit({ type: 'haptic', style: 'selection' });
        postPaused = !postPaused;
        updatePausePlayUI();
      });

      window.__solaceoStage = function (mode) {
        if (mode === 'login') startBeforeLoginSequence();
        else if (mode === 'companion') startAfterLoginSequence(selectedProvider);
        else if (currentStage === 'pre') startBeforeLoginSequence();
        else startAfterLoginSequence(selectedProvider);
      };

      function resizeAll() {
        var rect = viewportScreen.getBoundingClientRect();
        W = Math.max(240, rect.width || window.innerWidth || 393);
        H = Math.max(360, rect.height || window.innerHeight || 852);
        DPR = Math.min(window.devicePixelRatio || 1, 2);
        sceneCanvas.width = Math.round(W * DPR); sceneCanvas.height = Math.round(H * DPR);
        refractCanvas.width = Math.round(W * DPR); refractCanvas.height = Math.round(H * DPR);
        preGlCanvas.width = Math.round(W * DPR); preGlCanvas.height = Math.round(H * DPR);
        postCanvas.width = Math.round(W * DPR); postCanvas.height = Math.round(H * DPR);
        if (gl) gl.viewport(0, 0, preGlCanvas.width, preGlCanvas.height);
      }

      var lastTime = performance.now();
      function tick(now) {
        var dt = (now - lastTime) * 0.001;
        lastTime = now;
        if (currentStage === 'pre') {
          updateStageA(dt, now);
          renderStageA();
        } else {
          updateStageB(dt);
          renderStageB();
        }
        requestAnimationFrame(tick);
      }

      for (var i = 0; i < BUBBLE_PALETTE.length; i++) bubbleSprites.push(createBubbleSprite(BUBBLE_PALETTE[i]));
      for (var j = 0; j < COMPANION_ORBS.length; j++) orbArtworkCanvases.push(buildMentalHealthOrbArt(COMPANION_ORBS[j].id));

      initPreWebGL();
      resizeAll();
      window.addEventListener('resize', resizeAll);
      if ('${startInCompanion ? "companion" : "login"}' === 'companion') {
        startAfterLoginSequence('solaceo');
      } else {
        startBeforeLoginSequence();
      }
      requestAnimationFrame(tick);
    })();
  </script>
</body>
</html>`;
}
