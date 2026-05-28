// frontend/src/pages/TranscriptPage.tsx
import { FileText } from 'lucide-react'
import { useAppStore } from '@/store/appStore'
import { PageHeader } from '@/components/ui/PageHeader'
import { TranscriptViewer } from '@/components/transcript/TranscriptViewer'
import { LoadingState } from '@/components/ui/LoadingState'

export default function TranscriptPage() {
  const source = useAppStore(s => s.source)
  const transcript = useAppStore(s => s.transcript)

  if (!transcript || !source) {
    return (
      <LoadingState
        message="Loading transcript..."
        subMessage="Processing audio segments and aligning timestamps."
      />
    )
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
      <PageHeader
        icon={FileText}
        title="Interactive Transcript"
        description="Verify and browse high-fidelity speech-to-text segments grounded in original timing."
      />
      <div className="flex-1 min-h-0 flex flex-col">
        <TranscriptViewer transcript={transcript} />
      </div>
    </div>
  )
}
