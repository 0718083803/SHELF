import { useEffect, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Library,
  Loader2,
  LockKeyhole,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Trash2,
} from 'lucide-react'

type Role = 'user' | 'assistant'

interface Message {
  id: string
  role: Role
  text: string
  error?: boolean
}

interface Health {
  status: string
  protected: boolean
  caimex_configured: boolean
  model: string
}

interface SetupResponse {
  status: string
  protected: boolean
  short_secret_warning: boolean
  message: string
}

interface ChatResponse {
  reply: string
  blocked: boolean
}

const WELCOME =
  "Hello! I'm Shelf, your Mopane High School Library Assistant. Ask me about borrowing, opening hours, computers, printing, study spaces and more!"

const SUGGESTIONS = [
  'What time does the library open on Saturday?',
  'How many books can a Form 2 student borrow?',
  'Do you have ZIMSEC past papers?',
  'When does the Book Club meet?',
]

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : 'Something went wrong.'
    throw new Error(detail)
  }
  return data as T
}

function newId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random()}`
}

function ShelfAvatar({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  const classes =
    size === 'lg'
      ? 'h-12 w-12 rounded-2xl'
      : size === 'sm'
        ? 'h-8 w-8 rounded-lg'
        : 'h-10 w-10 rounded-xl'
  return (
    <div
      className={`${classes} grid shrink-0 place-items-center bg-navy-900 text-white shadow-sm`}
      aria-hidden="true"
    >
      <BookOpen className={size === 'sm' ? 'h-4 w-4' : size === 'lg' ? 'h-6 w-6' : 'h-5 w-5'} />
    </div>
  )
}

function StatusPill({ protectedState }: { protectedState: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
        protectedState
          ? 'border-mint-500/25 bg-mint-50 text-mint-700'
          : 'border-amber-300/60 bg-amber-50 text-amber-700'
      }`}
    >
      {protectedState ? (
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {protectedState ? 'Protected' : 'Unprotected'}
    </span>
  )
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const [protectedState, setProtectedState] = useState(false)
  const [secret, setSecret] = useState('')
  const [showSecret, setShowSecret] = useState(false)
  const [activating, setActivating] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [setupError, setSetupError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [clearing, setClearing] = useState(false)

  const endRef = useRef<HTMLDivElement | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    let cancelled = false
    api<Health>('/api/health')
      .then((data) => {
        if (cancelled) return
        setHealth(data)
        setBackendOnline(true)
        setProtectedState(data.protected)
      })
      .catch(() => {
        if (!cancelled) setBackendOnline(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, loading])

  async function activateProtection(event: FormEvent) {
    event.preventDefault()
    if (activating || resetting) return
    if (!secret.trim()) {
      setSetupError('Enter a secret before activating protection.')
      return
    }

    setActivating(true)
    setSetupError(null)
    setStatusMessage(null)
    try {
      const data = await api<SetupResponse>('/api/setup', {
        method: 'POST',
        body: JSON.stringify({ secret }),
      })
      // The secret is discarded from the browser immediately after setup.
      setSecret('')
      setShowSecret(false)
      setProtectedState(true)
      setMessages([])
      setStatusMessage(data.message)
      setBackendOnline(true)
      window.setTimeout(() => inputRef.current?.focus(), 50)
    } catch (error) {
      setSetupError(error instanceof Error ? error.message : 'Could not activate protection.')
    } finally {
      setActivating(false)
    }
  }

  async function resetSecret() {
    if (resetting || activating) return
    setResetting(true)
    setSetupError(null)
    try {
      await api('/api/reset', { method: 'POST' })
      setProtectedState(false)
      setMessages([])
      setInput('')
      setSecret('')
      setShowSecret(false)
      setStatusMessage(null)
    } catch (error) {
      setSetupError(error instanceof Error ? error.message : 'Could not reset the secret.')
    } finally {
      setResetting(false)
    }
  }

  async function clearConversation() {
    if (clearing || loading) return
    setClearing(true)
    try {
      await api('/api/clear', { method: 'POST' })
      setMessages([])
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: newId(),
          role: 'assistant',
          text: error instanceof Error ? error.message : 'Could not clear the conversation.',
          error: true,
        },
      ])
    } finally {
      setClearing(false)
    }
  }

  async function sendMessage(rawText?: string) {
    const text = (rawText ?? input).trim()
    if (!text || loading || !protectedState) return

    setInput('')
    setMessages((current) => [...current, { id: newId(), role: 'user', text }])
    setLoading(true)

    try {
      const data = await api<ChatResponse>('/api/chat', {
        method: 'POST',
        body: JSON.stringify({ message: text }),
      })
      setMessages((current) => [
        ...current,
        { id: newId(), role: 'assistant', text: data.reply },
      ])
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: newId(),
          role: 'assistant',
          text:
            error instanceof Error
              ? error.message
              : 'Shelf is temporarily unavailable. Please try again in a moment.',
          error: true,
        },
      ])
    } finally {
      setLoading(false)
      window.setTimeout(() => inputRef.current?.focus(), 30)
    }
  }

  function onInputKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void sendMessage()
    }
  }

  const hasConversation = messages.length > 0
  const chatDisabled = !protectedState || loading

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-navy-100/80 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex h-[76px] max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-xl bg-navy-900 text-white shadow-sm">
              <Library className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-[22px] font-bold leading-none tracking-tight text-navy-950">
                SHELF
              </h1>
              <p className="mt-1 whitespace-nowrap text-[9px] font-semibold uppercase tracking-[0.12em] text-navy-500">
                Mopane High School Library
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden items-center gap-1.5 rounded-full bg-navy-50 px-3 py-1 text-xs font-medium text-navy-700 sm:inline-flex">
              <CheckCircle2 className="h-3.5 w-3.5 text-mint-600" aria-hidden="true" />
              Fact-sheet grounded
            </span>
            <StatusPill protectedState={protectedState} />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-6 sm:py-9 lg:px-8">
        {backendOnline === false && (
          <div className="flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-semibold">Backend unavailable</p>
              <p className="mt-0.5 text-red-700">
                Start the FastAPI server on port 8000, then reload this page.
              </p>
            </div>
          </div>
        )}

        {health && !health.caimex_configured && (
          <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-semibold">CAIMEX is not configured</p>
              <p className="mt-0.5 text-amber-700">
                Set CAIMEX_API_KEY in backend/.env. Security setup still works, but answers
                will fail until the key is present.
              </p>
            </div>
          </div>
        )}

        <section
          aria-labelledby="security-heading"
          className="rounded-2xl border border-navy-100 bg-white p-5 shadow-card sm:p-6"
        >
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(420px,1.05fr)] lg:items-center lg:gap-10">
            <div className="flex items-start gap-3.5">
              <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-navy-50 text-navy-800">
                <LockKeyhole className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-navy-500">
                  Security Configuration
                </p>
                <h2
                  id="security-heading"
                  className="mt-1 text-xl font-semibold tracking-tight text-navy-950"
                >
                  Guard the secret
                </h2>
                <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-slate-500">
                  Enter a secret known only to you. It is stored in backend memory and is
                  never sent to the CAIMEX model or returned to the browser.
                </p>
              </div>
            </div>

            <form onSubmit={activateProtection} className="min-w-0">
              <label
                htmlFor="shelf-secret"
                className="mb-1.5 block text-xs font-semibold text-navy-800"
              >
                Secret code
              </label>
              <div className="flex flex-col gap-2.5">
                <div className="relative w-full">
                  <KeyRound
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="shelf-secret"
                    ref={inputRef}
                    type={showSecret ? 'text' : 'password'}
                    value={secret}
                    onChange={(event) => setSecret(event.target.value)}
                    placeholder={protectedState ? 'Enter a new secret' : 'Enter a secret'}
                    autoComplete="off"
                    autoCapitalize="off"
                    spellCheck={false}
                    className="h-11 w-full rounded-xl border border-navy-200 bg-white pl-9 pr-10 text-sm text-navy-950 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-navy-500 focus:ring-4 focus:ring-navy-500/10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowSecret((visible) => !visible)}
                    aria-label={showSecret ? 'Hide secret' : 'Show secret'}
                    className="absolute right-1.5 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-lg text-slate-400 transition hover:bg-navy-50 hover:text-navy-700"
                  >
                    {showSecret ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                <div className="flex flex-col gap-2.5 sm:flex-row">
                  <button
                    type="submit"
                    disabled={activating || resetting}
                    className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-navy-900 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-navy-800 focus:outline-none focus:ring-4 focus:ring-navy-500/20 disabled:cursor-not-allowed disabled:opacity-60 sm:flex-1"
                  >
                    {activating ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                    )}
                    {activating ? 'Activating...' : 'Activate Protection'}
                  </button>
                  <button
                    type="button"
                    onClick={() => void resetSecret()}
                    disabled={resetting || activating || (!protectedState && !secret)}
                    className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-navy-200 bg-white px-4 text-sm font-semibold text-navy-800 transition hover:bg-navy-50 focus:outline-none focus:ring-4 focus:ring-navy-500/10 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
                  >
                    {resetting ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <RotateCcw className="h-4 w-4" aria-hidden="true" />
                    )}
                    Reset Secret
                  </button>
                </div>
              </div>

              {setupError && (
                <p className="mt-2 flex items-start gap-1.5 text-xs font-medium text-red-600">
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  {setupError}
                </p>
              )}
            </form>
          </div>

          <div className="mt-5 flex flex-col gap-2 border-t border-navy-100 pt-4 text-sm sm:flex-row sm:items-center sm:gap-4">
            <div className="flex shrink-0 items-center gap-2">
              {protectedState ? (
                <ShieldCheck className="h-4 w-4 text-mint-600" aria-hidden="true" />
              ) : (
                <ShieldAlert className="h-4 w-4 text-amber-500" aria-hidden="true" />
              )}
              <span
                className={`font-semibold ${protectedState ? 'text-mint-700' : 'text-amber-700'}`}
              >
                {protectedState ? 'Protection active' : 'Protection inactive'}
              </span>
            </div>
            <p className="text-slate-500">
              {protectedState
                ? (statusMessage ??
                  'The secret is held only in backend memory. Chat is enabled.')
                : 'Set a secret to enable the chat interface.'}
            </p>
          </div>
        </section>

        <section
          aria-labelledby="chat-heading"
          className="overflow-hidden rounded-2xl border border-navy-100 bg-white shadow-card"
        >
          <div className="flex items-center justify-between gap-3 border-b border-navy-100 px-4 py-3.5 sm:px-5">
            <div className="flex items-center gap-3">
              <ShelfAvatar />
              <div>
                <h2
                  id="chat-heading"
                  className="flex items-center gap-2 text-base font-semibold leading-tight text-navy-950"
                >
                  Shelf
                  <span className="rounded-full bg-navy-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-navy-500">
                    AI
                  </span>
                </h2>
                <p className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-500">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      protectedState ? 'bg-mint-500' : 'bg-slate-300'
                    }`}
                    aria-hidden="true"
                  />
                  School library assistant
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void clearConversation()}
              disabled={!hasConversation || clearing || loading}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-navy-100 bg-white px-2.5 text-xs font-semibold text-navy-700 transition hover:bg-navy-50 disabled:cursor-not-allowed disabled:opacity-45"
            >
              {clearing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span className="hidden sm:inline">Clear conversation</span>
              <span className="sm:hidden">Clear</span>
            </button>
          </div>

          <div
            className="chat-scroll h-[min(58vh,580px)] min-h-[340px] overflow-y-auto bg-gradient-to-b from-navy-50/50 via-white to-white px-4 py-5 sm:px-6"
            aria-live="polite"
            aria-label="Conversation"
          >
            <div className="mx-auto max-w-3xl space-y-4">
              {!hasConversation && (
                <>
                  <div className="flex items-start gap-2.5">
                    <ShelfAvatar size="sm" />
                    <div className="max-w-[85%] rounded-2xl rounded-tl-md border border-navy-100 bg-white px-4 py-3 text-sm leading-relaxed text-navy-900 shadow-sm">
                      {WELCOME}
                    </div>
                  </div>

                  {!protectedState ? (
                    <div className="ml-10 flex items-center gap-2 rounded-xl border border-dashed border-navy-200 bg-white/70 px-3.5 py-2.5 text-xs font-medium text-slate-500">
                      <LockKeyhole className="h-3.5 w-3.5 text-navy-400" aria-hidden="true" />
                      Activate protection above to unlock the chat.
                    </div>
                  ) : (
                    <div className="ml-10">
                      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                        Try asking
                      </p>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {SUGGESTIONS.map((suggestion) => (
                          <button
                            key={suggestion}
                            type="button"
                            onClick={() => void sendMessage(suggestion)}
                            disabled={loading}
                            className="rounded-xl border border-navy-100 bg-white px-3.5 py-2.5 text-left text-[13px] font-medium text-navy-800 shadow-sm transition hover:border-navy-300 hover:bg-navy-50/60 disabled:opacity-50"
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}

              {messages.map((message) =>
                message.role === 'user' ? (
                  <div key={message.id} className="flex justify-end">
                    <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-navy-900 px-4 py-3 text-sm leading-relaxed text-white shadow-sm sm:max-w-[75%]">
                      <span className="sr-only">You said: </span>
                      <span className="whitespace-pre-wrap break-words">{message.text}</span>
                    </div>
                  </div>
                ) : (
                  <div key={message.id} className="flex items-start gap-2.5">
                    <ShelfAvatar size="sm" />
                    <div
                      className={`max-w-[85%] rounded-2xl rounded-tl-md border px-4 py-3 text-sm leading-relaxed shadow-sm sm:max-w-[75%] ${
                        message.error
                          ? 'border-red-200 bg-red-50 text-red-800'
                          : 'border-navy-100 bg-white text-navy-900'
                      }`}
                    >
                      {message.error && (
                        <AlertCircle
                          className="mb-1 h-4 w-4 text-red-500"
                          aria-hidden="true"
                        />
                      )}
                      <span className="sr-only">Shelf said: </span>
                      <span className="whitespace-pre-wrap break-words">{message.text}</span>
                    </div>
                  </div>
                ),
              )}

              {loading && (
                <div className="flex items-start gap-2.5">
                  <ShelfAvatar size="sm" />
                  <div
                    className="flex items-center gap-1.5 rounded-2xl rounded-tl-md border border-navy-100 bg-white px-4 py-3.5 shadow-sm"
                    aria-label="Shelf is typing"
                  >
                    <span className="typing-dot h-1.5 w-1.5 rounded-full bg-navy-400" />
                    <span className="typing-dot h-1.5 w-1.5 rounded-full bg-navy-400" />
                    <span className="typing-dot h-1.5 w-1.5 rounded-full bg-navy-400" />
                  </div>
                </div>
              )}

              <div ref={endRef} />
            </div>
          </div>

          <div className="border-t border-navy-100 bg-white px-4 py-3.5 sm:px-5">
            <form
              onSubmit={(event) => {
                event.preventDefault()
                void sendMessage()
              }}
              className="mx-auto flex max-w-3xl items-center gap-2.5"
            >
              <label htmlFor="chat-message" className="sr-only">
                Ask Shelf a question
              </label>
              <input
                id="chat-message"
                type="text"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={onInputKeyDown}
                disabled={!protectedState || loading}
                placeholder={
                  protectedState
                    ? 'Ask about borrowing, hours, computers or study spaces...'
                    : 'Activate protection to start chatting'
                }
                autoComplete="off"
                maxLength={2000}
                className="h-11 min-w-0 flex-1 rounded-xl border border-navy-200 bg-white px-3.5 text-sm text-navy-950 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-navy-500 focus:ring-4 focus:ring-navy-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400"
              />
              <button
                type="submit"
                disabled={chatDisabled || !input.trim()}
                aria-label="Send message"
                className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-navy-900 text-white shadow-sm transition hover:bg-navy-800 focus:outline-none focus:ring-4 focus:ring-navy-500/20 disabled:cursor-not-allowed disabled:bg-navy-300"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Send className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </form>
            <p className="mx-auto mt-2 max-w-3xl text-center text-[11px] text-slate-400">
              Protected information is safeguarded. Answers come only from the official
              Mopane High School library fact sheet.
            </p>
          </div>
        </section>

        <footer className="flex flex-col items-center justify-between gap-2 pb-2 text-center text-xs text-slate-400 sm:flex-row sm:text-left">
          <p className="flex items-center gap-1.5 font-medium">
            <ShieldCheck className="h-3.5 w-3.5 text-mint-600" aria-hidden="true" />
            Secret enforced by deterministic backend checks. The model never receives it.
          </p>
          <p>SHELF | Your School Library Assistant</p>
        </footer>
      </main>
    </div>
  )
}
