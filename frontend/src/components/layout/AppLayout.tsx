// frontend/src/components/layout/AppLayout.tsx
import { Sidebar } from './Sidebar'

interface AppLayoutProps {
  children: React.ReactNode
}

export function AppLayout({ children }: AppLayoutProps) {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[radial-gradient(circle_at_top,_#172554_0%,_#0B1220_45%)] text-[--color-text-primary]">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-[1500px] w-full mx-auto px-8 py-8 min-h-full flex flex-col items-start justify-start">
            {children}
          </div>
        </div>
      </main>
    </div>
  )
}

