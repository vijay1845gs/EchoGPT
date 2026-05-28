// frontend/src/pages/AskPage.tsx
import { Sparkles } from 'lucide-react'
import { useAppStore } from '@/store/appStore'
import { PageHeader } from '@/components/ui/PageHeader'
import { AskWorkspace } from '@/components/chat/AskWorkspace'
import { LoadingState } from '@/components/ui/LoadingState'

export default function AskPage() {
  const source = useAppStore(s => s.source)
  const transcript = useAppStore(s => s.transcript)

  if (!transcript || !source) {
    return (
      <LoadingState
        message="Initializing workspace..."
        subMessage="Warming semantic indices and grounding engines."
      />
    )
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[--color-bg-base]">
      <PageHeader
        icon={Sparkles}
        title="Semantic Workspace"
        description="Pose questions and request synthesis grounded directly in source media."
      />
      <div className="flex-1 min-h-0 flex flex-col">
        <AskWorkspace />
      </div>
    </div>
  )
}
