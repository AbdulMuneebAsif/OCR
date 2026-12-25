const MAX_PIXELS = 40e6;

async function loadPixels(file) {
  // Keep the stored colour values exactly: no colour conversion or alpha premultiplying.
  const bitmap = await createImageBitmap(file, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  if (bitmap.width * bitmap.height > MAX_PIXELS) throw new Error('Picture is larger than 40 megapixels.');
  const canvas = document.createElement('canvas');
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const context = canvas.getContext('2d');
  context.drawImage(bitmap, 0, 0);
  return { canvas, context, image: context.getImageData(0, 0, canvas.width, canvas.height) };
}

function download(blob, name, output, label) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.textContent = label;
  output.append(link);
  return link;
}

function onSubmit(id, action) {
  const form = document.getElementById(id);
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const output = form.querySelector('output');
    const button = form.querySelector('button');
    output.textContent = 'Working…';
    button.disabled = true;
    try {
      await action(form.elements, output);
    } catch (error) {
      output.textContent = error.message;
    }
    button.disabled = false;
  });
}

onSubmit('hide', async (fields, output) => {
  const secret = fields.secret.files[0];
  if (!secret && !fields.message.value) throw new Error('Type a message or choose a file.');
  if (secret && fields.message.value) throw new Error('Use a message or a file, not both.');
  const data = secret ? new Uint8Array(await secret.arrayBuffer()) : new TextEncoder().encode(fields.message.value);
  const { canvas, context, image } = await loadPixels(fields.picture.files[0]);
  if (data.length > Vault.capacity(image.data)) throw new Error('Picture is too small for this file.');
  Vault.embed(image.data, await Vault.seal(data, secret ? secret.name : '', fields.password.value));
  context.putImageData(image, 0, 0);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
  output.textContent = 'Done. ';
  download(blob, 'vault.png', output, 'Download vault.png').click();
});

onSubmit('reveal', async (fields, output) => {
  const { image } = await loadPixels(fields.picture.files[0]);
  const { name, data } = await Vault.open(Vault.extract(image.data), fields.password.value);
  if (!name) {
    output.textContent = new TextDecoder().decode(data);
    return;
  }
  output.textContent = 'Found a file: ';
  // Served as a generic download so a hidden web page is never opened.
  download(new Blob([data], { type: 'application/octet-stream' }), name, output, name);
});
