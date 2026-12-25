# Secret vault

Open `index.html` in a current browser. Everything runs on your device.

- The message or file is encrypted with AES-256-GCM, key from your password (PBKDF2, 600,000 rounds).
- The result is written into the lowest bit of the picture's colour values and saved as PNG.
- Lossy compression, resizing or screenshots destroy it.
- Encryption protects the contents. It does not hide that something is there.
- A forgotten password cannot be recovered.

Test: `node --test vault/*.test.js`
