// Durations came from serial measurements. Show them on a shared time axis.
function prepareRace() {
  el('raceStats').hidden = raceStart !== null;
  el('raceKind').textContent = portable ? 'Recorded' : 'Local';
  el('lanes').innerHTML = readers
    .map(
      (name, i) =>
        '<div class="lane" style="--accent:' +
        colors[i] +
        '"><div class="between"><strong>' +
        name +
        '</strong><span></span></div><div class="track"><div></div></div><div class="between"><small></small><b></b></div></div>',
    )
    .join('');
  el('timing').textContent =
    'One measurement per reader on the same image. The animation scales their elapsed times. Hardware, caching and process startup affect timing.';
  if (!lastRun) {
    el('raceStats').textContent = note();
    paintRace(running ? progress || 0 : 0);
  } else {
    paintRace(raceStart === null ? 1 : 0);
    el('raceStats').innerHTML =
      readers
        .map((name, i) => {
          const r = trial.race[i];
          return (
            '<details class="reader"><summary>' +
            name +
            '</summary>' +
            rowInfo('Output', results[r.status]) +
            rowInfo('Bytes', r.size?.toLocaleString('en-US') ?? '—') +
            (r.hash
              ? '<p class="muted">SHA-256</p><code>' +
                r.hash +
                '</code><p class="muted">Source offset + length in bytes</p><code>' +
                r.extents.map((a) => a.join(' + ')).join(' / ') +
                '</code>'
              : '') +
            '</details>'
          );
        })
        .join('') +
      '<p class="muted">Shared NTFS image · SHA-256</p><code>' +
      trial.source +
      '</code>';
    el('raceStats').firstElementChild.open = true;
  }
}
function paintRace(f) {
  const values = trial?.race || [],
    longest = Math.max(1, ...values.map((r) => r.ms || 0));
  all('.lane').forEach((lane, i) => {
    const r = values[i],
      unavailable = r?.status === 'unavailable';
    const elapsed = f * longest,
      finished = !!r && !unavailable && f > 0 && elapsed >= r.ms;
    lane.querySelector('.track div').style.width =
      (r && !unavailable ? 100 * Math.min(elapsed / r.ms, 1) : 0) + '%';
    lane.querySelector('span').textContent = unavailable
      ? 'Unavailable'
      : finished
        ? r.ms.toFixed(1) + ' ms'
        : f
          ? elapsed.toFixed(0) + ' ms'
          : 'Ready';
    lane.querySelector('small').textContent = unavailable
      ? 'PhotoRec is missing or could not run.'
      : finished
        ? r.size.toLocaleString('en-US') + ' bytes'
        : f
          ? 'Reading…'
          : 'Waiting for race';
    const badge = lane.querySelector('b');
    badge.textContent = finished ? results[r.status] : '';
    badge.className = finished && r.status === 'exact' ? 'pass' : 'attention';
  });
}
el('startRace').onclick = () => {
  if (!lastRun || running) return el('run').click();
  raceStart = performance.now();
  paintRace(0);
  el('raceStats').hidden = false;
  el('raceStats').innerHTML =
    '<p>Comparing elapsed times…</p><p class="muted">Each reader sees the same 16 MiB image. A fast finish can still leave the target missing.</p>';
};
function benchmarkView(i) {
  all('#metric button').forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
  el('bench').innerHTML = DATA.benchmark.readers
    .map((r, j) => {
      const [n, total] = r[i + 1],
        pct = ((100 * n) / total).toFixed(2);
      return (
        '<div style="--accent:' +
        colors[j] +
        '"><div class="between"><b>' +
        r[0] +
        '</b><strong>' +
        pct +
        '%</strong></div><div class="track"><div style="width:' +
        pct +
        '%"></div></div><small>' +
        n +
        ' / ' +
        total +
        ' exact · ' +
        r[3] +
        ' wrong full outputs overall</small></div>'
      );
    })
    .join('');
  el('benchNote').textContent =
    'Historical results on 83 volumes. ' +
    (i
      ? 'All placements include 192 damaged or unavailable instances.'
      : 'Intact placements exclude damaged and unavailable instances.') +
    ' The three demo photos are outside this benchmark.';
  el('solvers').innerHTML = DATA.benchmark.solvers.map((v) => rowInfo(...v)).join('');
}
all('#metric button').forEach((b, i) => (b.onclick = () => benchmarkView(i)));
benchmarkView(0);
