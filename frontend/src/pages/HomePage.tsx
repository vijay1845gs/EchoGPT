// frontend/src/pages/HomePage.tsx
import { useState, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Link2, Upload, Loader2, CheckCircle2, AlertCircle, AudioWaveform, ArrowRight, MessageSquare } from 'lucide-react'
import { clsx } from 'clsx'
import { api } from '@/api/client'
import { useAppStore, selectIsProcessing } from '@/store/appStore'
import type { MediaSource, ProcessMediaResponse, MediaUploadResponse, TranscriptResponse } from '@/types/api'

type Tab = 'youtube' | 'upload'

const STEPS = [
  { key: 'ingesting',   label: 'Downloading & extracting audio…' },
  { key: 'transcribing', label: 'Transcribing with Whisper…' },
  { key: 'indexing',    label: 'Indexing into vector store…' },
]

export function HomePage() {
  const [tab, setTab] = useState<Tab>('youtube')
  const [url, setUrl] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const { processingStatus, errorMessage, setSource, setProcessingStatus, setTranscript } = useAppStore()
  const isProcessing = useAppStore(selectIsProcessing)

  const handleYouTube = async () => {
    if (!url.trim() || isProcessing) return
    try {
      setProcessingStatus('ingesting')
      const media: ProcessMediaResponse = await api.processYoutube(url.trim())
      const source: MediaSource = {
        source_id: media.source_id,
        title: media.title,
        source_type: 'youtube',
        duration_seconds: media.duration_seconds,
        thumbnail: media.thumbnail,
      }
      setSource(source)
      setProcessingStatus('transcribing')
      const transcript: TranscriptResponse = await api.transcribe(media.source_id)
      setTranscript(transcript)
      setProcessingStatus('done')
    } catch (err) {
      setProcessingStatus('error', (err as Error).message)
    }
  }

  const handleFile = async (file: File) => {
    if (isProcessing) return
    try {
      setProcessingStatus('ingesting')
      const media: MediaUploadResponse = await api.uploadAudio(file)
      const source: MediaSource = {
        source_id: media.source_id,
        title: media.original_filename,
        source_type: 'upload',
        duration_seconds: media.duration_seconds,
      }
      setSource(source)
      setProcessingStatus('transcribing')
      const transcript: TranscriptResponse = await api.transcribe(media.source_id)
      setTranscript(transcript)
      setProcessingStatus('done')
    } catch (err) {
      setProcessingStatus('error', (err as Error).message)
    }
  }

  const onFileDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file) handleFile(file)
  }

  const currentStepIndex = STEPS.findIndex(s => s.key === processingStatus)

  return (
    <div className="flex-1 flex flex-col items-center justify-center py-8 md:py-12">
      {/* Hero */}
      <motion.div
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.15, ease: 'easeOut' }}
        className="text-center mb-10 max-w-xl"
      >
        <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-[--color-bg-elevated] border border-[--color-border] text-[--color-accent] mb-5">
          <AudioWaveform size={20} />
        </div>

        <h1 className="text-[32px] font-semibold text-[--color-text-primary] tracking-tight mb-3">
          Turn media into knowledge
        </h1>
        <p className="text-[15px] text-[--color-text-secondary] leading-relaxed max-w-md mx-auto">
          Upload audio or paste a YouTube video to ask questions, generate notes, and explore grounded insights.
        </p>
      </motion.div>

      {/* Input card */}
      <motion.div
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.15, delay: 0.05, ease: 'easeOut' }}
        className="w-full max-w-md"
      >
        <div className="bg-gradient-to-b from-[--color-bg-elevated] to-[--color-bg-surface] border border-[--color-border] rounded-2xl overflow-hidden shadow-[0_8px_32px_rgba(0,0,0,0.2)]">
          {/* Opaque Sleek Tabs */}
          <div className="flex bg-[--color-bg-elevated] border-b border-[--color-border]/60 p-1">
            {(['youtube', 'upload'] as Tab[]).map(t => {
              const active = tab === t
              return (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={clsx(
                    'flex-1 py-1.5 text-xs font-semibold rounded-lg transition-colors cursor-pointer select-none',
                    active
                      ? 'bg-[--color-bg-surface] text-[--color-text-primary] shadow-sm'
                      : 'text-[--color-text-muted] hover:text-[--color-text-secondary]',
                  )}
                >
                  {t === 'youtube' ? 'YouTube URL' : 'Upload Audio'}
                </button>
              )
            })}
          </div>

          <div className="p-5">
            <AnimatePresence mode="wait">
              {tab === 'youtube' ? (
                <motion.div
                  key="youtube"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.1 }}
                >
                  <div className="relative">
                    <div className="absolute left-3 top-1/2 -translate-y-1/2 text-[--color-text-muted] pointer-events-none">
                      <Link2 size={13} />
                    </div>
                    <input
                      type="url"
                      value={url}
                      onChange={e => setUrl(e.target.value)}
                      onKeyDown={e => e.key === 'Enter' && handleYouTube()}
                      placeholder="https://youtube.com/watch?v=..."
                      disabled={isProcessing}
                      className="w-full bg-[--color-bg-base] border border-[--color-border] rounded-xl pl-9 pr-4 py-2.5 text-xs text-[--color-text-primary] placeholder:text-[--color-text-muted] focus:outline-none focus:border-[--color-accent] transition-colors disabled:opacity-50"
                    />
                  </div>
                  <button
                    onClick={handleYouTube}
                    disabled={!url.trim() || isProcessing}
                    className="mt-3.5 w-full flex items-center justify-center gap-1.5 bg-[--color-accent] hover:bg-[--color-accent-hover] text-white text-xs font-semibold py-2.5 rounded-xl transition-all cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    {isProcessing ? (
                      <Loader2 size={12} className="animate-spin" />
                    ) : (
                      <ArrowRight size={12} />
                    )}
                    {isProcessing ? 'Processing…' : 'Process Video'}
                  </button>
                </motion.div>
              ) : (
                <motion.div
                  key="upload"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.1 }}
                >
                  <div
                    onDragOver={e => { e.preventDefault(); setDragOver(true) }}
                    onDragLeave={() => setDragOver(false)}
                    onDrop={onFileDrop}
                    onClick={() => !isProcessing && fileRef.current?.click()}
                    className={clsx(
                      'relative flex flex-col items-center justify-center gap-1.5 h-28 rounded-xl border border-dashed cursor-pointer transition-all duration-150',
                      dragOver
                        ? 'border-[--color-accent] bg-[--color-bg-elevated]'
                        : 'border-[--color-border] hover:border-[--color-accent]/40 hover:bg-[--color-bg-hover]/30',
                      isProcessing && 'opacity-50 cursor-not-allowed',
                    )}
                  >
                    <Upload size={16} className="text-[--color-text-muted]" />
                    <p className="text-xs text-[--color-text-secondary] font-medium">
                      Drop audio file or <span className="text-[--color-accent]">browse</span>
                    </p>
                    <p className="text-[10px] text-[--color-text-muted]">MP3, WAV, M4A — up to 200 MB</p>
                    <input
                      ref={fileRef}
                      type="file"
                      accept=".mp3,.wav,.m4a,.ogg,.flac"
                      className="hidden"
                      onChange={e => {
                        const f = e.target.files?.[0]
                        if (f) handleFile(f)
                      }}
                    />
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>

        {/* Processing steps */}
        <AnimatePresence>
          {isProcessing && (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="mt-3.5 bg-[--color-bg-elevated] border border-[--color-border]/60 rounded-xl p-4 space-y-2.5"
            >
              {STEPS.map((step, i) => {
                const done = i < currentStepIndex
                const active = i === currentStepIndex
                return (
                  <div key={step.key} className="flex items-center gap-3">
                    <div className="w-5 h-5 flex items-center justify-center flex-shrink-0">
                      {done ? (
                        <CheckCircle2 size={13} className="text-[--color-success]" />
                      ) : active ? (
                        <Loader2 size={12} className="animate-spin text-[--color-accent]" />
                      ) : (
                        <div className="w-1 h-1 rounded-full bg-[--color-text-muted]/40" />
                      )}
                    </div>
                    <span className={clsx(
                      'text-xs font-medium',
                      done ? 'text-[--color-text-muted] line-through' : active ? 'text-[--color-text-primary]' : 'text-[--color-text-muted]',
                    )}>
                      {step.label}
                    </span>
                  </div>
                )
              })}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Success state */}
        <AnimatePresence>
          {processingStatus === 'done' && (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-3.5 flex items-center gap-2.5 px-4 py-3 rounded-xl bg-[--color-success-bg] border border-[--color-success-border]"
            >
              <CheckCircle2 size={13} className="text-[--color-success] flex-shrink-0" />
              <p className="text-xs text-[--color-success] font-medium leading-normal">
                Processing complete — select explore options from the sidebar.
              </p>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Error state */}
        <AnimatePresence>
          {processingStatus === 'error' && errorMessage && (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-3.5 flex items-start gap-2.5 px-4 py-3 rounded-xl bg-[--color-error-bg] border border-[--color-error-border]"
            >
              <AlertCircle size={13} className="text-[--color-error] flex-shrink-0 mt-0.5" />
              <p className="text-xs text-[--color-error] font-medium leading-relaxed">{errorMessage}</p>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      {/* Feature Strip */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, delay: 0.15, ease: 'easeOut' }}
        className="w-full max-w-4xl mt-20 grid grid-cols-1 md:grid-cols-3 gap-4"
      >
        <div className="p-5 rounded-2xl bg-[--color-bg-elevated] border border-[--color-border] flex flex-col gap-2">
          <div className="text-[--color-accent] mb-1"><MessageSquare size={16} /></div>
          <h3 className="text-sm font-semibold text-[--color-text-primary]">Grounded AI</h3>
          <p className="text-[13px] text-[--color-text-secondary] leading-relaxed">Ask questions with timestamp-backed evidence directly from your media.</p>
        </div>
        <div className="p-5 rounded-2xl bg-[--color-bg-elevated] border border-[--color-border] flex flex-col gap-2">
          <div className="text-[--color-accent] mb-1"><AudioWaveform size={16} /></div>
          <h3 className="text-sm font-semibold text-[--color-text-primary]">Whisper Transcription</h3>
          <p className="text-[13px] text-[--color-text-secondary] leading-relaxed">Fast, accurate speech-to-text indexing using state-of-the-art models.</p>
        </div>
        <div className="p-5 rounded-2xl bg-[--color-bg-elevated] border border-[--color-border] flex flex-col gap-2">
          <div className="text-[--color-accent] mb-1"><Link2 size={16} /></div>
          <h3 className="text-sm font-semibold text-[--color-text-primary]">Persistent Workspace</h3>
          <p className="text-[13px] text-[--color-text-secondary] leading-relaxed">Continue conversations and revisit insights across all your active sessions.</p>
        </div>
      </motion.div>

      {/* Intelligence Preview Section */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, delay: 0.25, ease: 'easeOut' }}
        className="w-full max-w-4xl mt-24 mb-16"
      >
        <h2 className="text-[20px] font-semibold text-[--color-text-primary] tracking-tight text-center mb-10">
          See what EchoGPT can do
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Card 1 */}
          <div className="group rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/60 overflow-hidden hover:shadow-lg hover:-translate-y-1 transition-all duration-300 flex flex-col h-full">
            <div className="p-4 border-b border-[--color-border]/30 bg-[--color-bg-elevated]/50">
              <p className="text-[13px] font-semibold text-[--color-text-primary]">"Summarize this lecture"</p>
            </div>
            <div className="p-5 flex-1 bg-gradient-to-b from-transparent to-[--color-bg-base]/30">
              <div className="space-y-2">
                <div className="h-2 bg-[--color-bg-secondary] rounded w-3/4"></div>
                <div className="h-2 bg-[--color-bg-secondary] rounded w-full"></div>
                <div className="h-2 bg-[--color-bg-secondary] rounded w-5/6"></div>
              </div>
              <p className="mt-4 text-[13px] text-[--color-text-secondary] leading-[1.6]">
                <span className="font-semibold text-[--color-text-primary]">Overview:</span> The lecture covers the fundamentals of vector embeddings and their application in semantic search.
              </p>
            </div>
          </div>

          {/* Card 2 */}
          <div className="group rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/60 overflow-hidden hover:shadow-lg hover:-translate-y-1 transition-all duration-300 flex flex-col h-full">
            <div className="p-4 border-b border-[--color-border]/30 bg-[--color-bg-elevated]/50">
              <p className="text-[13px] font-semibold text-[--color-text-primary]">"Find timestamped evidence"</p>
            </div>
            <div className="p-5 flex-1 bg-gradient-to-b from-transparent to-[--color-bg-base]/30 space-y-3">
              <p className="text-[13px] text-[--color-text-secondary] leading-[1.6]">
                The speaker first mentions RAG architectures at this timestamp:
              </p>
              <div className="inline-flex items-center gap-1.5 px-2 py-1 rounded bg-[--color-accent-muted] border border-[--color-accent]/20">
                <span className="text-[11px] font-semibold text-[--color-accent]">14:23</span>
                <span className="text-[11px] text-[--color-text-secondary]">"When implementing retrieval augmented generation..."</span>
              </div>
            </div>
          </div>

          {/* Card 3 */}
          <div className="group rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/60 overflow-hidden hover:shadow-lg hover:-translate-y-1 transition-all duration-300 flex flex-col h-full">
            <div className="p-4 border-b border-[--color-border]/30 bg-[--color-bg-elevated]/50">
              <p className="text-[13px] font-semibold text-[--color-text-primary]">"Generate study notes"</p>
            </div>
            <div className="p-5 flex-1 bg-gradient-to-b from-transparent to-[--color-bg-base]/30">
              <div className="flex items-start gap-3">
                <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-[--color-accent] flex-shrink-0" />
                <p className="text-[13px] text-[--color-text-secondary] leading-[1.6]">
                  <span className="text-[--color-text-primary] font-medium bg-[--color-accent-muted] px-1 rounded-sm border-b border-[--color-accent]/20">Cosine Similarity</span> is used to measure the distance between vectors.
                </p>
              </div>
              <div className="flex items-start gap-3 mt-2">
                <div className="mt-1.5 w-1.5 h-1.5 rounded-full bg-[--color-accent] flex-shrink-0" />
                <p className="text-[13px] text-[--color-text-secondary] leading-[1.6]">
                  Highly dimensional spaces require specialized indexing algorithms.
                </p>
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </div>
  )
}

