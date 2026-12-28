disk.onSelect = fragments;
function fragments() {
  const list = disk.fragments;
  el('pieceCount').textContent = list.length + ' run' + (list.length === 1 ? '' : 's');
  el('fragmentRows').innerHTML = list
    .map(([a, n], i) => {
      const cells = disk.cells.slice(a, a + n);
      let kind = cells.includes(5) ? 5 : cells.includes(6) ? 6 : state.deleted ? 4 : 7;
      return (
        '<tr class="' +
        (disk.focus === i ? 'marked' : '') +
        '"><td><button aria-label="Inspect fragment ' +
        (i + 1) +
        '">' +
        F(i) +
        '</button></td><td>' +
        a.toLocaleString('en-US') +
        '</td><td>' +
        n +
        '</td><td><span class="swatch" style="--c:' +
        color[kind] +
        '">' +
        kinds[kind] +
        '</span></td></tr>'
      );
    })
    .join('');
  all('#fragmentRows tr').forEach(
    (tr, i) =>
      (tr.onclick = () => {
        disk.select(i);
        fragments();
        if (innerWidth < 890) el('surface').scrollIntoView({ block: 'center' });
      }),
  );
}
