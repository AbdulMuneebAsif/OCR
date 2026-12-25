const test = require('node:test');
const assert = require('node:assert');
const X = require('./xray.js');
const V = require('./core.js');

// A "photo-like" picture whose histogram is uneven between even and odd values, as real ones often are.
function photo(w, h) {
  let seed = 7;
  const rand = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const rgba = new Uint8ClampedArray(w * h * 4).fill(255);
  for (let i = 0; i < rgba.length; i++) {
    if (i % 4 !== 3) rgba[i] = 2 * Math.floor(20 + rand() * 40 + rand() * 40) + (rand() < 0.2);
  }
  return rgba;
}
const random = (n) => {
  const out = new Uint8Array(n);
  for (let i = 0; i < n; i += 65536) crypto.getRandomValues(out.subarray(i, i + 65536));
  return out;
};

test('clean picture is not suspicious', () => {
  assert.strictEqual(X.analyse(photo(400, 400)).share, 0);
});

test('finds roughly how much of the picture was filled', () => {
  const image = photo(400, 400);
  V.embed(image, random(Math.floor(V.capacity(image) / 2)));
  const { share } = X.analyse(image);
  assert.ok(share > 0.4 && share < 0.6, String(share));
});

test('says it cannot tell for a flat picture', () => {
  assert.strictEqual(X.analyse(new Uint8ClampedArray(400 * 400 * 4).fill(255)).share, null);
});

test('bit plane shows the lowest bit in black or white', () => {
  const out = X.bitPlane(new Uint8ClampedArray([2, 3, 4, 9]));
  assert.deepStrictEqual([...out], [0, 255, 0, 255]);
});
