import shutil, sys
p = sys.argv[1] if len(sys.argv) > 1 else "App.tsx"
s = open(p).read()
if "drawRobot" in s:
    sys.exit("already patched - nothing to do")
start_marker = "  if (pose) {\n    const [rx, ry] = toPx(pose.x, pose.y)"
i = s.find(start_marker)
assert i >= 0, "could not find the old robot-drawing block"
j = s.find("\n  }\n}", i)
assert j >= 0, "could not find the end of the draw function"
j += len("\n  }\n")
new_block = """  if (pose) {
    const [rx, ry] = toPx(pose.x, pose.y)
    drawRobot(ctx, rx, ry, pose.yaw, SCALE)
  }
"""
s = s[:i] + new_block + s[j:]
helper = """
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
"""
k = s.find("function draw")
assert k >= 0, "could not find function draw"
s = s[:k] + helper.lstrip("\n") + "\n" + s[k:]
shutil.copy(p, p + ".bak")
open(p, "w").write(s)
print("robot icon patch OK (backup saved as", p + ".bak)")
