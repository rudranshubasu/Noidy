import { useEffect, useRef } from "react"

const W = 128
const H = 64
const SCALE = 3

const MOOD_COLORS = {
  hype: "#22c55e",
  sass: "#eab308",
  boss: "#ef4444",
}

const BG = "#0a0a0a"
const TRANSITION_MS = 420

function roundedRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function drawRoundedRect(ctx, x, y, w, h, r, fill) {
  roundedRect(ctx, x, y, w, h, r)
  ctx.fillStyle = fill
  ctx.fill()
}

function easeOutBounce(t) {
  const n1 = 7.5625
  const d1 = 2.75
  if (t < 1 / d1) return n1 * t * t
  if (t < 2 / d1) return n1 * (t -= 1.5 / d1) * t + 0.75
  if (t < 2.5 / d1) return n1 * (t -= 2.25 / d1) * t + 0.9375
  return n1 * (t -= 2.625 / d1) * t + 0.984375
}

function getBlinkPhase(t) {
  const cycle = 3.5 + (Math.sin(t * 0.17) * 0.5 + 0.5)
  const phase = t % cycle
  if (phase < 0.12) return phase / 0.12
  return -1
}

function getLookOffset(t) {
  const cycle = 9 + (Math.sin(t * 0.11) * 1 + 1)
  const phase = t % cycle
  if (phase < 1.2) {
    const dir = Math.sin(t * 0.07) > 0 ? 3 : -3
    return dir
  }
  return 0
}

function getTransitionOffset(mood, elapsed) {
  const p = Math.min(1, elapsed / TRANSITION_MS)
  if (p >= 1) return { dx: 0, dy: 0, rot: 0, alpha: 1 }

  switch (mood) {
    case "hype": {
      const jump = p < 0.35 ? -8 * (1 - p / 0.35) : easeOutBounce((p - 0.35) / 0.65) * 8 - 8
      return { dx: 0, dy: jump, rot: 0, alpha: 1 }
    }
    case "sass": {
      const rot = p < 0.4 ? -0.12 * (1 - p / 0.4) : 0
      return { dx: 0, dy: 0, rot, alpha: 1 }
    }
    case "boss": {
      const alpha = p < 0.08 ? 0 : Math.min(1, (p - 0.08) / 0.2)
      return { dx: 0, dy: 0, rot: 0, alpha }
    }
    default:
      return { dx: 0, dy: 0, rot: 0, alpha: 1 }
  }
}

function drawEye(ctx, cx, cy, ew, eh, color, pupilShiftX, heavyLid) {
  const x = cx - ew / 2
  const y = cy - eh / 2
  drawRoundedRect(ctx, x, y, ew, eh, 2, color)

  if (pupilShiftX !== 0 && eh >= 6) {
    const pw = Math.max(3, ew * 0.35)
    const ph = Math.max(3, eh * 0.55)
    const px = cx + pupilShiftX - pw / 2
    const py = cy - ph / 2
    ctx.globalAlpha = 0.35
    drawRoundedRect(ctx, px, py, pw, ph, 1, BG)
    ctx.globalAlpha = 1
  }

  if (heavyLid) {
    const lidH = eh * 0.4
    drawRoundedRect(ctx, x, y, ew, lidH, 2, BG)
  }
}

function drawSparkles(ctx, cx, cy, t, color) {
  const pulse = 0.5 + Math.sin(t * 8) * 0.5
  const rays = 8
  for (let i = 0; i < rays; i++) {
    const angle = (i / rays) * Math.PI * 2 + t * 2
    const dist = 9 + pulse * 2
    const sx = Math.round(cx + Math.cos(angle) * dist)
    const sy = Math.round(cy + Math.sin(angle) * dist)
    ctx.globalAlpha = 0.4 + pulse * 0.6
    ctx.fillStyle = color
    ctx.fillRect(sx, sy, 1, 1)
    if (i % 2 === 0) ctx.fillRect(sx + 1, sy, 1, 1)
  }
  ctx.globalAlpha = 1
}

function drawMouth(ctx, mood, state, color) {
  const cx = 64
  const cy = 44
  ctx.strokeStyle = color
  ctx.lineWidth = 2
  ctx.lineCap = "round"

  if (state === "thinking") {
    ctx.beginPath()
    ctx.moveTo(cx - 8, cy)
    ctx.lineTo(cx + 8, cy)
    ctx.stroke()
    return
  }

  if (state === "responding" && mood === "hype") {
    ctx.beginPath()
    ctx.ellipse(cx, cy + 1, 5, 4, 0, 0, Math.PI * 2)
    ctx.stroke()
    return
  }

  if (mood === "sass" || (state === "responding" && mood === "sass")) {
    ctx.beginPath()
    ctx.moveTo(cx - 10, cy - 1)
    ctx.quadraticCurveTo(cx - 2, cy + 4, cx + 10, cy)
    ctx.stroke()
    return
  }

  if (mood === "boss") {
    ctx.beginPath()
    ctx.moveTo(cx - 9, cy)
    ctx.lineTo(cx + 9, cy)
    ctx.stroke()
    return
  }

  // hype idle / default happy curve
  ctx.beginPath()
  ctx.moveTo(cx - 9, cy)
  ctx.quadraticCurveTo(cx, cy + 5, cx + 9, cy)
  ctx.stroke()
}

function drawThinkingDots(ctx, t, color) {
  const baseX = 58
  const y = 52
  const active = Math.floor(t * 3) % 4
  for (let i = 0; i < 3; i++) {
    ctx.globalAlpha = i < active ? 1 : 0.25
    ctx.fillStyle = color
    ctx.fillRect(baseX + i * 5, y, 2, 2)
  }
  ctx.globalAlpha = 1
}

function drawCheeks(ctx, leftCx, rightCx, cy, t, color) {
  const pulse = 0.25 + Math.sin(t * 3) * 0.1
  ctx.globalAlpha = pulse
  ctx.fillStyle = color
  ctx.fillRect(Math.round(leftCx - 10), cy + 6, 3, 2)
  ctx.fillRect(Math.round(rightCx + 7), cy + 6, 3, 2)
  ctx.globalAlpha = 1
}

function drawScanlines(ctx) {
  ctx.fillStyle = "rgba(0,0,0,0.12)"
  for (let y = 0; y < H; y += 2) {
    ctx.fillRect(0, y, W, 1)
  }
}

function drawFrame(ctx, t, mood, state, transitionMood, transitionElapsed) {
  const color = MOOD_COLORS[mood] ?? MOOD_COLORS.hype
  const trans = transitionMood
    ? getTransitionOffset(transitionMood, transitionElapsed)
    : { dx: 0, dy: 0, rot: 0, alpha: 1 }

  let bobY = 0
  let bounceY = 0
  let tilt = 0
  let pupilScan = 0
  let blinkSquish = 1
  let lookX = 0
  let noBlink = false
  let noBob = false

  if (state === "idle" && mood !== "boss") {
    const blink = getBlinkPhase(t)
    if (blink >= 0) blinkSquish = 0.2 + (1 - blink) * 0.8
    lookX = getLookOffset(t)
    bobY = Math.sin(t * 1.8) * 1.5
  }

  if (state === "thinking") {
    pupilScan = Math.sin(t * 2.2) * 4
    noBlink = true
  }

  if (state === "responding") {
    if (mood === "hype") {
      bounceY = Math.sin(t * 14) * 3
      noBlink = true
    } else if (mood === "sass") {
      tilt = -0.052
      noBlink = true
    } else if (mood === "boss") {
      noBlink = true
      noBob = true
    }
  }

  if (mood === "boss" && state === "idle") {
    noBlink = true
    noBob = true
  }

  ctx.clearRect(0, 0, W, H)
  ctx.fillStyle = BG
  ctx.fillRect(0, 0, W, H)

  ctx.save()
  ctx.globalAlpha = trans.alpha
  const faceCx = 64 + trans.dx
  const faceCy = 32 + trans.dy + (noBob ? 0 : bobY) + bounceY
  ctx.translate(faceCx, faceCy)
  ctx.rotate(trans.rot + tilt)
  ctx.translate(-faceCx, -faceCy)

  const leftCx = 46
  const rightCx = 82
  const eyeY = 26

  let leftW = 12
  let leftH = 10
  let rightW = 12
  let rightH = 10
  let leftPupil = lookX
  let rightPupil = lookX
  let heavyLid = false

  if (state === "thinking") {
    leftH = rightH = 4
    leftPupil = pupilScan
    rightPupil = pupilScan
  } else if (state === "responding" && mood === "hype") {
    leftW = rightW = 14
    leftH = rightH = 13
    leftPupil = rightPupil = 0
  } else if (state === "responding" && mood === "sass") {
    rightH = 5
    leftPupil = lookX
    rightPupil = lookX
  } else if ((state === "responding" && mood === "boss") || (mood === "boss" && state === "idle")) {
    heavyLid = true
    leftPupil = rightPupil = 0
  } else if (!noBlink && blinkSquish < 1) {
    leftH = rightH = Math.max(2, 10 * blinkSquish)
  }

  drawEye(ctx, leftCx, eyeY, leftW, leftH, color, leftPupil, heavyLid)
  drawEye(ctx, rightCx, eyeY, rightW, rightH, color, rightPupil, heavyLid)

  if (state === "responding" && mood === "hype") {
    drawSparkles(ctx, leftCx, eyeY, t, color)
    drawSparkles(ctx, rightCx, eyeY, t, color)
  }

  if (mood === "hype") {
    drawCheeks(ctx, leftCx, rightCx, eyeY, t, color)
  }

  drawMouth(ctx, mood, state, color)

  if (state === "thinking") {
    drawThinkingDots(ctx, t, color)
  }

  ctx.restore()
  drawScanlines(ctx)
}

export default function NoidyFace({ mood = "hype", state = "idle", className = "" }) {
  const canvasRef = useRef(null)
  const moodRef = useRef(mood)
  const transitionRef = useRef(null)
  const startRef = useRef(performance.now())

  useEffect(() => {
    if (moodRef.current !== mood) {
      transitionRef.current = { mood, start: performance.now() }
      moodRef.current = mood
    }
  }, [mood])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return undefined

    const ctx = canvas.getContext("2d")
    if (!ctx) return undefined

    let frameId = 0

    const loop = (now) => {
      const t = (now - startRef.current) / 1000
      let transitionMood = null
      let transitionElapsed = 0
      if (transitionRef.current) {
        transitionElapsed = now - transitionRef.current.start
        transitionMood = transitionRef.current.mood
        if (transitionElapsed >= TRANSITION_MS) {
          transitionRef.current = null
        }
      }

      drawFrame(ctx, t, mood, state, transitionMood, transitionElapsed)
      frameId = requestAnimationFrame(loop)
    }

    frameId = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(frameId)
  }, [mood, state])

  return (
    <div
      className={`inline-flex rounded-2xl overflow-hidden border border-zinc-800 bg-[#0a0a0a] shadow-lg ${className}`.trim()}
      style={{ width: W * SCALE, height: H * SCALE }}
    >
      <canvas
        ref={canvasRef}
        width={W}
        height={H}
        className="block w-full h-full"
        style={{
          width: W * SCALE,
          height: H * SCALE,
          imageRendering: "pixelated",
        }}
        aria-label={`Noidy face — ${mood} mood, ${state}`}
        role="img"
      />
    </div>
  )
}
