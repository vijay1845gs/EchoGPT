// frontend/src/components/notes/NotesViewer.tsx
import { useState } from 'react'
import { motion } from 'framer-motion'
import { Copy, Check, Highlighter } from 'lucide-react'
import type { NotesResponse } from '@/types/api'

interface NotesViewerProps {
  notes: NotesResponse
}

export function NotesViewer({ notes }: NotesViewerProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(notes.notes)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch (err) {
      console.error('Failed to copy text: ', err)
    }
  }

  // Parse markdown notes into clean study-note bullet segments with highlighted definitions
  const renderFormattedNotes = (rawText: string) => {
    const lines = rawText.split('\n')
    const parsedElements: React.ReactNode[] = []
    let key = 0

    lines.forEach((line) => {
      const trimmed = line.trim()
      if (!trimmed) return

      if (trimmed.startsWith('# ') || trimmed.startsWith('## ') || trimmed.startsWith('### ')) {
        const text = trimmed.replace(/^#+\s+/, '')
        parsedElements.push(
          <h3 key={key++} className="text-[18px] font-bold text-[--color-text-primary] tracking-tight mt-10 mb-5 pb-3 border-b border-[--color-border]/30 select-none">
            {text}
          </h3>
        )
      } else if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
        const text = trimmed.replace(/^[-*]\s+/, '')
        
        // Match bold text (**concept**) inside notes and highlight it elegantly
        const boldRegex = /\*\*(.*?)\*\*/g
        const parts = text.split(boldRegex)
        
        parsedElements.push(
          <div key={key++} className="flex items-start gap-4 my-5 pl-2">
            <div className="mt-2.5 w-1.5 h-1.5 rounded-full bg-[--color-accent] flex-shrink-0 shadow-[0_0_8px_rgba(124,140,255,0.4)]" />
            <p className="text-[16px] text-[--color-text-secondary] leading-[1.8] font-sans">
              {parts.map((part, i) =>
                i % 2 === 1 ? (
                  <span key={i} className="text-[--color-text-primary] font-medium border-b border-[--color-accent]/20 bg-[--color-accent-muted] px-1 rounded-sm">
                    {part}
                  </span>
                ) : (
                  part
                )
              )}
            </p>
          </div>
        )
      } else {
        parsedElements.push(
          <p key={key++} className="text-[16px] text-[--color-text-secondary] leading-[1.8] my-5 pl-2 font-sans">
            {trimmed}
          </p>
        )
      }
    })

    return parsedElements
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
      {/* ── Actions Header ─────────────────────────────────── */}
      <div className="flex items-center justify-end pb-4 mb-6 flex-shrink-0 max-w-5xl w-full mx-auto px-4">
        {/* Copy Button */}
        <button
          onClick={handleCopy}
          className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-[--color-bg-surface] border border-[--color-border] text-[13px] font-semibold text-[--color-text-secondary] hover:text-[--color-text-primary] hover:bg-[--color-bg-elevated] transition-all duration-200 cursor-pointer shadow-sm hover:shadow"
        >
          {copied ? (
            <>
              <Check size={14} className="text-[--color-success]" />
              <span className="text-[--color-success]">Copied</span>
            </>
          ) : (
            <>
              <Copy size={14} />
              <span>Copy Notes</span>
            </>
          )}
        </button>
      </div>

      {/* ── Study Notes Body ──────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto pr-2 -mr-2 no-scrollbar">
        <div className="max-w-5xl w-full mx-auto px-4 space-y-8 pb-16 relative">
          
          <div className="relative pl-10">
            {/* Animated left timeline wow moment */}
            <motion.div
              initial={{ height: 0 }}
              animate={{ height: '100%' }}
              transition={{ duration: 1.5, ease: 'easeOut' }}
              className="absolute left-2 top-2 w-[2px] bg-gradient-to-b from-[--color-accent] to-transparent shadow-[0_0_12px_rgba(124,140,255,0.6)]"
            />
            <div className="absolute left-2 top-10 bottom-0 w-[2px] border-l border-dashed border-[--color-border]/50" />

            {/* Title Header */}
            <div className="flex items-center gap-2 text-[11px] text-[--color-accent] font-bold uppercase tracking-widest mb-2 select-none animate-in fade-in duration-500">
              <Highlighter size={14} />
              <span>Synthesis Outline</span>
            </div>
            <h2 className="text-[24px] font-semibold text-[--color-text-primary] tracking-tight mb-8 animate-in fade-in duration-500 delay-75">
              {notes.title || 'Study Outline'}
            </h2>

            {/* Note content items */}
            <div className="bg-[--color-bg-surface] border border-[--color-border]/60 rounded-2xl p-8 shadow-sm animate-in fade-in slide-in-from-bottom-4 duration-700 ease-out">
              {renderFormattedNotes(notes.notes)}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

