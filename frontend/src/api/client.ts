// frontend/src/api/client.ts
// Axios singleton with typed error handling

import axios, { AxiosError, type AxiosInstance, type AxiosResponse } from 'axios'
import type { APIError } from '@/types/api'

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api/v1'

const client: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 1_800_000, // 30 min — support transcribing long files (e.g. 1 hour+) on CPU
  headers: { 'Content-Type': 'application/json' },
})

// ── Response interceptor: unwrap data ───────────────────────────────────────
client.interceptors.response.use(
  (res: AxiosResponse) => res,
  (err: AxiosError<APIError>) => {
    const apiError = err.response?.data?.error
    const message =
      apiError?.message ??
      err.message ??
      'An unexpected error occurred. Please try again.'

    return Promise.reject(new Error(message))
  },
)

// ── Typed API helpers ───────────────────────────────────────────────────────

export const api = {
  // Media
  processYoutube: (url: string) =>
    client.post('/media/process-youtube', { url }).then(r => r.data),

  uploadAudio: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return client.post('/media/upload-audio', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then(r => r.data)
  },

  // Transcription
  transcribe: (source_id: string) =>
    client.post('/transcribe', { source_id }).then(r => r.data),

  searchTranscript: (source_id: string, query: string) =>
    client.post('/transcribe/search', { source_id, query }).then(r => r.data),

  // RAG
  ask: (source_id: string, query: string, top_k?: number) =>
    client.post('/ask', { source_id, query, top_k }).then(r => r.data),

  summary: (source_id: string, title?: string) =>
    client.post('/summary', { source_id, title: title ?? '' }).then(r => r.data),

  notes: (source_id: string, title?: string) =>
    client.post('/notes', { source_id, title: title ?? '' }).then(r => r.data),

  // Health
  health: () =>
    client.get('/health').then(r => r.data),
}

export default client
