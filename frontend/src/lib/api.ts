export interface ProviderModel {
  id: string
  label: string
  vision: boolean
  context_window: number
}

export interface ProviderInfo {
  name: string
  models: ProviderModel[]
}

export interface AppSettings {
  provider: "gemini" | "openai" | "groq"
  model: string
  has_gemini_key: boolean
  has_openai_key: boolean
  has_groq_key: boolean
  gemini_key_masked: string
  openai_key_masked: string
  groq_key_masked: string
  context_token_limit: number
  top_k_pages: number
  send_page_images: boolean
  language: "ar" | "en"
}

export interface DocumentStats {
  doc_id: string
  short_label: string
  title: string
  title_ar: string
  category: string
  total_pages: number
  relevant_pages: number
  skipped_pages: number
  analyzed_pages: number
  embedded_pages: number
  rendered_pages: number
  wiring_pages: number
  illustration_pages: number
  coverage_percent: number
}

export interface RetrievedPageRef {
  doc_id: string
  doc_label: string
  doc_title?: string
  page_number: number
  chapter_or_system: string
  section_title: string
  score: number
  has_wiring_diagram: boolean
}

export interface ChatMessage {
  id: number
  conversation_id: string
  role: "user" | "assistant" | "system"
  content: string
  cited_pages: Array<{ doc_id: string; doc_label: string; page_number: number } | number>
  retrieved_pages: RetrievedPageRef[]
  provider: string
  model: string
  token_estimate: number
  created_at: number
}

export interface ConversationSummary {
  id: string
  title: string
  rolling_summary: string
  summary_up_to_msg_id: number
  message_count: number
  total_tokens: number
  created_at: number
  updated_at: number
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[]
}

export interface PageDetail {
  doc_id: string
  doc_label: string
  doc_title: string
  page_number: number
  total_pages: number
  analyzed: boolean
  image_url: string
  hires_url: string
  data: {
    doc_id: string
    doc_title: string
    page_number: number
    chapter_or_system: string
    section_title: string
    transcribed_text: string
    visual_description: string
    component_codes: string
    keywords: string
    has_wiring_diagram: number
    has_illustration: number
    batch_id: string
  } | null
}

export interface CoverageStats {
  total_pages: number
  relevant_pages: number
  skipped_pages: number
  analyzed_pages: number
  embedded_pages: number
  rendered_pages: number
  wiring_pages: number
  illustration_pages: number
  coverage_percent: number
  documents: DocumentStats[]
  chapters: Array<{
    doc_id: string
    chapter_or_system: string
    analyzed_pages: number
    min_page: number
    max_page: number
    wiring_pages: number
    illustration_pages: number
  }>
  batches: Array<{
    batch_id: string
    doc_id: string
    chapter_or_system: string
    start_page: number
    end_page: number
    pages_count: number
    status: string
    notes: string
    created_at: number
  }>
  next_batch_suggestion: { start_page: number; end_page: number } | null
}

export interface ManualStructure {
  manual_title: string
  total_pages: number
  chapters: Array<{
    code: string
    title_en: string
    title_ar: string
    start_page: number
    end_page?: number
    system?: string
    status?: "INCLUDE" | "SKIP"
    reason?: string
  }>
  wiring_legend?: Record<string, string>
}

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try {
      const err = await res.json()
      msg = err.detail || msg
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return res.json()
}

export const api = {
  getProviders: () => req<{ providers: Record<string, ProviderInfo> }>("/api/providers"),
  getDocuments: () => req<{ documents: DocumentStats[] }>("/api/documents"),
  getSettings: () => req<AppSettings>("/api/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    req<AppSettings>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  getCoverage: () => req<CoverageStats>("/api/coverage"),
  getStructure: () => req<ManualStructure>("/api/structure"),
  getPage: (pageNumber: number, docId = "mr312") =>
    req<PageDetail>(`/api/pages/${pageNumber}?doc_id=${encodeURIComponent(docId)}`),
  renderBatch: (start_page: number, end_page: number, dpi = 150, doc_id = "mr312") =>
    req<{ rendered: number; skipped: number }>("/api/render-batch", {
      method: "POST",
      body: JSON.stringify({ doc_id, start_page, end_page, dpi }),
    }),
  searchPages: (q: string, top_k = 6, docId?: string) =>
    req<{ results: RetrievedPageRef[] }>(
      `/api/search?q=${encodeURIComponent(q)}&top_k=${top_k}${docId ? `&doc_id=${encodeURIComponent(docId)}` : ""}`
    ),
  listConversations: () => req<{ conversations: ConversationSummary[] }>("/api/conversations"),
  createConversation: (title?: string) =>
    req<ConversationSummary>("/api/conversations", {
      method: "POST",
      body: JSON.stringify({ title }),
    }),
  getConversation: (id: string) => req<ConversationDetail>(`/api/conversations/${id}`),
  deleteConversation: (id: string) => req<{ deleted: boolean }>(`/api/conversations/${id}`, { method: "DELETE" }),
  sendChat: (payload: {
    conversation_id?: string | null
    message: string
    provider?: string
    model?: string
    chapter_filter?: string | null
    doc_filter?: string | null
  }) =>
    req<{
      conversation_id: string
      user_message: ChatMessage
      assistant_message: ChatMessage
      retrieved_pages: RetrievedPageRef[]
      context_usage: { used_tokens: number; limit_tokens: number; has_rolling_summary: boolean }
    }>("/api/chat", { method: "POST", body: JSON.stringify(payload) }),
}
