// Encrypt a file and hide it in the lowest bit of each red, green and blue value.
// Layout: 4-byte length | 16-byte salt | 12-byte IV | AES-GCM(name length, name, data)
(function (root) {
  const FAIL = 'Wrong password or nothing hidden in this picture.';
  const ITERATIONS = 600000;
  const subtle = globalThis.crypto.subtle;

  async function deriveKey(password, salt) {
    const base = await subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey']);
    return subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ITERATIONS },
      base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  }

  async function seal(data, name, password) {
    if (password.length < 8) throw new Error('Use a password of at least 8 characters.');
    const nameBytes = new TextEncoder().encode(name);
    const plain = new Uint8Array(2 + nameBytes.length + data.length);
    new DataView(plain.buffer).setUint16(0, nameBytes.length);
    plain.set(nameBytes, 2);
    plain.set(data, 2 + nameBytes.length);
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const sealed = await subtle.encrypt({ name: 'AES-GCM', iv }, await deriveKey(password, salt), plain);
    const out = new Uint8Array(28 + sealed.byteLength);
    out.set(salt);
    out.set(iv, 16);
    out.set(new Uint8Array(sealed), 28);
    return out;
  }

  async function open(box, password) {
    let plain;
    try {
      const key = await deriveKey(password, box.slice(0, 16));
      plain = new Uint8Array(await subtle.decrypt({ name: 'AES-GCM', iv: box.slice(16, 28) }, key, box.slice(28)));
    } catch {
      throw new Error(FAIL);
    }
    const end = 2 + new DataView(plain.buffer).getUint16(0);
    return { name: new TextDecoder().decode(plain.slice(2, end)), data: plain.slice(end) };
  }

  // Bit number n lives in the n-th colour value, skipping alpha.
  const position = (n) => n + Math.floor(n / 3);
  const capacity = (rgba) => Math.max(0, Math.floor((rgba.length / 4) * 3 / 8) - 4);

  function embed(rgba, box) {
    if (box.length > capacity(rgba)) throw new Error('Picture is too small for this file.');
    const bytes = new Uint8Array(4 + box.length);
    new DataView(bytes.buffer).setUint32(0, box.length);
    bytes.set(box, 4);
    for (let i = 3; i < rgba.length; i += 4) rgba[i] = 255; // transparency would alter colours on save
    for (let n = 0; n < bytes.length * 8; n++) {
      const p = position(n);
      rgba[p] = (rgba[p] & 254) | ((bytes[n >> 3] >> (7 - (n & 7))) & 1);
    }
  }

  function read(rgba, start, length) {
    const out = new Uint8Array(length);
    for (let n = 0; n < length * 8; n++) {
      out[n >> 3] |= (rgba[position(start * 8 + n)] & 1) << (7 - (n & 7));
    }
    return out;
  }

  function extract(rgba) {
    if (capacity(rgba) < 30) throw new Error(FAIL);
    const length = new DataView(read(rgba, 0, 4).buffer).getUint32(0);
    if (length < 46 || length > capacity(rgba)) throw new Error(FAIL);
    return read(rgba, 4, length);
  }

  const api = { seal, open, embed, extract, capacity };
  if (typeof module !== 'undefined') module.exports = api;
  else root.Vault = api;
})(this);
