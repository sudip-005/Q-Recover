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
