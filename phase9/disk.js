// Orthographic projection of a stack of cylindrical platters. One sector per 4 KiB block.
// Cache the radial materials in local coordinates, then transform every face by the camera.
const TAU = 2 * Math.PI,
  clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const el = (id) => document.getElementById(id);
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
function surface(canvas) {
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  if (!w || !h) return;
  const scale = Math.min(2, devicePixelRatio || 1),
    ctx = canvas.getContext('2d');
  if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
  }
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { w, h, ctx };
}
const color = ['#354964', '#3488eb', '#12cbb4', '#479aff', '#b186ff', '#ff796b', '#51face', '#79baff'];
const kinds = ['Free', 'NTFS', 'Other data', 'Other JPEG', 'Deleted', 'Damaged', 'Read back', 'Stored'];
const ring = (c, r, a = 0, b = TAU) => {
  c.beginPath();
  c.arc(0, 0, r, a, b);
  c.stroke();
};
function paint(c, r, fill) {
  c.fillStyle = fill;
  c.beginPath();
  c.arc(0, 0, r, 0, TAU);
  c.fill();
}
function ramp(c, r, stops, dy = 0) {
  const g = c.createLinearGradient(-r, -dy, r, dy);
  stops.forEach((s, i) => g.addColorStop(i / (stops.length - 1), s));
  return g;
}
class Disk {
  constructor(canvas) {
    this.canvas = canvas;
    this.spin = !reduced;
    this.mode = '3d';
    this.angle = -1.38;
    this.tilt = 0.54;
    this.zoom = 1;
    this.shift = [0, 0];
    this.dirty = true;
    this.texture = document.createElement('canvas');
    this.texture.width = this.texture.height = 1800;
    this.update([], [], false);
    new ResizeObserver(() => (this.dirty = true)).observe(canvas);
    const pos = (e) => {
      const b = canvas.getBoundingClientRect();
      return [e.clientX - b.left, e.clientY - b.top];
    };
    canvas.onpointerdown = (e) => {
      this.drag = pos(e);
      this.down = this.drag;
      canvas.setPointerCapture(e.pointerId);
      this.hover = null;
    };
    canvas.onpointermove = (e) => {
      const pt = pos(e);
      if (this.drag) {
        let dx = pt[0] - this.drag[0],
          dy = pt[1] - this.drag[1];
        if (this.mode === '3d') {
          this.angle += dx * 0.009;
          this.tilt = clamp(this.tilt + dy * 0.004, 0.18, 0.94);
        } else {
          this.shift[0] += dx;
          this.shift[1] += dy;
        }
        this.drag = pt;
        this.dirty = true;
        this.describe(null);
      } else if (e.pointerType !== 'touch') {
        this.hover = pt;
        this.dirty = true;
      }
    };
    canvas.onpointerleave = () => {
      this.hover = null;
      this.describe(this.pinned);
      this.dirty = true;
    };
    canvas.onpointercancel = () => {
      this.drag = null;
    };
    canvas.onpointerup = (e) => {
      const pt = pos(e);
      if (this.drag && Math.hypot(pt[0] - this.down[0], pt[1] - this.down[1]) < 5) {
        const label =
          this.mode === '3d' &&
          this.labels?.find((a) => Math.abs(pt[0] - a.tx) < 21 && Math.abs(pt[1] - a.ty) < 13);
        const id = label ? this.fragments[label.i]?.[0] : this.hit?.(...pt);
        this.pinned = id === this.pinned ? null : id;
        this.hover = null;
        this.focus = this.fragments.findIndex(([a, n]) => this.pinned >= a && this.pinned < a + n);
        this.onSelect?.();
      }
      this.drag = null;
      this.dirty = true;
    };
    canvas.onwheel = (e) => {
      if (e.ctrlKey || e.metaKey) return;
      e.preventDefault();
      this.magnify(e.deltaY < 0 ? 1.1 : 0.91);
    };
    canvas.onkeydown = (e) => {
      if (['+', '=', '-'].includes(e.key)) this.magnify(e.key === '-' ? 0.9 : 1.1);
      else if (e.key.startsWith('Arrow')) {
        let dx = Number(e.key === 'ArrowRight') - Number(e.key === 'ArrowLeft'),
          dy = Number(e.key === 'ArrowDown') - Number(e.key === 'ArrowUp');
        if (this.mode === '3d') {
          this.angle += dx * 0.15;
          this.tilt = clamp(this.tilt + dy * 0.045, 0.18, 0.94);
        } else {
          this.shift[0] += dx * 20;
          this.shift[1] += dy * 20;
        }
        this.dirty = true;
      } else if (e.key === 'Home') this.reset();
      else return;
      e.preventDefault();
    };
  }
  magnify(f) {
    this.zoom = clamp(this.zoom * f, 0.72, 2.35);
    this.dirty = true;
  }
  reset() {
    this.zoom = 1;
    this.shift = [0, 0];
    this.angle = -1.38;
    this.tilt = 0.54;
    this.focus = -1;
    this.pinned = null;
    this.hover = null;
    this.dirty = true;
  }
  select(i) {
    this.focus = this.focus === i ? -1 : i;
    this.pinned = this.focus < 0 ? null : this.fragments[this.focus][0];
    this.dirty = true;
  }
  update(runs, faults, deleted, read = []) {
    this.fragments = runs;
    this.labels = [];
    this.cells = DATA.state.slice();
    for (const [a, n] of runs) this.cells.fill(deleted ? 4 : 7, a, a + n);
    for (const [offset, n] of read) this.cells.fill(6, offset / 4096, Math.ceil((offset + n) / 4096));
    for (const b of faults) this.cells[b] = 5;
    this.focus = -1;
    this.pinned = null;
    this.dirty = true;
    this.material();
  }
  material() {
    let c = this.texture.getContext('2d');
    c.resetTransform();
    c.clearRect(0, 0, 1800, 1800);
    c.translate(900, 900);
    c.scale(8.8, 8.8);
    paint(c, 100, '#101d32');
    for (let t = 0; t < 16; t++) {
      const r = 26.9 + 4.37 * t;
      c.lineWidth = 0.18;
      c.strokeStyle = '#48719488';
      ring(c, r - 2.1);
      for (let j = 0; j < 256; j++) {
        const idx = t * 256 + j,
          kind = this.cells[idx],
          ang = (j * TAU) / 256,
          delta = TAU / 256;
        const bright = kind >= 4;
        c.lineWidth = bright ? 3.94 : 3.43;
        let v = Math.sin((Math.floor(j / (4 + (t % 4))) + t * 23) * 81.1) * 0.5 + 0.5;
        c.strokeStyle =
          kind === 0
            ? ['#263854', '#324868', '#273e5b', '#3d536e'][Math.floor(v * 3.999)]
            : kind === 1
              ? ['#387bff', '#428efc', '#3269bc'][Math.floor(v * 2.999)]
              : kind === 2
                ? ['#27d8cf', '#20a6c6', '#2ddab7', '#159a99'][Math.floor(v * 3.999)]
                : color[kind];
        if (bright) {
          c.shadowBlur = 15;
          c.shadowColor = color[kind];
        }
        ring(c, r, ang + 0.00135, ang + delta - 0.00135);
        c.shadowBlur = 0;
        if (kind) {
          c.lineWidth = 0.29;
          c.strokeStyle = bright ? '#fcfcff' : '#e3ffff64';
          ring(c, r + 1.54, ang + 0.002, ang + delta - 0.002);
        }
      }
    }
    c.strokeStyle = '#6893bc88';
    c.lineWidth = 0.32;
    ring(c, 95.5);
    for (let i = 0; i < 128; i++) {
      c.lineWidth = i % 8 ? 0.6 : 1.8;
      c.strokeStyle = i % 8 ? '#8ebbd799' : '#b5e5ff';
      ring(c, 97, (TAU * i) / 128, (TAU * i) / 128 + 0.006);
    }
    c.lineWidth = 0.6;
    c.strokeStyle = '#6090ae';
    ring(c, 99.1);
  }
  describe(id) {
    const tip = el('inspect');
    if (id == null || id < 0 || id >= 4096) {
      tip.hidden = true;
      return;
    }
    let i = this.fragments.findIndex(([a, n]) => id >= a && id < a + n);
    let msg =
      'Cluster ' +
      id +
      ' · ' +
      kinds[this.cells[id]] +
      (i < 0 ? '' : ' · F' + String(i + 1).padStart(2, '0'));
    if (msg !== tip.textContent) tip.textContent = msg;
    tip.hidden = false;
  }
  tick(t, dt, progress) {
    if (this.spin && this.mode === '3d' && !this.drag && !this.hover) {
      this.angle += dt * 0.000098;
      this.dirty = true;
    }
    if (!this.dirty && progress === null) return;
    const s = surface(this.canvas);
    if (!s) return;
    this.dirty = false;
    if (this.mode === '3d') this.three(s, progress);
    else this.flat(s, progress);
  }
  flat({ w, h, ctx: c }, progress) {
    const bw = (w - 70) * 0.96 * this.zoom,
      bh = (h - 100) * this.zoom,
      dx = bw / 128,
      dy = bh / 32;
    const x = (w - bw) / 2 + this.shift[0],
      y = (h - bh) / 2 + this.shift[1] + 6;
    this.hit = (u, v) =>
      u >= x && v >= y && u < x + bw && v < y + bh
        ? Math.floor((v - y) / dy) * 128 + Math.floor((u - x) / dx)
        : null;
    const id = this.hover ? this.hit(...this.hover) : this.pinned;
    this.describe(id);
    for (let j = 0; j < 4096; j++) {
      let kind = this.cells[j];
      c.fillStyle = j === id ? 'white' : color[kind];
      c.fillRect(x + (j % 128) * dx, y + Math.floor(j / 128) * dy, Math.max(0.8, dx - 1), dy - 1);
    }
    if (progress !== null) {
      c.fillStyle = '#b1fae3';
      c.fillRect(x, y + bh * progress, bw, 2);
    }
  }
  three({ w, h, ctx: c }, progress) {
    const small = w < 560,
      r = Math.min(w * (small ? 0.402 : 0.348), h * 0.678) * this.zoom;
    const cx = w * 0.492,
      cy = h * 0.457 + (small ? 4 : 0),
      rot = -0.105,
      cs = Math.cos(rot),
      sn = Math.sin(rot);
    const k = this.tilt,
      dep = Math.sqrt(1 - k * k),
      angle = this.angle;
    const project = (rad, a, z = 0) => {
      const x = rad * r * Math.cos(a + angle),
        y = rad * r * Math.sin(a + angle) * k + z * r * dep;
      return [cx + cs * x - sn * y, cy + sn * x + cs * y];
    };
    this.hit = (u, v) => {
      let x = ((u - cx) * cs + (v - cy) * sn) / r,
        y = (-(u - cx) * sn + (v - cy) * cs) / (r * k);
      const tr = Math.round((Math.hypot(x, y) * 100 - 26.9) / 4.37);
      if (tr < 0 || tr >= 16) return null;
      return tr * 256 + Math.floor((((((Math.atan2(y, x) - angle) % TAU) + TAU) % TAU) / TAU) * 256);
    };
    const picked = this.hover ? this.hit(...this.hover) : this.pinned;
    this.describe(picked);
    c.save();
    c.translate(cx, cy);
    c.rotate(rot);
    c.save();
    c.translate(0, r * 0.17 * dep);
    c.scale(1, k * 0.96);
    const shade = c.createRadialGradient(0, 0, r * 0.6, 0, 0, 1.25 * r);
    shade.addColorStop(0, '#02060eff');
    shade.addColorStop(0.53, '#031021dd');
    shade.addColorStop(0.81, '#0d72992e');
    shade.addColorStop(1, '#0000');
    paint(c, r * 1.25, shade);
    c.restore();
    // Draw only the front half of each cylindrical wall, from back to front.
    const wall = (rr, z, depth, metal) => {
      c.beginPath();
      c.ellipse(0, z, rr, rr * k, 0, 0, Math.PI);
      c.ellipse(0, z + depth, rr, rr * k, 0, Math.PI, 0, true);
      c.closePath();
      c.fillStyle = metal;
      c.fill();
    };
    const steel = (rr) =>
      ramp(c, rr, [
        '#386083',
        '#172f50',
        '#7599b3',
        '#152838',
        '#0b152a',
        '#224169',
        '#263b5d',
        '#83a1b8',
        '#162644',
        '#436581',
        '#1a324b',
      ]);
    const metal = steel(r);
    for (let i = 2; i >= 0; i--) {
      const y = r * dep * i * 0.061,
        rr = i ? r * 0.994 : r;
      wall(rr, y, 0.06 * r * dep, '#07101d');
      wall(rr, y, 0.035 * r * dep, metal);
      wall(rr, y + 0.027 * r * dep, 0.004 * r * dep, '#8aceff85');
      if (i === 0) {
        c.shadowBlur = 10;
        c.shadowColor = '#5bcffb';
        wall(rr, y + 0.045 * r * dep, 0.004 * r * dep, '#59cee6');
        c.shadowBlur = 0;
      }
    }
    c.save();
    c.scale(1, k);
    c.save();
    c.rotate(angle);
    c.drawImage(this.texture, (-r * 900) / 880, (-r * 900) / 880, (r * 1800) / 880, (r * 1800) / 880);
    for (const [i, [a, n]] of this.fragments.entries()) {
      for (let j = a; j < a + n; j++) {
        const rad = ((26.9 + 4.37 * Math.floor(j / 256)) * r) / 100;
        c.strokeStyle =
          this.cells[j] === 5
            ? '#ff8f6e'
            : this.cells[j] === 6
              ? '#8bffdd'
              : this.cells[j] === 7
                ? '#b9edff'
                : '#c49aff';
        c.lineWidth = r * 0.038;
        c.shadowBlur = 12;
        c.shadowColor = c.strokeStyle;
        ring(c, rad, ((j % 256) * TAU) / 256 + 0.0013, (((j % 256) + 1) * TAU) / 256 - 0.0013);
        c.shadowBlur = 0;
        if (i === this.focus || picked === j) {
          c.lineWidth = r * 0.047;
          c.strokeStyle = '#ffffff';
          ring(c, rad, ((j % 256) * TAU) / 256, (((j % 256) + 1) * TAU) / 256);
        }
      }
    }
    if (picked != null) {
      c.strokeStyle = '#fff';
      c.lineWidth = r * 0.045;
      ring(
        c,
        ((26.9 + 4.37 * Math.floor(picked / 256)) * r) / 100,
        ((picked % 256) * TAU) / 256,
        (((picked % 256) + 1) * TAU) / 256,
      );
    }
    c.restore();
    const finish = c.createConicGradient ? c.createConicGradient(-0.8, 0, 0) : null;
    if (finish) {
      [
        '#090b2430',
        '#b7eaff15',
        '#00031222',
        '#bdecff1e',
        '#00051f46',
        '#fefeff12',
        '#01041920',
        '#ace9ff28',
        '#090b2430',
      ].forEach((s, i) => finish.addColorStop(i / 8, s));
      paint(c, r * 0.991, finish);
    }
    if (progress !== null) {
      const a0 = progress * TAU * 2;
      for (let j = 0; j < 36; j++) {
        c.strokeStyle = 'rgba(106,255,224,' + 0.6 * (1 - j / 36) + ')';
        c.lineWidth = 0.74 * r;
        ring(c, 0.62 * r, a0 - j * 0.016, a0 - (j - 1) * 0.016);
      }
      c.strokeStyle = '#fff';
      c.lineWidth = 0.73 * r;
      ring(c, 0.62 * r, a0, a0 + 0.009);
    }
    c.lineWidth = 1.4;
    c.strokeStyle = '#98bdd6';
    ring(c, r * 0.994);
    paint(c, r * 0.242, '#07111e');
    c.lineWidth = 1;
    c.strokeStyle = '#5c8bac';
    ring(c, r * 0.238);
    c.restore();
    // Raised spindle with a rotating flange and brushed highlights.
    const hub = 0.211 * r;
    wall(hub, -0.038 * r * dep, 0.05 * r * dep, steel(hub));
    c.translate(0, -0.038 * r * dep);
    c.scale(1, k);
    paint(
      c,
      hub,
      ramp(c, hub, ['#37536e', '#8daac0', '#233a53', '#52687c', '#bbd4de', '#35475e'], hub * 0.5),
    );
    c.strokeStyle = '#d0edf8';
    c.lineWidth = 0.85;
    ring(c, hub);
    paint(c, 0.151 * r, '#1b2b42');
    c.strokeStyle = '#87b7cf';
    ring(c, r * 0.149);
    c.save();
    c.rotate(angle);
    for (let i = 0; i < 8; i++) {
      c.rotate(TAU / 8);
      c.save();
      c.translate(0, r * 0.18);
      paint(c, 0.014 * r, '#132337');
      c.restore();
    }
    c.restore();
    paint(c, 0.12 * r, ramp(c, 0.11 * r, ['#0d1b30', '#234764', '#101c2e'], 0.13 * r));
    c.strokeStyle = '#50f0d0';
    c.lineWidth = 0.008 * r;
    c.shadowColor = '#44f7db';
    c.shadowBlur = 6;
    ring(c, 0.111 * r);
    c.shadowBlur = 0;
    c.lineWidth = r * 0.017;
    c.strokeStyle = '#88f7e0';
    ring(c, 0.051 * r, 1.1, TAU + 0.43);
    c.beginPath();
    c.moveTo(r * 0.014, r * 0.014);
    c.lineTo(r * 0.063, r * 0.063);
    c.stroke();
    c.restore();
    this.callouts(c, w, h, r, project);
  }
  callouts(c, w, h, r, project) {
    const labels = [];
    for (let i = 0; i < this.fragments.length; i++) {
      let [start, n] = this.fragments[i],
        id = start + Math.floor(n / 2);
      let [x, y] = project((26.9 + 4.37 * Math.floor(id / 256)) / 100, (((id % 256) + 0.5) * TAU) / 256);
      if (x < 4 || x > w - 4 || y < 3 || y > h - 2) continue;
      const sign = x > w / 2 ? 1 : -1;
      let tx = clamp(w * 0.493 + sign * (r + 28), 23, w - 27),
        ty = clamp((y - h * 0.46) * 1.38 + h * 0.46, 39, h - 43);
      if (w < 540) tx = sign > 0 ? w - 24 : 24;
      if (sign > 0 && w > 540 && Math.abs(ty - h / 2) < 65) tx = Math.min(w - 78, tx);
      if (sign < 0 && ty < 66) ty = 74;
      const col = color[this.cells[id]];
      labels.push({ x, y, tx, ty, sign, i, col });
    }
    for (const sign of [-1, 1]) {
      const side = labels.filter((a) => a.sign === sign).sort((a, b) => a.ty - b.ty);
      const gap = w < 530 ? 24 : 29;
      side.forEach((a, i) => {
        if (i) a.ty = Math.max(a.ty, side[i - 1].ty + gap);
      });
      for (let i = side.length - 1; i >= 0; i--)
        side[i].ty = Math.min(side[i].ty, i < side.length - 1 ? side[i + 1].ty - gap : h - 48);
    }
    this.labels = labels;
    for (const { x, y, tx, ty, sign, i, col } of labels) {
      const focused = i === this.focus;
      c.beginPath();
      c.moveTo(x, y);
      c.lineTo(x + sign * Math.min(Math.abs(ty - y), Math.abs(tx - x) * 0.55), ty);
      c.lineTo(tx, ty);
      c.strokeStyle = focused ? 'white' : col + 'b8';
      c.lineWidth = focused ? 1.6 : 1;
      c.stroke();
      c.fillStyle = col;
      c.beginPath();
      c.arc(x, y, 3, 0, TAU);
      c.fill();
      c.strokeStyle = '#f7f5ff';
      c.lineWidth = 1;
      c.stroke();
      c.fillStyle = focused ? '#473973' : '#13182b';
      c.beginPath();
      c.roundRect(tx - 19, ty - 10, 38, 20, 5);
      c.fill();
      c.strokeStyle = col + '9a';
      c.stroke();
      c.fillStyle = '#f0edff';
      c.textAlign = 'center';
      c.font = 'bold 11px monospace';
      c.fillText('F' + String(i + 1).padStart(2, '0'), tx, ty + 3.6);
    }
  }
}
