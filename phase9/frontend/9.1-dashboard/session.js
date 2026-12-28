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
