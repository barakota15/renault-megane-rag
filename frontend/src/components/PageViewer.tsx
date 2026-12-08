import React, { useEffect, useRef, useState } from "react"
import {
  ChevronLeft,
  ChevronRight,
  FileSearch,
  Info,
  Maximize2,
  RotateCw,
  Sparkles,
  ZoomIn,
  ZoomOut,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { dict, type Lang } from "@/lib/i18n"
import { api, type DocumentStats, type PageDetail, type RetrievedPageRef } from "@/lib/api"

interface PageViewerProps {
  lang: Lang
  docId: string
  pageNumber: number
  documents: DocumentStats[]
  onChangeDocPage: (docId: string, page: number) => void
  retrievedPages: RetrievedPageRef[]
}

export const PageViewer: React.FC<PageViewerProps> = ({
  lang,
  docId,
  pageNumber,
  documents,
  onChangeDocPage,
  retrievedPages,
}) => {
  const t = dict[lang]
  const [pageDetail, setPageDetail] = useState<PageDetail | null>(null)
  const [hires, setHires] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [rotation, setRotation] = useState(0)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [dragging, setDragging] = useState(false)
  const [showInspector, setShowInspector] = useState(false)
  const [pageInput, setPageInput] = useState(String(pageNumber))
  const [imgLoading, setImgLoading] = useState(true)

  const dragStart = useRef({ x: 0, y: 0, panX: 0, panY: 0 })

  const activeDoc = documents.find((d) => d.doc_id === docId)
  const totalPages = pageDetail?.total_pages ?? activeDoc?.total_pages ?? 2492

  useEffect(() => {
    setPageInput(String(pageNumber))
    setZoom(1)
    setRotation(0)
    setPan({ x: 0, y: 0 })
    setImgLoading(true)

    let cancelled = false
    api
      .getPage(pageNumber, docId)
      .then((d) => {
        if (!cancelled) setPageDetail(d)
      })
      .catch(() => {
        if (!cancelled) setPageDetail(null)
      })
    return () => {
      cancelled = true
    }
  }, [docId, pageNumber])

  const clampPage = (n: number) => Math.max(1, Math.min(totalPages || 1, n))

  const handleJump = (e: React.FormEvent) => {
    e.preventDefault()
    const n = parseInt(pageInput, 10)
    if (!Number.isNaN(n)) {
      onChangeDocPage(docId, clampPage(n))
    }
  }

  const handleZoom = (delta: number) => {
    setZoom((z) => {
      const next = Math.max(0.5, Math.min(4.5, Number((z + delta).toFixed(2))))
      if (next > 1.75 && !hires) setHires(true)
      return next
    })
  }

  const resetView = () => {
    setZoom(1)
    setRotation(0)
    setPan({ x: 0, y: 0 })
  }

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    setDragging(true)
    dragStart.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y }
  }

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragging) return
    setPan({
      x: dragStart.current.panX + (e.clientX - dragStart.current.x),
      y: dragStart.current.panY + (e.clientY - dragStart.current.y),
    })
  }

  const onPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (dragging) {
      e.currentTarget.releasePointerCapture(e.pointerId)
      setDragging(false)
    }
  }

  const onWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (e.ctrlKey || e.metaKey || Math.abs(e.deltaY) > 0) {
      e.preventDefault()
      handleZoom(e.deltaY < 0 ? 0.18 : -0.18)
    }
  }

  const imgSrc = `/api/pages/${pageNumber}/image?doc_id=${encodeURIComponent(docId)}${hires ? "&hires=true" : ""}`

  return (
    <section className="flex h-full w-[44%] min-w-[380px] max-w-[760px] shrink-0 flex-col border-s border-white/[0.08] bg-[#111113]">
      {/* Viewer Top Bar */}
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-white/[0.08] px-3">
        {/* Document Selector + Page Nav */}
        <div className="flex items-center gap-1.5 min-w-0">
          <select
            aria-label="Source Document"
            value={docId}
            onChange={(e) => onChangeDocPage(e.target.value, 1)}
            className="h-7 rounded-md border border-amber-500/30 bg-amber-500/10 px-2 font-mono-tabular text-[11px] font-medium text-amber-300 focus:border-amber-500 focus:outline-none cursor-pointer max-w-[118px] truncate"
          >
            {documents.map((d) => (
              <option key={d.doc_id} value={d.doc_id} className="bg-[#161618] text-[#F4F4F5]">
                {d.short_label}
              </option>
            ))}
          </select>

          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => onChangeDocPage(docId, clampPage(pageNumber - 1))}
            disabled={pageNumber <= 1}
            aria-label="Previous Page"
          >
            {lang === "ar" ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </Button>

          <form onSubmit={handleJump} className="flex items-center gap-1">
            <input
              type="text"
              inputMode="numeric"
              value={pageInput}
              onChange={(e) => setPageInput(e.target.value)}
              className="h-7 w-12 rounded-md border border-white/[0.09] bg-[#161618] px-1 text-center font-mono-tabular text-xs text-[#FAFAFA] focus:border-amber-500/50 focus:outline-none"
            />
            <span className="font-mono-tabular text-[11px] text-[#71717A]">/ {totalPages}</span>
          </form>

          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => onChangeDocPage(docId, clampPage(pageNumber + 1))}
            disabled={pageNumber >= totalPages}
            aria-label="Next Page"
          >
            {lang === "ar" ? <ChevronLeft className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </Button>
        </div>

        {/* Zoom / Rotate / 300 DPI / Inspector Controls */}
        <div className="flex items-center gap-1 shrink-0">
          <Button variant="ghost" size="icon-sm" onClick={() => handleZoom(-0.25)} title="Zoom Out">
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <span className="w-9 text-center font-mono-tabular text-[11px] text-[#D4D4D8]">
            {Math.round(zoom * 100)}%
          </span>
          <Button variant="ghost" size="icon-sm" onClick={() => handleZoom(0.25)} title="Zoom In">
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={resetView} title={t.fit}>
            <Maximize2 className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setRotation((r) => (r + 90) % 360)}
            title={t.rotate}
          >
            <RotateCw className="h-3.5 w-3.5" />
          </Button>

          <button
            type="button"
            onClick={() => setHires((h) => !h)}
            className={cn(
              "pressable rounded-md border px-1.5 py-1 font-mono-tabular text-[10px] font-medium cursor-pointer",
              hires
                ? "border-amber-500/40 bg-amber-500/15 text-amber-300"
                : "border-white/[0.08] bg-[#161618] text-[#A1A1AA] hover:text-[#E4E4E7]"
            )}
          >
            {t.hires}
          </button>

          <Button
            variant={showInspector ? "default" : "secondary"}
            size="sm"
            className="h-7 px-2 text-[11px]"
            onClick={() => setShowInspector((s) => !s)}
          >
            <Info className="h-3 w-3" />
            <span className="hidden xl:inline">{t.inspector}</span>
          </Button>
        </div>
      </div>

      {/* Page Status Subbar */}
      <div className="flex items-center justify-between gap-2 border-b border-white/[0.06] bg-[#0D0D0F] px-3 py-1.5 text-[11px]">
        <div className="flex items-center gap-1.5 min-w-0">
          {pageDetail?.analyzed ? (
            <Badge variant="emerald">{t.analyzedBadge}</Badge>
          ) : (
            <Badge variant="muted">{t.notAnalyzedBadge}</Badge>
          )}
          <span className="truncate text-[#D4D4D8] font-medium">
            {pageDetail?.data?.chapter_or_system || activeDoc?.title || docId}
          </span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          {pageDetail?.data?.has_wiring_diagram === 1 && <Badge variant="sky">{t.wiringBadge}</Badge>}
          {pageDetail?.data?.has_illustration === 1 && (
            <Badge variant="amber">{t.illustrationBadge}</Badge>
          )}
        </div>
      </div>

      {/* Interactive Pan/Zoom Canvas */}
      <div className="relative flex-1 overflow-hidden bg-[#080809]">
        <div
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onDoubleClick={resetView}
          onWheel={onWheel}
          className={cn(
            "flex h-full w-full items-center justify-center overflow-hidden touch-none",
            dragging ? "cursor-grabbing" : "cursor-grab"
          )}
        >
          {imgLoading && (
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="flex items-center gap-2 rounded-lg border border-white/[0.08] bg-[#161618] px-3 py-1.5 text-xs text-[#A1A1AA]">
                <FileSearch className="h-3.5 w-3.5 text-amber-400 animate-pulse" />
                <span className="font-mono-tabular">
                  {activeDoc?.short_label ?? docId} · p.{pageNumber}
                </span>
              </div>
            </div>
          )}

          <img
            src={imgSrc}
            alt={`${activeDoc?.short_label ?? docId} Page ${pageNumber}`}
            draggable={false}
            onLoad={() => setImgLoading(false)}
            onError={() => setImgLoading(false)}
            style={{
              transform: `translate3d(${pan.x}px, ${pan.y}px, 0) scale(${zoom}) rotate(${rotation}deg)`,
              transition: dragging ? "none" : "transform 140ms var(--ease-out)",
            }}
            className="max-h-[96%] max-w-[96%] rounded-sm object-contain shadow-2xl shadow-black/80 select-none"
          />
        </div>

        {/* Agent Extracted Page Intel Drawer */}
        {showInspector && (
          <div className="animate-panel-in absolute inset-x-3 bottom-3 max-h-[58%] overflow-y-auto rounded-xl border border-white/[0.12] bg-[#111113]/95 backdrop-blur-xl p-3.5 shadow-2xl shadow-black/80">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
                <Sparkles className="h-3.5 w-3.5" />
                <span>
                  {pageDetail?.doc_label || activeDoc?.short_label || docId} · p.{pageNumber}
                </span>
              </div>
              {pageDetail?.data?.section_title && (
                <span className="text-[11px] text-[#A1A1AA] truncate max-w-[60%]">
                  {pageDetail.data.section_title}
                </span>
              )}
            </div>

            {pageDetail?.data ? (
              <div className="space-y-3 text-xs">
                {pageDetail.data.component_codes && (
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wider text-[#8E8E93] mb-1">
                      {t.componentCodes}
                    </div>
                    <div className="font-mono-tabular text-[11px] text-amber-200 bg-[#161618] rounded-md px-2.5 py-1.5 border border-white/[0.06]">
                      {pageDetail.data.component_codes}
                    </div>
                  </div>
                )}

                {pageDetail.data.visual_description && (
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wider text-[#8E8E93] mb-1">
                      {t.visualDescription}
                    </div>
                    <p className="text-[#E4E4E7] leading-relaxed whitespace-pre-wrap">
                      {pageDetail.data.visual_description}
                    </p>
                  </div>
                )}

                {pageDetail.data.transcribed_text && (
                  <div>
                    <div className="text-[10px] font-medium uppercase tracking-wider text-[#8E8E93] mb-1">
                      {t.transcribedText}
                    </div>
                    <pre className="whitespace-pre-wrap font-mono-tabular text-[11px] text-[#D4D4D8] bg-[#0A0A0B] rounded-md p-2.5 border border-white/[0.06] leading-relaxed">
                      {pageDetail.data.transcribed_text}
                    </pre>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-[#8E8E93] py-2">
                {lang === "ar"
                  ? "لم يتم تحليل هذه الصفحة بصرياً بعد. يمكنك تصفح صورتها مباشرة الآن."
                  : "This page has not been visually indexed yet. You can still inspect the high-res scan directly."}
              </p>
            )}
          </div>
        )}
      </div>

      {/* Retrieved Pages Strip */}
      {retrievedPages.length > 0 && (
        <div className="shrink-0 border-t border-white/[0.08] bg-[#0E0E10] px-3 py-2">
          <div className="mb-1.5 flex items-center justify-between text-[10px] font-medium text-[#8E8E93]">
            <span>{t.retrievedStrip}</span>
            <span className="font-mono-tabular">{retrievedPages.length}</span>
          </div>
          <div className="flex gap-2 overflow-x-auto pb-0.5">
            {retrievedPages.map((rp) => {
              const rpDocId = rp.doc_id || "mr312"
              const isCurrent = rpDocId === docId && rp.page_number === pageNumber
              return (
                <button
                  key={`${rpDocId}-${rp.page_number}`}
                  type="button"
                  onClick={() => onChangeDocPage(rpDocId, rp.page_number)}
                  className={cn(
                    "pressable flex shrink-0 items-center gap-2 rounded-lg border px-2.5 py-1.5 text-start cursor-pointer",
                    isCurrent
                      ? "border-amber-500/45 bg-amber-500/12 text-amber-200"
                      : "border-white/[0.07] bg-[#161618] text-[#D4D4D8] hover:border-white/[0.15]"
                  )}
                >
                  <span className="font-mono-tabular text-xs font-semibold text-amber-400">
                    {rp.doc_label || "MR312"} · p.{rp.page_number}
                  </span>
                  <span className="max-w-[110px] truncate text-[11px] text-[#A1A1AA]">
                    {rp.chapter_or_system}
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}
    </section>
  )
}
