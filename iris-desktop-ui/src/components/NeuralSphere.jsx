
import { useEffect, useRef } from 'react'

function NeuralSphere({ status = 'idle' }) {
  const canvasRef = useRef(null)
  const statusRef = useRef(status)

  useEffect(() => {
    statusRef.current = status
  }, [status])

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')

    let animationFrame
    let width = 0
    let height = 0
    let rotation = 0
    let lastFrame = 0

    const nodeCount = 110
    const nodes = Array.from({ length: nodeCount }, (_, index) => {
      const y = 1 - (index / (nodeCount - 1)) * 2
      const radius = Math.sqrt(1 - y * y)
      const angle = Math.PI * (3 - Math.sqrt(5)) * index

      return {
        x: Math.cos(angle) * radius,
        y,
        z: Math.sin(angle) * radius,
        phase: Math.random() * Math.PI * 2,
      }
    })

    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5)

      width = rect.width
      height = rect.height

      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    }

    const draw = (timestamp) => {
      animationFrame = requestAnimationFrame(draw)

      // Limit animation work to approximately 30 FPS.
      if (timestamp - lastFrame < 33) return
      lastFrame = timestamp

      ctx.clearRect(0, 0, width, height)

      const currentStatus = statusRef.current

      const speed =
        currentStatus === 'thinking' ? 0.012 :
        currentStatus === 'listening' ? 0.004 :
        0.002

      rotation += speed

      const centerX = width / 2
      const centerY = height / 2
      const radius = Math.min(width, height) * 0.37

      // Outer energy field.
      const glow = ctx.createRadialGradient(
        centerX,
        centerY,
        radius * 0.1,
        centerX,
        centerY,
        radius * 1.6,
      )

      glow.addColorStop(0, 'rgba(0, 217, 255, 0.13)')
      glow.addColorStop(0.55, 'rgba(54, 139, 255, 0.05)')
      glow.addColorStop(1, 'rgba(6, 10, 18, 0)')

      ctx.fillStyle = glow
      ctx.fillRect(0, 0, width, height)

      const projected = nodes.map((node) => {
        const x = node.x * Math.cos(rotation) - node.z * Math.sin(rotation)
        const z = node.x * Math.sin(rotation) + node.z * Math.cos(rotation)

        const perspective = 2.6 / (2.6 + z * 0.45)

        return {
          x: centerX + x * radius * perspective,
          y: centerY + node.y * radius * perspective,
          z,
          depth: (z + 1) / 2,
          phase: node.phase,
        }
      })

      // Connect nearby nodes.
      ctx.lineWidth = 0.65

      for (let i = 0; i < projected.length; i++) {
        for (let j = i + 1; j < projected.length; j++) {
          const a = projected[i]
          const b = projected[j]

          const dx = a.x - b.x
          const dy = a.y - b.y
          const distance = Math.sqrt(dx * dx + dy * dy)

          if (distance < radius * 0.39) {
            const alpha = (1 - distance / (radius * 0.39)) * 0.28

            ctx.strokeStyle = `rgba(0, 217, 255, ${alpha})`
            ctx.beginPath()
            ctx.moveTo(a.x, a.y)
            ctx.lineTo(b.x, b.y)
            ctx.stroke()
          }
        }
      }

      // Draw nodes.
      projected.forEach((point) => {
        const pulse = 0.65 + Math.sin(timestamp * 0.002 + point.phase) * 0.35
        const size = 1 + point.depth * 1.8

        ctx.beginPath()
        ctx.arc(point.x, point.y, size * pulse, 0, Math.PI * 2)

        ctx.fillStyle = `rgba(100, 225, 255, ${0.3 + point.depth * 0.7})`
        ctx.shadowBlur = 9
        ctx.shadowColor = '#00D9FF'
        ctx.fill()
        ctx.shadowBlur = 0
      })

      // Central luminous core.
      const core = ctx.createRadialGradient(
        centerX,
        centerY,
        0,
        centerX,
        centerY,
        radius * 0.48,
      )

      core.addColorStop(0, 'rgba(0, 217, 255, 0.16)')
      core.addColorStop(0.45, 'rgba(54, 139, 255, 0.08)')
      core.addColorStop(1, 'rgba(0, 217, 255, 0)')

      ctx.fillStyle = core
      ctx.beginPath()
      ctx.arc(centerX, centerY, radius * 0.48, 0, Math.PI * 2)
      ctx.fill()
    }

    resize()

    const observer = new ResizeObserver(resize)
    observer.observe(canvas)

    animationFrame = requestAnimationFrame(draw)

    return () => {
      cancelAnimationFrame(animationFrame)
      observer.disconnect()
    }
  }, [])

  return (
    <div className="relative mx-auto h-[300px] w-full max-w-[420px]">
      <canvas
        ref={canvasRef}
        className="h-full w-full"
        aria-label={`IRIS neural visualization, ${status} state`}
        role="img"
      />
    </div>
  )
}

export default NeuralSphere
