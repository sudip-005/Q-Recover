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
