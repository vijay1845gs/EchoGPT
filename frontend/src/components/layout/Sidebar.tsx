// frontend/src/components/layout/Sidebar.tsx
import { motion, AnimatePresence } from 'framer-motion'
import {
  AudioWaveform,
  FileText,
  MessageSquare,
  Sparkles,
  StickyNote,
  Home,
  PanelLeftClose,
  PanelLeftOpen,
  Clock,
  Trash2,
  Plus,
  Play,
  Video,
  Upload
} from 'lucide-react'

import { clsx } from 'clsx'
import { useAppStore, selectHasSource, selectHasTranscript } from '@/store/appStore'
import type { Section } from '@/types/api'

const NAV_ITEMS: { section: Section; icon: typeof Home; label: string; requiresSource?: boolean; requiresTranscript?: boolean }[] = [
  { section: 'home',       icon: Home,          label: 'Upload Media' },
  { section: 'transcript', icon: FileText,       label: 'Transcript',  requiresTranscript: true },
  { section: 'ask',        icon: MessageSquare,  label: 'Ask AI',      requiresTranscript: true },
  { section: 'summary',    icon: Sparkles,       label: 'Summary',     requiresTranscript: true },
  { section: 'notes',      icon: StickyNote,     label: 'Notes',       requiresTranscript: true },
]

export function Sidebar() {
  const {
    activeSection,
    setActiveSection,
    isSidebarCollapsed,
    toggleSidebar,
    source,
    resetSession,
    sessions,
    activeSessionId,
    selectSession,
    deleteSession,
  } = useAppStore()
  
  const hasSource = useAppStore(selectHasSource)
  const hasTranscript = useAppStore(selectHasTranscript)

  const formatDuration = (s: number) => {
    const m = Math.floor(s / 60)
    const sec = Math.floor(s % 60)
    return `${m}:${sec.toString().padStart(2, '0')}`
  }

  return (
    <motion.aside
      animate={{ width: isSidebarCollapsed ? 56 : 300 }}
      transition={{ duration: 0.15, ease: 'easeOut' }}
      className="relative flex flex-col h-full bg-[--color-bg-surface] border-r border-[--color-border] overflow-hidden flex-shrink-0 shadow-lg"
    >
      {/* ── Brand ─────────────────────────────────────────────────── */}
      <div className="flex items-center gap-2.5 px-4 h-14 border-b border-[--color-border]/60 flex-shrink-0">
        <div className="flex items-center justify-center w-7 h-7 rounded-lg bg-[--color-accent] flex-shrink-0 shadow-sm shadow-[--color-accent]/20">
          <AudioWaveform size={14} className="text-white" />
        </div>
        <AnimatePresence>
          {!isSidebarCollapsed && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.1 }}
              className="flex flex-col overflow-hidden"
            >
              <span className="text-sm font-semibold text-[--color-text-primary] leading-none whitespace-nowrap tracking-tight">
                EchoGPT
              </span>
              <span className="text-[10px] text-[--color-text-muted] mt-1 whitespace-nowrap font-medium tracking-normal">
                Media Knowledge
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* ── New Workspace Prominent Trigger ────────────────────────── */}
      <AnimatePresence>
        {!isSidebarCollapsed && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.12 }}
            className="px-4 pt-4 pb-1 flex-shrink-0"
          >
            <button
              onClick={resetSession}
              className="w-full flex items-center justify-center gap-2 rounded-2xl border border-[--color-border] bg-gradient-to-b from-[--color-bg-elevated] to-[--color-bg-surface] hover:border-[--color-accent]/40 hover:text-[--color-accent-hover] text-[13px] font-semibold py-3 text-[--color-text-primary] transition-all cursor-pointer shadow-md shadow-black/20"
            >
              <Plus size={14} className="text-[--color-accent] group-hover:text-[--color-accent-hover]" />
              <span>New Workspace</span>
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Nav ───────────────────────────────────────────────────── */}
      <nav className="px-2 py-3 space-y-1 flex-shrink-0">
        {NAV_ITEMS.map(({ section, icon: Icon, label, requiresTranscript }) => {
          const disabled = requiresTranscript && !hasTranscript
          const active = activeSection === section

          return (
            <button
              key={section}
              onClick={() => !disabled && setActiveSection(section)}
              disabled={disabled}
              title={isSidebarCollapsed ? label : undefined}
              className={clsx(
                'relative flex items-center gap-3 w-full rounded-xl px-3 py-2.5 text-[13px] transition-all duration-200 group cursor-pointer select-none font-medium',
                active
                  ? 'bg-[--color-accent-muted] text-[--color-text-primary]'
                  : disabled
                  ? 'text-[--color-text-muted] cursor-not-allowed opacity-30'
                  : 'text-[--color-text-secondary] hover:text-[--color-text-primary] hover:bg-[--color-bg-hover]'
              )}
            >
              {active && (
                <motion.div
                  layoutId="active-nav-indicator"
                  className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-5 bg-[--color-accent] rounded-r-full shadow-[0_0_8px_rgba(124,140,255,0.6)]"
                />
              )}
              <Icon
                size={14}
                className={clsx(
                  'flex-shrink-0 transition-colors',
                  active ? 'text-[--color-accent]' : 'text-[--color-text-secondary] group-hover:text-[--color-text-primary]'
                )}
              />
              <AnimatePresence>
                {!isSidebarCollapsed && (
                  <motion.span
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.1 }}
                    className="whitespace-nowrap overflow-hidden text-ellipsis"
                  >
                    {label}
                  </motion.span>
                )}
              </AnimatePresence>
            </button>
          )
        })}
      </nav>

      {/* ── Recent Sessions ────────────────────────────────────────── */}
      <AnimatePresence>
        {!isSidebarCollapsed && sessions.length > 0 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="flex-1 flex flex-col min-h-0 px-3 py-2 border-t border-[--color-border]/40 overflow-hidden"
          >
            <p className="text-[10px] text-[--color-text-muted] font-bold uppercase tracking-wider px-2 mb-3 flex-shrink-0">
              Recent Sessions
            </p>
            <div className="flex-1 overflow-y-auto space-y-1.5 pr-1 no-scrollbar">
              {sessions.map((s) => {
                const isActive = s.id === activeSessionId
                const isYoutube = s.source.source_type === 'youtube'
                const SourceIcon = isYoutube ? Video : Upload
                
                return (
                  <div
                    key={s.id}
                    className={clsx(
                      'group flex items-center justify-between rounded-xl p-2.5 transition-all duration-200 border',
                      isActive
                        ? 'bg-[--color-bg-secondary] text-[--color-text-primary] border-[--color-border] shadow-md ring-1 ring-[--color-border]/50'
                        : 'bg-[--color-bg-base]/30 text-[--color-text-secondary] hover:text-[--color-text-primary] hover:bg-[--color-bg-elevated] border-transparent hover:border-[--color-border]/50 hover:shadow-sm'
                    )}
                  >
                    <button
                      onClick={() => selectSession(s.id)}
                      className="flex-1 text-left truncate cursor-pointer pr-2 flex gap-3"
                      title={s.source.title}
                    >
                      <div className={clsx("mt-0.5 flex-shrink-0", isActive ? "text-[--color-accent]" : "text-[--color-text-muted] group-hover:text-[--color-text-secondary]")}>
                        <SourceIcon size={14} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className={clsx("font-semibold truncate text-[13px]", isActive ? "text-[--color-text-primary]" : "")}>{s.source.title}</div>
                        <div className="flex items-center gap-1.5 text-[11px] text-[--color-text-muted] mt-0.5 font-medium">
                          <span>{isYoutube ? 'YouTube' : 'Audio Upload'}</span>
                          <span>•</span>
                          <span>{formatDuration(s.source.duration_seconds)}</span>
                        </div>
                      </div>
                    </button>
                    <button
                      onClick={() => deleteSession(s.id)}
                      className="opacity-0 group-hover:opacity-100 text-[--color-text-muted] hover:text-[--color-error] transition-all cursor-pointer p-1.5 flex-shrink-0 rounded-lg hover:bg-[--color-error-bg]"
                      title="Delete session"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                )
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Active Source panel ────────────────────────────────────────── */}
      <AnimatePresence>
        {hasSource && !isSidebarCollapsed && source && (
          <motion.div
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="mx-3 my-2 p-3 rounded-xl bg-[--color-bg-elevated] border border-[--color-border]/60 flex-shrink-0"
          >
            <div className="flex items-center gap-1.5 text-[9px] text-[--color-text-muted] font-bold uppercase tracking-wider mb-2">
              <Play size={8} className="text-[--color-accent] fill-[--color-accent]" />
              <span>Active Source</span>
            </div>
            <p className="text-xs text-[--color-text-primary] font-semibold leading-normal line-clamp-2 mb-2">
              {source.title || source.source_id.slice(0, 16) + '…'}
            </p>
            <div className="flex items-center gap-2 text-[10px] text-[--color-text-secondary] font-medium">
              <Clock size={10} className="text-[--color-text-muted]" />
              <span>{formatDuration(source.duration_seconds)}</span>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Branding Technical Footer ────────────────────────────── */}
      {!isSidebarCollapsed && (
        <div className="text-[9px] text-[--color-text-muted] font-medium text-center tracking-normal py-2 border-t border-[--color-border]/40 select-none flex-shrink-0">
          Whisper • ChromaDB • Qwen
        </div>
      )}

      {/* ── Collapse toggle ────────────────────────────────────────── */}
      <div className="px-2 pb-2 flex-shrink-0">
        <button
          onClick={toggleSidebar}
          className="flex items-center justify-center w-full h-8 rounded-lg text-[--color-text-muted] hover:text-[--color-text-primary] hover:bg-[--color-bg-hover] transition-all cursor-pointer"
        >
          {isSidebarCollapsed
            ? <PanelLeftOpen size={13} />
            : <PanelLeftClose size={13} />
          }
        </button>
      </div>
    </motion.aside>
  )
}

