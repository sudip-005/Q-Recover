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
