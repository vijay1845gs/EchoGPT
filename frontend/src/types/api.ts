// frontend/src/types/api.ts
// Typed contracts mirroring backend Pydantic schemas

// ── Media ──────────────────────────────────────────────────────────────────

export interface ProcessMediaResponse {
  source_id: string
  title: string
  source_type: 'youtube'
  duration_seconds: number
  uploader: string
  thumbnail: string
  message: string
}

export interface MediaUploadResponse {
  source_id: string
  original_filename: string
  source_type: 'upload'
  duration_seconds: number
  file_size_kb: number
  message: string
}

// ── Transcript ─────────────────────────────────────────────────────────────

export interface TimestampedSegment {
  start: number
  end: number
  text: string
}

export interface TranscriptResponse {
  source_id: string
  language: string
  raw_transcript: string
  cleaned_transcript: string
  segments: TimestampedSegment[]
  duration_seconds: number
  word_count: number
  model_used: string
  processing_time_ms: number
  message: string
}

export interface TranscriptSearchResult {
  segment_index: number
  start: number
  end: number
  text: string
  match_snippet: string
}

export interface TranscriptSearchResponse {
  source_id: string
  query: string
  results: TranscriptSearchResult[]
  total_matches: number
}

// ── Generation ─────────────────────────────────────────────────────────────

export interface GenerationMetadata {
  source_id: string
  model_used: string
  prompt_type: string
  context_chunks: number
  processing_time_ms: number
  generated_at: string
}

export interface SourceChunk {
  chunk_id: string
  source_id: string
  text: string
  start_time: number
  end_time: number
  chunk_index: number
  score: number
}

export interface AskResponse {
  answer: string
  query: string
  source_chunks: SourceChunk[]
  has_answer: boolean
  metadata: GenerationMetadata
}

export interface SummaryResponse {
  summary: string
  title: string
  word_count: number
  metadata: GenerationMetadata
}

export interface NotesResponse {
  notes: string
  title: string
  metadata: GenerationMetadata
}

// ── Health ─────────────────────────────────────────────────────────────────

export interface SubsystemStatus {
  status: 'ok' | 'degraded' | 'unavailable'
  detail: string
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  app: string
  version: string
  env: string
  uptime_seconds: number
  timestamp: string
  subsystems: Record<string, SubsystemStatus>
}

// ── API Error ──────────────────────────────────────────────────────────────

export interface APIError {
  error: {
    code: string
    message: string
    detail?: unknown
  }
}

// ── App state ──────────────────────────────────────────────────────────────

export type Section = 'home' | 'transcript' | 'ask' | 'summary' | 'notes'

export type ProcessingStatus = 'idle' | 'ingesting' | 'transcribing' | 'indexing' | 'done' | 'error'

export interface MediaSource {
  source_id: string
  title: string
  source_type: 'youtube' | 'upload'
  duration_seconds: number
  thumbnail?: string
}

export interface ChatMessage {
  id: string
  query: string
  response: AskResponse
  timestamp: string
}

export interface MediaSession {
  id: string
  source: MediaSource
  transcript: TranscriptResponse | null
  summary: SummaryResponse | null
  notes: NotesResponse | null
  chatHistory: ChatMessage[]
  createdAt: string
  updatedAt: string
}
