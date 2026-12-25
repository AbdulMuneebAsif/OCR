// X-ray: show the lowest bits, and estimate how much of a picture holds hidden data.
// Chi-square "pairs of values" test (Westfeld and Pfitzmann): writing random bits
// into the lowest bit evens out how often values 2k and 2k+1 occur.
(function (root) {
  const BLOCKS = 20;

  function bitPlane(rgba) {
    return rgba.map((v, i) => (i % 4 === 3 ? 255 : (v & 1) * 255));
  }

  // True if the block's pairs look evened out, false if not, null if there is too little to judge.
  function looksFilled(rgba, start, end) {
    const counts = new Array(256).fill(0);
    for (let i = start; i < end; i++) if (i % 4 !== 3) counts[rgba[i]]++;
    let chi = 0, degrees = -1;
    for (let v = 0; v < 256; v += 2) {
      const expected = (counts[v] + counts[v + 1]) / 2;
      if (expected < 5) continue;
      chi += (counts[v] - counts[v + 1]) ** 2 / (2 * expected);
      degrees++;
    }
    if (degrees < 8) return null;
    // Wilson-Hilferty: chi-square to a standard normal score. 3 is far into the tail.
    const z = (Math.cbrt(chi / degrees) - (1 - 2 / (9 * degrees))) / Math.sqrt(2 / (9 * degrees));
    return z < 3;
  }

  // The vault fills from the top, so test the picture in horizontal slices.
  function analyse(rgba) {
    const size = rgba.length / 4;
    const blocks = [];
    for (let b = 0; b < BLOCKS; b++) {
      blocks.push(looksFilled(rgba, Math.floor(size * b / BLOCKS) * 4, Math.floor(size * (b + 1) / BLOCKS) * 4));
    }
    const judged = blocks.filter((x) => x !== null);
    const share = judged.length < BLOCKS / 2 ? null : judged.filter(Boolean).length / judged.length;
    return { blocks, share };
  }

  const api = { analyse, bitPlane };
  if (typeof module !== 'undefined') module.exports = api;
  else root.XRay = api;
})(this);
