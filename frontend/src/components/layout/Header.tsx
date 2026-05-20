import { Mic2, Wifi, WifiOff } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

export function Header() {
  const online = true // Could be wired to a health check later

  return (
    <header className="flex h-16 items-center justify-between border-b bg-card px-6 shrink-0">
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <Mic2 className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-lg font-bold leading-tight">Local Transcription Service</h1>
          <p className="text-xs text-muted-foreground">Self-hosted A/V transcription</p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Badge variant={online ? 'success' : 'destructive'} className="gap-1">
          {online ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
          {online ? 'Online' : 'Offline'}
        </Badge>
      </div>
    </header>
  )
}
