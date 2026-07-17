import { useEffect, useRef } from "react"

const WS_URL = "ws://localhost:8000/ws"
const RECONNECT_DELAY_MS = 3000

export function useWebSocket({ onMessage } = {}) {
  const onMessageRef = useRef(onMessage)
  onMessageRef.current = onMessage

  useEffect(() => {
    let ws = null
    let reconnectTimer = null
    let unmounted = false

    function connect() {
      ws = new WebSocket(WS_URL)

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          onMessageRef.current?.(data)
        } catch (err) {
          console.error("WebSocket message parse error", err)
        }
      }

      ws.onclose = () => {
        ws = null
        if (!unmounted) {
          reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
        }
      }

      ws.onerror = () => {
        ws?.close()
      }
    }

    connect()

    return () => {
      unmounted = true
      clearTimeout(reconnectTimer)
      if (ws?.readyState === WebSocket.OPEN || ws?.readyState === WebSocket.CONNECTING) {
        ws.close()
      }
    }
  }, [])
}
