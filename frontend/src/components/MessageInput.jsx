import { useState } from "react"

export default function MessageInput({ onSend, disabled }) {
  const [text, setText] = useState("")

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  function handleSubmit() {
    if (!text.trim() || disabled) return
    onSend(text.trim())
    setText("")
  }

  return (
    <div className="px-4 py-4 border-t border-zinc-800 flex gap-3 items-end">
      <textarea
        rows={1}
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder="Talk to Noidy..."
        className="flex-1 bg-zinc-800 text-zinc-100 placeholder-zinc-500 rounded-xl px-4 py-3 text-sm resize-none outline-none focus:ring-1 focus:ring-violet-500 disabled:opacity-50"
      />
      <button
        onClick={handleSubmit}
        disabled={disabled || !text.trim()}
        className="bg-violet-600 hover:bg-violet-500 disabled:opacity-40 text-white rounded-xl px-4 py-3 text-sm font-medium transition-colors"
      >
        Send
      </button>
    </div>
  )
}