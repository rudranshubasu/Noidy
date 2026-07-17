const API_ROOT = "http://localhost:8000"
const BASE_URL = `${API_ROOT}/api/v1`
const SETTINGS_URL = `${API_ROOT}/api/settings`

const HIDDEN_BLOCK_COMPLETE =
  /\[\[(?:TASK|EDIT_TASK|DELETE_TASK|REMINDER):[\s\S]*?\]\]/g
const HIDDEN_BLOCK_PARTIAL = /\[\[(?:TASK|EDIT_TASK|DELETE_TASK|REMINDER):[\s\S]*$/

/** Remove invisible task command blocks (complete or still streaming). */
export function stripTaskBlock(text) {
  return text
    .replace(HIDDEN_BLOCK_COMPLETE, "")
    .replace(HIDDEN_BLOCK_PARTIAL, "")
    .trim()
}

export async function sendMessage(
  message,
  userId = 1,
  { onToken, onTasksChanged } = {},
) {
  const response = await fetch(`${BASE_URL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, user_id: userId }),
  })
  if (!response.ok) throw new Error("Failed to send message")

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  let mood = null
  let fullReply = ""

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split("\n")
    buffer = lines.pop() ?? ""

    for (const line of lines) {
      if (!line.trim()) continue
      const raw = line.startsWith("data: ") ? line.slice(6) : line
      const event = JSON.parse(raw)
      if (event.token) {
        fullReply += event.token
        onToken?.(event.token, stripTaskBlock(fullReply))
      }
      if (event.task_created || event.task_updated || event.task_deleted) {
        onTasksChanged?.()
      }
      if (event.done) {
        mood = event.mood
      }
    }
  }

  return { response: stripTaskBlock(fullReply), mood }
}

export async function getTasks(userId = 1) {
  const response = await fetch(`${BASE_URL}/tasks/${userId}`)
  if (!response.ok) throw new Error("Failed to fetch tasks")
  return response.json()
}

export async function getSettings(userId = 1) {
  const response = await fetch(`${SETTINGS_URL}?user_id=${userId}`)
  if (!response.ok) throw new Error("Failed to fetch settings")
  return response.json()
}

export async function saveSettings({ openrouter_api_key }, userId = 1) {
  const response = await fetch(`${SETTINGS_URL}?user_id=${userId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ openrouter_api_key }),
  })
  if (!response.ok) throw new Error("Failed to save settings")
  return response.json()
}
