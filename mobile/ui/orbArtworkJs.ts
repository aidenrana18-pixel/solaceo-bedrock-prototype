export type OrbId =
  | "daily-checkin"
  | "empathetic-chat"
  | "peer-circles"
  | "grounding"
  | "thought-reframe"
  | "sleep-winddown"
  | "gratitude-vault"
  | "crisis-care";

export type OrbSpec = {
  id: OrbId;
  tag: string;
  title: string;
  subtitle: string;
  auraRGB: [number, number, number];
  colX: number;
  colY: number;
};

// Shared 8 Mental Health & Peer Support Orbs (index 1 = Empathetic Chat centered by default)
export const COMPANION_ORBS: OrbSpec[] = [
  {
    id: "daily-checkin",
    tag: "MOOD & NERVOUS SYSTEM PULSE",
    title: "Daily Check-In",
    subtitle: "Mood & nervous system pulse",
    auraRGB: [248, 178, 92],
    colX: 0.30,
    colY: 0.21,
  },
  {
    id: "empathetic-chat",
    tag: "24/7 COMPASSIONATE LISTENER",
    title: "Empathetic Chat",
    subtitle: "24/7 compassionate AI listener",
    auraRGB: [148, 166, 242],
    colX: 0.69,
    colY: 0.23,
  },
  {
    id: "peer-circles",
    tag: "SOLACE COMMUNITY CIRCLES",
    title: "Peer Circles",
    subtitle: "Anonymous community support rooms",
    auraRGB: [232, 148, 128],
    colX: 0.29,
    colY: 0.37,
  },
  {
    id: "grounding",
    tag: "SOMATIC & BREATH PACER",
    title: "Grounding",
    subtitle: "Somatic 5-4-3-2-1 & box breathing",
    auraRGB: [108, 174, 144],
    colX: 0.70,
    colY: 0.39,
  },
  {
    id: "thought-reframe",
    tag: "GENTLE CBT CLARITY",
    title: "Thought Reframe",
    subtitle: "Gentle CBT cognitive clarity",
    auraRGB: [224, 134, 102],
    colX: 0.31,
    colY: 0.54,
  },
  {
    id: "sleep-winddown",
    tag: "EVENING DECOMPRESSION",
    title: "Sleep & Wind-Down",
    subtitle: "Evening decompression & soundscapes",
    auraRGB: [104, 118, 198],
    colX: 0.69,
    colY: 0.56,
  },
  {
    id: "gratitude-vault",
    tag: "SMALL WINS & ANCHORS",
    title: "Gratitude Vault",
    subtitle: "Small wins & emotional anchors",
    auraRGB: [236, 186, 104],
    colX: 0.32,
    colY: 0.70,
  },
  {
    id: "crisis-care",
    tag: "IMMEDIATE SUPPORT · AU",
    title: "Crisis & Care",
    subtitle: "Immediate grounding & AU support lines",
    auraRGB: [88, 168, 132],
    colX: 0.68,
    colY: 0.72,
  },
];

// Single source of truth for the procedural Canvas2D orb artwork used in both
// Stage B Phases 2-3 (onboarding constellation & vortex) and Phase 4 Curved Arc Carousel.
export function buildOrbArtworkScript(): string {
  return `
    var COMPANION_ORBS = ${JSON.stringify(COMPANION_ORBS)};

    function buildMentalHealthOrbArt(id) {
      var S = 336;
      var c = document.createElement('canvas');
      c.width = S;
      c.height = S;
      var ctx = c.getContext('2d');
      var cx = S * 0.5;
      var cy = S * 0.5;
      var r = S * 0.47;

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.clip();

      if (id === 'daily-checkin') {
        var bg = ctx.createLinearGradient(0, 0, 0, S);
        bg.addColorStop(0, '#FFAE6D');
        bg.addColorStop(0.55, '#FFD993');
        bg.addColorStop(1, '#FFF3D6');
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, S, S);

        var sun = ctx.createRadialGradient(cx, cy - 12, 10, cx, cy - 12, 92);
        sun.addColorStop(0, '#FFFDF7');
        sun.addColorStop(0.45, '#FFE59E');
        sun.addColorStop(1, 'rgba(255, 217, 147, 0)');
        ctx.fillStyle = sun;
        ctx.fillRect(0, 0, S, S);

        for (var w = 0; w < 3; w++) {
          ctx.beginPath();
          ctx.strokeStyle = 'rgba(214, 126, 62, ' + (0.42 - w * 0.1) + ')';
          ctx.lineWidth = 4.5 - w * 0.8;
          var baseY = cy + 28 + w * 22;
          for (var x = 24; x <= S - 24; x += 4) {
            var y = baseY + Math.sin((x / S) * Math.PI * 2.4 + w * 0.9) * 14;
            if (x === 24) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          }
          ctx.stroke();
        }
      } else if (id === 'empathetic-chat') {
        var bg2 = ctx.createRadialGradient(cx - 24, cy - 28, 18, cx, cy, r);
        bg2.addColorStop(0, '#FFFDF9');
        bg2.addColorStop(0.48, '#DCE3FF');
        bg2.addColorStop(1, '#9BAEF2');
        ctx.fillStyle = bg2;
        ctx.fillRect(0, 0, S, S);

        var warm = ctx.createRadialGradient(cx + 38, cy + 34, 8, cx + 38, cy + 34, 98);
        warm.addColorStop(0, 'rgba(255, 232, 204, 0.92)');
        warm.addColorStop(1, 'rgba(255, 232, 204, 0)');
        ctx.fillStyle = warm;
        ctx.fillRect(0, 0, S, S);

        ctx.fillStyle = 'rgba(255, 255, 255, 0.84)';
        ctx.beginPath();
        ctx.roundRect(cx - 66, cy - 42, 92, 54, 27);
        ctx.fill();

        ctx.fillStyle = 'rgba(116, 136, 218, 0.28)';
        ctx.beginPath();
        ctx.roundRect(cx - 24, cy + 4, 92, 50, 25);
        ctx.fill();

        ctx.fillStyle = '#6A7CC8';
        [-14, 0, 14].forEach(function (dx) {
          ctx.beginPath();
          ctx.arc(cx - 20 + dx, cy - 15, 4.5, 0, Math.PI * 2);
          ctx.fill();
        });
      } else if (id === 'peer-circles') {
        var bg3 = ctx.createLinearGradient(0, 0, S, S);
        bg3.addColorStop(0, '#FDF5F0');
        bg3.addColorStop(1, '#EFE7DF');
        ctx.fillStyle = bg3;
        ctx.fillRect(0, 0, S, S);

        ctx.fillStyle = 'rgba(232, 134, 114, 0.42)';
        ctx.beginPath();
        ctx.arc(cx - 28, cy - 12, 58, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = 'rgba(114, 168, 140, 0.42)';
        ctx.beginPath();
        ctx.arc(cx + 30, cy - 8, 56, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = 'rgba(242, 194, 118, 0.42)';
        ctx.beginPath();
        ctx.arc(cx, cy + 32, 54, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = 'rgba(255, 255, 255, 0.85)';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(cx, cy + 4, 66, 0, Math.PI * 2);
        ctx.stroke();
      } else if (id === 'grounding') {
        var bg4 = ctx.createRadialGradient(cx, cy, 16, cx, cy, r);
        bg4.addColorStop(0, '#F1F8F4');
        bg4.addColorStop(0.58, '#CBE4D6');
        bg4.addColorStop(1, '#8EC0A6');
        ctx.fillStyle = bg4;
        ctx.fillRect(0, 0, S, S);

        [44, 76, 108].forEach(function (rr, idx) {
          ctx.strokeStyle = 'rgba(255, 255, 255, ' + (0.72 - idx * 0.18) + ')';
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.arc(cx, cy + 16, rr, 0, Math.PI * 2);
          ctx.stroke();
        });

        ctx.strokeStyle = '#3E735B';
        ctx.lineWidth = 4;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(cx - 12, cy + 68);
        ctx.quadraticCurveTo(cx - 4, cy, cx + 18, cy - 66);
        ctx.stroke();

        ctx.fillStyle = '#4E876C';
        for (var i = 0; i < 6; i++) {
          var t = i / 5;
          var lx = cx - 8 + t * 22;
          var ly = cy + 42 - t * 88;
          ctx.beginPath();
          ctx.ellipse(lx - 18, ly - 4, 18, 7, -0.45, 0, Math.PI * 2);
          ctx.ellipse(lx + 18, ly - 8, 18, 7, 0.45, 0, Math.PI * 2);
          ctx.fill();
        }
      } else if (id === 'thought-reframe') {
        var bg5 = ctx.createLinearGradient(0, 0, 0, S);
        bg5.addColorStop(0, '#FBECE4');
        bg5.addColorStop(0.55, '#F2C3AD');
        bg5.addColorStop(1, '#D68A6E');
        ctx.fillStyle = bg5;
        ctx.fillRect(0, 0, S, S);

        var beam = ctx.createLinearGradient(cx, cy - 10, S, cy + 28);
        beam.addColorStop(0, 'rgba(255, 255, 255, 0.85)');
        beam.addColorStop(0.5, 'rgba(255, 224, 158, 0.55)');
        beam.addColorStop(1, 'rgba(176, 224, 255, 0.45)');
        ctx.fillStyle = beam;
        ctx.beginPath();
        ctx.moveTo(cx + 6, cy - 18);
        ctx.lineTo(S, cy - 36);
        ctx.lineTo(S, cy + 54);
        ctx.lineTo(cx + 12, cy + 16);
        ctx.closePath();
        ctx.fill();

        ctx.fillStyle = 'rgba(255, 255, 255, 0.78)';
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 3.5;
        ctx.beginPath();
        ctx.moveTo(cx, cy - 58);
        ctx.lineTo(cx + 56, cy + 44);
        ctx.lineTo(cx - 56, cy + 44);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else if (id === 'sleep-winddown') {
        var sky = ctx.createRadialGradient(cx + 22, cy - 28, 12, cx, cy, r);
        sky.addColorStop(0, '#465896');
        sky.addColorStop(0.55, '#25315E');
        sky.addColorStop(1, '#141B38');
        ctx.fillStyle = sky;
        ctx.fillRect(0, 0, S, S);

        var halo = ctx.createRadialGradient(cx + 16, cy - 16, 12, cx + 16, cy - 16, 86);
        halo.addColorStop(0, 'rgba(235, 242, 255, 0.45)');
        halo.addColorStop(1, 'rgba(235, 242, 255, 0)');
        ctx.fillStyle = halo;
        ctx.fillRect(0, 0, S, S);

        ctx.fillStyle = '#FAF6EC';
        ctx.beginPath();
        ctx.arc(cx + 12, cy - 12, 42, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = '#2B386B';
        ctx.beginPath();
        ctx.arc(cx + 28, cy - 22, 36, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = '#FFFDF5';
        [[-48, -36, 3.5], [-62, 18, 2.5], [46, 42, 3], [-22, 54, 2.8]].forEach(function (st) {
          ctx.beginPath();
          ctx.arc(cx + st[0], cy + st[1], st[2], 0, Math.PI * 2);
          ctx.fill();
        });
      } else if (id === 'gratitude-vault') {
        var bg7 = ctx.createRadialGradient(cx, cy, 14, cx, cy, r);
        bg7.addColorStop(0, '#FFFDF5');
        bg7.addColorStop(0.52, '#FBE6B8');
        bg7.addColorStop(1, '#E8BE72');
        ctx.fillStyle = bg7;
        ctx.fillRect(0, 0, S, S);

        ctx.strokeStyle = '#6E8C5E';
        ctx.lineWidth = 4;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(cx - 10, cy + 72);
        ctx.quadraticCurveTo(cx - 4, cy + 16, cx + 8, cy - 22);
        ctx.stroke();

        var fx = cx + 8;
        var fy = cy - 24;
        ctx.fillStyle = 'rgba(255, 255, 255, 0.92)';
        for (var p = 0; p < 5; p++) {
          var ang = (p / 5) * Math.PI * 2 - Math.PI * 0.5;
          ctx.beginPath();
          ctx.ellipse(fx + Math.cos(ang) * 24, fy + Math.sin(ang) * 24, 18, 12, ang, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.fillStyle = '#E69D35';
        ctx.beginPath();
        ctx.arc(fx, fy, 12, 0, Math.PI * 2);
        ctx.fill();
      } else if (id === 'crisis-care') {
        var bg8 = ctx.createRadialGradient(cx, cy, 14, cx, cy, r);
        bg8.addColorStop(0, '#FFFDF7');
        bg8.addColorStop(0.5, '#DDF0E6');
        bg8.addColorStop(1, '#8CC2A8');
        ctx.fillStyle = bg8;
        ctx.fillRect(0, 0, S, S);

        var glow = ctx.createRadialGradient(cx, cy + 6, 8, cx, cy + 6, 92);
        glow.addColorStop(0, 'rgba(255, 224, 152, 0.92)');
        glow.addColorStop(0.55, 'rgba(255, 224, 152, 0.28)');
        glow.addColorStop(1, 'rgba(255, 224, 152, 0)');
        ctx.fillStyle = glow;
        ctx.fillRect(0, 0, S, S);

        ctx.strokeStyle = '#386953';
        ctx.lineWidth = 4.5;
        ctx.fillStyle = 'rgba(255, 248, 232, 0.92)';
        ctx.beginPath();
        ctx.roundRect(cx - 32, cy - 26, 64, 74, 24);
        ctx.fill();
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(cx, cy - 26, 20, Math.PI, 0);
        ctx.stroke();

        ctx.fillStyle = '#F29F38';
        ctx.beginPath();
        ctx.ellipse(cx, cy + 12, 9, 15, 0, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(cx, cy, r - 2, 0, Math.PI * 2);
      ctx.lineWidth = 4.5;
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.9)';
      ctx.stroke();

      ctx.restore();
      return c;
    }
  `;
}
