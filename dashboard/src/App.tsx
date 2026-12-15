import ControlPad from "./ControlPad";
import { useEffect, useRef, useState } from 'react'

type Pose = { x: number; y: number; yaw: number }
type Stats = { count: number; last: number; avg: number; min: number; max: number }

const SCALE = 120 // pixels per metre
const SIZE = 600

function toPx(x: number, y: number): [number, number] {
  return [SIZE / 2 + x * SCALE, SIZE / 2 - y * SCALE] // y flipped: ROS y points up
}

// 2D robot icon (TurtleBot3-style): body, two wheels, lidar and a front marker
function drawRobot(ctx: CanvasRenderingContext2D, rx: number, ry: number, yaw: number, scale: number) {
  ctx.save()
  ctx.translate(rx, ry)
  ctx.rotate(-yaw)
  const L = 0.30 * scale
  const W = 0.24 * scale
  ctx.fillStyle = '#333'
  ctx.fillRect(-0.06 * scale, -W / 2 - 0.045 * scale, 0.12 * scale, 0.045 * scale)
  ctx.fillRect(-0.06 * scale, W / 2, 0.12 * scale, 0.045 * scale)
  ctx.fillStyle = '#4a90d9'
  ctx.strokeStyle = '#1d3f66'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.rect(-L / 2, -W / 2, L, W)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = '#222'
  ctx.beginPath()
  ctx.arc(-0.03 * scale, 0, 0.06 * scale, 0, 2 * Math.PI)
  ctx.fill()
  ctx.fillStyle = '#e8453c'
  ctx.beginPath()
  ctx.moveTo(L / 2 + 0.07 * scale, 0)
  ctx.lineTo(L / 2 - 0.01 * scale, -0.07 * scale)
  ctx.lineTo(L / 2 - 0.01 * scale, 0.07 * scale)
  ctx.closePath()
  ctx.fill()
  ctx.restore()
}

function draw(canvas: HTMLCanvasElement, pose: Pose | null, trail: [number, number][]) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.clearRect(0, 0, SIZE, SIZE)

  ctx.strokeStyle = '#e0e0e0'
  ctx.lineWidth = 1
  for (let g = -2.5; g <= 2.5; g += 0.5) {
    const [ax, ay] = toPx(g, -2.5)
    const [bx, by] = toPx(g, 2.5)
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke()
    const [cx, cy] = toPx(-2.5, g)
    const [dx, dy] = toPx(2.5, g)
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(dx, dy); ctx.stroke()
  }

  ctx.strokeStyle = '#999'
  ctx.lineWidth = 2
  ctx.beginPath(); ctx.moveTo(0, SIZE / 2); ctx.lineTo(SIZE, SIZE / 2); ctx.stroke()
  ctx.beginPath(); ctx.moveTo(SIZE / 2, 0); ctx.lineTo(SIZE / 2, SIZE); ctx.stroke()
  ctx.fillStyle = '#666'
  ctx.font = '12px sans-serif'
  ctx.fillText('x (m) \u2192', SIZE - 70, SIZE / 2 - 6)
  ctx.fillText('y (m) \u2191', SIZE / 2 + 6, 14)
  ctx.fillText('scale: 1 m = ' + SCALE + ' px', 10, SIZE - 10)

  if (trail.length > 1) {
    ctx.strokeStyle = '#4a90d9'
    ctx.lineWidth = 2
    ctx.beginPath()
    trail.forEach(([x, y], i) => {
      const [px, py] = toPx(x, y)
      if (i === 0) ctx.moveTo(px, py)
      else ctx.lineTo(px, py)
    })
    ctx.stroke()
  }

  if (pose) {
    const [rx, ry] = toPx(pose.x, pose.y)
    drawRobot(ctx, rx, ry, pose.yaw, SCALE)
  }
}

export default function App() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const trailRef = useRef<[number, number][]>([])
  const totalsRef = useRef({ count: 0, total: 0, min: Infinity, max: -Infinity })
  const [status, setStatus] = useState('Connecting...')
  const [pose, setPose] = useState<Pose | null>(null)
  const [lat, setLat] = useState<Stats>({ count: 0, last: 0, avg: 0, min: 0, max: 0 })

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8080')
    ws.onopen = () => setStatus('Connected')
    ws.onclose = () => setStatus('Disconnected')
    ws.onerror = () => setStatus('Error')
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data)
      // combined /twin_state message: send time "t" plus odometry
      if (m.type === undefined && typeof m.t === 'number') {
        const l = Date.now() - m.t
        const s = totalsRef.current
        s.count++
        s.total += l
        s.min = Math.min(s.min, l)
        s.max = Math.max(s.max, l)
        setLat({ count: s.count, last: l, avg: s.total / s.count, min: s.min, max: s.max })
        const yaw = Math.atan2(2 * (m.qw * m.qz + m.qx * m.qy), 1 - 2 * (m.qy * m.qy + m.qz * m.qz))
        trailRef.current.push([m.x, m.y])
        if (trailRef.current.length > 3000) trailRef.current.shift()
        setPose({ x: m.x, y: m.y, yaw })
      } else if (m.type === 'latency') {
        const l = Date.now() - m.t
        const s = totalsRef.current
        s.count++
        s.total += l
        s.min = Math.min(s.min, l)
        s.max = Math.max(s.max, l)
        setLat({ count: s.count, last: l, avg: s.total / s.count, min: s.min, max: s.max })
      } else if (m.type === 'odom') {
        const yaw = Math.atan2(2 * (m.qw * m.qz + m.qx * m.qy), 1 - 2 * (m.qy * m.qy + m.qz * m.qz))
        trailRef.current.push([m.x, m.y])
        if (trailRef.current.length > 3000) trailRef.current.shift()
        setPose({ x: m.x, y: m.y, yaw })
      }
    }
    return () => ws.close()
  }, [])

  useEffect(() => {
    if (canvasRef.current) draw(canvasRef.current, pose, trailRef.current)
  }, [pose])

  return (
    <div style={{ padding: 20 }}>
      <h1>Web-Based Digital Twin</h1>
      <p>Status: <b>{status}</b></p>
      <div style={{ display: 'flex', gap: 40, flexWrap: 'wrap' }}>
        <div>
          <h2>Robot position (2D view)</h2>
          <p>
            x: {pose ? pose.x.toFixed(3) : '-'} m &nbsp; y: {pose ? pose.y.toFixed(3) : '-'} m
            &nbsp; heading: {pose ? ((pose.yaw * 180) / Math.PI).toFixed(1) : '-'}&deg;
          </p>
          <canvas ref={canvasRef} width={SIZE} height={SIZE}
            style={{ border: '1px solid #888', background: '#fafafa' }} />
        </div>
        <div>
          <h2>Latency (custom backend)</h2>
          <p>Messages received: {lat.count}</p>
          <p>Latest latency: {lat.last.toFixed(2)} ms</p>
          <p>Average latency: {lat.avg.toFixed(2)} ms</p>
          <p>Min / Max latency: {lat.count ? lat.min.toFixed(2) : '-'} / {lat.count ? lat.max.toFixed(2) : '-'} ms</p>
        </div>
      </div>
    <ControlPad />
</div>
  )
}
