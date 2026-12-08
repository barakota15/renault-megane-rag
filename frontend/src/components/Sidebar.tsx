import React, { useState } from "react"
import {
  BookOpen,
  Database,
  FileText,
  Layers,
  MessageSquare,
  Plus,
  Settings,
  Trash2,
  Wrench,
  Zap,
  ChevronRight,
  ChevronLeft,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { dict, type Lang } from "@/lib/i18n"
import type { ConversationSummary, CoverageStats, ManualStructure } from "@/lib/api"

interface SidebarProps {
  lang: Lang
  onToggleLang: () => void
  conversations: ConversationSummary[]
  activeConvId: string | null
  onSelectConv: (id: string) => void
  onNewChat: () => void
  onDeleteConv: (id: string) => void
  coverage: CoverageStats | null
  structure: ManualStructure | null
  activeDocId: string
  onJumpToDocPage: (docId: string, page: number) => void
  onOpenSettings: () => void
}

type SidebarTab = "chats" | "chapters" | "coverage"

export const Sidebar: React.FC<SidebarProps> = ({
  lang,
  onToggleLang,
  conversations,
  activeConvId,
  onSelectConv,
  onNewChat,
  onDeleteConv,
  coverage,
  structure,
  activeDocId,
  onJumpToDocPage,
  onOpenSettings,
}) => {
  const t = dict[lang]
  const [tab, setTab] = useState<SidebarTab>("chats")
  const [pageJump, setPageJump] = useState("")

  const analyzed = coverage?.analyzed_pages ?? 0
  const relevant = coverage?.relevant_pages ?? 927
  const skipped = coverage?.skipped_pages ?? 0
  const pct = relevant > 0 ? Math.min(100, (analyzed / relevant) * 100) : 0
  const documents = coverage?.documents ?? []

  const activeDoc = documents.find((d) => d.doc_id === activeDocId)
  const activeDocMax = activeDoc?.total_pages ?? 2492

  const handleJumpSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const num = parseInt(pageJump.trim(), 10)
    if (!Number.isNaN(num) && num >= 1 && num <= activeDocMax) {
      onJumpToDocPage(activeDocId, num)
      setPageJump("")
    }
  }

  return (
    <aside className="flex h-full w-[286px] shrink-0 flex-col border-e border-white/[0.08] bg-[#111113] select-none">
      {/* Header */}
      <div className="flex h-14 items-center justify-between border-b border-white/[0.08] px-3.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-400">
            <Wrench className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold tracking-tight text-[#FAFAFA] leading-tight">
              {t.appName}
            </div>
            <div className="truncate text-[11px] text-[#8E8E93] leading-tight mt-0.5">
              {t.appSub}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={onToggleLang}
          className="pressable rounded-md border border-white/[0.08] bg-[#161618] px-2 py-1 text-[11px] font-medium text-[#D4D4D8] hover:border-white/[0.16] hover:text-white cursor-pointer font-mono-tabular"
          title="Switch Language / تغيير اللغة"
        >
          {lang === "ar" ? "EN" : "عربي"}
        </button>
      </div>

      {/* New Chat + Segmented Tabs */}
      <div className="px-3 pt-3 pb-2 space-y-2.5">
        <Button onClick={onNewChat} className="w-full justify-center gap-2 h-9 text-xs">
          <Plus className="h-3.5 w-3.5" />
          <span>{t.newChat}</span>
        </Button>

        <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#0A0A0B] p-1 border border-white/[0.06]">
          {(
            [
              { id: "chats", label: t.chats, icon: MessageSquare },
              { id: "chapters", label: t.chapters, icon: BookOpen },
              { id: "coverage", label: t.coverage, icon: Database },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={cn(
                "pressable flex items-center justify-center gap-1 rounded-md py-1.5 text-[11px] font-medium cursor-pointer",
                tab === id
                  ? "bg-[#1C1C1F] text-[#FAFAFA] shadow-sm"
                  : "text-[#8E8E93] hover:text-[#D4D4D8]"
              )}
            >
              <Icon className="h-3 w-3 shrink-0" />
              <span className="truncate">{label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Tab Body */}
      <div className="flex-1 overflow-y-auto px-2.5 py-1.5">
        {tab === "chats" && (
          <div className="space-y-1">
            {conversations.length === 0 ? (
              <div className="px-3 py-8 text-center">
                <MessageSquare className="mx-auto h-6 w-6 text-[#52525B] mb-2" />
                <p className="text-xs font-medium text-[#A1A1AA]">{t.noChatsYet}</p>
                <p className="mt-1 text-[11px] text-[#71717A] leading-relaxed">{t.noChatsHint}</p>
              </div>
            ) : (
              conversations.map((c) => {
                const active = c.id === activeConvId
                return (
                  <div
                    key={c.id}
                    onClick={() => onSelectConv(c.id)}
                    className={cn(
                      "group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs cursor-pointer transition-colors",
                      active
                        ? "bg-[#1C1C1F] text-[#FAFAFA] border border-white/[0.08]"
                        : "text-[#A1A1AA] hover:bg-white/[0.04] hover:text-[#E4E4E7] border border-transparent"
                    )}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{c.title}</div>
                      <div className="mt-0.5 flex items-center gap-2 text-[10px] text-[#71717A] font-mono-tabular">
                        <span>{c.message_count} msg</span>
                        <span>·</span>
                        <span>~{c.total_tokens.toLocaleString()} tok</span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation()
                        onDeleteConv(c.id)
                      }}
                      title={t.deleteChat}
                      className="opacity-0 group-hover:opacity-100 rounded p-1 text-[#71717A] hover:bg-red-500/15 hover:text-red-400 transition-opacity cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )
              })
            )}
          </div>
        )}

        {tab === "chapters" && (
          <div className="space-y-3">
            <form onSubmit={handleJumpSubmit} className="flex gap-1.5 px-0.5">
              <input
                type="number"
                min={1}
                max={activeDocMax}
                value={pageJump}
                onChange={(e) => setPageJump(e.target.value)}
                placeholder={`${activeDoc?.short_label ?? "MR312"} (1-${activeDocMax})`}
                className="h-8 flex-1 rounded-md border border-white/[0.08] bg-[#0A0A0B] px-2.5 text-xs text-[#F4F4F5] placeholder:text-[#71717A] focus:border-amber-500/50 focus:outline-none font-mono-tabular"
              />
              <Button type="submit" variant="secondary" size="sm" className="h-8 px-2.5">
                {lang === "ar" ? <ChevronLeft className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
              </Button>
            </form>

            {/* All 8 Source PDFs */}
            <div>
              <div className="px-1 text-[10px] font-semibold uppercase tracking-wider text-[#8E8E93] mb-1.5">
                {t.sourcesHeading}
              </div>
              <div className="space-y-1">
                {documents.map((doc) => {
                  const isActive = doc.doc_id === activeDocId
                  return (
                    <button
                      key={doc.doc_id}
                      type="button"
                      onClick={() => onJumpToDocPage(doc.doc_id, doc.doc_id === "mr312" ? 539 : 1)}
                      className={cn(
                        "pressable w-full flex items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-start cursor-pointer",
                        isActive
                          ? "border-amber-500/35 bg-amber-500/[0.08]"
                          : "border-transparent hover:bg-white/[0.04] hover:border-white/[0.06]"
                      )}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          <FileText className="h-3 w-3 shrink-0 text-amber-400" />
                          <span className="truncate text-xs font-medium text-[#FAFAFA]">
                            {doc.short_label}
                          </span>
                        </div>
                        <div className="truncate text-[10px] text-[#8E8E93] mt-0.5">
                          {lang === "ar" ? doc.title_ar : doc.title}
                        </div>
                      </div>
                      <span className="shrink-0 font-mono-tabular text-[10px] text-emerald-400">
                        {doc.analyzed_pages}/{doc.relevant_pages}
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* MR312 Shared Chapters */}
            {structure && structure.chapters && structure.chapters.length > 0 && (
              <div>
                <div className="px-1 text-[10px] font-semibold uppercase tracking-wider text-[#8E8E93] mb-1.5">
                  {t.chaptersHeading}
                </div>
                <div className="space-y-1">
                  {structure.chapters
                    .filter((ch) => ch.status !== "SKIP")
                    .map((ch, idx) => (
                      <button
                        key={`${ch.code}-${idx}`}
                        type="button"
                        onClick={() => onJumpToDocPage("mr312", ch.start_page)}
                        className="pressable w-full flex items-center justify-between gap-2 rounded-lg border border-transparent px-2.5 py-1.5 text-start hover:bg-white/[0.04] hover:border-white/[0.06] cursor-pointer"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5">
                            {ch.code && (
                              <span className="font-mono-tabular text-[10px] font-medium text-amber-400">
                                {ch.code}
                              </span>
                            )}
                            <span className="truncate text-xs text-[#E4E4E7]">
                              {lang === "ar" ? ch.title_ar || ch.title_en : ch.title_en}
                            </span>
                          </div>
                        </div>
                        <span className="shrink-0 font-mono-tabular text-[10px] text-[#8E8E93]">
                          p.{ch.start_page}
                        </span>
                      </button>
                    ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "coverage" && (
          <div className="space-y-3 px-1">
            <div className="rounded-xl border border-white/[0.08] bg-[#161618] p-3">
              <div className="text-xs font-semibold text-[#FAFAFA]">{t.coverageTitle}</div>
              <div className="mt-0.5 text-[11px] text-[#8E8E93] leading-relaxed">
                {t.coverageSubtitle}
              </div>

              <div className="mt-3 flex items-baseline justify-between font-mono-tabular">
                <span className="text-lg font-semibold text-amber-400">
                  {analyzed.toLocaleString()}
                </span>
                <span className="text-xs text-[#8E8E93]">
                  / {relevant.toLocaleString()} ({pct.toFixed(1)}%)
                </span>
              </div>
              {skipped > 0 && (
                <div className="mt-1 flex items-center justify-between text-[10px] text-[#71717A] font-mono-tabular">
                  <span>{t.relevantLabel}</span>
                  <span>
                    {skipped.toLocaleString()} {t.skippedLabel}
                  </span>
                </div>
              )}

              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.07]">
                <div
                  className="h-full rounded-full bg-amber-500 transition-[width] duration-300"
                  style={{ width: `${Math.max(pct, analyzed > 0 ? 1.5 : 0)}%` }}
                />
              </div>

              <div className="mt-3 grid grid-cols-3 gap-1.5 text-center">
                <div className="rounded-lg bg-[#0A0A0B] p-1.5 border border-white/[0.05]">
                  <div className="font-mono-tabular text-xs font-semibold text-[#F4F4F5]">
                    {coverage?.rendered_pages ?? 0}
                  </div>
                  <div className="text-[10px] text-[#8E8E93] truncate">{t.renderedPages}</div>
                </div>
                <div className="rounded-lg bg-[#0A0A0B] p-1.5 border border-white/[0.05]">
                  <div className="font-mono-tabular text-xs font-semibold text-emerald-400">
                    {coverage?.embedded_pages ?? 0}
                  </div>
                  <div className="text-[10px] text-[#8E8E93] truncate">{t.embeddedPages}</div>
                </div>
                <div className="rounded-lg bg-[#0A0A0B] p-1.5 border border-white/[0.05]">
                  <div className="font-mono-tabular text-xs font-semibold text-sky-400">
                    {coverage?.wiring_pages ?? 0}
                  </div>
                  <div className="text-[10px] text-[#8E8E93] truncate">{t.wiringPages}</div>
                </div>
              </div>
            </div>

            {/* Per-Document Coverage Breakdown */}
            <div>
              <div className="px-1 text-[10px] font-semibold uppercase tracking-wider text-[#8E8E93] mb-1.5">
                {t.perDocBreakdown}
              </div>
              <div className="space-y-1.5">
                {documents.map((doc) => {
                  const docPct = Math.min(100, doc.coverage_percent)
                  return (
                    <button
                      key={doc.doc_id}
                      type="button"
                      onClick={() => onJumpToDocPage(doc.doc_id, doc.doc_id === "mr312" ? 539 : 1)}
                      className="pressable w-full rounded-lg border border-white/[0.06] bg-[#161618] p-2 text-start hover:border-white/[0.14] cursor-pointer"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-medium text-[#FAFAFA]">
                          {doc.short_label}
                        </span>
                        <Badge
                          variant={docPct >= 100 ? "emerald" : "amber"}
                          className="font-mono-tabular text-[10px] px-1.5 py-0"
                        >
                          {doc.analyzed_pages}/{doc.relevant_pages}
                        </Badge>
                      </div>
                      <div className="mt-1 truncate text-[10px] text-[#8E8E93]">
                        {lang === "ar" ? doc.title_ar : doc.title}
                      </div>
                      <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-white/[0.07]">
                        <div
                          className={cn(
                            "h-full rounded-full",
                            docPct >= 100 ? "bg-emerald-500" : "bg-amber-500"
                          )}
                          style={{ width: `${docPct}%` }}
                        />
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Footer: Coverage mini-bar + Settings */}
      <div className="border-t border-white/[0.08] p-3 space-y-2.5 bg-[#0E0E10]">
        <button
          type="button"
          onClick={() => setTab("coverage")}
          className="pressable w-full rounded-lg border border-white/[0.06] bg-[#161618] px-2.5 py-2 text-start hover:border-white/[0.12] cursor-pointer"
        >
          <div className="flex items-center justify-between text-[11px]">
            <span className="flex items-center gap-1.5 text-[#A1A1AA]">
              <Layers className="h-3 w-3 text-amber-400" />
              <span>{t.coverage}</span>
            </span>
            <span className="font-mono-tabular text-[#E4E4E7]">
              {analyzed.toLocaleString()} / {relevant.toLocaleString()}
            </span>
          </div>
          <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-white/[0.07]">
            <div
              className="h-full rounded-full bg-amber-500"
              style={{ width: `${Math.max(pct, analyzed > 0 ? 1.5 : 0)}%` }}
            />
          </div>
        </button>

        <Button
          variant="secondary"
          className="w-full justify-between h-9 px-3 text-xs"
          onClick={onOpenSettings}
        >
          <span className="flex items-center gap-2">
            <Settings className="h-3.5 w-3.5 text-[#A1A1AA]" />
            <span>{t.settings}</span>
          </span>
          <Zap className="h-3.5 w-3.5 text-amber-400" />
        </Button>
      </div>
    </aside>
  )
}
