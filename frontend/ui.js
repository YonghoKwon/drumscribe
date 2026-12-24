// Presentation only: settings sheets, beat dots and the early/late needle.
// Reads what the practice scripts already write; never changes their state.
(() => {
  const ready = fn => document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', fn) : fn();

  ready(() => {
    document.body.classList.add('has-tabs');

    for (const drop of document.querySelectorAll('.drop')) {
      for (const type of ['dragenter', 'dragover', 'dragleave', 'drop']) {
        drop.addEventListener(type, event => {
          event.preventDefault();
          drop.classList.toggle('over', type === 'dragenter' || type === 'dragover');
        });
      }
    }

    document.querySelectorAll('[data-sheet]').forEach(button => {
      const sheet = document.getElementById(button.dataset.sheet);
      if (!sheet) return;
      button.addEventListener('click', () => sheet.showModal());
    });
    document.querySelectorAll('dialog.settings').forEach(sheet => {
      sheet.addEventListener('click', event => { if (event.target === sheet) sheet.close(); });
      sheet.querySelectorAll('[data-close]').forEach(b => b.addEventListener('click', () => sheet.close()));
    });

    document.querySelectorAll('.count[data-source]').forEach(count => {
      const source = document.getElementById(count.dataset.source);
      const dots = count.querySelector('.count-dots');
      const meter = count.dataset.meter ? document.getElementById(count.dataset.meter) : null;
      const build = () => {
        // The practice screen says how many beats the metronome counts in this bar.
        const beats = Number(count.dataset.beats);
        const n = beats ? Math.max(1, Math.min(16, beats)) : Math.max(2, Math.min(7, Number(meter?.value) || 4));
        if (dots.children.length === n) return;
        dots.replaceChildren(...Array.from({ length: n }, (_, i) => {
          const dot = document.createElement('i');
          dot.textContent = String(i + 1);
          if (i === 0) dot.classList.add('first');
          return dot;
        }));
      };
      const paint = () => {
        build();
        const label = (source.textContent || '').trim();
        const beat = Number.parseInt(label, 10);
        if (Number.isFinite(beat)) {
          [...dots.children].forEach((dot, i) => dot.classList.toggle('on', i === beat - 1));
        } else if (!/^[e&a]$/.test(label)) {
          [...dots.children].forEach(dot => dot.classList.remove('on'));
        }
      };
      meter?.addEventListener('change', paint);
      new MutationObserver(paint).observe(source, { childList: true, characterData: true, subtree: true });
      paint();
    });

    document.querySelectorAll('.needle[data-source]').forEach(needle => {
      const source = document.getElementById(needle.dataset.source);
      const bpmSource = document.getElementById(needle.dataset.bpm);
      const pin = needle.querySelector('.needle-pin');
      const zone = needle.querySelector('.needle-zone');
      const span = 120;
      const paint = () => {
        const text = source.textContent || '';
        const match = text.match(/(-?\d+(?:\.\d+)?)\s*ms/);
        const bpm = Number.parseFloat(bpmSource?.textContent) || Number(bpmSource?.value) || 120;
        const tolerance = Math.min(40, .18 * 15000 / bpm);
        zone.style.left = `${50 - tolerance / span * 50}%`;
        zone.style.width = `${tolerance / span * 100}%`;
        if (!match) { pin.style.left = '50%'; pin.dataset.direction = ''; return; }
        const ms = Math.abs(Number(match[1])) * (/빠름/.test(text) ? -1 : 1);
        const direction = /맞음/.test(text) || Math.abs(ms) <= tolerance ? 'ok' : ms < 0 ? 'early' : 'late';
        pin.dataset.direction = direction;
        pin.style.left = `${50 + Math.max(-1, Math.min(1, ms / span)) * 50}%`;
      };
      new MutationObserver(paint).observe(source, { childList: true, characterData: true, subtree: true });
      paint();
    });
  });
})();
