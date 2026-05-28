// frontend/src/components/transcript/TranscriptViewer.tsx
import { useState, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Search } from 'lucide-react'
import type { TranscriptResponse } from '@/types/api'

interface TranscriptViewerProps {
  transcript: TranscriptResponse
}

export function TranscriptViewer({ transcript }: TranscriptViewerProps) {
  const [searchQuery, setSearchQuery] = useState('')

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60)
    const s = Math.floor(seconds % 60)
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  // Filtered segments
  const filteredSegments = useMemo(() => {
    if (!searchQuery.trim()) return transcript.segments
    const q = searchQuery.toLowerCase()
    return transcript.segments.filter(s => s.text.toLowerCase().includes(q))
  }, [transcript.segments, searchQuery])

  // Helper to highlight matching text
  const highlightText = (text: string, highlight: string) => {
    if (!highlight.trim()) return <span>{text}</span>
    const regex = new RegExp(`(${highlight.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')})`, 'gi')
    const parts = text.split(regex)
    return (
      <span>
        {parts.map((part, i) =>
          regex.test(part) ? (
            <mark key={i} className="bg-[--color-accent]/20 text-[--color-accent] rounded px-0.5 border border-[--color-accent]/10 font-medium">
              {part}
            </mark>
          ) : (
            part
          )
        )}
      </span>
    )
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
      {/* Search Bar (Centered/Quiet) */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 mb-6 flex-shrink-0">
        <div className="relative w-full sm:max-w-xs">
          <div className="absolute left-3 top-1/2 -translate-y-1/2 text-[--color-text-muted] pointer-events-none">
            <Search size={13} />
          </div>
          <input
            type="text"
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            placeholder="Search transcript..."
            className="w-full bg-[--color-bg-surface] border border-[--color-border] rounded-xl pl-9 pr-4 py-2 text-xs text-[--color-text-primary] placeholder:text-[--color-text-muted] focus:outline-none focus:border-[--color-accent] transition-colors"
          />
        </div>
      </div>

      {/* Segments list */}
      <div className="flex-1 overflow-y-auto pr-2 -mr-2 space-y-4 no-scrollbar max-w-3xl w-full">
        <AnimatePresence mode="popLayout">
          {filteredSegments.length === 0 ? (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="text-center py-20 px-4 border border-dashed border-[--color-border] rounded-xl bg-[--color-bg-elevated]/20"
            >
              <p className="text-xs font-semibold text-[--color-text-secondary]">No matches found</p>
              <p className="text-[10px] text-[--color-text-muted] mt-1 max-w-xs mx-auto">
                Try searching for other keywords, phrases, or topics discussed in the media.
              </p>
            </motion.div>
          ) : (
            filteredSegments.map((segment, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15, delay: Math.min(index * 0.005, 0.05) }}
                className="group flex items-start gap-4 p-2 rounded-xl hover:bg-[--color-bg-elevated]/30 border border-transparent transition-all duration-150"
              >
                {/* Sleek Pill Timestamp tag */}
                <button
                  type="button"
                  title="Jump to timestamp"
                  className="flex-shrink-0 w-14 inline-flex items-center justify-center py-0.5 rounded-lg bg-[--color-bg-elevated] border border-[--color-border] text-[10px] text-[--color-accent] font-semibold tracking-tight hover:bg-[--color-accent-muted] hover:text-[--color-accent-hover] hover:border-[--color-accent]/20 transition-all cursor-pointer shadow-sm"
                >
                  {formatTime(segment.start)}
                </button>

                {/* Text segment content */}
                <p className="flex-1 text-[16px] text-[--color-text-secondary] leading-[1.8] font-sans max-w-3xl selection:bg-[--color-accent]/20 selection:text-[--color-text-primary]">
                  {highlightText(segment.text, searchQuery)}
                </p>
              </motion.div>
            ))
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

