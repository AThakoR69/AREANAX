// ==========================================================================
// ArenaX — AJAX Fetch Helper
// ==========================================================================

async function sendAjax(url, method = "GET", data = null) {
  const options = {
    method: method,
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json"
    }
  };

  if (data && method !== "GET") {
    options.body = JSON.stringify(data);
  }

  const response = await fetch(url, options);
  return await response.json();
}
