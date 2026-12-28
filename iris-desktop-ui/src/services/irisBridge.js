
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
function patch(endpoint, payload) {
  return request(endpoint, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

function remove(endpoint) {
  return request(endpoint, {
    method: "DELETE",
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

export function launchApplication(appName) {
  return post("/api/operator/launch", {
    app_name: appName,
  });
}

export function closeApplication(appName) {
  return post("/api/operator/close", {
    app_name: appName,
  });
}
export function cloneRepository(repositoryUrl, destinationName = null) {
  return post("/api/operator/git/clone", {
    repository_url: repositoryUrl,
    destination_name: destinationName,
  });
}
export function setSystemVolume(level) {
  return post("/api/operator/volume", {
    mode: "set",
    value: level,
  });
}

export function adjustSystemVolume(delta) {
  return post("/api/operator/volume", {
    mode: "adjust",
    value: delta,
  });
}
export function muteSystemVolume() {
  return post("/api/operator/volume", {
    mode: "mute",
    value: 0,
  });
}

export function unmuteSystemVolume() {
  return post("/api/operator/volume", {
    mode: "unmute",
    value: 0,
  });
}
export function setSystemBrightness(level) {
  return post("/api/operator/brightness", {
    mode: "set",
    value: level,
  });
}

export function adjustSystemBrightness(delta) {
  return post("/api/operator/brightness", {
    mode: "adjust",
    value: delta,
  });
}

export function startVoiceListening() {
  return post("/api/voice/listen/start", {});
}

export function stopVoiceListening() {
  return post("/api/voice/listen/stop", {});
}
export function getVoiceEvent() {
  return request("/api/voice/events");
}

export async function speakWithIris(text) {
  const controller = new AbortController();

  const timeout = window.setTimeout(
    () => controller.abort(),
    120000
  );

  try {
    const response = await fetch(`${API_BASE_URL}/api/voice/speak`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text }),
      signal: controller.signal,
    });

    if (!response.ok) {
      let message = "IRIS could not generate speech.";

      try {
        const data = await response.json();
        message = data.detail || message;
      } catch {
        // Keep the default error message.
      }

      throw new Error(message);
    }

    return await response.blob();
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error("Speech generation timed out.");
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

// IRIS conversational engine — OpenRouter
export function chatWithIris(message, history = []) {
  return post("/api/conversation", {
    message,
    history: history.slice(-12),
  });
}

// ============================================================
// IRIS PERSISTENT CONVERSATIONS
// ============================================================

export function createConversation(title = "New conversation") {
  return post("/api/conversations", { title });
}

export function getConversations({
  includeArchived = false,
  limit = 100,
} = {}) {
  const params = new URLSearchParams({
    include_archived: String(includeArchived),
    limit: String(limit),
  });

  return request(`/api/conversations?${params.toString()}`);
}

export function searchConversations(query, limit = 50) {
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
  });

  return request(`/api/conversations/search?${params.toString()}`);
}

export function getConversation(conversationId) {
  return request(
    `/api/conversations/${encodeURIComponent(conversationId)}`
  );
}

export function sendConversationMessage(conversationId, message) {
  return post(
    `/api/conversations/${encodeURIComponent(conversationId)}/messages`,
    { message }
  );
}

export function renameConversation(conversationId, title) {
  return patch(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    { title }
  );
}

export function archiveConversation(conversationId) {
  return remove(
    `/api/conversations/${encodeURIComponent(conversationId)}`
  );
}
// ============================================================
// IRIS STRUCTURED MEMORY
// ============================================================

export function getMemories({
  category = null,
  includeArchived = false,
  limit = 50,
} = {}) {
  const params = new URLSearchParams({
    include_archived: String(includeArchived),
    limit: String(limit),
  });

  if (category) {
    params.set("category", category);
  }

  return request(`/api/memory?${params.toString()}`);
}

export function searchMemories(
  query,
  {
    category = null,
    includeArchived = false,
    limit = 50,
  } = {},
) {
  const params = new URLSearchParams({
    q: query,
    include_archived: String(includeArchived),
    limit: String(limit),
  });

  if (category) {
    params.set("category", category);
  }

  return request(`/api/memory/search?${params.toString()}`);
}

export function createMemory(memory) {
  return post("/api/memory", memory);
}

export function updateMemory(memoryId, updates) {
  return patch(`/api/memory/${memoryId}`, updates);
}

export function archiveMemory(memoryId) {
  return remove(`/api/memory/${memoryId}`);
}
export async function captureScreenWithIris() {
  const response = await fetch(
    `${API_BASE_URL}/api/screen/capture`,
    {
      method: "POST",
      headers: {
        Accept: "image/png",
      },
    }
  );

  if (!response.ok) {
    let message = "IRIS could not capture the screen.";

    try {
      const data = await response.json();
      message = data.detail || message;
    } catch {
      // Keep the default error.
    }

    throw new Error(message);
  }

  const blob = await response.blob();

  if (!blob.type.includes("image/png")) {
    throw new Error("IRIS received an invalid screenshot.");
  }

  return new File(
    [blob],
    `iris-screen-${Date.now()}.png`,
    { type: "image/png" }
  );
}
// ============================================================
// IRIS SCREEN INTELLIGENCE
// ============================================================

export async function analyzeScreenImage({
  image,
  instruction,
  cloudConsent,
  conversationId,
}) {
  const controller = new AbortController();

  const timeout = window.setTimeout(
    () => controller.abort(),
    120000
  );

  try {
    const formData = new FormData();

    formData.append("image", image);
    formData.append("instruction", instruction);
    formData.append(
      "cloud_consent",
      String(cloudConsent)
    );

    if (conversationId) {
      formData.append(
        "conversation_id",
        String(conversationId)
      );
    }
    const response = await fetch(
      `${API_BASE_URL}/api/screen/analyze`,
      {
        method: "POST",
        body: formData,
        signal: controller.signal,
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail || "IRIS image analysis failed."
      );
    }

    return data;
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error(
        "Image analysis timed out. Please try again."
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