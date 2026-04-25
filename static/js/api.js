export async function fetchJson(path, payload = null, method = "GET") {
  const options = { method };
  if (payload) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }

  const response = await fetch(path, options);
  const rawText = await response.text();
  let body = {};
  if (rawText) {
    try {
      body = JSON.parse(rawText);
    } catch (_error) {
      body = {};
    }
  }
  if (!response.ok) {
    const message = body.error || response.statusText || "Request failed.";
    throw new Error(message);
  }
  return body;
}

export function installApiBridge(target = window) {
  target.sprechlyApi = {
    fetchJson,
  };
}
