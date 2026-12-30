import { useEffect, useRef, useState } from 'react'
import { history, ticket, socketUrl, type ChatMessage } from '../api'
import { Button } from '../../../shared/components/Button'
import { errorMessage } from '../../../shared/api/apiClient'
import { ReportChatDialog } from './ReportChatDialog'

// The chat box on the task's escrow page (EscrowPage shows it when chat_available is true).
//
// How it works:
//   1. Load the history over normal HTTP and show it.
//   2. Get a one-time ticket, then open a WebSocket with it (browsers cannot send the login
//      token on a WebSocket, so the ticket stands in for it).
//   3. The server pushes "history" (new messages) about every second; we push our messages.
//      The server answers "ack" when a message is saved, or "error".
//   4. If the connection drops, the user presses Reconnect, which repeats steps 1 and 2.

export function JobChat({ jobId }: { jobId: string }) {
  // State: the messages on screen, who I am, whether I may send, connection status, the text box.
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [userId, setUserId] = useState('')
  const [writable, setWritable] = useState(false)
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState('')
  const [body, setBody] = useState('')
  const [attempt, setAttempt] = useState(0) // bumping it reconnects (the effect below re-runs)
  // The message sent but not yet confirmed by an "ack". While set, the box is locked and the
  // button offers a retry with the SAME id, so the server never saves it twice.
  const [pending, setPending] = useState<{ id: string; body: string } | null>(null)
  const socket = useRef<WebSocket | null>(null) // the open connection (a ref: changing it needs no redraw)
  // What is being reported: one message, the whole conversation, or nothing.
  const [reporting, setReporting] = useState<ChatMessage | 'conversation' | null>(null)
  const [reported, setReported] = useState(false)
  // Merge new messages into the list: no duplicates (keyed by id), sorted by seq,
  // and any message hidden by an admin shown as "[Message hidden]".
  const add = (rows: ChatMessage[], hiddenIds: string[] = []) => setMessages(old => [...new Map([...old, ...rows].map(m => [m.id, hiddenIds.includes(m.id) ? { ...m, body: '[Message hidden]' } : m])).values()].sort((a, b) => a.seq - b.seq))
  // Connect when the chat appears, and again on every Reconnect.
  useEffect(() => {
    let active = true // false once this effect is cleaned up; late replies are then ignored
    let ws: WebSocket | undefined
    async function connect() {
      try {
        const initial = await history(jobId)
        if (!active) return
        add(initial.messages, initial.hidden_ids); setUserId(initial.user_id); setWritable(initial.writable)
        // Steps 2 and 3: ticket, then the WebSocket, with the ticket in the protocol list.
        const auth = await ticket(jobId)
        if (!active) return
        ws = new WebSocket(socketUrl(jobId), ['chat', `ticket.${auth.ticket}`])
        socket.current = ws
        ws.onopen = () => { if (active) { setConnected(true); setError('') } }
        // Messages from the server: new messages, a save confirmation, or an error.
        ws.onmessage = event => {
          if (!active) return
          const data = JSON.parse(event.data)
          if (data.type === 'history') { add(data.messages, data.hidden_ids); setWritable(data.writable) }
          if (data.type === 'ack') setPending(old => old?.id === data.id ? null : old)
          if (data.type === 'error') { setError(data.message); setPending(null) }
        }
        ws.onclose = () => { if (active) { setConnected(false); setError('Chat disconnected. Reconnect to recover messages or retry your last message.') } }
        ws.onerror = () => { if (active) setError('Unable to connect to chat.') }
      } catch (e) { if (active) setError(errorMessage(e)) }
    }
    void connect()
    // Cleanup: leaving the page (or reconnecting) closes the old connection.
    return () => { active = false; ws?.close(); socket.current = null }
  }, [jobId, attempt])
  // Send the typed message, or retry the pending one. The id is made here (crypto.randomUUID).
  function send() {
    if (!socket.current || socket.current.readyState !== WebSocket.OPEN || !writable) return
    const message = pending || { id: crypto.randomUUID(), body: body.trim() }
    if (!message.body) return
    socket.current.send(JSON.stringify(message)); setPending(message); setBody('')
  }
  // Only the other person's real messages can be reported (not mine, system or hidden ones).
  const canReport = (m: ChatMessage) => Boolean(m.sender_id) && m.sender_id !== userId && m.body !== '[Message hidden]'
  return <section className="mt-8 border-t border-[#d7e2de] pt-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-xl font-semibold">Job conversation</h2>
      {userId && <button type="button" onClick={() => setReporting('conversation')} className="cursor-pointer text-sm font-semibold text-red-700 hover:underline">⚑ Report this conversation</button>}
    </div>
    {reported && <p role="status" className="mt-3 rounded-xl bg-[#e6f6f1] p-3 text-sm text-[#12684f]">Thanks. Your report was sent to the GIG admins, who will review this conversation.</p>}
    <p className="mt-2 text-sm text-[#526d65]">{writable ? 'Chat is open until work is submitted as completed.' : 'Read-only chat history. Messaging is closed after completion or cancellation.'}</p>
    {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
    {!connected && <Button variant="secondary" className="mt-3" onClick={() => setAttempt(n => n + 1)}>Reconnect</Button>}
    {/* 100 messages on screen means there may be older ones: offer to load them */}
    {messages.length >= 100 && <button className="mt-3 text-sm font-semibold underline" onClick={async () => { try { add((await history(jobId, messages[0].seq)).messages) } catch (e) { setError(errorMessage(e)) } }}>Load older messages</button>}
    <ol aria-label="Conversation messages" className="mt-4 max-h-96 space-y-3 overflow-y-auto rounded-xl bg-[#f7faf9] p-4">
      {messages.map(m => <li key={m.id} className={`max-w-[90%] rounded-xl border border-[#d7e2de] p-3 ${m.sender_id === userId ? 'ml-auto bg-[#e6f6f1]' : 'bg-white'}`}>
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs font-semibold text-[#526d65]">{m.sender_id === userId ? 'You' : m.sender_id ? 'Other participant' : 'System'}</p>
          {canReport(m) && <button type="button" onClick={() => setReporting(m)} aria-label="Report this message" className="cursor-pointer rounded px-1.5 text-xs font-semibold text-[#526d65] hover:bg-red-50 hover:text-red-700">⚑ Report</button>}
        </div>
        <p className="mt-1 whitespace-pre-wrap break-words text-sm">{m.body}</p>
        <time className="mt-1 block text-xs text-[#526d65]">{new Date(m.created_at).toLocaleString()}</time>
      </li>)}
      {!messages.length && <li className="text-sm text-[#526d65]">No messages yet.</li>}
    </ol>
    {/* The text box appears only while the task is in progress */}
    {writable && <form className="mt-4" onSubmit={e => { e.preventDefault(); send() }}>
      <label htmlFor="chat-message" className="text-sm font-semibold">Message</label>
      <textarea id="chat-message" value={body} onChange={e => setBody(e.target.value)} maxLength={5000} disabled={Boolean(pending)} className="mt-2 min-h-20 w-full rounded-xl border border-[#d7e2de] p-3" />
      <Button className="mt-2" disabled={!connected || (!pending && !body.trim())} type="submit">{pending ? 'Retry pending message' : 'Send message'}</Button>
    </form>}
    {reporting && <ReportChatDialog
      jobId={jobId}
      message={reporting === 'conversation' ? null : reporting}
      onClose={() => setReporting(null)}
      onReported={() => { setReporting(null); setReported(true) }}
    />}
  </section>
}
