import { useEffect, useRef } from 'react';

export default function ControlPad() {
  const wsRef = useRef<WebSocket | null>(null);
  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8080');
    wsRef.current = ws;
    return () => ws.close();
  }, []);
  const send = (lin: number, ang: number) => {
    if (wsRef.current?.readyState === 1)
      wsRef.current.send(JSON.stringify({ type: 'cmd', lin, ang }));
  };
  const b = { padding: '10px 18px', margin: 4, fontSize: 16 } as const;
  return (
    <div style={{ marginTop: 12 }}>
      <h3>Control</h3>
      <button style={b} onClick={() => send(0.15, 0)}>Forward</button>
      <button style={b} onClick={() => send(0, 0.8)}>Left</button>
      <button style={b} onClick={() => send(0, -0.8)}>Right</button>
      <button style={b} onClick={() => send(-0.1, 0)}>Back</button>
      <button style={{ ...b, background: '#e55', color: '#fff' }} onClick={() => send(0, 0)}>Stop</button>
    </div>
  );
}
