// frontend/src/components/ui/PageHeader.tsx
import { motion } from 'framer-motion'
import type { LucideIcon } from 'lucide-react'

interface PageHeaderProps {
  icon: LucideIcon
  title: string
  description?: string
  action?: React.ReactNode
}

export function PageHeader({ icon: Icon, title, description, action }: PageHeaderProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.15, ease: 'easeOut' }}
      className="flex items-start justify-between gap-5 mb-8"
    >
      <div className="flex items-center gap-4">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-[--color-bg-elevated] border border-[--color-border] text-[--color-accent] flex-shrink-0">
          <Icon size={18} />
        </div>
        <div>
          <h1 className="text-[28px] font-semibold text-[--color-text-primary] tracking-tight leading-none">
            {title}
          </h1>
          {description && (
            <p className="text-xs text-[--color-text-secondary] mt-2 font-normal">{description}</p>
          )}
        </div>
      </div>
      {action && <div className="flex-shrink-0">{action}</div>}
    </motion.div>
  )
}

