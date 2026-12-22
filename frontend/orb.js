// Solaceo's point cloud. Project a rotating, rippling sphere onto a small
// additive light buffer, shared by the visible brand marks on the page.
(() => {
  const marks = [...document.querySelectorAll('[data-orb]')];
  if (!marks.length) return;

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const size = 420;
  const radius = size * .42;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const base = ctx.createImageData(size, size);
  const frame = ctx.createImageData(size, size);
  const {sin, cos, PI} = Math;

  // Dark interior with a soft, transparent boundary under the particle rim.
  for (let y = 0; y < size; ++y) {
    for (let x = 0; x < size; ++x) {
      const d = Math.hypot(x - size / 2, y - size / 2) / radius;
      const offset = (y * size + x) * 4;
      base.data[offset] = 3;
      base.data[offset + 1] = 3;
      base.data[offset + 2] = 9 + 12 * Math.max(0, 1 - d);
      base.data[offset + 3] = 255 * (1.015 - d) / .065;
    }
  }

  // Use a stable seed so that every instance has the same silhouette.
  let seed = 1729;
  const random = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296;
  const colors = [
    [76, 192, 255], [87, 107, 255], [119, 66, 245], [78, 110, 252],
    [139, 72, 220], [236, 48, 156], [255, 35, 96], [255, 66, 52], [255, 154, 44]
  ];
  const points = [];
  for (let row = 0; row < 80; row++) {
    const lat = PI * ((row + .5) / 80 - .5);
    const count = Math.round(162 * cos(lat));
    for (let col = 0; col < count; col++) {
      const lon = col * 2 * PI / count;
      const wave = 3 * lon + 5 * lat;
      const drift = random() < .24 ? random() ** 2 * .11 : 0;
      const tint = Math.max(0, Math.min(7.999, 4 + 4 * sin(lat) + .85 * sin(wave) + random() - .5));
      const k = Math.floor(tint);
      const rgb = colors[k].map((c, i) => c + (colors[k + 1][i] - c) * (tint - k));
      points.push({
        x: cos(lat) * cos(lon), y: sin(lat), z: cos(lat) * sin(lon),
        wave, ripple: 8 * lon - 10 * lat + 1.7 * sin(wave),
        spread: drift, light: .6 + random() * .75, spark: random() < .006, rgb
      });
    }
  }

  // Weighted pixels keep subpixel dots moving smoothly without a blur filter.
  const pixels = frame.data;
  function add(i, amount, r, g, b) {
    pixels[i] += r * amount;
    pixels[i + 1] += g * amount;
    pixels[i + 2] += b * amount;
    pixels[i + 3] += 330 * amount;
  }

  let yaw = 0, pitch = 0, spin = 0, lift = 0, volume = 0;
  let drag = null, paused = reduced.matches;
  const callView = document.getElementById('callView');

  function render(t) {
    pixels.set(base.data);
    const c = cos(yaw), s = sin(yaw);
    const tilt = pitch + .32 + .24 * sin(t * .83);
    const roll = .38 * sin(t * .95);
    const cr = cos(roll), sr = sin(roll);
    const ct = cos(tilt), st = sin(tilt);
    for (const p of points) {
      const depth = p.x * s + p.z * c;
      const z = depth * ct + p.y * st;
      const x = p.x * c - p.z * s;
      const y = p.y * ct - depth * st;
      const wave = sin(p.wave + t * 1.2);
      const ripple = sin(p.ripple + wave * 2 - t * 1.45);
      const scale = radius * (1 + .042 * wave + (.024 + volume * .044) * ripple + p.spread * (.64 + .32 * wave));
      const u = size / 2 + (x * cr - y * sr) * scale, v = size / 2 + (x * sr + y * cr) * scale;
      if (u < 2 || v < 2 || u >= size - 2 || v >= size - 2) continue;
      const i = (Math.floor(v) * size + Math.floor(u)) * 4;
      const dx = u % 1, dy = v % 1;
      const edge = Math.max(0, 1 - Math.abs(z) * 2.4);
      const rim = edge * edge;
      const flash = p.spark ? 1.5 * Math.max(0, sin(t * 2 + p.wave)) : 0;
      const brightness = p.light * (1 + volume * .85) * (1.65 + 3.7 * rim + .8 * wave + .6 * ripple + flash) *
        (z < 0 ? .42 + .58 * edge : 1);
      const white = rim * (14 + volume * 55) + flash * 100;
      const r = p.rgb[0] + white, g = p.rgb[1] + white, b = p.rgb[2] + white;
      // Smooth three-pixel footprint preserves the fine mesh on small displays.
      const left = .5 * (1 - dx) ** 2, right = .5 * dx ** 2;
      const middle = 1 - left - right;
      const top = .5 * (1 - dy) ** 2, bottom = .5 * dy ** 2;
      const power = brightness * 2.1;
      for (let j = -1; j <= 1; j++) {
        const row = i + j * size * 4;
        const light = power * (j < 0 ? top : j > 0 ? bottom : 1 - top - bottom);
        add(row - 4, light * left, r, g, b);
        add(row, light * middle, r, g, b);
        add(row + 4, light * right, r, g, b);
      }
    }
    ctx.putImageData(frame, 0, 0);
  }

  const targets = new Map();
  const visible = new Set();
  let request = 0, previous = 0, elapsed = 0;
  function paint() {
    render(elapsed);
    for (const mark of visible) {
      const target = targets.get(mark);
      target.clearRect(0, 0, size, size);
      target.drawImage(canvas, 0, 0);
      if (mark.closest('#callView')) {
        mark.style.scale = String(1 + volume * .15);
        mark.style.filter = volume ? 'brightness(' + (1 + volume * .4) + ')' : '';
      }
    }
  }

  function tick(now) {
    if (now - previous >= 1000 / 30 - 1) {
      const dt = previous ? Math.min(now - previous, 80) / 1000 : 0;
      previous = now;
      elapsed += dt;
      const level = callView?.readVoiceLevel?.() || 0;
      volume += (level - volume) * (1 - Math.exp(-dt * (level > volume ? 22 : 7)));
      if (!drag) {
        yaw += (1.15 + spin + .85 * volume) * dt;
        pitch += lift * dt;
        spin *= Math.exp(-2.3 * dt);
        lift *= Math.exp(-3 * dt);
        pitch *= Math.exp(-1.35 * dt);
      }
      paint();
    }
    request = requestAnimationFrame(tick);
  }
  function sync() {
    const run = visible.size && !paused && !document.hidden;
    if (document.hidden) drag = null;
    if (run && !request) request = requestAnimationFrame(tick);
    if (!run && request) {
      cancelAnimationFrame(request);
      previous = request = 0;
    }
    for (const mark of marks) {
      const label = (paused ? 'Play' : 'Pause') + ' Solaceo orb. Drag or use arrow keys to rotate.';
      mark.classList.toggle('orb-paused', paused);
      mark.title = label;
      mark.setAttribute('aria-label', label);
      mark.classList.toggle('animated', visible.has(mark));
    }
    if (paused && visible.size) {
      volume = 0;
      paint();
    }
  }

  function interact(mark) {
    mark.disabled = false;
    mark.classList.add('interactive');
    let moved = false;
    mark.addEventListener('pointerdown', e => {
      if (e.button !== 0 || drag || !e.isPrimary) return;
      mark.setPointerCapture(e.pointerId);
      drag = {id: e.pointerId, x: e.clientX, y: e.clientY, time: e.timeStamp};
      moved = false;
      spin = lift = 0;
    });
    mark.addEventListener('pointermove', e => {
      if (!drag || e.pointerId !== drag.id) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      moved = true;
      const scale = PI / mark.clientWidth;
      yaw -= dx * scale;
      pitch -= dy * scale;
      const dt = Math.max(12, e.timeStamp - drag.time);
      const velocity = delta => Math.max(-9, Math.min(9, -1000 * delta * scale / dt));
      spin = velocity(dx);
      lift = velocity(dy);
      drag = {id: e.pointerId, x: e.clientX, y: e.clientY, time: e.timeStamp};
      if (paused) paint();
    });
    mark.addEventListener('lostpointercapture', e => {
      if (drag?.id !== e.pointerId) return;
      if (paused || e.timeStamp - drag.time > 100) spin = lift = 0;
      drag = null;
    });
    mark.addEventListener('click', e => {
      if (moved && e.detail) return;
      paused = !paused;
      sync();
    });
    mark.addEventListener('keydown', e => {
      if (!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)) return;
      e.preventDefault();
      if (e.key === 'ArrowUp') pitch += .35;
      if (e.key === 'ArrowDown') pitch -= .35;
      if (e.key === 'ArrowLeft') yaw += .42;
      if (e.key === 'ArrowRight') yaw -= .42;
      if (paused) paint();
    });
  }

  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) visible.add(entry.target);
      else visible.delete(entry.target);
    }
    sync();
  });
  for (const mark of marks) {
    const surface = document.createElement('canvas');
    surface.width = surface.height = size;
    const target = surface.getContext('2d');
    if (!target) continue;
    targets.set(mark, target);
    mark.append(surface);
    interact(mark);
    observer.observe(mark);
  }
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', () => { paused = reduced.matches; sync(); });
})();
