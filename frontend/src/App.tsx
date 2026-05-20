import { Toaster } from 'sonner'
import { AppShell } from '@/components/layout/AppShell'

export default function App() {
  return (
    <>
      <Toaster position="top-right" richColors closeButton />
      <AppShell />
    </>
  )
}
