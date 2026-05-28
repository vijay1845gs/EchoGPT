// frontend/src/components/summary/SummaryViewer.tsx
import { useState } from 'react'
import { Copy, Check, Sparkles } from 'lucide-react'
import type { SummaryResponse } from '@/types/api'

interface SummaryViewerProps {
  summary: SummaryResponse
}

export function SummaryViewer({ summary }: SummaryViewerProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(summary.summary)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch (err) {
      console.error('Failed to copy text: ', err)
    }
  }

  // Parse markdown summary into key section cards (Overview, Key Takeaways, Timeline Details, etc.)
  const renderFormattedSummary = (rawText: string) => {
    const lines = rawText.split('\n')
    const sections: React.ReactNode[] = []
    let currentTitle = ''
    let currentBullets: string[] = []
    let currentParagraphs: string[] = []
    let key = 0

    const flushCurrentSection = () => {
      if (currentTitle || currentBullets.length > 0 || currentParagraphs.length > 0) {
        sections.push(
          <div
            key={key++}
            className="bg-[--color-bg-surface] border border-[--color-border]/60 rounded-2xl p-8 space-y-5 shadow-sm transition-all hover:shadow-md hover:-translate-y-0.5 animate-in fade-in slide-in-from-bottom-2 duration-700 ease-out"
          >
            {currentTitle && (
              <h3 className="text-[13px] font-bold text-[--color-text-primary] uppercase tracking-widest border-b border-[--color-border]/30 pb-3 select-none">
                {currentTitle}
              </h3>
            )}
            {currentParagraphs.map((para, idx) => (
              <p key={idx} className="text-[16px] text-[--color-text-secondary] leading-[1.8] font-sans">
                {para}
              </p>
            ))}
            {currentBullets.length > 0 && (
              <div className="space-y-3 pt-2">
                {currentBullets.map((bullet, idx) => (
                  <div key={idx} className="flex items-start gap-3 pl-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-[--color-accent] mt-2.5 flex-shrink-0" />
                    <p className="text-[16px] text-[--color-text-secondary] leading-[1.8]">
                      {bullet}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )
        currentBullets = []
        currentParagraphs = []
      }
    }

    lines.forEach((line) => {
      const trimmed = line.trim()
      if (!trimmed) return

      if (trimmed.startsWith('# ') || trimmed.startsWith('## ') || trimmed.startsWith('### ')) {
        flushCurrentSection()
        currentTitle = trimmed.replace(/^#+\s+/, '')
      } else if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
        currentBullets.push(trimmed.replace(/^[-*]\s+/, ''))
      } else {
        currentParagraphs.push(trimmed)
      }
    })

    flushCurrentSection()
    return sections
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
              <span>Copy Summary</span>
            </>
          )}
        </button>
      </div>

      {/* ── Summary Content Viewer ────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto pr-2 -mr-2 no-scrollbar">
        <div className="max-w-5xl w-full mx-auto px-4 space-y-8 pb-16">
          {/* Executive Overview Highlight Card */}
          <div className="p-8 rounded-2xl bg-gradient-to-br from-[--color-bg-elevated] to-[--color-bg-surface] border border-[--color-border] shadow-[0_8px_32px_rgba(0,0,0,0.15)] animate-in fade-in slide-in-from-bottom-4 duration-700 ease-out">
            <div className="flex items-center gap-2 text-[11px] text-[--color-accent] font-bold uppercase tracking-widest mb-4 select-none">
              <Sparkles size={14} />
              <span>Executive Overview</span>
            </div>
            <h2 className="text-[22px] font-semibold text-[--color-text-primary] tracking-tight mb-4">
              {summary.title || 'Media Overview'}
            </h2>
            <p className="text-[16px] leading-[1.8] text-[--color-text-secondary] font-sans">
              Consolidated outline of key arguments, core topics, and structural developments across the media runtime.
            </p>
          </div>

          {/* Structured Document Section Cards */}
          <div className="space-y-6">
            {renderFormattedSummary(summary.summary)}
          </div>
        </div>
      </div>
    </div>
  )
}

