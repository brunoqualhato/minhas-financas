export async function api(path, options = {}) {
  const isForm = options.body instanceof FormData;
  const response = await fetch(`/api${path}`, {
    credentials: "same-origin",
    ...options,
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      ...options.headers,
    },
    body: options.body && !isForm ? JSON.stringify(options.body) : options.body,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok || body?.ok === false) {
    throw responseError(body, response.status);
  }
  return body;
}

function responseError(body, status) {
  const payload = body || {};
  const detail = Array.isArray(payload.detail)
    ? payload.detail.map((x) => `${x.loc?.at(-1)}: ${x.msg}`).join("; ")
    : payload.detail;
  const error = new Error(
    detail || payload.error || "Não foi possível completar a operação.",
  );
  error.status = status;
  return error;
}
