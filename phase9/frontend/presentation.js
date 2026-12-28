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
