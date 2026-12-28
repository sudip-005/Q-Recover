// Presentation controls share the same active experiment as the recovery lab.
const readers = ['Q-Recover', 'Phase 3', 'PhotoRec'];
const results = {
  exact: 'Exact bytes',
  different: 'Byte mismatch',
  partial: 'Partial',
  none: 'No output',
  unavailable: 'Unavailable',
};
const colors = ['#55ebcc', '#84adff', '#b59af9'];
let lastRun = null,
  scene = -1,
  route = [],
  reveal = 0,
  routeClock = 0,
  raceStart = null,
  proofVersion = 0;
const rowInfo = (name, value) =>
  '<div class="lineItem"><span>' + name + '</span><strong>' + value + '</strong></div>';
const note = () =>
  !state.deleted
    ? 'Enable deletion in Recovery lab.'
    : loading
      ? 'Preparing the disk…'
      : !trial
        ? 'Choose another file in Recovery lab.'
        : running
          ? 'Running recovery…'
          : 'Run recovery to inspect the current case.';
function clearScene() {
  lastRun = null;
  proofVersion++;
  stopPath();
  route = [];
  reveal = 0;
  raceStart = null;
}
function refreshScene() {
  for (const node of all('.caseName'))
    node.textContent = [
      current().name,
      state.count + (state.count === 1 ? ' fragment' : ' fragments'),
      problem(),
    ].join('  ·  ');
  for (const btn of all('#verifyRun,#wallRun,#startRace')) {
    btn.disabled = el('run').disabled;
    btn.innerHTML = running
      ? 'Cancel'
      : icon('play') + (btn.id === 'startRace' ? (lastRun ? 'Replay race' : 'Start race') : 'Run recovery');
  }
  if (scene >= 0) {
    const done = lastRun && [1, 4, 5].includes(scene) ? '  ·  ' + lastRun.title : '';
    el('position').textContent = 'DEMO TOUR  /  ' + (scene + 1) + ' OF ' + scenes.length + done;
  }
  el('tour').disabled = running || loading;
  el('nextScene').disabled = running || loading;
  if (page === 'gnn') renderPath();
  if (page === 'race') prepareRace();
  if (page === 'integrity') integrity();
}
for (const button of all('#verifyRun,#wallRun')) button.onclick = () => el('run').click();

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

// Trace the actual ordered reader extents. Never infer a path from the highest softmax.
function stopPath() {
  clearInterval(routeClock);
  routeClock = 0;
  reveal = route.length;
  el('pathPlay').textContent = 'Play path';
}
function renderPath() {
  const g = graphData();
  route = (lastRun?.result?.extents || []).map(
    ([start]) => g?.nodes.findIndex(([a]) => a * 4096 === start) ?? -1,
  );
  if (route.includes(-1)) route = [];
  reveal = route.length;
  el('pathPlay').disabled = !route.length;
  el('pathNodes').innerHTML = route
    .map(
      (v, i) =>
        '<button class="hop" data-hop="' +
        i +
        '"><small>' +
        String(i + 1).padStart(2, '0') +
        '</small>' +
        nodeLabel(v) +
        ' · C' +
        g.nodes[v][0] +
        '</button>',
    )
    .join('');
  for (const b of all('[data-hop]'))
    b.onclick = () => {
      stopWalk();
      stopPath();
      reveal = Number(b.dataset.hop) + 1;
      lightPath();
    };
  el('pathNote').textContent = route.length
    ? lastRun.title +
      ' · ' +
      lastRun.calls +
      ' beam evaluations. Gold follows the exported byte ranges. Dashed red links are decoder-blocked actions from the selected node.'
    : lastRun
      ? 'No mapped output path. Unrelated candidate nodes can remain.'
      : note();
  markHops();
}
function markHops() {
  all('[data-hop]').forEach((b, i) => b.classList.toggle('lit', i < reveal));
}
function lightPath() {
  setNode(route[reveal - 1]);
  markHops();
}
el('pathPlay').onclick = () => {
  if (routeClock) {
    stopPath();
    markHops();
    return;
  }
  stopWalk();
  reveal = 1;
  lightPath();
  if (route.length < 2) return;
  el('pathPlay').textContent = 'Show all';
  routeClock = setInterval(() => {
    reveal++;
    lightPath();
    if (reveal >= route.length) stopPath();
  }, 1100);
};
function updatePlaybacks(t) {
  if (page === 'race') {
    if (running) paintRace(progress || 0);
    else if (raceStart !== null) {
      const fraction = clamp((t - raceStart) / (reduced ? 400 : 3400), 0, 1);
      paintRace(fraction);
      if (fraction === 1) {
        raceStart = null;
        prepareRace();
      }
    }
  }
}

// Reassemble only the output of the blind reader. Original bytes are never used to fill gaps.
function showBits(before, after) {
  const bits = (value, other) =>
    Array.from(value.toString(2).padStart(8, '0'), (digit, i) => {
      const changed = (value ^ other) & (128 >> i);
      return changed ? '<mark>' + digit + '</mark>' : digit;
    }).join('');
  el('bits').innerHTML =
    '<div>Read <b>' +
    bits(before, after) +
    '</b></div><div>Repaired <b>' +
    bits(after, before) +
    '</b></div>';
  el('bits').hidden = false;
}
const unpack = (str) => Uint8Array.from(atob(str), (c) => c.charCodeAt(0));
function outputBytes(t) {
  const encoded = t.output.map((c) => unpack(typeof c === 'number' ? DATA.pool[c] : c));
  const data = new Uint8Array(encoded.reduce((s, c) => s + c.length, 0));
  let pos = 0;
  for (const c of encoded) {
    data.set(c, pos);
    pos += c.length;
  }
  return data;
}
const hex = (buf) => Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
const digest = async (data) => hex(await crypto.subtle.digest('SHA-256', data));
async function verifySigned(source, proof, expected) {
  const record = unpack(proof.record),
    key = unpack(proof.public);
  if (
    record.length !== 91 ||
    key.length !== 32 ||
    hex(record.slice(0, 14)) !== 'ffef0059515265636f7665720001'
  )
    throw Error('The protection record is invalid.');
  const header = record.subarray(0, 27),
    view = new DataView(header.buffer);
  if (view.getUint32(14) !== source.length || view.getUint32(18) > source.length)
    throw Error('Record length mismatch.');
  const body = source.slice();
  const correction = proof.correction;
  if (correction) {
    const { original_offset: at, xor_mask: mask } = correction;
    if (
      !Number.isInteger(at) ||
      at < 0 ||
      at >= body.length ||
      !Number.isInteger(mask) ||
      mask <= 0 ||
      mask > 128 ||
      mask & (mask - 1)
    )
      throw Error('Invalid correction.');
    body[at] ^= mask;
  }
  const signed = new Uint8Array(header.length + body.length);
  signed.set(header);
  signed.set(body, header.length);
  const publicKey = await crypto.subtle.importKey('raw', key, 'Ed25519', false, ['verify']);
  if (
    !(await crypto.subtle.verify('Ed25519', publicKey, record.subarray(27), signed)) ||
    (await digest(body)) !== expected ||
    proof.restored !== expected
  )
    throw Error('The signed record could not confirm the file. Export remains locked.');
  return body;
}
function downloadVerified(data) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data], { type: 'image/jpeg' }));
  a.download = 'Q-Recover-verified.jpg';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2500);
}
function integrity() {
  const version = ++proofVersion,
    box = el('proofPanel'),
    entry = lastRun;
  if (!entry) {
    box.innerHTML =
      '<article class="panel empty"><h3>Check the recovered bytes</h3><p>' + note() + '</p></article>';
    return;
  }
  const r = entry.result,
    full = r?.state === 'review',
    thumb = entry.thumbnail,
    candidate = r?.exact ? thumb : r?.preview;
  const banner = (s, t) => '<div class="between"><h2>' + s + '</h2><span class="tag">' + t + '</span></div>';
  box.innerHTML =
    '<div class="workspace"><article class="panel"><div class="head"><h2>Visual comparison</h2><span class="tag">' +
    entry.title +
    '</span></div><div class="inset"><div class="compare"><figure><img alt="Original" src="' +
    thumb +
    '"><figcaption>Original</figcaption></figure><figure>' +
    (candidate
      ? '<img alt="Review candidate" src="' + candidate + '">'
      : '<div class="missing">No complete JPEG</div>') +
    '<figcaption>Blind output</figcaption></figure></div><p>' +
    entry.message +
    '</p><div class="checks">' +
    rowInfo('Complete JPEG', full ? 'Yes' : 'No') +
    rowInfo('Reader warning', full ? (r.warning ? 'Raised' : 'None') : '—') +
    rowInfo('Different bytes', full ? r.different.toLocaleString('en-US') : '—') +
    rowInfo('Blind approval', 'Disabled') +
    '</div><p class="muted">Original SHA-256</p><code>' +
    entry.original +
    '</code><p class="muted">Output SHA-256 · browser check</p><code id="actualDigest">Checking…</code></div></article>' +
    '<div class="stack"><article class="panel inset">' +
    banner('Compare a hash', 'SHA-256') +
    '<p class="muted">Compare the full output to a value saved before loss. The default is the lab original.</p><label for="reference">Expected digest</label><input id="reference" maxlength="64" spellcheck="false" autocomplete="off" value="' +
    entry.original +
    '"><button class="btn" disabled id="checkHash">Check hash</button><p id="hashResult" role="status"></p></article>' +
    '<article class="panel inset">' +
    banner('Signed protection', 'Ed25519') +
    '<p class="muted">Before simulating loss, the lab saved a signed record and public key separately. A single changed bit can be corrected only when the resulting signature verifies.</p><button class="btn primary" id="proofCheck" disabled>Verify signed copy</button><p role="status" id="proofText"></p><div hidden id="bits"></div><button hidden id="downloadGood" class="btn">' +
    icon('download') +
    'Download verified JPEG</button></article></div></div>';
  const proof = trial.proof;
  const describe = (s) => {
    el('proofText').textContent = s;
  };
  if (!r?.size) {
    el('actualDigest').textContent = 'No bytes to check';
    describe('No candidate. Recovery is unavailable.');
    return;
  }
  if (!window.crypto?.subtle) {
    el('actualDigest').textContent = 'Browser verification unavailable. Use HTTPS or localhost.';
    describe('Export locked.');
    return;
  }
  const buf = outputBytes(trial);
  digest(buf)
    .then((hash) => {
      if (version !== proofVersion) return;
      if (hash !== r.hash || buf.length !== r.size) throw Error('Trace mismatch');
      el('actualDigest').textContent = hash;
      if (!full) {
        describe('Only a prefix survived. Missing bytes cannot be restored by this check.');
        el('hashResult').textContent = 'Full-file comparison unavailable.';
        return;
      }
      const check = el('checkHash');
      check.disabled = false;
      el('reference').oninput = () => {
        el('hashResult').textContent = '';
      };
      check.onclick = () => {
        const expected = el('reference').value.trim().toLowerCase(),
          msg = el('hashResult');
        msg.className = expected === hash ? 'pass' : 'attention';
        msg.textContent = !/^[0-9a-f]{64}$/.test(expected)
          ? 'Enter 64 hexadecimal characters.'
          : expected === hash
            ? 'Matches the supplied digest.'
            : 'Digest mismatch. Keep this candidate under review.';
      };
      check.click();
      el('proofCheck').disabled = false;
      el('proofCheck').onclick = async () => {
        el('proofCheck').disabled = true;
        describe('Verifying signature…');
        try {
          const verified = await verifySigned(buf, proof, entry.original);
          if (version !== proofVersion) return;
          const correction = proof.correction;
          describe(
            (correction
              ? 'Corrected one bit at byte offset ' + correction.original_offset + '. '
              : 'No repair needed. ') + 'Signature and original SHA-256 verified.',
          );
          el('proofText').className = 'pass';
          if (correction) showBits(buf[correction.original_offset], verified[correction.original_offset]);
          el('downloadGood').hidden = false;
          el('downloadGood').onclick = () => downloadVerified(verified);
          entry.signedCheck = { status: proof.status, correction, hash: proof.restored };
        } catch (e) {
          if (version !== proofVersion) return;
          el('proofText').className = 'attention';
          describe(
            e.name === 'NotSupportedError'
              ? 'This browser lacks Ed25519 verification. Export locked.'
              : 'Signature verification failed. Export locked.',
          );
          entry.signedCheck = { status: 'unverified' };
        }
      };
    })
    .catch(() => {
      if (version === proofVersion) {
        el('actualDigest').textContent = 'Output failed validation.';
        describe('Export locked.');
      }
    });
}

// A predictable presentation sequence with no timed slide changes.
const scenes = [
  [
    'Where is the file?',
    'Blue Ridge.jpg occupies five runs. Drag the platter or switch to 2D. The five labels identify the pieces of the same photo.',
    'Delete & recover',
  ],
  [
    'Release the clusters',
    'Deletion releases the clusters. The reader searches the free space without the original or its file map.',
    'Show 3D path',
  ],
  [
    'Follow the reader',
    'Gold follows the exported pieces in file order. Select a node to see competing links. Red dashes show decoder blocks.',
    'Race readers',
  ],
  [
    'Which reader recovered it?',
    'All three readers scanned the same disk. Check the output as well as the time. The study below covers a separate set of 83 volumes.',
    'Flip one bit',
  ],
  [
    'Can you trust your eyes?',
    'Both images can look alike. Compare the digests and press Verify signed copy to test a record saved before loss. Only a verified result can be downloaded.',
    'Overwrite tail',
  ],
  [
    'What was lost?',
    'The final clusters were overwritten. Red lights mark damage. The reader can keep a prefix, but the signature cannot recreate missing bytes.',
    'Show history',
  ],
  [
    'Compare your runs',
    'Inspect the clean, one-bit and overwrite cases. Export JSON to keep a record of the results without the photos.',
    'Finish',
  ],
];
function leaveTour() {
  scene = -1;
  el('guide').hidden = true;
  el('tour').hidden = false;
}
async function preset(count, mode, level, deleted, pageId) {
  state = { file: '0', count, mode, level, deleted };
  clearScene();
  navigate(pageId);
  await change();
  if (scene < 0 || !trial) return;
  if (deleted) el('run').click();
}
async function nextScene() {
  if (loading || running) return;
  if (++scene === scenes.length) {
    leaveTour();
    navigate('lab');
    el('reset').click();
    return;
  }
  const [title, script, action] = scenes[scene];
  el('tour').hidden = true;
  el('guide').hidden = false;
  el('position').textContent = 'DEMO TOUR  /  ' + (scene + 1) + ' OF ' + scenes.length;
  el('cue').textContent = title;
  el('script').textContent = script;
  el('nextScene').textContent = action;
  if (scene === 0) {
    view('3d');
    disk.spin = !reduced;
    spin();
    await preset(5, 'clean', 0, false, 'lab');
  } else if (scene === 1) {
    navigate('lab');
    if (!state.deleted) el('deleted').click();
    el('run').click();
  } else if (scene === 2) {
    navigate('gnn');
    el('pathPlay').click();
  } else if (scene === 3) {
    navigate('race');
    el('startRace').click();
  } else if (scene === 4) await preset(4, 'flip', 1, true, 'integrity');
  else if (scene === 5) await preset(4, 'overwrite', 25, true, 'wall');
  else navigate('history');
  window.scrollTo(0, 0);
}
el('tour').onclick = el('nextScene').onclick = nextScene;
el('exitTour').onclick = leaveTour;
for (const control of all(
  'nav button,.back,#choose,#deleted,#reset,#types button,#pieces,#amount,#explore,#smallGraph',
)) {
  control.addEventListener(control.tagName === 'INPUT' ? 'input' : 'click', (e) => {
    if (e.isTrusted) leaveTour();
  });
}
