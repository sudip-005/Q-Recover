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
