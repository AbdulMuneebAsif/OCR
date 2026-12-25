# Secret vault

Open `index.html` in a current browser. Everything runs on your device.

- The message or file is encrypted with AES-256-GCM, key from your password (PBKDF2, 600,000 rounds).
- The result is written into the lowest bit of the picture's colour values and saved as PNG.
- Lossy compression, resizing or screenshots destroy it.
- Encryption protects the contents. It does not hide that something is there.
- A forgotten password cannot be recovered.

## X-ray
Shows the lowest bit of each colour and runs a chi-square test on 20 horizontal slices.
It is aimed at data written in order from the top, as this vault does. It can miss small or
scattered messages and can flag very noisy pictures.

Test: `node --test vault/*.test.js`
