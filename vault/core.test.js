const test = require('node:test');
const assert = require('node:assert');
const V = require('./core.js');

const pixels = (w, h) => new Uint8ClampedArray(w * h * 4).map((_, i) => (i * 31) % 251);
const text = new TextEncoder().encode('meet at 5 — €20');

test('hide then reveal returns the same file', async () => {
  const image = pixels(64, 64);
  V.embed(image, await V.seal(text, 'note.txt', 'correct horse'));
  const out = await V.open(V.extract(image), 'correct horse');
  assert.strictEqual(out.name, 'note.txt');
  assert.deepStrictEqual(out.data, text);
});

test('changes each colour value by at most 1 and keeps the image opaque', async () => {
  const before = pixels(64, 64), after = before.slice();
  V.embed(after, await V.seal(text, 'a', 'correct horse'));
  after.forEach((v, i) => i % 4 === 3 ? assert.strictEqual(v, 255) : assert.ok(Math.abs(v - before[i]) <= 1));
});

test('wrong password and ordinary images fail the same way', async () => {
  const image = pixels(64, 64);
  V.embed(image, await V.seal(text, 'a', 'correct horse'));
  await assert.rejects(V.open(V.extract(image), 'wrong horse!'), /Wrong password or nothing hidden/);
  assert.throws(() => V.extract(pixels(64, 64).fill(255)), /Wrong password or nothing hidden/);
});

test('rejects data that does not fit and weak passwords', async () => {
  assert.throws(() => V.embed(pixels(4, 4), new Uint8Array(100)), /too small/);
  await assert.rejects(V.seal(text, 'a', 'short'), /at least 8/);
});
