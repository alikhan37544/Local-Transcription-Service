import { useEffect } from 'react'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { useJobStore } from '@/store/jobStore'
import { listTasks } from '@/services/api'
import { toast } from 'sonner'
import type { TaskStatusResponse, OutputFormat } from '@/types'

function mapTaskToJob(task: TaskStatusResponse) {
  return {
    task_id: task.task_id,
    filename: 'Unknown file',
    status: task.status,
    progress: task.progress,
    model: 'whisper-large-v3-turbo' as const,
    output_formats: ['txt'] as OutputFormat[],
    error_message: task.error_message,
    created_at: task.created_at,
    completed_at: task.completed_at,
  }
}

export function Sidebar() {
  const jobs = useJobStore((s) => s.jobs)
  const activeJobId = useJobStore((s) => s.activeJobId)
  const setJobs = useJobStore((s) => s.setJobs)
  const setActiveJob = useJobStore((s) => s.setActiveJob)
  const setLoadingList = useJobStore((s) => s.setLoadingList)

  useEffect(() => {
    let cancelled = false
    setLoadingList(true)
    listTasks(50, 0)
      .then((res) => {
        if (cancelled) return
        setJobs(res.tasks.map(mapTaskToJob))
      })
      .catch(() => {
        toast.error('Failed to load job history')
      })
      .finally(() => {
        if (!cancelled) setLoadingList(false)
      })
    return () => {
      cancelled = true
    }
  }, [setJobs, setLoadingList])

  return (
    <aside className="hidden w-80 flex-col border-r bg-card lg:flex">
      <div className="flex h-16 items-center px-6 border-b">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Job History
        </h2>
      </div>
      <ScrollArea className="flex-1">
        <div className="space-y-1 p-3">
          {jobs.length === 0 && (
            <div className="px-3 py-8 text-center text-sm text-muted-foreground">
              No jobs yet. Upload a file to get started.
            </div>
          )}
          {jobs.map((job) => (
            <button
              key={job.task_id}
              onClick={() => setActiveJob(job.task_id === activeJobId ? null : job.task_id)}
              className={`w-full rounded-lg border p-3 text-left transition-colors hover:bg-accent ${
                job.task_id === activeJobId ? 'border-primary bg-accent/50 ring-1 ring-primary' : 'border-transparent'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-sm font-medium">{job.filename}</span>
                <StatusBadge status={job.status} />
              </div>
              <div className="mt-2">
                <Progress value={job.progress * 100} max={100} className="h-2" />
              </div>
              <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                <span>{job.model}</span>
                <span>{new Date(job.created_at).toLocaleTimeString()}</span>
              </div>
              {job.error_message && (
                <div className="mt-2 rounded bg-destructive/10 px-2 py-1 text-xs text-destructive">
                  {job.error_message}
                </div>
              )}
            </button>
          ))}
        </div>
      </ScrollArea>
      <Separator />
      <div className="px-6 py-4 text-xs text-muted-foreground">
        {jobs.length} job{jobs.length !== 1 ? 's' : ''} total
      </div>
    </aside>
  )
}

function StatusBadge({ status }: { status: string }) {
  const variantMap: Record<string, 'default' | 'secondary' | 'success' | 'destructive' | 'warning'> = {
    pending: 'secondary',
    queued: 'secondary',
    processing: 'default',
    completed: 'success',
    failed: 'destructive',
    cancelled: 'warning',
    recovering: 'warning',
  }
  return (
    <Badge variant={variantMap[status] || 'secondary'} className="text-[10px]">
      {status}
    </Badge>
  )
}
