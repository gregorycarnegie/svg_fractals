const ITER_RANGES = JSON.parse(
  document.getElementById('iter-ranges').textContent
);
let currentSvg = '';

// ── helpers ──────────────────────────────────────────────────

function setColour(inputId, hexLabelId, hex) {
  document.getElementById(inputId).value = hex;
  document.getElementById(hexLabelId).textContent = hex;
}

function setPattern(pattern) {
  document.getElementById('pattern').value = pattern;
  const [lo, hi] = ITER_RANGES[pattern];
  const slider = document.getElementById('iterations');
  slider.min = lo;
  slider.max = hi;
  slider.value = Math.min(Math.max(parseInt(slider.value, 10), lo), hi);
  document.getElementById('iter-display').textContent = slider.value;
}

function showError(message) {
  const banner = document.getElementById('error-banner');
  banner.textContent = message || '';
  banner.classList.toggle('active', Boolean(message));
}

function showSvg(svg) {
  showError('');
  currentSvg = svg;
  const wrap = document.getElementById('svg-wrap');
  wrap.innerHTML = svg;
  document.getElementById('placeholder')?.remove();
  document.getElementById('btn-dl').disabled = false;
}

function syncCurrentSvg() {
  const svg = document.querySelector('#svg-wrap svg');
  if (svg) currentSvg = svg.outerHTML;
}

function applyPreviewColours() {
  const svg = document.querySelector('#svg-wrap svg');
  if (!svg) return;
  svg.querySelector('rect')?.setAttribute('fill', document.getElementById('background').value);
  svg.querySelector('polyline')?.setAttribute('stroke', document.getElementById('colour').value);
  syncCurrentSvg();
}

function setLoading(on) {
  document.getElementById('spinner').classList.toggle('active', on);
}

async function parseResponse(res) {
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = Array.isArray(data?.detail)
      ? data.detail.map(item => item.msg).join('; ')
      : data?.detail;
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return data;
}

// ── API calls ─────────────────────────────────────────────────

async function generate() {
  setLoading(true);
  try {
    const res = await fetch('/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        pattern: document.getElementById('pattern').value,
        background: document.getElementById('background').value,
        colour: document.getElementById('colour').value,
        iterations: parseInt(document.getElementById('iterations').value, 10),
      }),
    });
    const data = await parseResponse(res);
    showSvg(data.svg);
  } catch (err) {
    showError(err instanceof Error ? err.message : 'Failed to generate SVG');
  } finally {
    setLoading(false);
  }
}

async function randomise() {
  setLoading(true);
  try {
    const res = await fetch('/randomise');
    const data = await parseResponse(res);
    setPattern(data.pattern);
    document.getElementById('iterations').value = data.iterations;
    document.getElementById('iter-display').textContent = data.iterations;
    setColour('background', 'bg-hex', data.background);
    setColour('colour', 'col-hex', data.colour);
    showSvg(data.svg);
  } catch (err) {
    showError(err instanceof Error ? err.message : 'Failed to randomise SVG');
  } finally {
    setLoading(false);
  }
}

function download() {
  if (!currentSvg) return;
  const pattern = document.getElementById('pattern').value;
  const iterations = document.getElementById('iterations').value;
  const url = URL.createObjectURL(new Blob([currentSvg], { type: 'image/svg+xml' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `${pattern}-${iterations}.svg`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

// ── Live controls ─────────────────────────────────────────────

setPattern(document.getElementById('pattern').value);

document.getElementById('btn-gen').addEventListener('click', generate);
document.getElementById('btn-rand').addEventListener('click', randomise);
document.getElementById('btn-dl').addEventListener('click', download);

document.getElementById('pattern').addEventListener('change', () => {
  setPattern(document.getElementById('pattern').value);
  generate();
});

// Show value while dragging; generate only on release
document.getElementById('iterations').addEventListener('input', e => {
  document.getElementById('iter-display').textContent = e.target.value;
});
document.getElementById('iterations').addEventListener('change', generate);

document.getElementById('background').addEventListener('input', e => {
  document.getElementById('bg-hex').textContent = e.target.value;
  applyPreviewColours();
});

document.getElementById('colour').addEventListener('input', e => {
  document.getElementById('col-hex').textContent = e.target.value;
  applyPreviewColours();
});
