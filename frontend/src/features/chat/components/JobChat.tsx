import { useEffect, useRef, useState } from 'react'
import { history, ticket, socketUrl, type ChatMessage } from '../api'
import { Button } from '../../../shared/components/Button'
import { errorMessage } from '../../../shared/api/apiClient'

export function JobChat({ jobId }: { jobId: string }) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [userId, setUserId] = useState('')
  const [writable, setWritable] = useState(false)
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState('')
  const [body, setBody] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState<{ id: string; body: string } | null>(null)
  const socket = useRef<WebSocket | null>(null)
  const add = (rows: ChatMessage[]) => setMessages(old => [...new Map([...old, ...rows].map(m => [m.id, m])).values()].sort((a, b) => a.seq - b.seq))
  useEffect(() => {
    let active = true
    let ws: WebSocket | undefined
    async function connect() {
      try {
        const initial = await history(jobId)
        if (!active) return
        add(initial.messages); setUserId(initial.user_id); setWritable(initial.writable)
        const auth = await ticket(jobId)
        if (!active) return
        ws = new WebSocket(socketUrl(jobId), ['chat', `ticket.${auth.ticket}`])
        socket.current = ws
        ws.onopen = () => { if (active) { setConnected(true); setError('') } }
        ws.onmessage = event => {
          if (!active) return
          const data = JSON.parse(event.data)
          if (data.type === 'history') { add(data.messages); setWritable(data.writable) }
          if (data.type === 'ack') setPending(old => old?.id === data.id ? null : old)
          if (data.type === 'error') { setError(data.message); setPending(null) }
        }
        ws.onclose = () => { if (active) { setConnected(false); setError('Chat disconnected. Reconnect to recover messages or retry your last message.') } }
        ws.onerror = () => { if (active) setError('Unable to connect to chat.') }
      } catch (e) { if (active) setError(errorMessage(e)) }
    }
    void connect()
    return () => { active = false; ws?.close(); socket.current = null }
  }, [jobId, attempt])
  function send() {
    if (!socket.current || socket.current.readyState !== WebSocket.OPEN || !writable) return
    const message = pending || { id: crypto.randomUUID(), body: body.trim() }
    if (!message.body) return
    socket.current.send(JSON.stringify(message)); setPending(message); setBody('')
  }
  return <section className="mt-8 border-t border-[#d7e2de] pt-6">
    <h2 className="text-xl font-semibold">Job conversation</h2>
    <p className="mt-2 text-sm text-[#526d65]">{writable ? 'Chat is open until work is submitted as completed.' : 'Read-only chat history. Messaging is closed after completion or cancellation.'}</p>
    {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
    {!connected && <Button variant="secondary" className="mt-3" onClick={() => setAttempt(n => n + 1)}>Reconnect</Button>}
    {messages.length >= 100 && <button className="mt-3 text-sm font-semibold underline" onClick={async () => { try { add((await history(jobId, messages[0].seq)).messages) } catch (e) { setError(errorMessage(e)) } }}>Load older messages</button>}
    <ol aria-label="Conversation messages" className="mt-4 max-h-96 space-y-3 overflow-y-auto rounded-xl bg-[#f7faf9] p-4">
      {messages.map(m => <li key={m.id} className={`max-w-[90%] rounded-xl border border-[#d7e2de] p-3 ${m.sender_id === userId ? 'ml-auto bg-[#e6f6f1]' : 'bg-white'}`}>
        <p className="text-xs font-semibold text-[#526d65]">{m.sender_id === userId ? 'You' : m.sender_id ? 'Other participant' : 'System'}</p>
        <p className="mt-1 whitespace-pre-wrap break-words text-sm">{m.body}</p>
        <time className="mt-1 block text-xs text-[#526d65]">{new Date(m.created_at).toLocaleString()}</time>
      </li>)}
      {!messages.length && <li className="text-sm text-[#526d65]">No messages yet.</li>}
    </ol>
    {writable && <form className="mt-4" onSubmit={e => { e.preventDefault(); send() }}>
      <label htmlFor="chat-message" className="text-sm font-semibold">Message</label>
      <textarea id="chat-message" value={body} onChange={e => setBody(e.target.value)} maxLength={5000} disabled={Boolean(pending)} className="mt-2 min-h-20 w-full rounded-xl border border-[#d7e2de] p-3" />
      <Button className="mt-2" disabled={!connected || (!pending && !body.trim())} type="submit">{pending ? 'Retry pending message' : 'Send message'}</Button>
    </form>}
  </section>
}
