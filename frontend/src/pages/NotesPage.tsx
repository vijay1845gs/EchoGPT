// frontend/src/pages/NotesPage.tsx
import { useEffect, useState } from 'react'
import { StickyNote, AlertCircle } from 'lucide-react'
import { useAppStore } from '@/store/appStore'
import { api } from '@/api/client'
import { PageHeader } from '@/components/ui/PageHeader'
import { NotesViewer } from '@/components/notes/NotesViewer'
import { LoadingState } from '@/components/ui/LoadingState'

export default function NotesPage() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const source = useAppStore(s => s.source)
  const notes = useAppStore(s => s.notes)
  const setNotes = useAppStore(s => s.setNotes)

  useEffect(() => {
    const generateNotes = async () => {
      if (notes || !source || loading) return
      setLoading(true)
      setError(null)
      try {
        const response = await api.notes(source.source_id)
        setNotes(response)
      } catch (err) {
        setError((err as Error).message)
      } finally {
        setLoading(false)
      }
    }
    generateNotes()
  }, [source, notes])

  if (!source) {
    return <LoadingState message="Awaiting active source..." subMessage="Please process a YouTube link or upload an audio file." />
  }

  if (loading) {
    return (
      <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
        <PageHeader
          icon={StickyNote}
          title="Study Notes"
          description="Inspect high-fidelity structured study points and core definitions generated from the media."
        />
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-5xl w-full mx-auto px-4 py-8 relative">
            <div className="absolute left-6 top-10 bottom-12 w-px border-l border-dashed border-[--color-border]/50" />
            <div className="pl-12 space-y-8">
              <div className="h-4 w-48 bg-[--color-bg-surface] rounded mb-6 animate-pulse"></div>
              
              {/* Skeleton Cards */}
              <div className="p-6 rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/40 shadow-sm animate-pulse">
                <div className="space-y-4">
                  <div className="h-3 w-full bg-[--color-bg-secondary] rounded"></div>
                  <div className="h-3 w-5/6 bg-[--color-bg-secondary] rounded"></div>
                </div>
              </div>
              <div className="p-6 rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/40 shadow-sm animate-pulse">
                <div className="space-y-4">
                  <div className="h-3 w-full bg-[--color-bg-secondary] rounded"></div>
                  <div className="h-3 w-3/4 bg-[--color-bg-secondary] rounded"></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
      <PageHeader
        icon={StickyNote}
        title="Study Notes"
        description="Inspect high-fidelity structured study points and core definitions generated from the media."
      />
      <div className="flex-1 min-h-0 flex flex-col">
        {error ? (
          <div className="flex gap-2.5 px-4 py-3 rounded-lg bg-[--color-error]/10 border border-[--color-error]/20 text-[--color-error] text-xs max-w-xl mx-auto mt-8">
            <AlertCircle size={14} className="flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Failed to compile notes</p>
              <p className="mt-1 leading-relaxed">{error}</p>
            </div>
          </div>
        ) : (
          notes && <NotesViewer notes={notes} />
        )}
      </div>
    </div>
  )
}
