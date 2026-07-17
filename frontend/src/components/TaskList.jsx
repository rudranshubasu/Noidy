import { useEffect, useState } from "react"
import { getTasks } from "../api/client"

const STATUS_COLORS = {
  pending: "text-yellow-400",
  in_progress: "text-blue-400",
  done: "text-green-400",
  overdue: "text-red-400",
}

const PRIORITY_COLORS = {
  high: "bg-red-500/20 text-red-400",
  medium: "bg-yellow-500/20 text-yellow-400",
  low: "bg-zinc-700 text-zinc-400",
}

export default function TaskList({ refreshTrigger }) {
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const data = await getTasks()
        setTasks(data)
      } catch (err) {
        console.error("Failed to load tasks", err)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [refreshTrigger])

  return (
    <div className="w-72 border-l border-zinc-800 flex flex-col bg-zinc-950">
      <div className="px-4 py-4 border-b border-zinc-800">
        <h2 className="text-white font-semibold text-sm">Tasks</h2>
        <p className="text-zinc-500 text-xs mt-0.5">{tasks.length} total</p>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-3 flex flex-col gap-2">
        {loading && (
          <p className="text-zinc-600 text-xs text-center mt-4">Loading...</p>
        )}
        {!loading && tasks.length === 0 && (
          <p className="text-zinc-600 text-xs text-center mt-4">
            No tasks yet — tell Noidy what you need to do!
          </p>
        )}
        {tasks.map(task => (
          <div key={task.id} className="bg-zinc-900 rounded-xl px-3 py-3 flex flex-col gap-1.5">
            <div className="flex items-start justify-between gap-2">
              <span className="text-zinc-100 text-xs font-medium leading-snug">{task.title}</span>
              {task.priority && (
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-medium shrink-0 ${PRIORITY_COLORS[task.priority] || PRIORITY_COLORS.low}`}>
                  {task.priority}
                </span>
              )}
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-[10px] font-medium ${STATUS_COLORS[task.status] || "text-zinc-500"}`}>
                {task.status?.replace("_", " ")}
              </span>
              {task.category && (
                <span className="text-[10px] text-zinc-600">{task.category}</span>
              )}
            </div>
            {task.due_date && (
              <span className="text-[10px] text-zinc-600">Due: {task.due_date}</span>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}