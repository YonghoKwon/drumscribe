// OSMD 2.3 reads the note but drops MusicXML's notehead parentheses attribute.
// Anchor the missing glyphs to its rendered noteheads, including after resize.
const ghostKey = (measure, time, instrument, grace) => `${measure}:${Math.round(time * 1e6)}:${instrument}:${!!grace}`;
function readGhostCells(xml) {
  const cells = new Set();
  let divisions = 4;
  [...xml.querySelectorAll('part > measure')].forEach((measure, index) => {
    divisions = Number(measure.querySelector('attributes > divisions')?.textContent) || divisions;
    let time = 0, previous = 0;
    for (const item of measure.children) {
      const duration = Number(item.querySelector('duration')?.textContent) / divisions / 4 || 0;
      if (item.tagName === 'backup') { time -= duration; continue; }
      if (item.tagName === 'forward') { time += duration; continue; }
      if (item.tagName !== 'note') continue;
      const chord = !!item.querySelector('chord'), grace = !!item.querySelector('grace');
      const onset = chord ? previous : time;
      if (item.querySelector('notehead[parentheses="yes"]')) cells.add(ghostKey(index, onset, item.querySelector('instrument')?.getAttribute('id'), grace));
      if (!chord) { previous = onset; if (!grace) time += duration; }
    }
  });
  return cells;
}
function drawGhostParentheses(renderer, container, ghostCells) {
  for (const old of container.querySelectorAll('.ghost-parentheses')) old.remove();
  (renderer?.GraphicSheet?.MeasureList || []).forEach((staves, index) => {
    for (const measure of staves || []) for (const entry of measure?.staffEntries || []) {
      for (const voice of entry.graphicalVoiceEntries) for (const note of voice.notes) {
        const source = note.sourceNote;
        if (!ghostCells.has(ghostKey(index, entry.relInMeasureTimestamp.RealValue, source.PlaybackInstrumentId, source.IsGraceNote))) continue;
        const glyphs = note.getNoteheadSVGs();
        const glyph = glyphs?.[note.vfnoteIndex];
        if (!glyph) continue;
        const b = glyph.getBBox(), x = b.x - 3, right = b.x + b.width + 3, y = b.y - 3, bottom = b.y + b.height + 3;
        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        path.setAttribute('class', 'ghost-parentheses');
        path.setAttribute('d', `M${x} ${y}Q${x - 5} ${(y + bottom) / 2} ${x} ${bottom}M${right} ${y}Q${right + 5} ${(y + bottom) / 2} ${right} ${bottom}`);
        path.setAttribute('fill', 'none'); path.setAttribute('stroke', '#000'); path.setAttribute('stroke-width', '1');
        glyph.parentNode.appendChild(path);
      }
    }
  });
}
