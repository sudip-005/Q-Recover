function setNode(i) {
  if (!rank[i]) return;
  active = i;
  showRank();
}
function graphData() {
  return state.deleted && trial ? trial.graph : null;
}
function showRank() {
  const g = graphData();
  el('nodes').textContent = g ? g.nodes.length : '—';
  el('edges').textContent = g ? g.arcs.length : '—';
  el('msgs').textContent = g ? g.messages.length : '—';
  if (page !== 'gnn') return;
  el('sourceNode').disabled = el('walk').disabled = !g?.nodes.length;
  if (!g?.nodes.length) {
    el('sourceNode').innerHTML = '';
    el('rank').textContent = loading
      ? 'Preparing candidate graph…'
      : 'Choose a deleted JPEG with remaining fragments in the lab.';
    el('model').textContent = 'No active graph';
    return;
  }
  el('sourceNode').innerHTML = g.nodes
    .map(
      ([a, n], j) =>
        '<option value="' +
        j +
        '">' +
        nodeLabel(j) +
        ' · Cluster ' +
        a +
        ' · ' +
        n +
        ' block' +
        (n === 1 ? '' : 's') +
        '</option>',
    )
    .join('');
  el('sourceNode').value = active;
  const opts = rank[active];
  el('rank').innerHTML = opts
    .map(
      (a) =>
        '<button class="rank" data-node="' +
        a.to +
        '" ' +
        (a.to === active ? 'disabled' : '') +
        '><div class="between"><span>' +
        (a.to === active
          ? 'Stop'
          : nodeLabel(a.to) + ' <em>· ' + (a.blocked ? 'Blocked' : 'C' + g.nodes[a.to][0]) + '</em>') +
        '</span><b>' +
        (100 * a.score).toFixed(2) +
        '%</b></div><div class="progress"><div style="width:' +
        100 * a.score +
        '%"></div></div></button>',
    )
    .join('');
  el('rank').scrollTop = 0;
  all('.rank').forEach(
    (b) =>
      (b.onclick = () => {
        stopWalk();
        setNode(+b.dataset.node);
      }),
  );
  el('model').innerHTML = [
    ['Candidate runs', g.nodes.length],
    ['Scored actions', g.arcs.length],
    ['Prefix messages', g.messages.length],
    ['Checkpoints', DATA.nets.length],
    ['Search budget', '512 calls / header'],
  ]
    .map(([a, b]) => '<div><small>' + a + '</small><strong>' + b + '</strong></div>')
    .join('');
}
el('recenter').onclick = () => large.reset();
el('sourceNode').onchange = (e) => {
  stopWalk();
  setNode(+e.target.value);
};
function stopWalk() {
  clearInterval(walkTimer);
  walkTimer = null;
  el('walk').innerHTML = icon('play') + 'Step through';
}
el('walk').onclick = () => {
  stopPath();
  if (walkTimer) {
    stopWalk();
    return;
  }
  el('walk').innerHTML = icon('pause') + 'Pause';
  walkTimer = setInterval(() => setNode((active + 1) % rank.length), 1350);
};
