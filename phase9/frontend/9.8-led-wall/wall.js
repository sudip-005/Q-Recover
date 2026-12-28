// The virtual matrix and the serial interface consume exactly the same 256 values.
const lights = [
  '#19283c',
  '#3c78ca',
  '#18aeaf',
  '#699dfc',
  '#af84fa',
  '#ff695f',
  '#4bf3c3',
  '#89d7ff',
  '#ffcf84',
];
let serialPort = null,
  serialWriter = null,
  sending = false,
  lastFrame = 0;
function frameCodes(cells, fraction) {
  const codes = new Uint8Array(256),
    priority = [0, 1, 2, 3, 5, 7, 6, 4];
  for (let i = 0; i < cells.length; i++) {
    const k = i >> 4;
    if (priority[cells[i]] > priority[codes[k]]) codes[k] = cells[i];
  }
  if (fraction !== null) {
    const index = Math.floor(255 * fraction);
    if (codes[index] !== 5) codes[index] = 8;
  }
  return codes;
}
function packet(frame) {
  if (frame.length !== 256 || frame.some((v) => !Number.isInteger(v) || v < 0 || v > 8))
    throw Error('Invalid LED frame');
  const sum = frame.reduce((acc, n) => (acc + n) & 255, 0);
  return new TextEncoder().encode('QR1:' + frame.join('') + ':' + sum.toString(16).padStart(2, '0') + '\n');
}
async function disconnectPanel() {
  const w = serialWriter,
    p = serialPort;
  serialWriter = null;
  serialPort = null;
  el('serialState').textContent = 'Virtual only';
  el('serial').textContent = 'Connect ESP32';
  if (w) {
    try {
      w.releaseLock();
    } catch {}
  }
  if (p) {
    try {
      await p.close();
    } catch {}
  }
}
function drawPanel(frame) {
  const ctx = el('ledScreen').getContext('2d');
  ctx.clearRect(0, 0, 600, 600);
  frame.forEach((code, i) => {
    const x = (i % 16) * 36 + 30,
      y = Math.floor(i / 16) * 36 + 30;
    ctx.fillStyle = lights[code];
    ctx.shadowColor = lights[code];
    ctx.shadowBlur = code ? 16 : 0;
    ctx.beginPath();
    ctx.arc(x, y, 12, 0, TAU);
    ctx.fill();
    ctx.shadowBlur = 0;
    if (code) {
      ctx.fillStyle = '#fff4';
      ctx.beginPath();
      ctx.arc(x - 2, y - 3, 6, 0, TAU);
      ctx.fill();
    }
  });
  el('ledTitle').textContent = running
    ? 'Recovering…'
    : lastRun?.title || (state.deleted ? 'Clusters released' : 'File stored');
  el('ledText').textContent = running
    ? 'Playback · ' + Math.floor((progress || 0) * 100) + '%'
    : lastRun?.message || (trial ? 'Each row spans 256 logical clusters.' : 'Preparing the case.');
  el('ledMode').textContent = running ? 'Scanning' : '16 × 16';
  const groups = [4, 5, 6, 7]
    .map((i) => [kinds[i], disk.cells.filter((v) => v === i).length])
    .filter(([, n]) => n);
  const stats = groups.map(([name, n]) => rowInfo(name + ' clusters', n)).join('');
  if (el('ledStats').innerHTML !== stats) el('ledStats').innerHTML = stats;
}
function paintWall(t) {
  if ((page !== 'wall' && !serialWriter) || t - lastFrame < 105) return;
  lastFrame = t;
  const frame = frameCodes(disk.cells, progress);
  if (page === 'wall') drawPanel(frame);
  if (serialWriter && !sending) {
    const currentWriter = serialWriter;
    sending = true;
    currentWriter
      .write(packet(frame))
      .catch(() => {
        if (currentWriter === serialWriter) {
          disconnectPanel();
          notice('Panel disconnected. Virtual display remains active.');
        }
      })
      .finally(() => (sending = false));
  }
}
el('ledLegend').innerHTML = [1, 2, 3, 4, 5, 6, 7, 8]
  .map((i) => '<span style="--c:' + lights[i] + '">' + (kinds[i] || 'Scan') + '</span>')
  .join('');
if (!navigator.serial || !window.isSecureContext) {
  el('serial').disabled = true;
  el('serialNote').textContent =
    'Virtual mode is active. Hardware needs a desktop browser with Web Serial on HTTPS or localhost.';
}
el('serial').onclick = async () => {
  el('serial').disabled = true;
  try {
    if (serialPort) {
      await disconnectPanel();
      return;
    }
    const p = await navigator.serial.requestPort();
    serialPort = p;
    await p.open({ baudRate: 115200 });
    serialWriter = p.writable.getWriter();
    el('serial').textContent = 'Disconnect';
    el('serialState').textContent = 'USB open';
  } catch (e) {
    await disconnectPanel();
    if (e.name !== 'NotFoundError')
      notice('Cannot open the serial port. Use localhost, close the serial monitor and try again.');
  } finally {
    el('serial').disabled = false;
  }
};
navigator.serial?.addEventListener('disconnect', (e) => {
  if (e.target === serialPort) disconnectPanel();
});
window.addEventListener('pagehide', disconnectPanel);
