export default function ChatBubble({ message }) {
    const isNoidy = message.from === "noidy"
  
    return (
      <div className={`flex ${isNoidy ? "justify-start" : "justify-end"}`}>
        <div className={`max-w-[75%] px-4 py-3 rounded-2xl text-sm leading-relaxed ${
          isNoidy
            ? "bg-zinc-800 text-zinc-100 rounded-tl-sm whitespace-pre-wrap"
            : "bg-violet-600 text-white rounded-tr-sm"
        }`}>
          {message.text}
        </div>
      </div>
    )
  }