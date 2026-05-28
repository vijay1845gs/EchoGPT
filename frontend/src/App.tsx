import { AnimatePresence, motion } from 'framer-motion'
import { AppLayout } from '@/components/layout/AppLayout'
import { HomePage } from '@/pages/HomePage'
import TranscriptPage from '@/pages/TranscriptPage'
import AskPage from '@/pages/AskPage'
import SummaryPage from '@/pages/SummaryPage'
import NotesPage from '@/pages/NotesPage'
import { useAppStore } from '@/store/appStore'

// Lazy page imports — added in Phase 9B
// const PAGE_MAP: Record<string, React.ComponentType> = {}

const pageVariants = {
  initial: { opacity: 0, y: 6 },
  animate: { opacity: 1, y: 0 },
  exit:    { opacity: 0, y: -6 },
}

export default function App() {
  const activeSection = useAppStore(s => s.activeSection)

  const renderPage = () => {
    switch (activeSection) {
      case 'home':
        return <HomePage key="home" />
      case 'transcript':
        return <TranscriptPage key="transcript" />
      case 'ask':
        return <AskPage key="ask" />
      case 'summary':
        return <SummaryPage key="summary" />
      case 'notes':
        return <NotesPage key="notes" />
      default:
        return (
          <div key={activeSection} className="flex items-center justify-center h-full flex-1 min-h-[300px]">
            <p className="text-sm text-[--color-text-muted] font-medium tracking-tight">
              Section not found.
            </p>
          </div>
        )
    }
  }

  return (
    <AppLayout>
      <AnimatePresence mode="wait">
        <motion.div
          key={activeSection}
          variants={pageVariants}
          initial="initial"
          animate="animate"
          exit="exit"
          transition={{ duration: 0.2, ease: 'easeOut' }}
          className="h-full"
        >
          {renderPage()}
        </motion.div>
      </AnimatePresence>
    </AppLayout>
  )
}
