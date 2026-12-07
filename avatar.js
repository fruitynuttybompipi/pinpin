/* PINPIN pixel avatars: one 16x16 head-and-shoulders portrait from a short code.
   Shared by PINPIN and the Content Calendar (which loads this file from PINPIN's site).
   Code: "<body>.<skin>.<hair colour>.<hair style>.<face>.<shirt>", e.g. "f.1.3.0.2.4".
   body is m or f (it picks the hair styles); the rest are indexes into the lists below. */
(function () {
  const SKIN = ['#ffe0c2', '#f5c9a0', '#e0a97a', '#c68652', '#8d5a35', '#5c3a21'];
  const HAIR = ['#1d120a', '#4a2a14', '#8a5a2b', '#e3b34a', '#c2452d', '#9aa0a6', '#e86fb0', '#4d7cff'];
  const SHIRT = ['#ff6b6b', '#ffd43b', '#51cf66', '#4dabf7', '#b197fc', '#343a40'];
  const INK = '#1d120a';

  // 16 rows of 16. o outline, s skin, t shirt; '.' leaves the pixel as it is
  const BASE = [
    '................', '................', '................',
    '.....oooooo.....', '....osssssso....', '...osssssssso...', '...osssssssso...', '...osssssssso...',
    '...osssssssso...', '...osssssssso...', '....osssssso....', '.....oossoo.....', '......osso......',
    '...otttsstttto..', '..otttttttttto..', '..otttttttttto..'];
  // hair layers: h hair, o outline
  const STYLES = {
    m: [
      { name: 'Short', rows: { 2: '.....oooooo.....', 3: '....ohhhhhho....', 4: '...ohhhhhhhho...', 5: '...ohhhhhhhho...', 6: '...oh......ho...' } },
      { name: 'Spiky', rows: { 0: '....o..o..o.....', 1: '...oho.ho.oho...', 2: '...ohhhhhhhhho..', 3: '...ohhhhhhhhho..', 4: '...ohhhhhhhho...', 5: '...ohh.....ho...' } },
      { name: 'Fringe', rows: { 2: '.....oooooo.....', 3: '....ohhhhhho....', 4: '...ohhhhhhhho...', 5: '...ohhhhhhhho...', 6: '...ohhhhh..ho...', 7: '...ohh......o...' } },
    ],
    f: [
      { name: 'Long', rows: { 2: '.....oooooo.....', 3: '....ohhhhhho....', 4: '...ohhhhhhhho...', 5: '..ohhhhhhhhhho..', 6: '..ohh......hho..', 7: '..oh........ho..', 8: '..oh........ho..', 9: '..oh........ho..', 10: '..oh........ho..', 11: '..ohh......hho..', 12: '...oo......oo...' } },
      { name: 'Bob', rows: { 2: '.....oooooo.....', 3: '....ohhhhhho....', 4: '...ohhhhhhhho...', 5: '..ohhhhhhhhhho..', 6: '..ohhhhhhhhhho..', 7: '..ohh......hho..', 8: '..oh........ho..', 9: '..oh........ho..', 10: '..ohho....ohho..', 11: '...oo......oo...' } },
      { name: 'Bun', rows: { 0: '......oooo......', 1: '.....ohhhho.....', 2: '.....oohhoo.....', 3: '....ohhhhhho....', 4: '...ohhhhhhhho...', 5: '...ohhhhhhhho...', 6: '...oh......ho...' } },
    ],
  };
  // faces: e eye, m mouth, b blush, g shades
  const FACES = [
    { name: 'Smile', rows: { 7: '......e..e......', 9: '......m..m......', 10: '.......mm.......' } },
    { name: 'Grin', rows: { 7: '......e..e......', 9: '......mmmm......', 10: '.......mm.......' } },
    { name: 'Cool', rows: { 7: '.....gggggg.....', 8: '.....gg..gg.....', 10: '.......mm.......' } },
    { name: 'Wink', rows: { 7: '......e..ee.....', 9: '........mm......' } },
    { name: 'Blush', rows: { 7: '......e..e......', 8: '.....b....b.....', 9: '.......mm.......' } },
    { name: 'Sleepy', rows: { 7: '.....ee..ee.....', 9: '.......m........' } },
  ];

  const clamp = (n, list) => Math.min(list.length - 1, Math.max(0, n | 0));
  function parse(code) {
    const p = /^[mf](\.\d{1,2}){5}$/.test(code || '') ? code.split('.') : null;
    if (!p) return null;
    const g = p[0], n = p.slice(1).map(Number);
    return { g, skin: clamp(n[0], SKIN), hair: clamp(n[1], HAIR), style: clamp(n[2], STYLES[g]), face: clamp(n[3], FACES), shirt: clamp(n[4], SHIRT) };
  }
  const code = a => [a.g, a.skin, a.hair, a.style, a.face, a.shirt].join('.');

  function grid(a) {
    const g = BASE.map(r => r.split(''));
    const paint = rows => { for (const y in rows) rows[y].split('').forEach((c, x) => { if (c !== '.') g[y][x] = c; }); };
    paint(STYLES[a.g][a.style].rows);
    paint(FACES[a.face].rows);
    return g;
  }
  const COL = a => ({ o: INK, s: SKIN[a.skin], t: SHIRT[a.shirt], h: HAIR[a.hair], e: INK, m: '#8a2b2b', b: '#ff8fa3', g: INK });

  // an <svg> string, one rect per run of same-coloured pixels
  function svg(c, size = 32, label = '') {
    const a = typeof c === 'string' ? parse(c) : c;
    if (!a) return '';
    const col = COL(a), out = [];
    grid(a).forEach((row, y) => {
      for (let x = 0; x < 16;) {
        const k = row[x];
        let w = 1;
        while (x + w < 16 && row[x + w] === k) w++;
        if (k !== '.') out.push(`<rect x="${x}" y="${y}" width="${w}" height="1" fill="${col[k]}"/>`);
        x += w;
      }
    });
    return `<svg viewBox="0 0 16 16" width="${size}" height="${size}" shape-rendering="crispEdges" ${label ? `role="img" aria-label="${label.replace(/[<>&"]/g, '')}"` : 'aria-hidden="true"'}>${out.join('')}</svg>`;
  }
  const random = () => { const g = Math.random() < .5 ? 'm' : 'f', r = l => Math.random() * l.length | 0;
    return code({ g, skin: r(SKIN), hair: r(HAIR), style: r(STYLES[g]), face: r(FACES), shirt: r(SHIRT) }); };

  window.PixelAvatar = { SKIN, HAIR, SHIRT, STYLES, FACES, parse, code, svg, random };
})();
