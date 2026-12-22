// Dump the measurable elements under ROOT: text, rects relative to ROOT, and computed styles.
// Use with: bun cdp.ts eval <tab> measure.js > refs/<surface>.json
// Scroll the root into view first if the page lazy-paints (screenshots of unpainted areas are blank).
(async () => {
  const ROOT = 'main'; // CSS selector of the surface to measure; edit per surface
  const root = document.querySelector(ROOT);
  if (!root) return { error: `no element for ${ROOT}` };
  root.scrollIntoView({ block: 'start' });
  await new Promise((r) => setTimeout(r, 600));
  const B = root.getBoundingClientRect();
  const out = [];
  for (const el of [root, ...root.querySelectorAll('*')]) {
    const cs = getComputedStyle(el);
    const own = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(' ');
    const svg = el.tagName === 'svg';
    const boxy = cs.borderTopWidth !== '0px' || cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || ['INPUT', 'TEXTAREA', 'IMG'].includes(el.tagName);
    if (!own && !svg && !boxy) continue;
    const b = el.getBoundingClientRect();
    if (b.width === 0 && b.height === 0) continue;
    out.push({
      tag: el.tagName,
      cls: (el.getAttribute('class') || '').slice(0, 80),
      text: (own || el.value || '').slice(0, 160),
      x: +(b.x - B.x).toFixed(2), y: +(b.y - B.y).toFixed(2), w: +b.width.toFixed(2), h: +b.height.toFixed(2),
      font: own ? `${cs.fontSize}/${cs.lineHeight} ${cs.fontWeight} ${cs.fontFamily.split(',')[0]}` : undefined,
      color: own || svg ? cs.color : undefined,
      bg: cs.backgroundColor !== 'rgba(0, 0, 0, 0)' ? cs.backgroundColor : undefined,
      border: cs.borderTopWidth !== '0px' ? `${cs.borderTopWidth} ${cs.borderTopColor}` : undefined,
      radius: cs.borderTopLeftRadius !== '0px' ? cs.borderTopLeftRadius : undefined,
      shadow: cs.boxShadow !== 'none' ? cs.boxShadow : undefined,
      padding: cs.padding !== '0px' ? cs.padding : undefined,
      svg: svg ? el.outerHTML : undefined,
    });
  }
  return { root: { pageX: B.x, pageY: B.y + scrollY, w: B.width, h: B.height }, clip: { x: B.x, y: B.y + scrollY, width: B.width, height: B.height }, out };
})()
