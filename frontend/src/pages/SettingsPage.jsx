import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { getSettings, saveSettings } from "../api/client"

export default function SettingsPage() {
  const [apiKey, setApiKey] = useState("")
  const [savedMasked, setSavedMasked] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    getSettings()
      .then((data) => {
        const masked = data.openrouter_api_key || ""
        setApiKey(masked)
        setSavedMasked(masked)
      })
      .catch(() => setError("Could not load settings."))
      .finally(() => setLoading(false))
  }, [])

  async function handleSave(e) {
    e.preventDefault()
    setError(null)
    setStatus(null)

    if (apiKey === savedMasked) {
      setStatus("No changes to save.")
      return
    }

    setSaving(true)
    try {
      const data = await saveSettings({ openrouter_api_key: apiKey })
      const masked = data.openrouter_api_key || ""
      setApiKey(masked)
      setSavedMasked(masked)
      setStatus("Saved.")
    } catch {
      setError("Could not save settings.")
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 flex flex-col">
      <header className="flex items-center gap-4 px-6 py-4 border-b border-zinc-800">
        <Link
          to="/"
          className="text-zinc-400 hover:text-zinc-200 text-sm transition-colors"
        >
          ← Back to chat
        </Link>
        <h1 className="text-white font-semibold text-lg">Settings</h1>
      </header>

      <main className="flex-1 px-6 py-8 max-w-lg">
        <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-6">
          <h2 className="text-white font-medium text-sm mb-4">AI Settings</h2>

          <form onSubmit={handleSave} className="flex flex-col gap-4">
            <div>
              <label
                htmlFor="openrouter-api-key"
                className="block text-zinc-400 text-xs font-medium mb-1.5"
              >
                OpenRouter API Key
              </label>
              <input
                id="openrouter-api-key"
                type="password"
                autoComplete="off"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                disabled={loading}
                placeholder={loading ? "Loading…" : "sk-or-v1-…"}
                className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:ring-2 focus:ring-violet-500/50 focus:border-violet-500/50 disabled:opacity-50"
              />
              <p className="text-zinc-500 text-xs mt-2 leading-relaxed">
                Your key is stored locally and used for complex requests.
              </p>
            </div>

            {error && (
              <p className="text-red-400 text-xs">{error}</p>
            )}
            {status && (
              <p className="text-violet-300 text-xs">{status}</p>
            )}

            <button
              type="submit"
              disabled={loading || saving}
              className="self-start rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {saving ? "Saving…" : "Save"}
            </button>
          </form>
        </section>
      </main>
    </div>
  )
}
