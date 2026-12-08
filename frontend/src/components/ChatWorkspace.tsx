import React, { useEffect, useRef, useState } from "react"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"
import remarkMath from "remark-math"
import rehypeKatex from "rehype-katex"
import {
  AlertCircle,
  ArrowUp,
  Cpu,
  FileText,
  Gauge,
  PanelLeft,
  PanelRight,
  Settings,
  Sparkles,
  Square,
  Wrench,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { dict, type Lang } from "@/lib/i18n"
import type {
  AppSettings,
  ChatMessage,
  ConversationDetail,
  ProviderInfo,
  RetrievedPageRef,
} from "@/lib/api"

interface ChatWorkspaceProps {
  lang: Lang
  conversation: ConversationDetail | null
  settings: AppSettings | null
  providers: Record<string, ProviderInfo>
  onSwitchProviderModel: (provider: string, model: string) => void
  onSendMessage: (text: string) => Promise<void>
  onStopGenerating: () => void
  sending: boolean
  streamStageLabel: string | null
  streamingText: string
  streamingSources: RetrievedPageRef[]
  pendingUserText: string | null
  error: string | null
  onCiteClick: (docId: string, pageNumber: number) => void
  onOpenSettings: () => void
  sidebarOpen: boolean
  onToggleSidebar: () => void
  viewerOpen: boolean
  onToggleViewer: () => void
}

const LABEL_TO_DOC_ID: Record<string, string> = {
  mr312: "mr312",
  "mr 312": "mr312",
  dp0_23a: "dp0_23a",
  "dp0 23a": "dp0_23a",
  dp0_parts: "dp0_parts",
  "dp0 parts": "dp0_parts",
  k4m_nt3784a: "k4m_nt3784a",
  "k4m nt3784a": "k4m_nt3784a",
  nt3784a: "k4m_nt3784a",
  "nt 3784a": "k4m_nt3784a",
  k4m_overhaul: "k4m_overhaul",
  "k4m overhaul": "k4m_overhaul",
  k4m_fs584: "k4m_fs584",
  "k4m specs": "k4m_fs584",
  fs5840120: "k4m_fs584",
  k4m_wiring: "k4m_wiring",
  "k4m wiring": "k4m_wiring",
  nt8145a: "nt8145a",
  "nt 8145a": "nt8145a",
}

function hasArabic(text: string): boolean {
  return /[\u0600-\u06FF]/.test(text)
}

/** Replace [DP0 23A · p.14] and legacy [Page 578] with clickable #docpage-<docId>-<num> links */
function linkifyCitations(text: string): string {
  let out = text.replace(
    /\[([A-Za-z0-9 _-]+?)\s*[·•,|/-]\s*(?:p\.?|page|صفحة)\s*(\d+)\]/gi,
    (full, rawLabel: string, num: string) => {
      const did = LABEL_TO_DOC_ID[rawLabel.trim().toLowerCase()]
      if (!did) return full
      return `[${rawLabel.trim()} · p.${num}](#docpage-${did}-${num})`
    }
  )
  out = out.replace(
    /\[(?:Page|صفحة|p\.?)\s*(\d+)\]/gi,
    (_m, num: string) => `[MR312 · p.${num}](#docpage-mr312-${num})`
  )
  return out
}

const MarkdownContent: React.FC<{
  content: string
  onCiteClick: (docId: string, pageNumber: number) => void
}> = ({ content, onCiteClick }) => {
  const rtl = hasArabic(content)
  return (
    <div className="mechanic-prose" dir={rtl ? "rtl" : "ltr"}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          p: ({ children }) => <p dir="auto">{children}</p>,
          li: ({ children }) => <li dir="auto">{children}</li>,
          h1: ({ children }) => <h1 dir="auto">{children}</h1>,
          h2: ({ children }) => <h2 dir="auto">{children}</h2>,
          h3: ({ children }) => <h3 dir="auto">{children}</h3>,
          blockquote: ({ children }) => <blockquote dir="auto">{children}</blockquote>,
          code: ({ className, children, ...props }) => {
            const isBlock = Boolean(className && className.includes("language-"))
            return (
              <code
                dir="ltr"
                className={cn("bidi-isolate", className)}
                {...props}
              >
                {children}
              </code>
            )
          },
          a: ({ href, children }) => {
            if (href && href.startsWith("#docpage-")) {
              const rest = href.replace("#docpage-", "")
              const lastDash = rest.lastIndexOf("-")
              const did = rest.slice(0, lastDash) || "mr312"
              const pno = parseInt(rest.slice(lastDash + 1), 10)
              return (
                <button
                  type="button"
                  dir="ltr"
                  onClick={() => onCiteClick(did, pno)}
                  className="bidi-isolate pressable mx-1 inline-flex items-center gap-1 rounded-md border border-amber-500/35 bg-amber-500/12 px-1.5 py-0.5 font-mono-tabular text-[11px] font-medium text-amber-300 hover:bg-amber-500/22 cursor-pointer align-baseline"
                >
                  <FileText className="h-2.5 w-2.5 shrink-0" />
                  <span>{children}</span>
                </button>
              )
            }
            return (
              <a
                href={href}
                target="_blank"
                rel="noreferrer"
                className="text-amber-400 underline underline-offset-4"
              >
                {children}
              </a>
            )
          },
        }}
      >
        {linkifyCitations(content)}
      </ReactMarkdown>
    </div>
  )
}

export const ChatWorkspace: React.FC<ChatWorkspaceProps> = ({
  lang,
  conversation,
  settings,
  providers,
  onSwitchProviderModel,
  onSendMessage,
  onStopGenerating,
  sending,
  streamStageLabel,
  streamingText,
  streamingSources,
  pendingUserText,
  error,
  onCiteClick,
  onOpenSettings,
  sidebarOpen,
  onToggleSidebar,
  viewerOpen,
  onToggleViewer,
}) => {
  const t = dict[lang]
  const [input, setInput] = useState("")
  const scrollRef = useRef<HTMLDivElement | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)

  const messages: ChatMessage[] = conversation?.messages ?? []
  const usedTokens = conversation?.total_tokens ?? 0
  const limitTokens = settings?.context_token_limit ?? 32000
  const ctxPct = Math.min(100, Math.round((usedTokens / Math.max(limitTokens, 1)) * 100))

  const activeProvider = settings?.provider ?? "gemini"
  const activeModel = settings?.model ?? "gemini-2.5-flash"
  const hasActiveKey =
    (activeProvider === "gemini" && settings?.has_gemini_key) ||
    (activeProvider === "openai" && settings?.has_openai_key) ||
    (activeProvider === "groq" && settings?.has_groq_key)

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages.length, sending, streamingText, streamStageLabel])

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault()
    const trimmed = input.trim()
    if (!trimmed || sending) return
    setInput("")
    await onSendMessage(trimmed)
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  const modelOptions: Array<{ provider: string; model: string; label: string }> = []
  Object.entries(providers).forEach(([pKey, pInfo]) => {
    pInfo.models.forEach((m) => {
      modelOptions.push({
        provider: pKey,
        model: m.id,
        label: m.label,
      })
    })
  })

  const showEmpty = messages.length === 0 && !pendingUserText && !sending

  return (
    <main className="relative flex h-full min-w-[380px] flex-1 flex-col bg-[#0A0A0B]">
      {/* Translucent macOS Top Toolbar */}
      <header className="mac-toolbar z-10 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-white/[0.08] px-3.5">
        <div className="flex items-center gap-2 min-w-0">
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={onToggleSidebar}
            title="Toggle Sidebar (⌘B)"
            className={cn(!sidebarOpen && "text-amber-400")}
          >
            <PanelLeft className="h-4 w-4" />
          </Button>
          <h1 className="truncate text-sm font-semibold tracking-tight text-[#FAFAFA]">
            {conversation?.title || t.emptyTitle}
          </h1>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <div className="relative flex items-center">
            <Cpu className="pointer-events-none absolute start-2.5 h-3.5 w-3.5 text-amber-400" />
            <select
              aria-label="Model Selector"
              value={`${activeProvider}::${activeModel}`}
              onChange={(e) => {
                const [p, m] = e.target.value.split("::")
                if (p && m) onSwitchProviderModel(p, m)
              }}
              className="h-8 rounded-lg border border-white/[0.08] bg-[#161618] ps-8 pe-3 text-xs text-[#E4E4E7] hover:border-white/[0.15] focus:border-amber-500/50 focus:outline-none cursor-pointer max-w-[168px] truncate"
            >
              {modelOptions.map((opt) => (
                <option key={`${opt.provider}::${opt.model}`} value={`${opt.provider}::${opt.model}`}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div
            className="hidden sm:flex items-center gap-2 rounded-lg border border-white/[0.08] bg-[#161618] px-2.5 h-8"
            title={`${t.contextWindow}: ${usedTokens.toLocaleString()} / ${limitTokens.toLocaleString()} tokens`}
          >
            <Gauge className="h-3.5 w-3.5 text-[#A1A1AA]" />
            <div className="flex flex-col">
              <div className="flex items-center gap-1.5 text-[10px] leading-none font-mono-tabular text-[#D4D4D8]">
                <span>{ctxPct}%</span>
                <span className="text-[#71717A]">
                  {(usedTokens / 1000).toFixed(1)}k/{Math.round(limitTokens / 1000)}k
                </span>
              </div>
              <div className="mt-1 h-1 w-14 overflow-hidden rounded-full bg-white/[0.08]">
                <div
                  className={cn(
                    "h-full rounded-full transition-[width] duration-200",
                    ctxPct > 80 ? "bg-amber-500" : "bg-emerald-500/80"
                  )}
                  style={{ width: `${Math.max(ctxPct, 3)}%` }}
                />
              </div>
            </div>
          </div>

          <Button
            variant="ghost"
            size="icon-sm"
            onClick={onToggleViewer}
            title="Toggle Schematic Viewer"
            className={cn(viewerOpen && "text-amber-400 bg-amber-500/10")}
          >
            <PanelRight className="h-4 w-4" />
          </Button>
        </div>
      </header>

      {settings && !hasActiveKey && (
        <div className="mx-4 mt-3 flex items-center justify-between gap-3 rounded-xl border border-amber-500/25 bg-amber-500/[0.07] px-3.5 py-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <AlertCircle className="h-4 w-4 shrink-0 text-amber-400" />
            <div className="min-w-0">
              <div className="text-xs font-semibold text-amber-200">{t.apiKeyMissingTitle}</div>
              <div className="text-[11px] text-amber-200/75 truncate">{t.apiKeyMissingDesc}</div>
            </div>
          </div>
          <Button size="sm" onClick={onOpenSettings} className="shrink-0 h-7 text-xs">
            <Settings className="h-3 w-3" />
            <span>{t.openSettings}</span>
          </Button>
        </div>
      )}

      {conversation?.rolling_summary && (
        <div className="mx-4 mt-2.5 flex items-center gap-2 text-[11px] text-[#8E8E93]">
          <Badge variant="emerald">{t.rollingSummaryActive}</Badge>
        </div>
      )}

      {/* Message Stream */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-5">
        {showEmpty ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center text-center px-2">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-amber-500/30 bg-amber-500/10 text-amber-400 mb-4">
              <Wrench className="h-6 w-6" />
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-[#FAFAFA]">
              {t.emptyTitle}
            </h2>
            <p className="mt-2 max-w-lg text-sm text-[#A1A1AA] leading-relaxed">
              {t.emptySubtitle}
            </p>

            <div className="mt-6 grid w-full grid-cols-1 sm:grid-cols-2 gap-2 text-start">
              {t.quickPrompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => {
                    setInput(prompt)
                    textareaRef.current?.focus()
                  }}
                  className="pressable rounded-xl border border-white/[0.08] bg-[#111113] p-3 text-xs text-[#D4D4D8] hover:border-amber-500/35 hover:bg-[#161618] leading-relaxed cursor-pointer text-start"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5">
            {messages.map((msg) => {
              const isUser = msg.role === "user"
              return (
                <div
                  key={msg.id}
                  className={cn("flex flex-col gap-1.5", isUser ? "items-end" : "items-start")}
                >
                  <div
                    className={cn(
                      "max-w-[92%] rounded-2xl px-4 py-3",
                      isUser
                        ? "bg-[#1C1C1F] border border-white/[0.09] text-[#FAFAFA] text-sm leading-relaxed"
                        : "w-full bg-[#111113] border border-white/[0.07]"
                    )}
                  >
                    {isUser ? (
                      <div dir="auto" className="whitespace-pre-wrap">
                        {msg.content}
                      </div>
                    ) : (
                      <>
                        <MarkdownContent content={msg.content} onCiteClick={onCiteClick} />

                        {(msg.cited_pages.length > 0 || msg.retrieved_pages.length > 0) && (
                          <div className="mt-3.5 flex flex-wrap items-center gap-1.5 border-t border-white/[0.06] pt-2.5">
                            {msg.retrieved_pages.map((rp) => (
                              <button
                                key={`${rp.doc_id || "mr312"}-${rp.page_number}`}
                                type="button"
                                dir="ltr"
                                onClick={() => onCiteClick(rp.doc_id || "mr312", rp.page_number)}
                                className="bidi-isolate pressable inline-flex items-center gap-1.5 rounded-md border border-white/[0.08] bg-[#161618] px-2 py-1 text-[11px] text-[#D4D4D8] hover:border-amber-500/40 hover:text-amber-200 cursor-pointer"
                              >
                                <span className="font-mono-tabular text-amber-400 font-medium">
                                  {rp.doc_label || "MR312"} · p.{rp.page_number}
                                </span>
                                <span className="max-w-[140px] truncate text-[#A1A1AA]">
                                  {rp.chapter_or_system}
                                </span>
                              </button>
                            ))}
                            {msg.model && (
                              <span
                                dir="ltr"
                                className="bidi-isolate ms-auto font-mono-tabular text-[10px] text-[#71717A]"
                              >
                                {msg.provider} · {msg.model}
                              </span>
                            )}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>
              )
            })}

            {/* Optimistic pending user message while streaming */}
            {pendingUserText && (
              <div className="flex flex-col gap-1.5 items-end">
                <div className="max-w-[92%] rounded-2xl px-4 py-3 bg-[#1C1C1F] border border-white/[0.09] text-[#FAFAFA] text-sm leading-relaxed">
                  <div dir="auto" className="whitespace-pre-wrap">
                    {pendingUserText}
                  </div>
                </div>
              </div>
            )}

            {/* Live SSE Streaming Assistant Bubble */}
            {sending && (
              <div className="flex flex-col gap-1.5 items-start">
                <div className="w-full rounded-2xl border border-white/[0.08] bg-[#111113] px-4 py-3">
                  {streamStageLabel && (
                    <div className="mb-2 flex items-center gap-2 text-xs text-amber-300/90">
                      <Sparkles className="h-3.5 w-3.5 text-amber-400 animate-pulse shrink-0" />
                      <span>{streamStageLabel}</span>
                    </div>
                  )}

                  {streamingText ? (
                    <div className="relative">
                      <MarkdownContent content={streamingText} onCiteClick={onCiteClick} />
                      <span className="inline-block h-3.5 w-1.5 ms-1 align-middle rounded-xs bg-amber-400 animate-pulse" />
                    </div>
                  ) : null}

                  {streamingSources.length > 0 && (
                    <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-white/[0.06] pt-2.5">
                      {streamingSources.map((rp) => (
                        <button
                          key={`${rp.doc_id || "mr312"}-${rp.page_number}`}
                          type="button"
                          dir="ltr"
                          onClick={() => onCiteClick(rp.doc_id || "mr312", rp.page_number)}
                          className="bidi-isolate pressable inline-flex items-center gap-1.5 rounded-md border border-white/[0.08] bg-[#161618] px-2 py-1 text-[11px] text-[#D4D4D8] hover:border-amber-500/40 cursor-pointer"
                        >
                          <span className="font-mono-tabular text-amber-400 font-medium">
                            {rp.doc_label || "MR312"} · p.{rp.page_number}
                          </span>
                          <span className="max-w-[140px] truncate text-[#A1A1AA]">
                            {rp.chapter_or_system}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span className="break-words">{error}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Composer */}
      <div className="shrink-0 border-t border-white/[0.08] bg-[#0D0D0F] p-3.5">
        <form
          onSubmit={handleSubmit}
          className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-white/[0.1] bg-[#161618] p-2 focus-within:border-amber-500/45 transition-colors"
        >
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t.askPlaceholder}
            className="max-h-36 min-h-[40px] flex-1 resize-none bg-transparent px-2.5 py-2.5 text-sm text-[#F4F4F5] placeholder:text-[#71717A] focus:outline-none leading-snug"
          />
          {sending ? (
            <Button
              type="button"
              variant="destructive"
              size="icon"
              onClick={onStopGenerating}
              className="h-9 w-9 shrink-0 rounded-xl"
              title={t.stopGenerating}
              aria-label={t.stopGenerating}
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </Button>
          ) : (
            <Button
              type="submit"
              size="icon"
              disabled={!input.trim()}
              className="h-9 w-9 shrink-0 rounded-xl"
              aria-label={t.send}
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          )}
        </form>
      </div>
    </main>
  )
}
