import React, { useEffect, useState } from "react"
import { Check, KeyRound } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { dict, type Lang } from "@/lib/i18n"
import type { AppSettings, ProviderInfo } from "@/lib/api"

interface SettingsModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  lang: Lang
  settings: AppSettings | null
  providers: Record<string, ProviderInfo>
  onSave: (payload: Record<string, unknown>) => Promise<void>
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  open,
  onOpenChange,
  lang,
  settings,
  providers,
  onSave,
}) => {
  const t = dict[lang]
  const [provider, setProvider] = useState<"gemini" | "openai" | "groq">("gemini")
  const [model, setModel] = useState("gemini-2.5-flash")
  const [geminiKey, setGeminiKey] = useState("")
  const [openaiKey, setOpenaiKey] = useState("")
  const [groqKey, setGroqKey] = useState("")
  const [contextLimit, setContextLimit] = useState(32000)
  const [topK, setTopK] = useState(4)
  const [sendImages, setSendImages] = useState(true)
  const [saving, setSaving] = useState(false)
  const [savedOk, setSavedOk] = useState(false)

  useEffect(() => {
    if (settings && open) {
      setProvider(settings.provider)
      setModel(settings.model)
      setGeminiKey(settings.gemini_key_masked || "")
      setOpenaiKey(settings.openai_key_masked || "")
      setGroqKey(settings.groq_key_masked || "")
      setContextLimit(settings.context_token_limit)
      setTopK(settings.top_k_pages)
      setSendImages(settings.send_page_images)
      setSavedOk(false)
    }
  }, [settings, open])

  const handleProviderChange = (nextProv: "gemini" | "openai" | "groq") => {
    setProvider(nextProv)
    const firstModel = providers[nextProv]?.models?.[0]?.id
    if (firstModel) setModel(firstModel)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await onSave({
        provider,
        model,
        gemini_api_key: geminiKey,
        openai_api_key: openaiKey,
        groq_api_key: groqKey,
        context_token_limit: contextLimit,
        top_k_pages: topK,
        send_page_images: sendImages,
      })
      setSavedOk(true)
      setTimeout(() => onOpenChange(false), 450)
    } finally {
      setSaving(false)
    }
  }

  const activeModels = providers[provider]?.models ?? []

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>{t.settingsTitle}</DialogTitle>
          <DialogDescription>{t.settingsDesc}</DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Provider selector */}
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-[#D4D4D8]">{t.providerLabel}</label>
            <div className="grid grid-cols-3 gap-1.5">
              {(["gemini", "openai", "groq"] as const).map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => handleProviderChange(p)}
                  className={`pressable rounded-lg border px-3 py-2 text-xs font-medium cursor-pointer ${
                    provider === p
                      ? "border-amber-500/50 bg-amber-500/15 text-amber-200"
                      : "border-white/[0.08] bg-[#161618] text-[#A1A1AA] hover:text-[#F4F4F5]"
                  }`}
                >
                  {providers[p]?.name ?? p}
                </button>
              ))}
            </div>
          </div>

          {/* Model selector */}
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-[#D4D4D8]">{t.modelLabel}</label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="h-9 w-full rounded-lg border border-white/[0.09] bg-[#161618] px-3 text-xs text-[#F4F4F5] focus:border-amber-500/50 focus:outline-none"
            >
              {activeModels.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label} {m.vision ? "• Vision" : "• Text"}
                </option>
              ))}
            </select>
          </div>

          {/* API Key Input for selected provider */}
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-xs font-medium text-[#D4D4D8]">
              <KeyRound className="h-3.5 w-3.5 text-amber-400" />
              <span>
                {providers[provider]?.name} {t.apiKeyLabel}
              </span>
            </label>
            {provider === "gemini" && (
              <Input
                type="password"
                dir="ltr"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder="AIza..."
                className="font-mono-tabular text-xs"
              />
            )}
            {provider === "openai" && (
              <Input
                type="password"
                dir="ltr"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder="sk-..."
                className="font-mono-tabular text-xs"
              />
            )}
            {provider === "groq" && (
              <Input
                type="password"
                dir="ltr"
                value={groqKey}
                onChange={(e) => setGroqKey(e.target.value)}
                placeholder="gsk_..."
                className="font-mono-tabular text-xs"
              />
            )}
          </div>

          {/* Context Limit & Top-K */}
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[#D4D4D8]">{t.contextLimitLabel}</label>
              <Input
                type="number"
                min={4000}
                max={1000000}
                step={4000}
                value={contextLimit}
                onChange={(e) => setContextLimit(parseInt(e.target.value, 10) || 32000)}
                className="font-mono-tabular text-xs"
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[#D4D4D8]">{t.topKLabel}</label>
              <Input
                type="number"
                min={1}
                max={8}
                value={topK}
                onChange={(e) => setTopK(parseInt(e.target.value, 10) || 4)}
                className="font-mono-tabular text-xs"
              />
            </div>
          </div>

          {/* Multimodal Image Toggle */}
          <div className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-[#161618] px-3.5 py-2.5">
            <span className="text-xs text-[#E4E4E7]">{t.sendImagesLabel}</span>
            <Switch checked={sendImages} onCheckedChange={setSendImages} />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              {t.close}
            </Button>
            <Button type="submit" disabled={saving}>
              {savedOk ? (
                <>
                  <Check className="h-3.5 w-3.5" />
                  <span>{t.saved}</span>
                </>
              ) : (
                <span>{t.saveSettings}</span>
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
