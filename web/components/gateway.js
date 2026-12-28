export async function callGateway(path, { key, method = "GET", body } = {}) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(key && { "X-API-Key": key }) },
    body: body && JSON.stringify(body),
  });
  if (!response.ok) {
    const error = new Error(`The gateway answered with error ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}
