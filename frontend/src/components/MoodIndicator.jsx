const MOODS = {
    hype: { emoji: "🔥", label: "Hype", color: "text-green-400" },
    sass: { emoji: "👀", label: "Sass", color: "text-yellow-400" },
    boss: { emoji: "💼", label: "Boss", color: "text-red-400" },
  }
  
  export default function MoodIndicator({ mood }) {
    const current = MOODS[mood] || MOODS.hype
  
    return (
      <div className={`flex items-center gap-1.5 text-xs font-medium ${current.color}`}>
        <span>{current.emoji}</span>
        <span>{current.label} Mode</span>
      </div>
    )
  }