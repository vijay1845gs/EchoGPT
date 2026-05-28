// frontend/src/components/chat/ChatMessage.tsx
import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Sparkles } from 'lucide-react'
import type { AskResponse, SourceChunk } from '@/types/api'

interface ChatMessageProps {
  query: string
  response: AskResponse
  timestamp: string
}

function CitationCard({ chunk }: { chunk: SourceChunk }) {
  const [isExpanded, setIsExpanded] = useState(false)

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60)
    const s = Math.floor(seconds % 60)
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="relative inline-block">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="group flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[--color-bg-elevated] border border-[--color-border]/50 hover:bg-[--color-bg-hover] hover:border-[--color-accent]/30 transition-all cursor-pointer shadow-sm hover:shadow"
      >
        <span className="text-[10px] font-mono font-bold text-[--color-accent] group-hover:text-[--color-accent-hover]">
          {formatTime(chunk.start_time)}
        </span>
      </button>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, y: 5, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 5, scale: 0.95 }}
            transition={{ duration: 0.15 }}
            className="absolute left-0 top-full mt-2 w-64 z-10 p-3 bg-[--color-bg-elevated] border border-[--color-border] rounded-xl shadow-xl backdrop-blur-md"
          >
            <p className="text-[11px] text-[--color-text-primary]/90 leading-relaxed font-sans italic">
              "{chunk.text}"
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export function ChatMessage({ query, response }: ChatMessageProps) {
  return (
    <div className="space-y-4 mb-8 w-full max-w-4xl mx-auto animate-in fade-in slide-in-from-bottom-2 duration-500 ease-out">
      {/* ── User Query ────────────────────────────────────────────── */}
      <div className="flex justify-end w-full">
        <div className="max-w-[80%] bg-[--color-bg-elevated] border border-[--color-border]/60 rounded-3xl rounded-tr-sm px-5 py-3 shadow-sm">
          <p className="text-[15px] font-medium text-[--color-text-primary] leading-relaxed">
            {query}
          </p>
        </div>
      </div>

      {/* ── AI Answer ─────────────────────────────────────────────── */}
      <div className="flex justify-start w-full">
        <div className="max-w-[90%] md:max-w-[85%] bg-gradient-to-br from-[--color-bg-surface] to-[--color-bg-base]/50 border border-[--color-border]/40 rounded-3xl rounded-tl-sm p-6 shadow-[0_4px_24px_rgba(0,0,0,0.1)]">
          <div className="flex items-center gap-2 mb-4">
            <div className="flex-shrink-0 w-6 h-6 rounded-full bg-[--color-accent]/10 flex items-center justify-center text-[--color-accent]">
              <Sparkles size={12} />
            </div>
            <span className="text-[11px] font-bold tracking-widest text-[--color-text-muted] uppercase">EchoGPT</span>
          </div>
          
          {/* Grounded Fact Answer */}
          <div className="text-[16px] text-[--color-text-primary]/90 leading-[1.8] font-sans whitespace-pre-line">
            {response.answer}
          </div>

          {/* Citations block */}
          {response.source_chunks && response.source_chunks.length > 0 && (
            <div className="pt-5 mt-5 border-t border-[--color-border]/30">
              <div className="flex flex-wrap gap-2">
                {response.source_chunks.map((chunk) => (
                  <CitationCard
                    key={chunk.chunk_id}
                    chunk={chunk}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

