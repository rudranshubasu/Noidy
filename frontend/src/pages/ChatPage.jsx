import { useState, useRef, useEffect, useCallback } from "react"
import { Link } from "react-router-dom"
import ChatBubble from "../components/ChatBubble"
import MessageInput from "../components/MessageInput"
import MoodIndicator from "../components/MoodIndicator"
import TaskList from "../components/TaskList"
import NoidyFace from "../components/NoidyFace"
import { sendMessage } from "../api/client"
import { useWebSocket } from "../useWebSocket"

export default function ChatPage() {
  const [messages, setMessages] = useState([
    { id: 1, from: "noidy", text: "Hey! I'm Noidy 👋 What's on your mind?" }
  ])
  const [mood, setMood] = useState("hype")
  const [loading, setLoading] = useState(false)
  const [taskRefresh, setTaskRefresh] = useState(0)
  const [reminderToast, setReminderToast] = useState(null)
  const [faceState, setFaceState] = useState("idle")
  const bottomRef = useRef(null)
  const faceStateTimerRef = useRef(null)

  const appendNoidyMessage = useCallback((text) => {
    setMessages(prev => [
      ...prev,
      { id: Date.now(), from: "noidy", text },
    ])
  }, [])

  const handleWebSocketMessage = useCallback(
    (data) => {
      if (!data.message) return

      if (data.type === "reminder") {
        setReminderToast(data.message)
        const detail = data.message.replace(/^Reminder:\s*/i, "")
        appendNoidyMessage(`Hey! ⏰ Just a nudge — ${detail}`)
        return
      }

      if (data.type === "morning_briefing" || data.type === "evening_wrapup") {
        appendNoidyMessage(data.message)
      }
    },
    [appendNoidyMessage],
  )

  useWebSocket({ onMessage: handleWebSocketMessage })

  useEffect(() => {
    if (!reminderToast) return
    const timer = setTimeout(() => setReminderToast(null), 5000)
    return () => clearTimeout(timer)
  }, [reminderToast])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages])

  useEffect(() => {
    return () => {
      if (faceStateTimerRef.current) clearTimeout(faceStateTimerRef.current)
    }
  }, [])

  async function handleSend(text) {
    const userMsg = { id: Date.now(), from: "user", text }
    const noidyId = Date.now() + 1
    setMessages(prev => [...prev, userMsg, { id: noidyId, from: "noidy", text: "" }])
    setLoading(true)
    setFaceState("thinking")
    if (faceStateTimerRef.current) clearTimeout(faceStateTimerRef.current)

    try {
      const data = await sendMessage(text, 1, {
        onToken: (_token, displayReply) => {
          setFaceState("responding")
          setMessages(prev =>
            prev.map(msg => (msg.id === noidyId ? { ...msg, text: displayReply } : msg))
          )
        },
        onTasksChanged: () => setTaskRefresh(n => n + 1),
      })
      setMessages(prev =>
        prev.map(msg => (msg.id === noidyId ? { ...msg, text: data.response } : msg))
      )
      if (data.mood) setMood(data.mood)
    } catch (err) {
      setMessages(prev =>
        prev.map(msg =>
          msg.id === noidyId
            ? { ...msg, text: "Hmm, something went wrong on my end. Try again?" }
            : msg
        )
      )
    } finally {
      setLoading(false)
      setFaceState("responding")
      faceStateTimerRef.current = setTimeout(() => setFaceState("idle"), 2000)
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-zinc-800">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-full bg-violet-500 flex items-center justify-center text-white font-bold text-sm">N</div>
          <span className="text-white font-semibold text-lg">Noidy</span>
        </div>
        <div className="flex items-center gap-3">
          <MoodIndicator mood={mood} />
          <Link
            to="/settings"
            className="text-zinc-400 hover:text-zinc-200 p-1.5 rounded-lg hover:bg-zinc-800 transition-colors"
            aria-label="Settings"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="w-5 h-5"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={1.75}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"
              />
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
              />
            </svg>
          </Link>
        </div>
      </div>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Chat */}
        <div className="flex-1 flex flex-col overflow-hidden relative">
          <div className="flex justify-center py-4 border-b border-zinc-800/80 bg-zinc-950">
            <NoidyFace mood={mood} state={faceState} />
          </div>
          {reminderToast && (
            <div
              className="absolute top-4 left-4 right-4 z-10 flex items-start gap-3 rounded-xl border border-violet-500/30 bg-zinc-900/95 px-4 py-3 shadow-lg backdrop-blur-sm"
              role="status"
            >
              <span className="text-violet-400 text-sm shrink-0" aria-hidden="true">
                ⏰
              </span>
              <div className="flex-1 min-w-0">
                <p className="text-violet-300 text-xs font-medium uppercase tracking-wide">
                  Reminder
                </p>
                <p className="text-zinc-100 text-sm mt-0.5 leading-snug">{reminderToast}</p>
              </div>
              <button
                type="button"
                onClick={() => setReminderToast(null)}
                className="text-zinc-500 hover:text-zinc-300 text-lg leading-none shrink-0"
                aria-label="Dismiss reminder"
              >
                ×
              </button>
            </div>
          )}
          <div className="flex-1 overflow-y-auto px-4 py-6 flex flex-col gap-3">
            {messages.map(msg =>
              msg.from !== "noidy" || msg.text ? (
                <ChatBubble key={msg.id} message={msg} />
              ) : null
            )}
            {loading && messages[messages.length - 1]?.text === "" && (
              <div className="text-zinc-500 text-sm pl-2 animate-pulse">Noidy is typing...</div>
            )}
            <div ref={bottomRef} />
          </div>
          <MessageInput onSend={handleSend} disabled={loading} />
        </div>

        {/* Task Panel */}
        <TaskList refreshTrigger={taskRefresh} />
      </div>
    </div>
  )
}