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
