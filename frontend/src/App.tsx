import React, { useCallback, useEffect, useRef, useState } from "react"
import { Sidebar } from "@/components/Sidebar"
import { ChatWorkspace } from "@/components/ChatWorkspace"
import { PageViewer } from "@/components/PageViewer"
import { SettingsModal } from "@/components/SettingsModal"
import {
  api,
  type AppSettings,
  type ConversationDetail,
  type ConversationSummary,
  type CoverageStats,
  type ManualStructure,
  type ProviderInfo,
  type RetrievedPageRef,
} from "@/lib/api"
import type { Lang } from "@/lib/i18n"

export default function App() {
  const [lang, setLang] = useState<Lang>("ar")
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [viewerOpen, setViewerOpen] = useState(true)
  const [settingsOpen, setSettingsOpen] = useState(false)

  const [providers, setProviders] = useState<Record<string, ProviderInfo>>({})
  const [settings, setSettings] = useState<AppSettings | null>(null)
  const [coverage, setCoverage] = useState<CoverageStats | null>(null)
  const [structure, setStructure] = useState<ManualStructure | null>(null)

  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [activeConv, setActiveConv] = useState<ConversationDetail | null>(null)

  const [viewerDocId, setViewerDocId] = useState("dp0_23a")
  const [viewerPage, setViewerPage] = useState(1)
  const [retrievedPages, setRetrievedPages] = useState<RetrievedPageRef[]>([])

  // SSE streaming state
  const [sending, setSending] = useState(false)
  const [streamStageLabel, setStreamStageLabel] = useState<string | null>(null)
  const [streamingText, setStreamingText] = useState("")
  const [streamingSources, setStreamingSources] = useState<RetrievedPageRef[]>([])
  const [pendingUserText, setPendingUserText] = useState<string | null>(null)
  const [chatError, setChatError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr"
  }, [lang])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "b") {
        e.preventDefault()
        setSidebarOpen((v) => !v)
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])

  const loadBootstrap = useCallback(async () => {
    try {
      const [provRes, setRes, covRes, strRes, convRes] = await Promise.all([
        api.getProviders(),
        api.getSettings(),
        api.getCoverage(),
        api.getStructure(),
        api.listConversations(),
      ])
      setProviders(provRes.providers)
      setSettings(setRes)
      if (setRes.language === "en" || setRes.language === "ar") {
        setLang(setRes.language)
      }
      setCoverage(covRes)
      setStructure(strRes)
      setConversations(convRes.conversations)
    } catch (err) {
      console.error("Bootstrap error:", err)
    }
  }, [])

  useEffect(() => {
    loadBootstrap()
  }, [loadBootstrap])

  const handleToggleLang = async () => {
    const next: Lang = lang === "ar" ? "en" : "ar"
    setLang(next)
    try {
      const updated = await api.updateSettings({ language: next })
      setSettings(updated)
    } catch {
      // ignore
    }
  }

  const handleSelectConv = async (id: string) => {
    setChatError(null)
    try {
      const detail = await api.getConversation(id)
      setActiveConv(detail)
      const lastAssistant = [...detail.messages].reverse().find((m) => m.role === "assistant")
      if (lastAssistant?.retrieved_pages?.length) {
        setRetrievedPages(lastAssistant.retrieved_pages)
        setViewerDocId(lastAssistant.retrieved_pages[0].doc_id || "mr312")
        setViewerPage(lastAssistant.retrieved_pages[0].page_number)
      }
    } catch (err) {
      console.error(err)
    }
  }

  const handleNewChat = async () => {
    abortRef.current?.abort()
    setChatError(null)
    setActiveConv(null)
    setRetrievedPages([])
    setStreamingText("")
    setStreamingSources([])
    setPendingUserText(null)
    setStreamStageLabel(null)
    setSending(false)
  }

  const handleDeleteConv = async (id: string) => {
    try {
      await api.deleteConversation(id)
      setConversations((prev) => prev.filter((c) => c.id !== id))
      if (activeConv?.id === id) {
        setActiveConv(null)
        setRetrievedPages([])
      }
    } catch (err) {
      console.error(err)
    }
  }

  const handleSwitchProviderModel = async (provider: string, model: string) => {
    try {
      const updated = await api.updateSettings({ provider, model })
      setSettings(updated)
    } catch (err) {
      console.error(err)
    }
  }

  const handleSaveSettings = async (payload: Record<string, unknown>) => {
    const updated = await api.updateSettings(payload)
    setSettings(updated)
  }

  const handleStopGenerating = () => {
    abortRef.current?.abort()
  }

  const handleSendMessage = async (text: string) => {
    setChatError(null)
    setSending(true)
    setPendingUserText(text)
    setStreamingText("")
    setStreamingSources([])
    setStreamStageLabel(lang === "ar" ? "فهم السؤال..." : "Understanding query...")

    const controller = new AbortController()
    abortRef.current = controller
    let resolvedConvId = activeConv?.id ?? null

    try {
      const res = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: activeConv?.id ?? null,
          message: text,
          provider: settings?.provider,
          model: settings?.model,
        }),
        signal: controller.signal,
      })

      if (!res.ok || !res.body) {
        let msg = `HTTP ${res.status}`
        try {
          const err = await res.json()
          msg = err.detail || msg
        } catch {
          // ignore
        }
        throw new Error(msg)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder("utf-8")
      let buffer = ""

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const parts = buffer.split("\n\n")
        buffer = parts.pop() || ""

        for (const rawBlock of parts) {
          const line = rawBlock
            .split("\n")
            .find((l) => l.startsWith("data:"))
          if (!line) continue
          const jsonStr = line.slice(5).trim()
          if (!jsonStr) continue

          let evt: Record<string, unknown>
          try {
            evt = JSON.parse(jsonStr)
          } catch {
            continue
          }

          if (evt.conversation_id && typeof evt.conversation_id === "string") {
            resolvedConvId = evt.conversation_id
          }

          if (evt.type === "status") {
            setStreamStageLabel(String(evt.label || ""))
          } else if (evt.type === "sources") {
            const pages = (evt.pages as RetrievedPageRef[]) || []
            setStreamingSources(pages)
            if (pages.length > 0) {
              setRetrievedPages(pages)
              setViewerDocId(pages[0].doc_id || "mr312")
              setViewerPage(pages[0].page_number)
              setViewerOpen(true)
            }
          } else if (evt.type === "delta") {
            const chunk = String(evt.text || "")
            if (chunk) {
              setStreamingText((prev) => prev + chunk)
            }
          } else if (evt.type === "error") {
            throw new Error(String(evt.detail || "Streaming error"))
          }
        }
      }

      if (resolvedConvId) {
        const [detail, convList] = await Promise.all([
          api.getConversation(resolvedConvId),
          api.listConversations(),
        ])
        setActiveConv(detail)
        setConversations(convList.conversations)
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        if (resolvedConvId) {
          try {
            const [detail, convList] = await Promise.all([
              api.getConversation(resolvedConvId),
              api.listConversations(),
            ])
            setActiveConv(detail)
            setConversations(convList.conversations)
          } catch {
            // ignore
          }
        }
      } else {
        const message = err instanceof Error ? err.message : "Failed to send message"
        setChatError(message)
      }
    } finally {
      abortRef.current = null
      setSending(false)
      setPendingUserText(null)
      setStreamingText("")
      setStreamingSources([])
      setStreamStageLabel(null)
    }
  }

  const handleJumpToDocPage = (docId: string, pageNumber: number) => {
    setViewerDocId(docId)
    setViewerPage(pageNumber)
    setViewerOpen(true)
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#0A0A0B] text-[#F4F4F5]">
      {sidebarOpen && (
        <Sidebar
          lang={lang}
          onToggleLang={handleToggleLang}
          conversations={conversations}
          activeConvId={activeConv?.id ?? null}
          onSelectConv={handleSelectConv}
          onNewChat={handleNewChat}
          onDeleteConv={handleDeleteConv}
          coverage={coverage}
          structure={structure}
          activeDocId={viewerDocId}
          onJumpToDocPage={handleJumpToDocPage}
          onOpenSettings={() => setSettingsOpen(true)}
        />
      )}

      <ChatWorkspace
        lang={lang}
        conversation={activeConv}
        settings={settings}
        providers={providers}
        onSwitchProviderModel={handleSwitchProviderModel}
        onSendMessage={handleSendMessage}
        onStopGenerating={handleStopGenerating}
        sending={sending}
        streamStageLabel={streamStageLabel}
        streamingText={streamingText}
        streamingSources={streamingSources}
        pendingUserText={pendingUserText}
        error={chatError}
        onCiteClick={handleJumpToDocPage}
        onOpenSettings={() => setSettingsOpen(true)}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        viewerOpen={viewerOpen}
        onToggleViewer={() => setViewerOpen((v) => !v)}
      />

      {viewerOpen && (
        <PageViewer
          lang={lang}
          docId={viewerDocId}
          pageNumber={viewerPage}
          documents={coverage?.documents ?? []}
          onChangeDocPage={handleJumpToDocPage}
          retrievedPages={retrievedPages}
        />
      )}

      <SettingsModal
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        lang={lang}
        settings={settings}
        providers={providers}
        onSave={handleSaveSettings}
      />
    </div>
  )
}
