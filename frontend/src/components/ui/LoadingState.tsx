// frontend/src/components/ui/LoadingState.tsx
import { motion } from 'framer-motion'
import { Loader2 } from 'lucide-react'

interface LoadingStateProps {
  message?: string
  subMessage?: string
}

export function LoadingState({ message = 'Loading workspace...', subMessage }: LoadingStateProps) {
  return (
    <div className="flex-1 flex flex-col items-center justify-center py-16 px-4">
      <div className="relative flex items-center justify-center w-16 h-16 mb-5">
        {/* Subtle pulsing background circles */}
        <motion.div
          animate={{ scale: [1, 1.15, 1], opacity: [0.05, 0, 0.05] }}
          transition={{ duration: 2.2, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute inset-0 rounded-full bg-[--color-accent]"
        />
        <motion.div
          animate={{ scale: [1.05, 1.22, 1.05], opacity: [0.03, 0, 0.03] }}
          transition={{ duration: 2.8, repeat: Infinity, ease: 'easeInOut', delay: 0.3 }}
          className="absolute inset-0 rounded-full bg-[--color-accent]"
        />
        
        {/* Clean central loader icon */}
        <div className="relative flex items-center justify-center w-10 h-10 rounded-lg bg-[--color-bg-surface] border border-[--color-border] shadow-sm">
          <Loader2 size={16} className="text-[--color-accent] animate-spin" />
        </div>
      </div>
      
      <motion.p
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: 'easeOut' }}
        className="text-sm font-semibold text-[--color-text-primary] tracking-tight text-center"
      >
        {message}
      </motion.p>
      
      {subMessage && (
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.3, delay: 0.1, ease: 'easeOut' }}
          className="text-xs text-[--color-text-muted] mt-1.5 text-center max-w-xs"
        >
          {subMessage}
        </motion.p>
      )}
    </div>
  )
}
