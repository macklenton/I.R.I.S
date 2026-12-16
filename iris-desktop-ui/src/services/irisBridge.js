
const API_BASE_URL = "http://127.0.0.1:8000";

async function request(endpoint, options = {}) {
  const controller = new AbortController();
  const timeout = window.setTimeout(
    () => controller.abort(),
    120000
  );

  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "IRIS API request failed.");
    }

    return data;
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error(
        "The request timed out. Scout may still be processing."
      );
    }

    if (error instanceof TypeError) {
      throw new Error(
        "Cannot reach IRIS. Check whether the Python API is running."
      );
    }

    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

function post(endpoint, payload) {
  return request(endpoint, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function checkIrisHealth() {
  return request("/api/health");
}

export function researchWithScout(query) {
  return post("/api/scout/research", { query });
}

export function searchWithScout(query) {
  return post("/api/scout/search", { query });
}

export function researchProgrammingWithScout(query) {
  return post("/api/scout/programming", { query });
}

export function listFoldersWithScout(limit = 200) {
  return post("/api/scout/folders", { limit });
}

export function searchLocalFilesWithScout(query) {
  return post("/api/scout/local-search", {
    query: `file:${query}`,
  });
}

export function searchLocalFoldersWithScout(query) {
  return post("/api/scout/local-search", {
    query: `folder:${query}`,
  });
}
export function openLocalPath(path, kind) {
  return post("/api/operator/open", { path, kind });
}

export function openChrome(target = "") {
  return post("/api/operator/chrome", { target });
}