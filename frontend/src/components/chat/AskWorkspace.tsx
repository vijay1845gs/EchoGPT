// frontend/src/components/chat/AskWorkspace.tsx
import { useState, useRef, useEffect, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send,
  Sparkles,
  AlertCircle,
  Loader2,
  Search,
  BookOpen,
  FileText,
  ArrowRight
} from 'lucide-react'
import { api } from '@/api/client'
import { useAppStore } from '@/store/appStore'
import { ChatMessage } from './ChatMessage'
import { LoadingState } from '../ui/LoadingState'

export function AskWorkspace() {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [isPreviewExpanded, setIsPreviewExpanded] = useState(false)
  
  const bottomRef = useRef<HTMLDivElement>(null)
  const source = useAppStore(s => s.source)
  const transcript = useAppStore(s => s.transcript)
  const chatHistory = useAppStore(s => s.chatHistory)
  const addChatMessage = useAppStore(s => s.addChatMessage)
  const setActiveSection = useAppStore(s => s.setActiveSection)

  // Scroll to bottom on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatHistory])

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim() || !source || loading) return

    const currentQuery = query.trim()
    setQuery('')
    setLoading(true)
    setError(null)

    try {
      const response = await api.ask(source.source_id, currentQuery)
      const newMessage = {
        id: Math.random().toString(36).substring(7),
        query: currentQuery,
        response,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }
      addChatMessage(newMessage)
    } catch (err) {
      setError((err as Error).message)
      setQuery(currentQuery) // Restore query in case of failure
    } finally {
      setLoading(false)
    }
  }

  const handleAskSuggested = async (questionText: string) => {
    if (!source || loading) return
    setLoading(true)
    setError(null)

    try {
      const response = await api.ask(source.source_id, questionText)
      const newMessage = {
        id: Math.random().toString(36).substring(7),
        query: questionText,
        response,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }
      addChatMessage(newMessage)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60)
    const s = Math.floor(seconds % 60)
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  // Filtered segments for compact panel
  const matchedSegments = useMemo(() => {
    if (!searchQuery.trim() || !transcript) return []
    const q = searchQuery.toLowerCase()
    return transcript.segments.filter(s => s.text.toLowerCase().includes(q))
  }, [transcript?.segments, searchQuery])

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

  const suggestedQuestions = [
    {
      title: "Executive Summary",
      desc: "Synthesize the main thesis, claims, and conclusions.",
      query: "Can you provide a high-level executive summary of this media, detailing the main topics discussed?",
    },
    {
      title: "Core Arguments",
      desc: "Analyze the foundational logic and key assertions.",
      query: "Break down the core arguments, structure, and backing evidence presented in this material.",
    },
    {
      title: "Key Timestamped Quotes",
      desc: "Locate high-impact statements and exact timestamps.",
      query: "Identify and list 3-5 of the most important quotes with their exact timestamps and context.",
    },
  ]

  if (!transcript || !source) {
    return <LoadingState message="Warming AI workspace..." subMessage="Loading source materials and semantic indices." />
  }

  return (
    <div className="flex-1 flex flex-col md:grid md:grid-cols-[25%_75%] xl:grid-cols-[23%_77%] gap-8 h-full min-h-0 bg-transparent items-start justify-start">
      {/* ── Left Column: Compact Source Context (23% layout) ── */}
      <div className="order-2 md:order-1 flex flex-col h-full min-h-0 border-t md:border-t-0 md:border-r border-[--color-border]/60 pt-4 md:pt-0 md:pr-6 w-full">
        <div className="mb-4 flex-shrink-0">
          <p className="text-[9px] text-[--color-text-muted] font-bold uppercase tracking-wider">
            Source Context
          </p>
          <h2 className="text-xs font-semibold text-[--color-text-primary] mt-1 truncate" title={source.title}>
            {source.title}
          </h2>
        </div>

        {/* Compact Search Bar */}
        <div className="relative mb-4 flex-shrink-0">
          <div className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[--color-text-muted] pointer-events-none">
            <Search size={12} />
          </div>
          <input
            type="text"
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            placeholder="Search segments..."
            className="w-full bg-[--color-bg-surface] border border-[--color-border] rounded-xl pl-8 pr-3 py-2 text-xs text-[--color-text-primary] placeholder:text-[--color-text-muted] focus:outline-none focus:border-[--color-accent] transition-colors"
          />
        </div>

        {/* Dynamic Context Lists Container with Layout Protection */}
        <div className="flex-1 flex flex-col min-h-0 overflow-hidden space-y-4">
          {searchQuery.trim() ? (
            <div className="flex-1 flex flex-col min-h-0 overflow-y-auto pr-1 no-scrollbar space-y-2">
              {matchedSegments.length === 0 ? (
                <div className="text-center py-8 flex-1 flex flex-col items-center justify-center">
                  <p className="text-[10px] text-[--color-text-muted]">No matching segments found.</p>
                </div>
              ) : (
                <>
                  <p className="text-[9px] text-[--color-text-muted] font-bold uppercase tracking-wider mb-2">
                    Search Results ({matchedSegments.length})
                  </p>
                  {matchedSegments.map((segment, idx) => (
                    <div key={idx} className="p-2.5 rounded-xl bg-[--color-bg-elevated]/20 border border-[--color-border]/60 flex items-start gap-2.5">
                      <span className="flex-shrink-0 text-[10px] text-[--color-accent] font-bold font-mono bg-[--color-accent-muted] px-1.5 py-0.5 rounded border border-[--color-accent]/10">
                        {formatTime(segment.start)}
                      </span>
                      <p className="text-[11px] text-[--color-text-secondary] leading-relaxed">
                        {highlightText(segment.text, searchQuery)}
                      </p>
                    </div>
                  ))}
                </>
              )}
            </div>
          ) : (
            <div className="flex-1 flex flex-col min-h-0 overflow-hidden space-y-4">
              {/* Collapsible Transcript Preview Accordion */}
              <div className="border border-[--color-border]/60 rounded-xl bg-[--color-bg-elevated]/20 overflow-hidden flex-shrink-0 transition-colors hover:border-[--color-border]">
                <button
                  onClick={() => setIsPreviewExpanded(!isPreviewExpanded)}
                  className="w-full flex items-center justify-between p-3 text-xs font-semibold text-[--color-text-secondary] hover:text-[--color-text-primary] hover:bg-[--color-bg-hover]/30 transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-2">
                    <FileText size={13} className="text-[--color-accent]" />
                    <span>{isPreviewExpanded ? "Hide Transcript Preview" : "View Transcript Preview"}</span>
                  </div>
                </button>
                <AnimatePresence initial={false}>
                  {isPreviewExpanded && (
                    <motion.div
                      initial={{ height: 0 }}
                      animate={{ height: 'auto' }}
                      exit={{ height: 0 }}
                      transition={{ duration: 0.15, ease: 'easeOut' }}
                      className="overflow-hidden border-t border-[--color-border]/40"
                    >
                      <div className="p-2.5 max-h-[250px] overflow-y-auto no-scrollbar bg-[--color-bg-surface]">
                        {transcript.segments.slice(0, 8).map((segment, idx) => (
                          <div key={idx} className="flex flex-col gap-1 p-2.5 rounded-lg bg-[--color-bg-elevated]/30 border border-[--color-border]/40 mb-1.5 hover:bg-[--color-bg-elevated] transition-colors">
                            <span className="text-[10px] text-[--color-accent] font-bold font-mono">
                              {formatTime(segment.start)}
                            </span>
                            <p className="text-[11px] text-[--color-text-secondary] leading-relaxed">
                              {segment.text}
                            </p>
                          </div>
                        ))}
                        {transcript.segments.length > 8 && (
                          <p className="text-[9px] text-center text-[--color-text-muted] italic pt-1">
                            ...and {transcript.segments.length - 8} more segments.
                          </p>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>
          )}

          {/* Sticky/Bottom Full Transcript Link Button */}
          <button
            onClick={() => setActiveSection('transcript')}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-[--color-border] bg-[--color-bg-elevated] hover:bg-[--color-bg-hover] text-xs font-semibold text-[--color-text-primary] hover:text-[--color-accent] transition-all cursor-pointer flex-shrink-0 mt-auto shadow-sm"
          >
            <BookOpen size={13} />
            <span>View Full Transcript</span>
          </button>
        </div>
      </div>

      {/* ── Right Column: Semantic AI Chat (77% layout) ── */}
      <div className="order-1 md:order-2 flex flex-col h-full min-h-0 w-full">
        <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-surface]/40 border border-[--color-border]/60 rounded-[2rem] shadow-sm relative overflow-hidden">
          
          {/* Top subtle header overlay */}
          <div className="absolute top-0 left-0 right-0 h-14 bg-gradient-to-b from-[--color-bg-surface] to-transparent z-10 pointer-events-none flex items-center px-8">
            <span className="text-[10px] font-bold text-[--color-text-muted] uppercase tracking-widest drop-shadow-md">
              Semantic Workspace
            </span>
          </div>

          {/* Message board */}
          <div className="flex-1 overflow-y-auto px-4 md:px-8 pt-16 pb-36 no-scrollbar min-h-0">
            {chatHistory.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center py-6 text-center max-w-2xl mx-auto animate-in fade-in duration-700">
                <div className="w-12 h-12 rounded-2xl bg-[--color-accent-muted] border border-[--color-accent]/15 flex items-center justify-center text-[--color-accent] mb-6 shadow-inner">
                  <Sparkles size={20} />
                </div>
                <h3 className="text-[18px] font-semibold text-[--color-text-primary] tracking-tight">
                  Start a synthesis session
                </h3>
                <p className="text-[14px] text-[--color-text-secondary] mt-2 max-w-md leading-[1.6]">
                  Pose deep inquiries, audit evidence chains, and construct synopses. Answers are compiled strictly from source segments with precise timestamp verifications.
                </p>

                {/* Suggested Questions Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-10 w-full">
                  {suggestedQuestions.map((item, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleAskSuggested(item.query)}
                      className="flex flex-col text-left p-5 rounded-2xl border border-[--color-border]/80 bg-[--color-bg-elevated]/50 hover:bg-[--color-bg-surface] hover:border-[--color-border] cursor-pointer transition-all duration-300 group hover:shadow-[0_8px_24px_rgba(0,0,0,0.1)] hover:-translate-y-1"
                    >
                      <h4 className="text-[12px] font-bold text-[--color-text-primary] group-hover:text-[--color-accent] flex items-center gap-1.5 transition-colors">
                        <span>{item.title}</span>
                        <ArrowRight size={12} className="opacity-0 group-hover:opacity-100 -translate-x-1 group-hover:translate-x-0 transition-all duration-200" />
                      </h4>
                      <p className="text-[11px] text-[--color-text-secondary] mt-2 leading-[1.5]">
                        {item.desc}
                      </p>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              chatHistory.map((chat) => (
                <ChatMessage
                  key={chat.id}
                  query={chat.query}
                  response={chat.response}
                  timestamp={chat.timestamp}
                />
              ))
            )}

            {/* Loading bubble */}
            {loading && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex gap-4 border-b border-[--color-border]/30 pb-8 mb-8 max-w-4xl mx-auto w-full"
              >
                <div className="flex-shrink-0 w-8 h-8 rounded-full bg-[--color-accent-muted] border border-[--color-accent]/15 flex items-center justify-center text-[--color-accent] shadow-sm">
                  <Loader2 size={13} className="animate-spin" />
                </div>
                <div className="flex-1 mt-1 space-y-3">
                  <p className="text-[13px] font-semibold text-[--color-text-secondary] animate-pulse">
                    Synthesizing response...
                  </p>
                  <div className="space-y-2 max-w-lg">
                    <div className="h-2.5 w-full rounded-full bg-[--color-bg-elevated] animate-pulse" />
                    <div className="h-2.5 w-[85%] rounded-full bg-[--color-bg-elevated] animate-pulse" />
                    <div className="h-2.5 w-[60%] rounded-full bg-[--color-bg-elevated] animate-pulse" />
                  </div>
                </div>
              </motion.div>
            )}

            {/* Error notice */}
            {error && (
              <div className="flex gap-3 px-5 py-4 rounded-2xl bg-[--color-error-bg] border border-[--color-error-border] text-[--color-error] text-[13px] shadow-sm max-w-4xl mx-auto w-full mb-8">
                <AlertCircle size={16} className="flex-shrink-0 mt-0.5" />
                <p className="font-semibold leading-relaxed">{error}</p>
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {/* Floating Input Bar */}
          <div className="absolute bottom-0 left-0 right-0 p-4 md:p-8 bg-gradient-to-t from-[--color-bg-base] via-[--color-bg-base]/80 to-transparent z-10 pointer-events-none">
            <form onSubmit={handleAsk} className="relative max-w-4xl mx-auto w-full pointer-events-auto rounded-2xl shadow-[0_8px_32px_rgba(0,0,0,0.3)]">
              <input
                type="text"
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Ask anything about the media..."
                disabled={loading}
                className="w-full bg-[--color-bg-surface] border border-[--color-border] rounded-2xl pl-6 pr-16 py-4 md:py-5 text-[15px] text-[--color-text-primary] placeholder:text-[--color-text-muted] focus:outline-none focus:border-[--color-accent]/80 focus:shadow-[0_0_32px_rgba(124,140,255,0.2)] transition-all disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={!query.trim() || loading}
                className="absolute right-3 top-1/2 -translate-y-1/2 w-10 h-10 rounded-xl bg-[--color-accent] hover:bg-[--color-accent-hover] text-white flex items-center justify-center transition-all duration-200 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer shadow-md hover:shadow-[0_4px_16px_rgba(124,140,255,0.4)]"
              >
                <Send size={15} className="-ml-0.5" />
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}

