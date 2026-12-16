import { buildOrbArtworkScript, COMPANION_ORBS, OrbId } from "./orbArtworkJs";

// Self-contained curved 8-orb carousel strip for Phase 4 Companion Workspace.
// Renders the exact procedural Canvas2D orb illustrations & ambient auras with
// 60fps spring drag/fling/tap physics and notifies React Native when centered orb changes.
export function buildOrbArcHtml(options: { dark?: boolean; initialOrb?: OrbId } = {}): string {
  const bg = options.dark ? "#0B0C10" : "#F7F3EE";
  const initialIdx = Math.max(
    0,
    COMPANION_ORBS.findIndex((o) => o.id === (options.initialOrb ?? "empathetic-chat"))
  );

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <style>
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; user-select: none; -webkit-user-select: none; }
    html, body {
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: ${bg};
      touch-action: none;
    }
    canvas {
      display: block;
      width: 100%;
      height: 100%;
      cursor: grab;
      touch-action: none;
    }
    canvas:active { cursor: grabbing; }
  </style>
</head>
<body>
  <canvas id="arcCanvas"></canvas>
  <script>
    (function () {
      'use strict';
      var canvas = document.getElementById('arcCanvas');
      var ctx = canvas.getContext('2d', { alpha: false });
      ${buildOrbArtworkScript()}

      var orbArtworkCanvases = COMPANION_ORBS.map(function (o) {
        return buildMentalHealthOrbArt(o.id);
      });

      var W = 393;
      var H = 152;
      var DPR = 2;

      var arcPos = ${initialIdx};
      var arcTarget = ${initialIdx};
      var arcVel = 0;
      var dragging = false;
      var dragStartX = 0;
      var dragLastX = 0;
      var dragMoved = false;
      var activeIdx = ${initialIdx};

      var orbStates = COMPANION_ORBS.map(function () {
        return { x: 0, y: 0, r: 40, alpha: 0 };
      });

      function mod8(n) {
        return ((n % 8) + 8) % 8;
      }

      function smoothstep(a, b, x) {
        var t = Math.max(0, Math.min(1, (x - a) / (b - a)));
        return t * t * (3 - 2 * t);
      }

      function emit(payload) {
        try {
          if (window.ReactNativeWebView && window.ReactNativeWebView.postMessage) {
            window.ReactNativeWebView.postMessage(JSON.stringify(payload));
          } else if (window.parent && window.parent !== window) {
            window.parent.postMessage(payload, '*');
          }
        } catch (e) {}
      }

      function focusById(id) {
        var targetIdx = -1;
        for (var i = 0; i < COMPANION_ORBS.length; i++) {
          if (COMPANION_ORBS[i].id === id) { targetIdx = i; break; }
        }
        if (targetIdx === -1) return;
        var diff = (targetIdx - arcPos) % 8;
        if (diff > 4) diff -= 8;
        if (diff < -4) diff += 8;
        arcTarget = arcPos + diff;
      }

      window.__solaceoFocusOrb = focusById;

      function resize() {
        W = Math.max(240, window.innerWidth || 393);
        H = Math.max(110, window.innerHeight || 152);
        DPR = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.round(W * DPR);
        canvas.height = Math.round(H * DPR);
      }

      function pointX(e) {
        if (e.touches && e.touches.length) return e.touches[0].clientX;
        if (e.changedTouches && e.changedTouches.length) return e.changedTouches[0].clientX;
        return e.clientX;
      }
      function pointY(e) {
        if (e.touches && e.touches.length) return e.touches[0].clientY;
        if (e.changedTouches && e.changedTouches.length) return e.changedTouches[0].clientY;
        return e.clientY;
      }

      function onDown(e) {
        dragging = true;
        dragMoved = false;
        dragStartX = pointX(e);
        dragLastX = dragStartX;
        arcVel = 0;
      }

      function onMove(e) {
        if (!dragging) return;
        var cx = pointX(e);
        var dx = cx - dragLastX;
        if (Math.abs(cx - dragStartX) > 6) dragMoved = true;
        var spacing = W * 0.31;
        arcPos -= dx / spacing;
        arcVel = -(dx / spacing) * 28;
        dragLastX = cx;
      }

      function onUp(e) {
        if (!dragging) return;
        dragging = false;
        if (!dragMoved) {
          var px = pointX(e);
          var py = pointY(e);
          var hitIdx = -1;
          var bestDist = Infinity;
          for (var i = 0; i < 8; i++) {
            var st = orbStates[i];
            if (st.alpha < 0.3) continue;
            var d = Math.hypot(px - st.x, py - st.y);
            if (d <= st.r * 1.24 && d < bestDist) {
              bestDist = d;
              hitIdx = i;
            }
          }
          if (hitIdx !== -1) {
            focusById(COMPANION_ORBS[hitIdx].id);
            return;
          }
        }
        arcTarget = Math.round(arcPos + arcVel * 0.14);
      }

      if (window.PointerEvent) {
        canvas.addEventListener('pointerdown', onDown);
        window.addEventListener('pointermove', onMove);
        window.addEventListener('pointerup', onUp);
        window.addEventListener('pointercancel', onUp);
      } else {
        canvas.addEventListener('touchstart', onDown, { passive: true });
        window.addEventListener('touchmove', onMove, { passive: true });
        window.addEventListener('touchend', onUp);
      }

      canvas.addEventListener('wheel', function (e) {
        e.preventDefault();
        var delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
        arcTarget += delta * 0.0045;
      }, { passive: false });

      var last = performance.now();
      function tick(now) {
        var cdt = Math.min((now - last) * 0.001, 0.033);
        last = now;

        if (!dragging) {
          var springForce = (arcTarget - arcPos) * 14.5;
          arcVel = (arcVel + springForce * cdt) * Math.pow(0.055, cdt);
          arcPos += arcVel * cdt;
        } else {
          arcPos += arcVel * cdt;
        }

        var nextIdx = mod8(Math.round(arcPos));
        if (nextIdx !== activeIdx) {
          activeIdx = nextIdx;
          emit({ type: 'focus', id: COMPANION_ORBS[nextIdx].id });
        }

        ctx.save();
        ctx.scale(DPR, DPR);
        ctx.fillStyle = '${bg}';
        ctx.fillRect(0, 0, W, H);

        var cx = W * 0.5;
        var spacingX = W * 0.31;
        var baseCenterY = H * 0.48;
        var baseRadius = Math.min(40, H * 0.27);

        for (var i = 0; i < 8; i++) {
          var diff = (i - arcPos) % 8;
          if (diff > 4) diff -= 8;
          if (diff < -4) diff += 8;
          var focus = Math.max(0, 1 - Math.abs(diff));
          var scaleFactor = 0.74 + Math.pow(focus, 1.55) * 0.42;
          orbStates[i].x = cx + diff * spacingX;
          orbStates[i].y = baseCenterY + Math.pow(diff, 2) * 11;
          orbStates[i].r = baseRadius * scaleFactor;
          orbStates[i].alpha = Math.abs(diff) > 2.35 ? 0 : (1 - smoothstep(1.5, 2.35, Math.abs(diff)) * 0.52);
        }

        var order = [0, 1, 2, 3, 4, 5, 6, 7].sort(function (a, b) {
          return orbStates[a].r - orbStates[b].r;
        });

        for (var k = 0; k < order.length; k++) {
          var idx = order[k];
          var st = orbStates[idx];
          if (st.alpha <= 0.01) continue;
          var orb = COMPANION_ORBS[idx];
          ctx.save();
          ctx.globalAlpha = st.alpha;
          var ar = orb.auraRGB[0], ag = orb.auraRGB[1], ab = orb.auraRGB[2];
          var auraR = st.r * 1.72;
          var aura = ctx.createRadialGradient(st.x, st.y + st.r * 0.12, st.r * 0.3, st.x, st.y + st.r * 0.12, auraR);
          aura.addColorStop(0, 'rgba(' + ar + ',' + ag + ',' + ab + ', 0.36)');
          aura.addColorStop(0.55, 'rgba(' + ar + ',' + ag + ',' + ab + ', 0.12)');
          aura.addColorStop(1, 'rgba(' + ar + ',' + ag + ',' + ab + ', 0)');
          ctx.fillStyle = aura;
          ctx.beginPath();
          ctx.arc(st.x, st.y + st.r * 0.12, auraR, 0, Math.PI * 2);
          ctx.fill();

          var art = orbArtworkCanvases[idx];
          var d = st.r * 2;
          ctx.drawImage(art, st.x - st.r, st.y - st.r, d, d);
          ctx.restore();
        }

        ctx.restore();
        requestAnimationFrame(tick);
      }

      window.addEventListener('resize', resize);
      resize();
      requestAnimationFrame(tick);
    })();
  </script>
</body>
</html>`;
}
