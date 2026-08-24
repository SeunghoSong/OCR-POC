const OCR_ENDPOINT = process.env.OCR_ENDPOINT;

async function recognize(imageDataUrl) {
  if (!OCR_ENDPOINT) {
    return `[MOCK OCR] frame received at ${new Date().toISOString()}`;
  }

  const res = await fetch(OCR_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ image: imageDataUrl }),
  });

  if (!res.ok) {
    throw new Error(`OCR server responded ${res.status}`);
  }

  const data = await res.json();
  return data.text ?? JSON.stringify(data);
}

module.exports = { recognize };
