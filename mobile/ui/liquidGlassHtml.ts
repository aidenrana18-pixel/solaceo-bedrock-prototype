// Exact WebGL Multi-Wavelength Liquid Glass Onboarding Engine ported from
// solaceo_ai_exact_liquid_glass_replica.html for full-bleed iPhone & Web surfaces.

export function buildLiquidGlassHtml(options: { dark?: boolean } = {}): string {
  const bg = options.dark ? "#0B0C10" : "#FAF7F4";
  const outsideMeetColor = options.dark ? "#98928B" : "#A8A29B";
  const refractMeetColor = options.dark ? "#FAF7F4" : "#2B2724";
  const outsideSubColor = options.dark ? "#7F7973" : "#B6B0A9";
  const refractSubColor = options.dark ? "#D5CEC6" : "#6B655F";
  const eraColor = options.dark ? "#B8B2AA" : "#A8A29B";
  const swipeColor = options.dark ? "#B8B2AA" : "#A9A39C";

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
  <title>Solaceo Liquid Glass</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,300;0,6..72,400;1,6..72,400&display=swap" rel="stylesheet" />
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
    .stage {
      position: relative;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: ${bg};
    }
    #glCanvas {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 10;
      touch-action: none;
    }
    .auth-stack {
      position: absolute;
      left: 24px;
      right: 24px;
      bottom: calc(28px + env(safe-area-inset-bottom, 16px));
      z-index: 30;
      display: flex;
      flex-direction: column;
      gap: 12px;
      opacity: 0;
      transform: translateY(22px);
      pointer-events: none;
      transition: opacity 0.65s cubic-bezier(0.22, 1, 0.36, 1), transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .auth-stack.visible {
      opacity: 1;
      transform: translateY(0);
      pointer-events: auto;
    }
    .auth-btn {
      width: 100%;
      height: 54px;
      border-radius: 15px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 15.5px;
      font-weight: 500;
      letter-spacing: -0.012em;
      cursor: pointer;
      border: none;
      transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.16s ease;
    }
    .auth-btn:active {
      transform: scale(0.972);
    }
    .btn-google {
      background: #FFFFFF;
      color: #1D1D1F;
      border: 1px solid rgba(0, 0, 0, 0.08);
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
    }
    .btn-apple {
      background: #121212;
      color: #FFFFFF;
      border: 1px solid rgba(255, 255, 255, 0.10);
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.18);
    }
    .auth-skip {
      margin-top: 2px;
      background: transparent;
      border: none;
      color: ${outsideMeetColor};
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 13px;
      font-weight: 500;
      padding: 8px 12px;
      cursor: pointer;
    }
    .auth-skip:active {
      opacity: 0.65;
    }
    .swipe-dome-hit {
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 40%;
      z-index: 35;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: calc(64px + env(safe-area-inset-bottom, 16px));
      pointer-events: none;
      opacity: 0;
      transition: opacity 0.6s ease;
      touch-action: none;
    }
    .swipe-dome-hit.visible {
      pointer-events: auto;
      opacity: 1;
    }
    .swipe-prompt-text {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      font-weight: 500;
      font-size: 10.5px;
      letter-spacing: 0.22em;
      color: ${swipeColor};
      text-transform: uppercase;
      pointer-events: none;
      animation: swipeShimmer 2.6s ease-in-out infinite;
    }
    @keyframes swipeShimmer {
      0%, 100% { opacity: 0.55; transform: translateY(0px); }
      50% { opacity: 1.0; transform: translateY(-2px); }
    }
  </style>
</head>
<body>
  <div class="stage" id="phoneScreen">
    <canvas id="glCanvas"></canvas>

    <div class="auth-stack" id="authStack">
      <button class="auth-btn btn-google" id="btnGoogle" type="button">
        <svg width="18" height="18" viewBox="0 0 24 24">
          <path fill="#4285F4" d="M23.745 12.27c0-.79-.07-1.54-.19-2.27h-11.3v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/>
          <path fill="#34A853" d="M12.255 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96h-3.98v3.09C3.515 21.3 7.565 24 12.255 24z"/>
          <path fill="#FBBC05" d="M5.525 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62h-3.98a11.86 11.86 0 0 0 0 10.76l3.98-3.09z"/>
          <path fill="#EA4335" d="M12.255 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C18.205 1.19 15.495 0 12.255 0c-4.69 0-8.74 2.7-10.71 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"/>
        </svg>
        <span>Continue with Google</span>
      </button>

      <button class="auth-btn btn-apple" id="btnApple" type="button">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor">
          <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09l.01-.01zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
        </svg>
        <span>Continue with Apple</span>
      </button>

      <button class="auth-skip" id="btnSolaceoSkip" type="button">Use Solaceo account or research preview</button>
    </div>

    <div class="swipe-dome-hit" id="swipeDomeHit" role="button" aria-label="Swipe up to enter Solaceo">
      <span class="swipe-prompt-text" id="swipePromptText">SWIPE UP TO ENTER</span>
    </div>
  </div>

  <script>
    (function () {
      'use strict';

      var phoneScreen = document.getElementById('phoneScreen');
      var glCanvas = document.getElementById('glCanvas');
      var authStack = document.getElementById('authStack');
      var btnGoogle = document.getElementById('btnGoogle');
      var btnApple = document.getElementById('btnApple');
      var btnSolaceoSkip = document.getElementById('btnSolaceoSkip');
      var swipeDomeHit = document.getElementById('swipeDomeHit');
      var swipePromptText = document.getElementById('swipePromptText');

      function emit(payload) {
        try {
          if (window.ReactNativeWebView && window.ReactNativeWebView.postMessage) {
            window.ReactNativeWebView.postMessage(JSON.stringify(payload));
          } else if (window.parent && window.parent !== window) {
            window.parent.postMessage(payload, '*');
          }
        } catch (e) {}
      }

      var sceneCanvas = document.createElement('canvas');
      var sceneCtx = sceneCanvas.getContext('2d', { alpha: false });
      var refractCanvas = document.createElement('canvas');
      var refractCtx = refractCanvas.getContext('2d', { alpha: false });

      var W = 393;
      var H = 852;
      var DPR = 2;

      var currentPhase = 1;
      var timeline = 0;
      var userInterruptedIntro = false;
      var selectedProvider = 'solaceo';

      var uiAlpha = { outsideMeet: 0, subtitle: 0, eraHeadline: 0, meetRefract: 1 };
      var orb = { x: 196, y: 860, vx: 0, vy: 0, tx: 196, ty: 400, r: 125, vr: 0, tr: 125, opacity: 1, tOpacity: 1, dragging: false };
      var dome = { progress: 0, tProgress: 0, dragOffset: 0, tDragOffset: 0, dragging: false, startY: 0, expanding: false, thresholdNotified: false };

      var BUBBLE_SPECS = [
        { emoji: '😊', c1: '#FFF8B8', c2: '#FFE047', c3: '#F2A918', r: 28 },
        { emoji: '👾', c1: '#EAD8FF', c2: '#B482FF', c3: '#7A42E6', r: 34 },
        { emoji: '✨', c1: '#E0FFAD', c2: '#98F03C', c3: '#4DC41A', r: 24 },
        { emoji: '💖', c1: '#FFD4EC', c2: '#FF70BE', c3: '#E02E8A', r: 31 },
        { emoji: '⚡', c1: '#FFF6A3', c2: '#FFD426', c3: '#F09311', r: 22 },
        { emoji: '⭐', c1: '#D2F8FF', c2: '#54DCFF', c3: '#1B9CE0', r: 26 },
        { emoji: '🎵', c1: '#FFE0C2', c2: '#FF9854', c3: '#EB5E28', r: 25 },
        { emoji: '📷', c1: '#E6F0FF', c2: '#98BFFF', c3: '#5382F0', r: 27 },
        { emoji: '☁️', c1: '#FFFFFF', c2: '#F2EFF5', c3: '#D5CEDE', r: 23 },
        { emoji: '🌙', c1: '#E4D9FF', c2: '#A385FF', c3: '#6844DB', r: 29 },
        { emoji: '🌱', c1: '#C8FFE0', c2: '#4CEB98', c3: '#16B868', r: 30 },
        { emoji: '🚀', c1: '#FFD9D4', c2: '#FF8578', c3: '#E6463B', r: 26 },
        { emoji: '🧠', c1: '#FFD6F0', c2: '#FF8AD4', c3: '#D94CA3', r: 33 },
        { emoji: '☀️', c1: '#FFF4B0', c2: '#FFC938', c3: '#F08816', r: 28 },
        { emoji: '🌸', c1: '#FFE0EE', c2: '#FF9AC6', c3: '#E65794', r: 24 },
        { emoji: '🌈', c1: '#CCF9FF', c2: '#66E6FF', c3: '#22AEE0', r: 32 },
        { emoji: '💎', c1: '#D6ECFF', c2: '#75C2FF', c3: '#2D84E8', r: 22 },
        { emoji: '🔥', c1: '#FFE2BA', c2: '#FF9A42', c3: '#E8531E', r: 25 },
        { emoji: '🦋', c1: '#E8D6FF', c2: '#BC8CFF', c3: '#844AE8', r: 27 },
        { emoji: '☕', c1: '#FFF0D6', c2: '#FFD08A', c3: '#E09643', r: 21 },
        { emoji: '💬', c1: '#C9FFE8', c2: '#54F0B4', c3: '#1BB87D', r: 26 },
        { emoji: '👑', c1: '#FFF8B3', c2: '#FFE042', c3: '#E8A315', r: 23 },
        { emoji: '🎨', c1: '#FFD4E6', c2: '#FF7EB6', c3: '#E03D82', r: 35 },
        { emoji: '🧭', c1: '#D6F5FF', c2: '#66D6FF', c3: '#1D98DB', r: 20 },
        { emoji: '👁️', c1: '#F5F0FF', c2: '#D8C8FF', c3: '#9D82EB', r: 19 },
        { emoji: '🍑', c1: '#FFE2D6', c2: '#FFA185', c3: '#EB6446', r: 29 }
      ];

      var bubbleSprites = [];
      var bubbles = [];
      var bubblesSpawned = false;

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
        ctx.fillStyle = 'rgba(130, 118, 108, 0.13)';
        ctx.filter = 'blur(4px)';
        ctx.fill();
        ctx.restore();

        var grad = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.34, r * 0.08, cx, cy, r);
        grad.addColorStop(0, spec.c1);
        grad.addColorStop(0.54, spec.c2);
        grad.addColorStop(0.92, spec.c3);
        grad.addColorStop(1, spec.c2);

        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fillStyle = grad;
        ctx.fill();

        var rimGrad = ctx.createRadialGradient(cx, cy + r * 0.45, r * 0.1, cx, cy, r);
        rimGrad.addColorStop(0, 'rgba(255,255,255,0)');
        rimGrad.addColorStop(0.72, 'rgba(255,255,255,0)');
        rimGrad.addColorStop(1, 'rgba(255,255,255,0.55)');
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fillStyle = rimGrad;
        ctx.fill();

        ctx.font = Math.round(r * 0.96) + 'px "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(spec.emoji, cx, cy + r * 0.06);

        ctx.save();
        ctx.beginPath();
        ctx.ellipse(cx - r * 0.30, cy - r * 0.36, r * 0.36, r * 0.20, -Math.PI * 0.24, 0, Math.PI * 2);
        var specGrad = ctx.createLinearGradient(cx - r * 0.5, cy - r * 0.6, cx, cy);
        specGrad.addColorStop(0, 'rgba(255, 255, 255, 0.85)');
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

      function initBubbleSprites() {
        for (var i = 0; i < BUBBLE_SPECS.length; i++) bubbleSprites.push(createBubbleSprite(BUBBLE_SPECS[i]));
      }

      function spawnBubbles(immediate) {
        bubbles = [];
        bubblesSpawned = true;
        var originX = W * 0.5;
        var originY = H * 0.38;
        var waveDelays = [
          0.0, 0.05, 0.10,
          0.32, 0.38, 0.44, 0.50,
          0.75, 0.81, 0.87, 0.93, 0.99, 1.05,
          1.30, 1.36, 1.42, 1.48, 1.54, 1.60, 1.66,
          1.90, 1.96, 2.02, 2.08, 2.14, 2.20
        ];
        for (var i = 0; i < BUBBLE_SPECS.length; i++) {
          var spec = BUBBLE_SPECS[i];
          var angle = -Math.PI * 0.5 + (Math.random() - 0.5) * 1.5;
          var speed = 3.6 + Math.random() * 4.4;
          var tx = 28 + Math.random() * Math.max(40, W - 56);
          var ty = 78 + Math.random() * (H * 0.24);
          bubbles.push({
            spriteIdx: i, r: spec.r,
            x: immediate ? tx : originX + (Math.random() - 0.5) * 16,
            y: immediate ? ty : originY + (Math.random() - 0.5) * 16,
            vx: immediate ? 0 : Math.cos(angle) * speed,
            vy: immediate ? 0 : Math.sin(angle) * speed - 2.4,
            scale: immediate ? 1 : 0.01, vScale: 0,
            delay: immediate ? 0 : waveDelays[i],
            age: immediate ? 5 : 0,
            tx: tx, ty: ty,
            phase: Math.random() * Math.PI * 2,
            bobSpeed: 0.85 + Math.random() * 0.85
          });
        }
      }

      var gl = null, program = null, bgTex = null, refractTex = null, loc = {}, webglReady = false;
      var VS_SRC = 'attribute vec2 a_pos; varying vec2 v_uv; void main() { v_uv = a_pos * 0.5 + 0.5; v_uv.y = 1.0 - v_uv.y; gl_Position = vec4(a_pos, 0.0, 1.0); }';
      var FS_SRC = \`
        precision highp float;
        uniform sampler2D u_bgTex;
        uniform sampler2D u_refractTex;
        uniform vec2 u_res;
        uniform vec2 u_orbPos;
        uniform float u_orbRadius;
        uniform float u_orbOpacity;
        uniform vec2 u_domeCenter;
        uniform float u_domeRadius;
        uniform float u_domeAlpha;
        uniform float u_time;
        varying vec2 v_uv;

        vec3 sample5Wavelength(sampler2D tex, vec2 pixel, vec2 dir, float baseOffset, float dispersion, vec2 res) {
          vec2 uvR = clamp((pixel - dir * baseOffset * (1.0 + dispersion * 1.65)) / res, 0.002, 0.998);
          vec2 uvO = clamp((pixel - dir * baseOffset * (1.0 + dispersion * 0.82)) / res, 0.002, 0.998);
          vec2 uvG = clamp((pixel - dir * baseOffset) / res, 0.002, 0.998);
          vec2 uvC = clamp((pixel - dir * baseOffset * (1.0 - dispersion * 0.85)) / res, 0.002, 0.998);
          vec2 uvB = clamp((pixel - dir * baseOffset * (1.0 - dispersion * 1.72)) / res, 0.002, 0.998);
          vec3 cR = texture2D(tex, uvR).rgb;
          vec3 cO = texture2D(tex, uvO).rgb;
          vec3 cG = texture2D(tex, uvG).rgb;
          vec3 cC = texture2D(tex, uvC).rgb;
          vec3 cB = texture2D(tex, uvB).rgb;
          vec3 col = vec3(0.0);
          col.r = cR.r * 0.62 + cO.r * 0.38;
          col.g = cO.g * 0.24 + cG.g * 0.52 + cC.g * 0.24;
          col.b = cC.b * 0.38 + cB.b * 0.62;
          return col;
        }

        void main() {
          vec2 pixel = v_uv * u_res;
          vec3 color = texture2D(u_bgTex, v_uv).rgb;

          if (u_orbOpacity > 0.005 && u_orbRadius > 2.0) {
            vec2 delta = pixel - u_orbPos;
            float dist = length(delta);
            float r = dist / u_orbRadius;

            vec2 sDelta = pixel - (u_orbPos + vec2(0.0, u_orbRadius * 0.07));
            float sr = length(sDelta) / u_orbRadius;
            float outerShadow = smoothstep(1.18, 0.98, sr) * smoothstep(0.95, 1.02, r);
            color = mix(color, color * vec3(0.92, 0.90, 0.88), outerShadow * 0.42 * u_orbOpacity);

            if (r < 1.02) {
              float rc = min(r, 0.999);
              vec2 dir = dist > 0.0001 ? (delta / dist) : vec2(0.0);
              float z = sqrt(max(0.0, 1.0 - rc * rc));
              float baseOffset = u_orbRadius * (pow(rc, 1.35) * 0.42 + pow(rc, 4.0) * 0.56);
              float dispersion = mix(0.012, 0.095, pow(rc, 2.2)) * clamp(u_orbRadius / 80.0, 0.45, 1.35);
              vec3 refracted = sample5Wavelength(u_refractTex, pixel, dir, baseOffset, dispersion, u_res);

              float rimRing = smoothstep(0.68, 0.99, rc);
              float ang = atan(dir.y, dir.x);
              vec3 prism = 0.5 + 0.5 * cos(ang * 2.0 + vec3(0.0, 2.1, 4.2));
              refracted = mix(refracted, refracted * (0.90 + 0.28 * prism), rimRing * 0.36);

              vec2 pNorm = delta / u_orbRadius;
              float specDist = length(pNorm - vec2(-0.34, -0.36));
              float specDot = smoothstep(0.28, 0.02, specDist) * 0.52;
              float topCrescent = smoothstep(0.74, 0.96, rc) * smoothstep(0.25, 0.92, dot(dir, normalize(vec2(-0.42, -0.90)))) * 0.65;
              float botCaustic = smoothstep(0.72, 0.95, rc) * smoothstep(0.30, 0.95, dot(dir, normalize(vec2(0.45, 0.88)))) * 0.28;
              float fresnel = pow(1.0 - z, 3.2) * 0.58;

              vec3 glass = refracted + vec3(1.0, 0.995, 0.985) * (fresnel + specDot + topCrescent + botCaustic);
              float edgeMask = (1.0 - smoothstep(0.98, 1.015, r)) * u_orbOpacity;
              color = mix(color, glass, edgeMask);
            }
          }

          if (u_domeAlpha > 0.005 && u_domeRadius > 10.0) {
            vec2 dDelta = pixel - u_domeCenter;
            float dDist = length(dDelta);
            float dr = dDist / u_domeRadius;
            float domeShadow = smoothstep(1.12, 1.0, dr) * smoothstep(0.98, 1.01, dr);
            color = mix(color, color * vec3(0.93, 0.91, 0.89), domeShadow * 0.35 * u_domeAlpha);

            if (dr < 1.01) {
              float drc = min(dr, 0.999);
              vec2 dDir = dDist > 0.0001 ? (dDelta / dDist) : vec2(0.0, -1.0);
              float dz = sqrt(max(0.0, 1.0 - drc * drc));
              float dOffset = u_domeRadius * (pow(drc, 2.0) * 0.16);
              vec2 dUv = clamp((pixel - dDir * dOffset) / u_res, 0.002, 0.998);
              vec2 blurStep = vec2(6.0, 6.0) / u_res;
              vec3 frosted = texture2D(u_bgTex, dUv).rgb * 0.36;
              frosted += texture2D(u_bgTex, clamp(dUv + vec2(blurStep.x, 0.0), 0.002, 0.998)).rgb * 0.16;
              frosted += texture2D(u_bgTex, clamp(dUv - vec2(blurStep.x, 0.0), 0.002, 0.998)).rgb * 0.16;
              frosted += texture2D(u_bgTex, clamp(dUv + vec2(0.0, blurStep.y), 0.002, 0.998)).rgb * 0.16;
              frosted += texture2D(u_bgTex, clamp(dUv - vec2(0.0, blurStep.y), 0.002, 0.998)).rgb * 0.16;

              vec3 pearl = mix(frosted, vec3(0.995, 0.988, 0.980), 0.56);
              float upperArc = smoothstep(0.84, 0.995, drc) * smoothstep(-0.1, 0.85, -dDir.y);
              float dAng = atan(dDir.y, dDir.x);
              vec3 irid = 0.5 + 0.5 * cos(dAng * 3.0 + u_time * 0.6 + vec3(0.0, 2.0, 4.0));
              pearl += vec3(1.0) * upperArc * 0.72;
              pearl = mix(pearl, pearl + irid * 0.07, upperArc);
              pearl += vec3(1.0) * pow(1.0 - dz, 2.6) * 0.25;

              float dMask = (1.0 - smoothstep(0.99, 1.008, dr)) * u_domeAlpha;
              color = mix(color, pearl, dMask);
            }
          }

          gl_FragColor = vec4(color, 1.0);
        }
      \`;

      function initWebGL() {
        try {
          gl = glCanvas.getContext('webgl', { antialias: true, alpha: false, preserveDrawingBuffer: false });
          if (!gl) return;
          var vs = gl.createShader(gl.VERTEX_SHADER);
          gl.shaderSource(vs, VS_SRC);
          gl.compileShader(vs);
          var fs = gl.createShader(gl.FRAGMENT_SHADER);
          gl.shaderSource(fs, FS_SRC);
          gl.compileShader(fs);
          if (!gl.getShaderParameter(fs, gl.COMPILE_STATUS)) return;

          program = gl.createProgram();
          gl.attachShader(program, vs);
          gl.attachShader(program, fs);
          gl.linkProgram(program);
          gl.useProgram(program);

          var buf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, buf);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
          var posLoc = gl.getAttribLocation(program, 'a_pos');
          gl.enableVertexAttribArray(posLoc);
          gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

          loc = {
            bgTex: gl.getUniformLocation(program, 'u_bgTex'),
            refractTex: gl.getUniformLocation(program, 'u_refractTex'),
            res: gl.getUniformLocation(program, 'u_res'),
            orbPos: gl.getUniformLocation(program, 'u_orbPos'),
            orbRadius: gl.getUniformLocation(program, 'u_orbRadius'),
            orbOpacity: gl.getUniformLocation(program, 'u_orbOpacity'),
            domeCenter: gl.getUniformLocation(program, 'u_domeCenter'),
            domeRadius: gl.getUniformLocation(program, 'u_domeRadius'),
            domeAlpha: gl.getUniformLocation(program, 'u_domeAlpha'),
            time: gl.getUniformLocation(program, 'u_time')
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
          bgTex = makeTex();
          refractTex = makeTex();
          webglReady = true;
        } catch (err) {}
      }

      function resize() {
        var rect = phoneScreen.getBoundingClientRect();
        W = Math.max(320, rect.width || window.innerWidth || 393);
        H = Math.max(568, rect.height || window.innerHeight || 852);
        DPR = Math.min(window.devicePixelRatio || 1, 2);
        sceneCanvas.width = Math.round(W * DPR);
        sceneCanvas.height = Math.round(H * DPR);
        refractCanvas.width = Math.round(W * DPR);
        refractCanvas.height = Math.round(H * DPR);
        glCanvas.width = Math.round(W * DPR);
        glCanvas.height = Math.round(H * DPR);
        if (gl) gl.viewport(0, 0, glCanvas.width, glCanvas.height);
      }

      function render2DBuffer(ctx, isRefract) {
        ctx.save();
        ctx.scale(DPR, DPR);
        ctx.fillStyle = '${bg}';
        ctx.fillRect(0, 0, W, H);

        var meetAlpha = isRefract ? uiAlpha.meetRefract : uiAlpha.outsideMeet;
        if (meetAlpha > 0.005) {
          ctx.save();
          ctx.globalAlpha = meetAlpha;
          ctx.fillStyle = isRefract ? '${refractMeetColor}' : '${outsideMeetColor}';
          ctx.textBaseline = 'middle';
          var titleY = H * 0.47;
          var fontSize = Math.min(W * 0.112, 44);
          var p1 = 'Meet ';
          var p2 = 'Solaceo.';
          ctx.font = '400 ' + fontSize + 'px "Instrument Serif", Georgia, serif';
          var w1 = ctx.measureText(p1).width;
          ctx.font = 'italic 400 ' + fontSize + 'px "Instrument Serif", Georgia, serif';
          var w2 = ctx.measureText(p2).width;
          var sx = (W - (w1 + w2)) * 0.5;
          ctx.textAlign = 'left';
          ctx.font = '400 ' + fontSize + 'px "Instrument Serif", Georgia, serif';
          ctx.fillText(p1, sx, titleY);
          ctx.font = 'italic 400 ' + fontSize + 'px "Instrument Serif", Georgia, serif';
          ctx.fillText(p2, sx + w1, titleY);
          ctx.restore();
        }

        if (uiAlpha.subtitle > 0.005) {
          ctx.save();
          ctx.globalAlpha = uiAlpha.subtitle;
          ctx.fillStyle = isRefract ? '${refractSubColor}' : '${outsideSubColor}';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.font = '300 17.5px "Newsreader", Georgia, serif';
          var subY = H * 0.47 + 44;
          ctx.fillText('The first personal', W * 0.5, subY);
          ctx.fillText('AI platform.', W * 0.5, subY + 23.6);
          ctx.restore();
        }

        if (uiAlpha.eraHeadline > 0.005) {
          ctx.save();
          ctx.globalAlpha = uiAlpha.eraHeadline;
          ctx.fillStyle = '${eraColor}';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.font = '400 30px "Instrument Serif", Georgia, serif';
          var eraY = H * 0.48;
          ctx.fillText('A new era of', W * 0.5, eraY - 17.7);
          ctx.fillText('intelligence is here.', W * 0.5, eraY + 17.7);
          ctx.restore();
        }

        for (var i = 0; i < bubbles.length; i++) {
          var b = bubbles[i];
          if (b.scale <= 0.02) continue;
          var sprite = bubbleSprites[b.spriteIdx];
          var drawSize = (b.r * 2 + 16) * b.scale;
          ctx.drawImage(sprite, b.x - drawSize * 0.5, b.y - drawSize * 0.5, drawSize, drawSize);
        }
        ctx.restore();
      }

      function smoothstep(edge0, edge1, x) {
        var t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
        return t * t * (3 - 2 * t);
      }

      function update(dt, now) {
        var cdt = Math.min(dt, 0.033);
        var timeSec = now * 0.001;

        if (currentPhase === 1 || currentPhase === 2) {
          timeline += cdt;
          if (currentPhase === 1 && !userInterruptedIntro) {
            var t = timeline;
            if (t < 0.6) {
              var p = smoothstep(0.0, 0.6, t);
              orb.tx = W * 0.46; orb.ty = H * (0.98 - 0.51 * p); orb.tr = 125;
            } else if (t < 1.55) {
              var p2 = smoothstep(0.6, 1.55, t);
              orb.tx = W * (0.46 + 0.16 * p2); orb.ty = H * (0.47 + 0.015 * Math.sin(p2 * Math.PI)); orb.tr = 125 - 43 * p2;
            } else if (t < 2.55) {
              var p3 = smoothstep(1.55, 2.55, t);
              orb.tx = W * (0.62 - 0.23 * p3); orb.ty = H * (0.47 - 0.01 * Math.sin(p3 * Math.PI)); orb.tr = 82 + 30 * p3;
            } else if (t < 3.65) {
              var p4 = smoothstep(2.55, 3.65, t);
              orb.tx = W * (0.39 + 0.11 * p4); orb.ty = H * (0.47 - 0.09 * p4); orb.tr = 112 - 81 * p4;
            } else {
              orb.tx = W * 0.5; orb.ty = H * 0.38; orb.tr = 31;
            }
          }
          uiAlpha.outsideMeet = smoothstep(3.7, 4.4, timeline);
          uiAlpha.meetRefract = 1.0;
          uiAlpha.subtitle = smoothstep(4.2, 4.8, timeline);
          if (timeline >= 4.3 && !authStack.classList.contains('visible')) authStack.classList.add('visible');
          if (timeline >= 4.6 && currentPhase === 1) {
            currentPhase = 2;
            if (!bubblesSpawned) spawnBubbles(false);
          }
        }

        if (currentPhase === 4) {
          uiAlpha.outsideMeet += (0 - uiAlpha.outsideMeet) * Math.min(1, cdt * 6.5);
          uiAlpha.meetRefract += (0 - uiAlpha.meetRefract) * Math.min(1, cdt * 6.5);
          uiAlpha.subtitle += (0 - uiAlpha.subtitle) * Math.min(1, cdt * 6.5);
          uiAlpha.eraHeadline += (1 - uiAlpha.eraHeadline) * Math.min(1, cdt * 4.2);
        } else {
          uiAlpha.eraHeadline += (0 - uiAlpha.eraHeadline) * Math.min(1, cdt * 7.0);
        }

        var stiff = orb.dragging ? 240 : 125;
        var damp = orb.dragging ? 21 : 16;
        orb.vx += ((orb.tx - orb.x) * stiff - orb.vx * damp) * cdt;
        orb.vy += ((orb.ty - orb.y) * stiff - orb.vy * damp) * cdt;
        orb.x += orb.vx * cdt; orb.y += orb.vy * cdt;
        orb.vr += ((orb.tr - orb.r) * 140 - orb.vr * 16) * cdt;
        orb.r = Math.max(4, orb.r + orb.vr * cdt);
        orb.opacity += (orb.tOpacity - orb.opacity) * Math.min(1, cdt * 6.5);

        dome.progress += (dome.tProgress - dome.progress) * Math.min(1, cdt * 4.5);
        dome.dragOffset += (dome.tDragOffset - dome.dragOffset) * Math.min(1, cdt * (dome.dragging ? 18 : 8));

        var maxClusterY = currentPhase === 4 ? (H * 0.225) : (H * 0.355);
        for (var i = 0; i < bubbles.length; i++) {
          var b = bubbles[i];
          b.age += cdt;
          if (b.age < b.delay) continue;
          b.vScale += ((1.0 - b.scale) * 190 - b.vScale * 14) * cdt;
          b.scale = Math.max(0.01, b.scale + b.vScale * cdt);
          var desiredY = currentPhase === 4 ? (64 + ((b.ty - 74) / (H * 0.25)) * (H * 0.145)) : b.ty;
          var driftX = Math.cos(timeSec * b.bobSpeed * 0.7 + b.phase) * 4.5;
          var driftY = Math.sin(timeSec * b.bobSpeed + b.phase) * 5.5;
          b.vx += ((b.tx + driftX) - b.x) * 1.6 * cdt;
          b.vy += ((desiredY + driftY) - b.y) * 2.4 * cdt;

          if (orb.opacity > 0.25 && orb.r > 24) {
            var dx = b.x - orb.x, dy = b.y - orb.y;
            var dist = Math.hypot(dx, dy);
            var minD = b.r + orb.r * 0.92;
            if (dist < minD && dist > 0.01) {
              var push = ((minD - dist) / minD) * (orb.dragging ? 28 : 9);
              b.vx += (dx / dist) * push * cdt * 60;
              b.vy += (dy / dist) * push * cdt * 60;
            }
          }
          b.vx *= 0.90; b.vy *= 0.90;
          b.x += b.vx; b.y += b.vy;
          var padX = b.r + 8;
          if (b.x < padX) { b.x = padX; b.vx *= -0.5; }
          if (b.x > W - padX) { b.x = W - padX; b.vx *= -0.5; }
          if (b.y < 52 + b.r * 0.6) { b.y = 52 + b.r * 0.6; b.vy *= -0.5; }
          if (b.y > maxClusterY) { b.y = maxClusterY; b.vy *= -0.45; }
        }

        for (var i = 0; i < bubbles.length; i++) {
          var a = bubbles[i];
          if (a.scale < 0.35) continue;
          for (var j = i + 1; j < bubbles.length; j++) {
            var c = bubbles[j];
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

      var lastTime = performance.now();
      function loop(now) {
        var dt = (now - lastTime) * 0.001;
        lastTime = now;
        if (currentPhase !== 5) {
          update(dt, now);
          render2DBuffer(sceneCtx, false);
          render2DBuffer(refractCtx, true);
          if (webglReady && gl) {
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, bgTex);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, sceneCanvas);
            gl.uniform1i(loc.bgTex, 0);
            gl.activeTexture(gl.TEXTURE1);
            gl.bindTexture(gl.TEXTURE_2D, refractTex);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, refractCanvas);
            gl.uniform1i(loc.refractTex, 1);
            gl.uniform2f(loc.res, glCanvas.width, glCanvas.height);
            gl.uniform2f(loc.orbPos, orb.x * DPR, orb.y * DPR);
            gl.uniform1f(loc.orbRadius, orb.r * DPR);
            gl.uniform1f(loc.orbOpacity, orb.opacity);
            var breath = Math.sin(now * 0.0018) * 4.5;
            var domeR = (218 + dome.dragOffset * 0.55) * DPR;
            var restingCenterY = H + 218 - H * 0.34;
            var hiddenCenterY = H + 260;
            var domeCenterY = (hiddenCenterY + (restingCenterY - hiddenCenterY) * dome.progress - dome.dragOffset * 1.15 + breath) * DPR;
            gl.uniform2f(loc.domeCenter, (W * 0.5) * DPR, domeCenterY);
            gl.uniform1f(loc.domeRadius, domeR);
            gl.uniform1f(loc.domeAlpha, dome.progress);
            gl.uniform1f(loc.time, now * 0.001);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
          }
        }
        requestAnimationFrame(loop);
      }

      function jumpToPhase1() {
        currentPhase = 1; timeline = 0; userInterruptedIntro = false;
        bubbles = []; bubblesSpawned = false;
        uiAlpha.outsideMeet = 0; uiAlpha.subtitle = 0; uiAlpha.eraHeadline = 0; uiAlpha.meetRefract = 1;
        authStack.classList.remove('visible');
        swipeDomeHit.classList.remove('visible');
        dome.progress = 0; dome.tProgress = 0; dome.dragOffset = 0; dome.tDragOffset = 0; dome.expanding = false;
        orb.x = W * 0.46; orb.y = H * 0.98; orb.vx = 0; orb.vy = 0;
        orb.tx = orb.x; orb.ty = orb.y; orb.r = 125; orb.tr = 125;
        orb.opacity = 1; orb.tOpacity = 1; orb.dragging = false;
      }

      function enterPhase4(provider) {
        selectedProvider = provider || 'solaceo';
        emit({ type: 'auth', provider: selectedProvider });
        emit({ type: 'haptic', style: 'light' });
        currentPhase = 4;
        authStack.classList.remove('visible');
        if (!bubblesSpawned || bubbles.length === 0) spawnBubbles(true);
        orb.tOpacity = 0; orb.tr = 18;
        dome.tProgress = 1; dome.tDragOffset = 0; dome.expanding = false; dome.thresholdNotified = false;
        setTimeout(function () {
          if (currentPhase === 4) {
            swipeDomeHit.classList.add('visible');
            swipePromptText.style.opacity = '';
          }
        }, 250);
      }

      function getLocalPos(e) {
        var rect = phoneScreen.getBoundingClientRect();
        var cx = e.touches ? e.touches[0].clientX : e.clientX;
        var cy = e.touches ? e.touches[0].clientY : e.clientY;
        return { x: cx - rect.left, y: cy - rect.top };
      }

      function onOrbStart(e) {
        if (currentPhase === 5 || dome.dragging) return;
        var pos = getLocalPos(e);
        orb.dragging = true; userInterruptedIntro = true;
        orb.tx = pos.x; orb.ty = pos.y; orb.tr = 108; orb.tOpacity = 1;
        emit({ type: 'haptic', style: 'light' });
      }
      function onOrbMove(e) {
        if (!orb.dragging) return;
        var pos = getLocalPos(e);
        orb.tx = pos.x; orb.ty = pos.y;
      }
      function onOrbEnd() {
        if (!orb.dragging) return;
        orb.dragging = false;
        if (currentPhase === 1 || currentPhase === 2) {
          orb.tx = W * 0.5; orb.ty = H * 0.38; orb.tr = 31; orb.tOpacity = 1;
        } else if (currentPhase === 4) {
          orb.tr = 18; orb.tOpacity = 0;
        }
      }

      glCanvas.addEventListener('mousedown', onOrbStart);
      window.addEventListener('mousemove', onOrbMove);
      window.addEventListener('mouseup', onOrbEnd);
      glCanvas.addEventListener('touchstart', onOrbStart, { passive: true });
      window.addEventListener('touchmove', function (e) { if (orb.dragging) onOrbMove(e); }, { passive: true });
      window.addEventListener('touchend', onOrbEnd);

      function onDomeStart(e) {
        if (currentPhase !== 4 || dome.expanding) return;
        dome.dragging = true;
        dome.thresholdNotified = false;
        dome.startY = e.touches ? e.touches[0].clientY : e.clientY;
        dome.tDragOffset = 0;
      }
      function onDomeMove(e) {
        if (!dome.dragging) return;
        var cy = e.touches ? e.touches[0].clientY : e.clientY;
        var upward = Math.max(-18, dome.startY - cy);
        dome.tDragOffset = upward;
        swipePromptText.style.opacity = String(Math.max(0, 1 - upward / 90));
        if (upward > 90 && !dome.thresholdNotified) {
          dome.thresholdNotified = true;
          emit({ type: 'haptic', style: 'selection' });
        }
      }
      function onDomeEnd() {
        if (!dome.dragging) return;
        dome.dragging = false;
        if (dome.tDragOffset > 90 || Math.abs(dome.tDragOffset) < 6) {
          dome.expanding = true;
          dome.tDragOffset = H * 0.85;
          swipePromptText.style.opacity = '0';
          emit({ type: 'haptic', style: 'success' });
          setTimeout(function () {
            currentPhase = 5;
            swipeDomeHit.classList.remove('visible');
            emit({ type: 'enter', provider: selectedProvider });
          }, 290);
        } else {
          dome.tDragOffset = 0;
          swipePromptText.style.opacity = '';
        }
      }

      swipeDomeHit.addEventListener('mousedown', onDomeStart);
      window.addEventListener('mousemove', onDomeMove);
      window.addEventListener('mouseup', onDomeEnd);
      swipeDomeHit.addEventListener('touchstart', onDomeStart, { passive: true });
      window.addEventListener('touchmove', function (e) { if (dome.dragging) onDomeMove(e); }, { passive: true });
      window.addEventListener('touchend', onDomeEnd);

      btnGoogle.addEventListener('click', function () { enterPhase4('google'); });
      btnApple.addEventListener('click', function () { enterPhase4('apple'); });
      btnSolaceoSkip.addEventListener('click', function () { enterPhase4('solaceo'); });

      window.__solaceoReplay = jumpToPhase1;
      window.addEventListener('resize', resize);
      initBubbleSprites();
      initWebGL();
      resize();
      jumpToPhase1();
      requestAnimationFrame(loop);
    })();
  </script>
</body>
</html>`;
}
