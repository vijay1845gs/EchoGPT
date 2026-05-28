// frontend/src/store/appStore.ts
// Zustand global state — single source of truth for the workspace

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type {
  MediaSource,
  NotesResponse,
  ProcessingStatus,
  Section,
  SummaryResponse,
  TranscriptResponse,
  ChatMessage,
  MediaSession,
} from '@/types/api'

interface AppState {
  // ── Session list ──────────────────────────────────────────────────────────
  sessions: MediaSession[]
  activeSessionId: string | null

  // ── Session ───────────────────────────────────────────────────────────────
  source: MediaSource | null
  processingStatus: ProcessingStatus
  errorMessage: string | null

  // ── Content ───────────────────────────────────────────────────────────────
  transcript: TranscriptResponse | null
  summary: SummaryResponse | null
  notes: NotesResponse | null
  chatHistory: ChatMessage[]

  // ── UI ────────────────────────────────────────────────────────────────────
  activeSection: Section
  isSidebarCollapsed: boolean

  // ── Actions ───────────────────────────────────────────────────────────────
  setSource: (source: MediaSource) => void
  setProcessingStatus: (status: ProcessingStatus, error?: string) => void
  setTranscript: (transcript: TranscriptResponse) => void
  setSummary: (summary: SummaryResponse) => void
  setNotes: (notes: NotesResponse) => void
  addChatMessage: (message: ChatMessage) => void
  setActiveSection: (section: Section) => void
  toggleSidebar: () => void
  selectSession: (sessionId: string) => void
  deleteSession: (sessionId: string) => void
  resetSession: () => void
}

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      // ── Initial state ─────────────────────────────────────────────────────────
      sessions: [],
      activeSessionId: null,
      source: null,
      processingStatus: 'idle',
      errorMessage: null,
      transcript: null,
      summary: null,
      notes: null,
      chatHistory: [],
      activeSection: 'home',
      isSidebarCollapsed: false,

      // ── Actions ───────────────────────────────────────────────────────────────
      setSource: (source) => {
        const now = new Date().toISOString()
        const newSession: MediaSession = {
          id: source.source_id,
          source,
          transcript: null,
          summary: null,
          notes: null,
          chatHistory: [],
          createdAt: now,
          updatedAt: now,
        }

        // Avoid duplicating sessions
        const filtered = get().sessions.filter((s) => s.id !== source.source_id)

        set({
          source,
          activeSessionId: source.source_id,
          transcript: null,
          summary: null,
          notes: null,
          chatHistory: [],
          errorMessage: null,
          sessions: [newSession, ...filtered],
        })
      },

      setProcessingStatus: (processingStatus, error) =>
        set({ processingStatus, errorMessage: error ?? null }),

      setTranscript: (transcript) => {
        const activeId = get().activeSessionId
        let sessions = get().sessions
        if (activeId) {
          sessions = sessions.map((s) =>
            s.id === activeId
              ? { ...s, transcript, updatedAt: new Date().toISOString() }
              : s
          )
        }
        set({
          transcript,
          activeSection: 'transcript',
          sessions,
        })
      },

      setSummary: (summary) => {
        const activeId = get().activeSessionId
        let sessions = get().sessions
        if (activeId) {
          sessions = sessions.map((s) =>
            s.id === activeId
              ? { ...s, summary, updatedAt: new Date().toISOString() }
              : s
          )
        }
        set({
          summary,
          activeSection: 'summary',
          sessions,
        })
      },

      setNotes: (notes) => {
        const activeId = get().activeSessionId
        let sessions = get().sessions
        if (activeId) {
          sessions = sessions.map((s) =>
            s.id === activeId
              ? { ...s, notes, updatedAt: new Date().toISOString() }
              : s
          )
        }
        set({
          notes,
          activeSection: 'notes',
          sessions,
        })
      },

      addChatMessage: (message) => {
        const activeId = get().activeSessionId
        const updatedHistory = [...get().chatHistory, message]
        let sessions = get().sessions
        if (activeId) {
          sessions = sessions.map((s) =>
            s.id === activeId
              ? { ...s, chatHistory: updatedHistory, updatedAt: new Date().toISOString() }
              : s
          )
        }
        set({
          chatHistory: updatedHistory,
          sessions,
        })
      },

      setActiveSection: (activeSection) =>
        set({ activeSection }),

      toggleSidebar: () =>
        set((state) => ({ isSidebarCollapsed: !state.isSidebarCollapsed })),

      selectSession: (sessionId) => {
        const session = get().sessions.find((s) => s.id === sessionId)
        if (!session) return

        set({
          activeSessionId: sessionId,
          source: session.source,
          transcript: session.transcript,
          summary: session.summary,
          notes: session.notes,
          chatHistory: session.chatHistory,
          processingStatus: 'done', // Since we reloaded a saved session, it is already done
          errorMessage: null,
          activeSection: session.transcript ? 'transcript' : 'home',
        })
      },

      deleteSession: (sessionId) => {
        const filtered = get().sessions.filter((s) => s.id !== sessionId)
        set({ sessions: filtered })

        if (get().activeSessionId === sessionId) {
          get().resetSession()
        }
      },

      resetSession: () =>
        set({
          source: null,
          activeSessionId: null,
          processingStatus: 'idle',
          errorMessage: null,
          transcript: null,
          summary: null,
          notes: null,
          chatHistory: [],
          activeSection: 'home',
        }),
    }),
    {
      name: 'echogpt-workspace-sessions',
      partialize: (state) => ({
        sessions: state.sessions,
        activeSessionId: state.activeSessionId,
        source: state.source,
        transcript: state.transcript,
        summary: state.summary,
        notes: state.notes,
        chatHistory: state.chatHistory,
        isSidebarCollapsed: state.isSidebarCollapsed,
        activeSection: state.activeSection,
      }),
    }
  )
)

// ── Selectors (memoized access) ───────────────────────────────────────────────
export const selectIsProcessing = (s: AppState) =>
  s.processingStatus === 'ingesting' ||
  s.processingStatus === 'transcribing' ||
  s.processingStatus === 'indexing'

export const selectHasSource = (s: AppState) => s.source !== null
export const selectHasTranscript = (s: AppState) => s.transcript !== null
