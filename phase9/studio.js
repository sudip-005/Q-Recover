'use strict';
const icons = {
  shield: 'M12 2 3 6v6c0 5 5 8 9 10 4-2 9-5 9-10V6ZM8 12l3 3 5-6',
  show: 'M3 3h18v14H3zM12 17v4M8 21h8M10 7l5 3-5 3z',
  lab: 'M9 3h6M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3M8 13h8',
  network:
    'M14.8 5a2.8 2.8 0 1 1-5.6 0 2.8 2.8 0 1 1 5.6 0 M8 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0 M22 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0 M6.5 15.4l4.1-8M13.4 7.4l4.1 8M8 18h8',
  history: 'M3 11a9 9 0 1 1 2.5 7M3 5v6h6M12 7v6l3.5 2',
  reset: 'M3 11a9 9 0 1 1 2.5 7M3 5v6h6',
  play: 'M6 4a1 1 0 0 1 1.6-.8l12 8a1 1 0 0 1 0 1.6l-12 8A1 1 0 0 1 6 20Z',
  pause: 'M8 5v14M16 5v14',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3.1 3.1 0 1 1 4 3c-1 .4-1 1-1 2M12 17h.01',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5M12 7.5h.01',
  drive:
    'M2 14l3.4-9A2 2 0 0 1 7 4h10a2 2 0 0 1 1.6 1L22 14M4 13h16a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2M6 16.5h.01M10 16.5h.01',
  cube: 'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5M12 12v10',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  expand: 'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',
  shrink: 'M9 3v6H3m12-6v6h6M9 21v-6H3m12 6v-6h6',
  fit: 'M8 4H4v4M16 4h4v4M20 16v4h-4M4 16v4h4M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0',
  move: 'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3',
  plus: 'M5 12h14M12 5v14',
  minus: 'M5 12h14',
  sliders:
    'M3 6h3m4 0h11M3 12h10m4 0h4M3 18h4m4 0h10M10 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  chev: 'M6 9l6 6 6-6',
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 14q0 1 1 1h10q1 0 1-1l1-14M10 10v7M14 10v7',
  layers: 'm2 7 10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5',
  inspect: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM15 15l6 6',
  bars: 'M4 19V9M10 19V4M16 19v-8M22 19V7',
  cpu: 'M5 5h14v14H5ZM9 9h6v6H9ZM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M19 9h3M2 15h3M19 15h3',
  close: 'M6 6l12 12M6 18 18 6',
  download: 'M12 3v12M7 10l5 5 5-5M4 16v5h16v-5',
  upload: 'M12 15V3M7 8l5-5 5 5M4 16v5h16v-5',
};
function icon(name) {
  return (
    '<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="' +
    (name === 'pause' ? 3 : 1.8) +
    '" fill="' +
    (name === 'play' ? 'currentColor' : 'none') +
    '"><path d="' +
    icons[name] +
    '"/></svg>'
  );
}
const all = (selector) => [...document.querySelectorAll(selector)];
all('[data-icon]').forEach((i) => (i.innerHTML = icon(i.dataset.icon)));
const escapeText = (s) =>
  String(s).replace(/[&<>"]/g, (a) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[a]);
const bytes = (n) => (n < 1024 ? n + ' B' : (n / 1024).toFixed(1) + ' KiB');
const F = (i) => 'F' + String(i + 1).padStart(2, '0');
const disk = new Disk(el('platter')),
  mini = new Network(el('smallGraph'), true),
  large = new Network(el('bigGraph'), false, (i) => {
    stopWalk();
    setNode(i);
  });
const portable = !DATA.token,
  archive = [],
  defaults = () => ({ file: '0', count: 4, mode: 'clean', level: 0, deleted: true });
let state = defaults(),
  page = 'lab',
  trial = null,
  rank = [],
  active = 0,
  custom = null,
  running = false,
  loading = false,
  progress = null,
  revision = 0,
  timer,
  walkTimer,
  request,
  tipTimer;
const current = () => (state.file === 'custom' ? custom : DATA.samples[+state.file]);
const key = () => [state.file, state.count, state.mode, state.level].join('-');
const problem = () =>
  state.mode === 'clean'
    ? 'No damage'
    : state.mode === 'flip'
      ? state.level + ' bit flip' + (state.level === 1 ? '' : 's')
      : state.level + '% overwrite';
function notice(text) {
  clearTimeout(tipTimer);
  el('notice').textContent = text;
  el('notice').hidden = false;
  tipTimer = setTimeout(() => (el('notice').hidden = true), 3800);
}
function modal(title, html) {
  el('modal').classList.toggle('wide', title === 'Run details');
  el('modal').scrollTop = 0;
  el('modalTitle').textContent = title;
  el('modalContent').innerHTML = html;
  if (!el('modal').open) el('modal').showModal();
}
function closeModal() {
  el('modal').close();
}
el('close').onclick = closeModal;
el('modal').onclick = (e) => {
  if (
    (e.target === el('modal') && e.target.getBoundingClientRect().left > e.clientX) ||
    (e.target === el('modal') && e.target.getBoundingClientRect().right < e.clientX)
  )
    closeModal();
};
function help() {
  modal(
    'Using Q-Recover Studio',
    '<p><b>Presenting?</b> Select Demo tour in Recovery lab. Use the highlighted button to advance at your own pace. Manual changes to the case end the tour.</p><p><b>1 · Set up a file.</b> Select a test JPEG and split it into up to eight runs. Each cluster stores 4 KiB. The disk uses 16 tracks with 256 clusters each, starting at the inner ring.</p><p><b>2 · Simulate loss.</b> Switch deletion off to see the stored layout, then on to release the clusters. This models deletion by scattering bytes into free NTFS space. It never deletes a real file. Bit flips change scan bytes. Overwrite replaces whole clusters from the end, rounded up.</p><p><b>3 · Recover.</b> Compare the blind reader’s candidate against the lab original. The graph ranks possible joins. Independent evidence is still required to confirm file integrity.</p><p>' +
      (portable
        ? 'Portable mode uses recorded Q-Recover runs for 312 combinations. The browser recalculates GNN scores. To use your own JPEG, run the local server with <code>python -m phase9.serve</code>'
        : 'Local mode runs the reader in a separate process on a disposable NTFS image. The original file remains unchanged. Uploads stay on this computer.') +
      '</p>',
  );
}
el('help').onclick = help;
el('info').onclick = help;
el('gnnHelp').onclick = () =>
  modal(
    'How to read the graph',
    '<p><b>Nodes</b> represent runs proposed by the reader. They include unrelated JPEG bytes. The 3D layout illustrates connectivity. Cluster numbers give physical locations.</p><p><b>Links</b> show candidate joins. Teal identifies the selected run, purple its highest-ranked non-blocked link, and blue the other nodes. Select any node for its outgoing scores. Self-links mean Stop.</p><p><b>Scores</b> are the softmax of the mean of three prefix GNN logits, including Stop and decoder-blocked actions. The beam search applies further constraints and may reject the highest rank.</p><p>Step through visits candidate nodes in disk order. The reader can reconstruct a file in a different order.</p>',
  );
function navigate(next) {
  stopWalk();
  stopPath();
  page = next;
  for (const id of ['lab', 'gnn', 'race', 'integrity', 'wall', 'history']) el(id).hidden = next !== id;
  all('nav button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.page === next)));
  if (next === 'gnn') showRank();
  if (next === 'history') showHistory();
  refreshScene();
  disk.dirty = true;
  window.scrollTo(0, 0);
}
all('nav button').forEach((b) => (b.onclick = () => navigate(b.dataset.page)));
el('explore').onclick = el('smallGraph').onclick = () => {
  if (!el('explore').disabled) navigate('gnn');
};
all('.back').forEach((b) => (b.onclick = () => navigate('lab')));
function expand() {
  const yes = el('surface').classList.toggle('expanded');
  el('expand').innerHTML = icon(yes ? 'shrink' : 'expand');
  el('expand').title = yes ? 'Exit expanded view' : 'Expand disk';
  el('expand').setAttribute('aria-label', el('expand').title);
  for (let panel of all('.bar,.intro,.workspace>*:not(#surface)')) panel.inert = yes;
  disk.dirty = true;
}
el('expand').onclick = expand;
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && el('surface').classList.contains('expanded') && !el('modal').open) expand();
});
function spin() {
  el('spin').innerHTML = icon(disk.spin ? 'pause' : 'play');
  el('spin').title = disk.spin ? 'Pause rotation' : 'Rotate disk';
  el('spin').setAttribute('aria-label', el('spin').title);
}
el('spin').onclick = () => {
  disk.spin = !disk.spin;
  spin();
};
el('zin').onclick = () => disk.magnify(1.15);
el('zout').onclick = () => disk.magnify(1 / 1.15);
el('home').onclick = () => {
  disk.reset();
  fragments();
};
function view(mode) {
  disk.mode = mode;
  disk.reset();
  el('spin').hidden = mode !== '3d';
  el('hint').textContent = mode === '3d' ? 'Drag to rotate' : 'Drag to pan';
  all('[data-view]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === mode)));
  fragments();
}
all('[data-view]').forEach((b) => (b.onclick = () => view(b.dataset.view)));
function chooser() {
  let files = DATA.samples.concat(custom?.url ? [custom] : []);
  modal(
    'Choose a target file',
    files
      .map(
        (o, i) =>
          '<button class="file" data-file="' +
          (i === 3 ? 'custom' : i) +
          '"><img alt="" src="' +
          o.url +
          '"><span><strong>' +
          escapeText(o.name) +
          '</strong><small>' +
          bytes(o.size) +
          ' · JPEG</small></span>' +
          '</button>',
      )
      .join('') +
      (portable
        ? '<p>Three synthetic originals are included. Use local mode for your own photo.</p>'
        : '<p>Use a baseline JPEG from 32 KiB to 1 MiB, up to 4 megapixels. Your original is never changed.</p><button class="btn" id="pick">' +
          icon('upload') +
          'Import JPEG</button>'),
  );
  all('[data-file]').forEach(
    (b) =>
      (b.onclick = () => {
        state.file = b.dataset.file;
        closeModal();
        change();
      }),
  );
  if (!portable) el('pick').onclick = () => el('upload').click();
}
el('choose').onclick = chooser;
el('upload').onchange = async (e) => {
  const file = e.target.files[0];
  e.target.value = '';
  if (running) return;
  if (!file) return;
  closeModal();
  if (file.size < 32768 || file.size > 1048576) {
    notice('JPEG must be between 32 KiB and 1 MiB.');
    return;
  }

  custom = { blob: file, url: null, name: file.name, size: file.size };
  state.file = 'custom';
  state.deleted = true;
  change();
};
function fillRange(id, value, max, min) {
  const r = el(id);
  r.max = max;
  r.value = value;
  r.style.setProperty('--fill', (100 * (value - min)) / (max - min) + '%');
}
function status() {
  el('connection').textContent = running
    ? 'Running'
    : loading
      ? 'Preparing disk'
      : trial
        ? 'Engine ready'
        : 'Unavailable';
  el('run').disabled = !state.deleted || (!running && (!trial || loading));
  el('run').innerHTML = running ? icon('close') + 'Cancel' : icon('play') + 'Run recovery';
  for (let input of all('#choose,#pieces,#deleted,#amount,[data-mode]')) input.disabled = running;
  el('reset').disabled = running;
  el('explore').disabled = !state.deleted || !trial?.graph.nodes.length;
  el('gnn').setAttribute('aria-busy', String(loading));
  refreshScene();
}
function setup() {
  const item = current();
  el('filename').textContent = item.name;
  el('filemeta').textContent = bytes(item.size) + ' · JPEG';
  el('thumb').hidden = !item.url;
  if (item.url) el('thumb').src = item.url;
  el('n').textContent = state.count;
  fillRange('pieces', state.count, 8, 1);
  el('deleted').setAttribute('aria-checked', String(state.deleted));
  el('deleteNote').textContent = state.deleted
    ? 'Clusters released for recovery.'
    : 'File stored. Enable deletion to recover.';
  all('[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(state.mode === b.dataset.mode)));
  el('severity').hidden = state.mode === 'clean';
  if (state.mode !== 'clean') {
    const vals = DATA.levels[state.mode];
    el('leveltitle').textContent = state.mode === 'flip' ? 'Bits flipped' : 'Tail overwritten';
    el('level').textContent = state.level + (state.mode === 'overwrite' ? '%' : '');
    fillRange('amount', vals.indexOf(state.level), vals.length - 1, 0);
  }
  el('legend').innerHTML = [
    [0, 'Free'],
    [1, 'NTFS'],
    [2, 'Other data'],
    [3, 'JPEG runs'],
    [state.deleted ? 4 : 7, state.deleted ? 'Deleted' : 'Stored'],
    [5, 'Damaged'],
  ]
    .map(([i, n]) => '<span style="--c:' + color[i] + '">' + n + '</span>')
    .join('');
  el('provenance').textContent = portable
    ? 'Portable replay · In-browser GNN'
    : 'Local engine · In-browser GNN';
  status();
}
el('pieces').oninput = (e) => {
  state.count = Number(e.target.value);
  change(true);
};
el('amount').oninput = (e) => {
  state.level = DATA.levels[state.mode][+e.target.value];
  change(true);
};
el('deleted').onclick = () => {
  clearScene();
  state.deleted = !state.deleted;
  if (!trial) return change();
  stopWalk();
  el('outcome').hidden = true;
  setup();
  apply(trial);
};
all('[data-mode]').forEach(
  (b) =>
    (b.onclick = () => {
      state.mode = b.dataset.mode;
      state.level = DATA.levels[state.mode][0];
      change();
    }),
);
el('reset').onclick = () => {
  state = defaults();
  disk.spin = !reduced;
  spin();
  view('3d');
  change();
  notice('Default simulation restored');
};
disk.onSelect = fragments;
function fragments() {
  const list = disk.fragments;
  el('pieceCount').textContent = list.length + ' run' + (list.length === 1 ? '' : 's');
  el('fragmentRows').innerHTML = list
    .map(([a, n], i) => {
      const cells = disk.cells.slice(a, a + n);
      let kind = cells.includes(5) ? 5 : cells.includes(6) ? 6 : state.deleted ? 4 : 7;
      return (
        '<tr class="' +
        (disk.focus === i ? 'marked' : '') +
        '"><td><button aria-label="Inspect fragment ' +
        (i + 1) +
        '">' +
        F(i) +
        '</button></td><td>' +
        a.toLocaleString('en-US') +
        '</td><td>' +
        n +
        '</td><td><span class="swatch" style="--c:' +
        color[kind] +
        '">' +
        kinds[kind] +
        '</span></td></tr>'
      );
    })
    .join('');
  all('#fragmentRows tr').forEach(
    (tr, i) =>
      (tr.onclick = () => {
        disk.select(i);
        fragments();
        if (innerWidth < 890) el('surface').scrollIntoView({ block: 'center' });
      }),
  );
}
function setNode(i) {
  if (!rank[i]) return;
  active = i;
  showRank();
}
function graphData() {
  return state.deleted && trial ? trial.graph : null;
}
function showRank() {
  const g = graphData();
  el('nodes').textContent = g ? g.nodes.length : '—';
  el('edges').textContent = g ? g.arcs.length : '—';
  el('msgs').textContent = g ? g.messages.length : '—';
  if (page !== 'gnn') return;
  el('sourceNode').disabled = el('walk').disabled = !g?.nodes.length;
  if (!g?.nodes.length) {
    el('sourceNode').innerHTML = '';
    el('rank').textContent = loading
      ? 'Preparing candidate graph…'
      : 'Choose a deleted JPEG with remaining fragments in the lab.';
    el('model').textContent = 'No active graph';
    return;
  }
  el('sourceNode').innerHTML = g.nodes
    .map(
      ([a, n], j) =>
        '<option value="' +
        j +
        '">' +
        nodeLabel(j) +
        ' · Cluster ' +
        a +
        ' · ' +
        n +
        ' block' +
        (n === 1 ? '' : 's') +
        '</option>',
    )
    .join('');
  el('sourceNode').value = active;
  const opts = rank[active];
  el('rank').innerHTML = opts
    .map(
      (a) =>
        '<button class="rank" data-node="' +
        a.to +
        '" ' +
        (a.to === active ? 'disabled' : '') +
        '><div class="between"><span>' +
        (a.to === active
          ? 'Stop'
          : nodeLabel(a.to) + ' <em>· ' + (a.blocked ? 'Blocked' : 'C' + g.nodes[a.to][0]) + '</em>') +
        '</span><b>' +
        (100 * a.score).toFixed(2) +
        '%</b></div><div class="progress"><div style="width:' +
        100 * a.score +
        '%"></div></div></button>',
    )
    .join('');
  el('rank').scrollTop = 0;
  all('.rank').forEach(
    (b) =>
      (b.onclick = () => {
        stopWalk();
        setNode(+b.dataset.node);
      }),
  );
  el('model').innerHTML = [
    ['Candidate runs', g.nodes.length],
    ['Scored actions', g.arcs.length],
    ['Prefix messages', g.messages.length],
    ['Checkpoints', DATA.nets.length],
    ['Search budget', '512 calls / header'],
  ]
    .map(([a, b]) => '<div><small>' + a + '</small><strong>' + b + '</strong></div>')
    .join('');
}
el('recenter').onclick = () => large.reset();
el('sourceNode').onchange = (e) => {
  stopWalk();
  setNode(+e.target.value);
};
function stopWalk() {
  clearInterval(walkTimer);
  walkTimer = null;
  el('walk').innerHTML = icon('play') + 'Step through';
}
el('walk').onclick = () => {
  stopPath();
  if (walkTimer) {
    stopWalk();
    return;
  }
  el('walk').innerHTML = icon('pause') + 'Pause';
  walkTimer = setInterval(() => setNode((active + 1) % rank.length), 1350);
};
async function fetchTrial(signal) {
  const response = await fetch('/trial/' + key(), {
    method: 'POST',
    body: state.file === 'custom' ? custom.blob : null,
    signal,
    headers: { 'X-Studio-Key': DATA.token },
  });
  if (!response.ok)
    throw Error(
      response.status === 422
        ? 'This JPEG is unsupported. Use a baseline JPEG with one scan.'
        : response.status === 429
          ? 'The reader is busy. Retry shortly.'
          : 'The reader could not finish this run.',
    );
  return await response.json();
}
function apply(t) {
  if (state.file !== 'custom' && current().hash !== t.original)
    throw Error('Sample does not match the recorded input.');
  const calculated = predict(t.graph, DATA.nets);
  if (state.file === 'custom') {
    custom.url = t.thumbnail;
    el('thumb').src = custom.url;
    el('thumb').hidden = false;
  }
  trial = t;
  rank = calculated;
  active = Math.max(
    0,
    t.graph.nodes.findIndex(([a]) => a === t.runs[0][0]),
  );
  disk.update(t.runs, t.faults, state.deleted);
  fragments();
  showRank();
}
function change(delay = false) {
  clearScene();
  revision++;
  const rev = revision;
  stopWalk();
  clearTimeout(timer);
  request?.abort();
  request = new AbortController();
  el('outcome').hidden = true;
  trial = null;
  rank = [];
  loading = true;
  progress = null;
  setup();
  if (!portable) {
    disk.update([], [], state.deleted);
    fragments();
    showRank();
  }
  const prepare = async () => {
    try {
      const t = portable ? DATA.traces[key()] : await fetchTrial(request.signal);
      if (revision !== rev) return;
      apply(t);
    } catch (e) {
      if (revision === rev) {
        leaveTour();
        notice(e.message);
        if (state.file === 'custom' && !custom.url) {
          custom = null;
          state.file = '0';
          change();
        }
      }
    } finally {
      if (revision === rev) {
        loading = false;
        status();
      }
    }
  };
  if (delay && !portable) timer = setTimeout(prepare, 240);
  else return prepare();
}
function details(entry) {
  const result = entry.result;
  const candidate = result?.exact ? entry.thumbnail : result?.preview;
  const comparison = candidate
    ? '<div class="compare"><figure><img alt="Lab original" src="' +
      entry.thumbnail +
      '"><figcaption>Original</figcaption></figure><figure><img alt="Reader candidate" src="' +
      candidate +
      '"><figcaption>Review candidate</figcaption></figure></div><p><b>' +
      result.different.toLocaleString('en-US') +
      ' differing byte' +
      (result.different === 1 ? '' : 's') +
      '</b> · Full files compared before resizing for display.</p>'
    : '';
  const fact = (title, value) =>
    '<p><b>' + title + '</b><code>' + escapeText(value || 'No output') + '</code></p>';
  modal(
    'Run details',
    '<h3>' +
      escapeText(entry.name) +
      ' · ' +
      entry.title +
      '</h3>' +
      comparison +
      '<p>' +
      entry.message +
      '</p><p>' +
      entry.count +
      (entry.count === 1 ? ' fragment · ' : ' fragments · ') +
      entry.damage +
      ' · ' +
      entry.calls +
      ' beam evaluations</p>' +
      fact('Original SHA-256', entry.original) +
      fact('Simulated file SHA-256', entry.payload) +
      fact('Candidate or prefix SHA-256', result?.hash) +
      fact('NTFS image SHA-256', entry.volume) +
      fact('Physical byte ranges', result?.extents.map(([a, n]) => a + ' + ' + n + ' bytes').join(' / ')) +
      '<p>The lab compares bytes after the blind search. Every complete output requires independent verification.</p>',
  );
}
function saveRun() {
  const result = trial.rows.find((r) => r.cluster === trial.runs[0][0]),
    matches = result?.exact;
  const [title, message] = matches
    ? [
        'Exact match',
        'All ' +
          bytes(result.size) +
          ' matched the original after the blind run. The reader held the candidate for review.',
      ]
    : result?.state === 'review'
      ? [
          'Byte mismatch',
          'The JPEG decodes, but its bytes differ from the original. ' +
            (result.warning ? 'A visual check raised a warning.' : 'No visual warning was raised.'),
        ]
      : result?.state === 'partial'
        ? [
            'Partial recovery',
            bytes(result.size) +
              ' retained. ' +
              (result.prefix
                ? 'The prefix matches the original.'
                : 'The retained prefix differs from the original.'),
          ]
        : ['No full recovery', 'No complete candidate survived the reader’s checks at this header.'];
  const entry = {
    name: current().name,
    time: new Date().toISOString(),
    title,
    message,
    count: state.count,
    damage: problem(),
    calls: result?.calls || 0,
    original: trial.original,
    thumbnail: trial.thumbnail || current().thumbnail,
    payload: trial.payload,
    volume: trial.source,
    result: result || null,
    mode: portable ? 'recorded' : 'local',
    faults: trial.faults,
    readers: trial.race.map((r, i) => ({ reader: readers[i], ...r })),
    runs: trial.runs,
    nodes: trial.graph.nodes.length,
    actions: trial.graph.arcs.length,
  };
  lastRun = entry;
  archive.unshift(entry);
  archive.length = Math.min(archive.length, 20);
  disk.update(trial.runs, trial.faults, true, result?.extents || []);
  fragments();
  if (result?.extents.length) el('legend').innerHTML += '<span style="--c:' + color[6] + '">Read back</span>';
  const box = el('outcome');
  box.classList.toggle('bad', !matches);
  box.innerHTML =
    '<div class="between"><div><h3>' +
    title +
    '</h3><p>' +
    message +
    '</p></div><button id="detailRun" class="btn small">View details ' +
    icon('inspect') +
    '</button></div>';
  el('detailRun').onclick = () => details(entry);
  if (page === 'history') showHistory();
  refreshScene();
}
function endRun() {
  running = false;
  progress = null;
  status();
  disk.dirty = true;
}
el('run').onclick = async () => {
  if (running) {
    leaveTour();
    revision++;
    request?.abort();
    endRun();
    el('outcome').hidden = true;
    notice('Run cancelled');
    return;
  }
  if (!state.deleted || !trial) return;
  clearScene();
  const rev = ++revision;
  running = true;
  setup();
  apply(trial);
  const box = el('outcome');
  box.hidden = false;
  box.classList.remove('bad');
  box.innerHTML =
    '<h3 id="step">Reading the virtual volume…</h3><p id="stageMessage"></p><div class="progress"><div id="bar" style="width:0"></div></div>';
  if (!portable) {
    request = new AbortController();
    try {
      const data = await fetchTrial(request.signal);
      if (rev !== revision) return;
      apply(data);
    } catch (e) {
      if (rev === revision) {
        leaveTour();
        endRun();
        box.hidden = true;
        notice(e.message);
      }
      return;
    }
  }
  const g = trial.graph,
    begin = performance.now(),
    duration = reduced ? 750 : 3700;
  const stages = [
    'Reading free clusters',
    'Ranking candidate joins',
    'Checking beam search results',
    'Comparing original bytes',
  ];
  const labels = [
    '4,096 clusters on the virtual disk',
    g.arcs.length + ' actions scored by three prefix networks',
    trial.rows.reduce((sum, r) => sum + r.calls, 0) + ' beam evaluations',
    'Independent lab comparison',
  ];
  const draw = (t) => {
    if (rev !== revision) return;
    progress = clamp((t - begin) / duration, 0, 1);
    const s = Math.min(3, Math.floor(progress * 4));
    el('step').textContent = stages[s];
    el('stageMessage').textContent = labels[s] + (portable ? ' · Recorded run' : ' · Run playback');
    el('bar').style.width = 100 * progress + '%';
    if (s === 1 && rank.length && page === 'lab')
      active = Math.floor(progress * 4 * rank.length) % rank.length;
    if (progress < 1) {
      requestAnimationFrame(draw);
      return;
    }
    endRun();
    active = Math.max(
      0,
      g.nodes.findIndex(([a]) => a === trial.runs[0][0]),
    );
    showRank();
    saveRun();
    if (scene < 0 && page === 'lab' && box.getBoundingClientRect().bottom > innerHeight)
      box.scrollIntoView({ block: 'center', behavior: reduced ? 'instant' : 'smooth' });
  };
  requestAnimationFrame(draw);
};
function showHistory() {
  el('export').disabled = el('clear').disabled = !archive.length;
  el('rows').innerHTML = archive.length
    ? archive
        .map(
          (r, i) =>
            '<div class="event"><div><strong>' +
            escapeText(r.name) +
            '</strong><p>' +
            new Date(r.time).toLocaleTimeString() +
            ' · ' +
            r.count +
            (r.count === 1 ? ' fragment · ' : ' fragments · ') +
            r.damage +
            '</p>' +
            (r.signedCheck?.status === 'verified_repair'
              ? '<span class="signBadge">Signed repair verified separately</span>'
              : '') +
            '</div><span class="swatch" style="--c:' +
            (r.result?.exact ? color[6] : color[5]) +
            '">' +
            r.title +
            '</span><button data-record="' +
            i +
            '" class="btn small">Details ' +
            icon('inspect') +
            '</button></div>',
        )
        .join('')
    : '<div class="empty"><h3>No runs yet</h3><p>Run a recovery to see its outcome here.</p><button id="toLab" class="btn">Open recovery lab</button></div>';
  if (!archive.length) el('toLab').onclick = () => navigate('lab');
  all('[data-record]').forEach((b) => (b.onclick = () => details(archive[b.dataset.record])));
}
el('clear').onclick = () => {
  archive.length = 0;
  showHistory();
};
el('export').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          { automaticApprovals: 0, runs: archive },
          (key, value) => (['thumbnail', 'preview'].includes(key) ? undefined : value),
          2,
        ),
      ],
      { type: 'application/json' },
    ),
  );
  a.download = 'Q-Recover-runs.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
let last = 0;
function loop(t) {
  requestAnimationFrame(loop);
  if (document.hidden || t - last < 30) return;
  const dt = Math.min(t - last, 100);
  last = t;
  const time = reduced ? 0 : t;
  updatePlaybacks(t);
  paintWall(t);
  if (page === 'lab') {
    disk.tick(time, dt, progress);
    if (!el('surface').classList.contains('expanded')) mini.draw(time, graphData(), rank, active);
  } else if (page === 'gnn') large.draw(time, graphData(), rank, active, route.slice(0, reveal));
}
async function boot() {
  document.body.inert = true;
  try {
    if (portable) {
      el('connection').textContent = 'Loading runs';
      const packed = Uint8Array.from(atob(DATA.packed), (c) => c.charCodeAt(0));
      const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'));
      DATA.traces = await new Response(stream).json();
      delete DATA.packed;
    }
    spin();
    change();
    requestAnimationFrame(loop);
    document.body.inert = false;
  } catch (e) {
    el('connection').textContent = 'Unavailable';
    el('notice').hidden = false;
    el('notice').textContent = 'Cannot load the studio. Open the complete HTML in an up-to-date browser.';
    console.error(e);
  }
}
