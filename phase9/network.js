// Browser implementation of phase4.prefix_score.forward. Use the same feature arrays,
// checkpoint tensors, elementwise maximum over incoming messages, and logit ensemble.
function predict(g, nets) {
  const relu = (value) => Math.max(0, value);
  function linear(w, name, x) {
    return w[name + '.weight'].map((row, i) => {
      let sum = w[name + '.bias'][i];
      if (x.length !== row.length) throw Error('Incorrect feature shape');
      for (let j = 0; j < x.length; j++) sum += x[j] * row[j];
      return sum;
    });
  }
  const scores = new Float64Array(g.arcs.length);
  for (const model of nets) {
    const received = Array.from(scores, () => new Float64Array(model['send.bias'].length));
    for (let j = 0; j < g.messages.length; j++) {
      const row = received[g.to[j]],
        sent = linear(model, 'send', g.messages[j]);
      for (let k = 0; k < row.length; k++) row[k] = Math.max(row[k], sent[k]);
    }
    g.inputs.forEach((row, index) => {
      const hidden = linear(model, 'hidden', row.concat(Array.from(received[index]))).map(relu);
      scores[index] += linear(model, 'out', hidden)[0] / nets.length;
    });
  }
  if (
    !nets.length ||
    scores.length !== g.expected.length ||
    scores.some(
      (v, i) =>
        !Number.isFinite(v) || !Number.isFinite(g.expected[i]) || Math.abs(v - g.expected[i]) > 0.0001,
    )
  )
    throw Error('Browser and reader scores differ');
  const options = g.nodes.map(() => []);
  g.arcs.forEach(([i, j], idx) =>
    options[i].push({ from: i, to: j, logit: scores[idx], blocked: !!g.invalid[idx], index: idx }),
  );
  for (const actions of options) {
    actions.sort((a, b) => b.logit - a.logit);
    if (!actions.length) continue;
    const mx = actions[0].logit;
    const tot = actions.reduce((s, a) => s + Math.exp(a.logit - mx), 0);
    for (const a of actions) a.score = Math.exp(a.logit - mx) / tot;
  }
  return options;
}
function nodeLabel(i) {
  return 'N' + String(i + 1).padStart(2, '0');
}

class Network {
  constructor(canvas, mini, onSelect) {
    this.canvas = canvas;
    this.mini = mini;
    this.reset();
    this.onSelect = onSelect;
    this.hover = -1;
    if (mini) return;
    let last = null,
      dist = 0;
    const target = (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left,
        y = e.clientY - rect.top;
      return this.points?.findIndex((p) => Math.hypot(x - p.x, y - p.y) < 23) ?? -1;
    };
    canvas.onpointerdown = (e) => {
      canvas.setPointerCapture(e.pointerId);
      last = [e.clientX, e.clientY];
      dist = 0;
    };
    canvas.onpointermove = (e) => {
      this.hover = target(e);
      if (!last) return;
      const x = e.clientX - last[0],
        y = e.clientY - last[1];
      dist += Math.abs(x) + Math.abs(y);
      this.yaw += x * 0.009;
      this.pitch = clamp(this.pitch + y * 0.007, -1.15, 1.15);
      last = [e.clientX, e.clientY];
    };
    canvas.onpointerup = (e) => {
      last = null;
      const k = target(e);
      if (dist < 6 && k >= 0) onSelect(k);
    };
    canvas.onpointercancel = () => (last = null);
    canvas.onpointerleave = () => (this.hover = -1);
    canvas.onkeydown = (e) => {
      if (!e.key.startsWith('Arrow')) return;
      e.preventDefault();
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown')
        this.pitch = clamp(this.pitch + (e.key === 'ArrowUp' ? -0.1 : 0.1), -1.15, 1.15);
      else this.yaw += e.key === 'ArrowLeft' ? -0.15 : 0.15;
    };
  }
  reset() {
    this.yaw = 0;
    this.pitch = 0.08;
  }
  draw(t, graph, rank, index, stage) {
    const s = surface(this.canvas);
    if (!s) return;
    let { ctx: c, w, h } = s;
    if (!graph?.nodes.length) {
      this.points = [];
      c.fillStyle = '#8c9bb2';
      c.font = '13px Inter';
      c.textAlign = 'center';
      c.fillText('No graph to display', w / 2, h / 2);
      return;
    }
    const n = graph.nodes.length,
      mini = this.mini;
    const angle = this.yaw + (reduced ? 0 : Math.sin(t * 0.00031) * 0.2),
      tilt = this.pitch;
    // Coordinates are a display projection. Links, scores, run sizes and locations
    // come directly from the reader. Self-edges are Stop actions in the table.
    const nodes = graph.nodes.map((node, i) => {
      let x, y, z;
      if (n <= 11) {
        const cols = n < 7 ? 3 : 5;
        const col = i % cols,
          level = Math.floor(i / cols),
          rows = Math.ceil((n - col) / cols);
        x = -1 + (2 * col) / (cols - 1);
        y = (level - (rows - 1) / 2) * 1.13 + Math.cos(col * 2.4) * 0.31;
        z = Math.sin(i * 9.03 + 0.7) * 0.46;
        if (!mini) {
          // Spiral in space to reduce occlusion when rotating.
          const phi = i * 2.39996 + 0.8,
            r = 0.29 + 0.72 * Math.sqrt((i + 0.45) / n);
          x = Math.cos(phi) * r;
          y = Math.sin(phi) * r;
          z = Math.sin(phi * 3) * 0.48;
        }
      } else {
        const phi = 2.39996 * i,
          r = Math.sqrt((i + 0.45) / n);
        x = Math.cos(phi) * r;
        y = Math.sin(phi) * r;
        z = Math.cos(3 * phi) * 0.6;
      }
      let xx = x * Math.cos(angle) + z * Math.sin(angle),
        zz = z * Math.cos(angle) - x * Math.sin(angle);
      let yy = y * Math.cos(tilt) - zz * Math.sin(tilt),
        depth = y * Math.sin(tilt) + zz * Math.cos(tilt);
      const f = 3.9 / (4 - depth);
      return {
        x: w / 2 + xx * f * w * (mini ? 0.384 : 0.38),
        y: h * (mini ? 0.48 : 0.465) + yy * f * h * (mini ? 0.339 : 0.37),
        f,
        i,
      };
    });
    this.points = nodes;
    const act = rank[index] || [],
      best = act.find((a) => a.to !== index && !a.blocked);
    function link(a, b, stroke, width) {
      c.beginPath();
      c.moveTo(a.x, a.y);
      c.lineTo(b.x, b.y);
      c.strokeStyle = stroke;
      c.lineWidth = width;
      c.stroke();
    }
    const seen = new Set();
    for (let i = 0; i < n; i++) {
      for (const e of rank[i].slice(0, n <= 16 ? n : 4)) {
        if (e.from === e.to || e.blocked) continue;
        const id = Math.min(i, e.to) * n + Math.max(i, e.to);
        if (seen.has(id)) continue;
        seen.add(id);
        link(nodes[i], nodes[e.to], e.score > 0.1 ? '#477dc595' : '#344e7b72', e.score > 0.1 ? 1.15 : 0.78);
      }
    }
    for (const a of act.slice(0, 20)) {
      if (a.to === index || a.blocked) continue;
      const p = nodes[index],
        q = nodes[a.to],
        hot = a === best;
      link(p, q, hot ? '#ab87ff' : mini ? '#47cfca78' : '#3aadafa1', hot ? 2 : 1.1);
      if (!reduced && t) {
        let f = (t * 0.00045 + a.to * 0.24) % 1;
        c.fillStyle = hot ? '#e5ceff' : '#7bffeb';
        c.beginPath();
        c.arc(p.x + (q.x - p.x) * f, p.y + (q.y - p.y) * f, hot ? 2.6 : 1.65, 0, TAU);
        c.fill();
      }
    }
    if (!mini) {
      c.save();
      c.setLineDash([5, 6]);
      for (const rejected of act.filter((a) => a.blocked && a.to !== index)) {
        link(nodes[index], nodes[rejected.to], '#ff8279', 2);
      }
      c.setLineDash([]);
      for (let i = 1; i < stage?.length; i++) {
        const a = nodes[stage[i - 1]],
          b = nodes[stage[i]];
        if (!a || !b) continue;
        c.shadowColor = '#ffa848';
        c.shadowBlur = 8;
        link(a, b, '#ffcb78', 3);
        const f = reduced ? 0.57 : (t * 0.00055) % 1;
        c.fillStyle = '#ffefc9';
        c.beginPath();
        c.arc(a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, 3.5, 0, TAU);
        c.fill();
      }
      c.restore();
    }
    for (const p of nodes.slice().sort((a, b) => a.f - b.f)) {
      const chosen = p.i === index,
        lead = p.i === best?.to;
      const shade = chosen ? '#4ffbd4' : lead ? '#b69aff' : '#609efd';
      const size = (mini ? 6.1 : 9.5) * p.f * (chosen ? 1.42 : lead ? 1.2 : 1);
      const halo = c.createRadialGradient(p.x, p.y, 0, p.x, p.y, size * 3.6);
      halo.addColorStop(0, shade + '8c');
      halo.addColorStop(1, shade + '00');
      c.fillStyle = halo;
      c.beginPath();
      c.arc(p.x, p.y, size * 3.6, 0, TAU);
      c.fill();
      const sphere = c.createRadialGradient(p.x - size * 0.28, p.y - size * 0.4, 0.05, p.x, p.y, size);
      sphere.addColorStop(0, '#ecffff');
      sphere.addColorStop(0.48, shade);
      sphere.addColorStop(1, chosen ? '#009b8f' : lead ? '#7649cc' : '#3061c1');
      c.fillStyle = sphere;
      c.beginPath();
      c.arc(p.x, p.y, size, 0, TAU);
      c.fill();
      if (!mini && stage?.includes(p.i)) {
        c.strokeStyle = '#ffcb78';
        c.lineWidth = 1.8;
        c.beginPath();
        c.arc(p.x, p.y, size + 8, 0, TAU);
        c.stroke();
      }
      if (chosen || p.i === this.hover) {
        c.strokeStyle = shade;
        c.lineWidth = 1.2;
        c.beginPath();
        c.arc(p.x, p.y, size + 4 + Math.sin(t * 0.003) * 1.25, 0, TAU);
        c.stroke();
      }
      if (!mini || chosen || lead) {
        c.fillStyle = chosen || lead ? shade : '#bdcbe2';
        c.font = '600 ' + (mini ? 10 : 12) + 'px monospace';
        c.textAlign = 'center';
        c.fillText(nodeLabel(p.i), p.x, p.y + size + 17);
      }
    }
  }
}
