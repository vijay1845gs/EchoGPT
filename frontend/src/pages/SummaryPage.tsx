// frontend/src/pages/SummaryPage.tsx
import { useEffect, useState } from 'react'
import { Sparkles, AlertCircle } from 'lucide-react'
import { useAppStore } from '@/store/appStore'
import { api } from '@/api/client'
import { PageHeader } from '@/components/ui/PageHeader'
import { SummaryViewer } from '@/components/summary/SummaryViewer'
import { LoadingState } from '@/components/ui/LoadingState'

export default function SummaryPage() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const source = useAppStore(s => s.source)
  const summary = useAppStore(s => s.summary)
  const setSummary = useAppStore(s => s.setSummary)

  useEffect(() => {
    const generateSummary = async () => {
      if (summary || !source || loading) return
      setLoading(true)
      setError(null)
      try {
        const response = await api.summary(source.source_id)
        setSummary(response)
      } catch (err) {
        setError((err as Error).message)
      } finally {
        setLoading(false)
      }
    }
    generateSummary()
  }, [source, summary])

  if (!source) {
    return <LoadingState message="Awaiting active source..." subMessage="Please upload or select active media first." />
  }

  if (loading) {
    return (
      <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
        <PageHeader
          icon={Sparkles}
          title="Executive Summary"
          description="Review structural outlines, timelines, and primary takeaways consolidated from the media."
        />
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-5xl w-full mx-auto px-4 py-8 space-y-8">
            {/* Skeleton Overview */}
            <div className="p-8 rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/40 shadow-sm animate-pulse">
              <div className="h-3 w-32 bg-[--color-bg-secondary] rounded mb-6"></div>
              <div className="h-6 w-64 bg-[--color-bg-secondary] rounded mb-5"></div>
              <div className="space-y-3">
                <div className="h-3 w-full bg-[--color-bg-secondary] rounded"></div>
                <div className="h-3 w-5/6 bg-[--color-bg-secondary] rounded"></div>
              </div>
            </div>
            {/* Skeleton Topics */}
            <div className="p-8 rounded-2xl bg-[--color-bg-surface] border border-[--color-border]/40 shadow-sm animate-pulse">
              <div className="h-4 w-40 bg-[--color-bg-secondary] rounded mb-6"></div>
              <div className="space-y-4">
                <div className="h-3 w-full bg-[--color-bg-secondary] rounded"></div>
                <div className="h-3 w-full bg-[--color-bg-secondary] rounded"></div>
                <div className="h-3 w-3/4 bg-[--color-bg-secondary] rounded"></div>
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
        icon={Sparkles}
        title="Executive Summary"
        description="Review structural outlines, timelines, and primary takeaways consolidated from the media."
      />
      <div className="flex-1 min-h-0 flex flex-col">
        {error ? (
          <div className="flex gap-2.5 px-4 py-3 rounded-lg bg-[--color-error]/10 border border-[--color-error]/20 text-[--color-error] text-xs max-w-xl mx-auto mt-8">
            <AlertCircle size={14} className="flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Failed to generate summary</p>
              <p className="mt-1 leading-relaxed">{error}</p>
            </div>
          </div>
        ) : (
          summary && <SummaryViewer summary={summary} />
        )}
      </div>
    </div>
  )
}
