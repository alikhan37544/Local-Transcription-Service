import { useEffect, useState } from 'react'
import { ArrowLeft, FileText, FileJson, Subtitles, Globe, AlertTriangle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import { ScrollArea } from '@/components/ui/scroll-area'
import { useJobStatus } from '@/hooks/useJobStatus'
import { useJobStore } from '@/store/jobStore'
import { getTaskResult } from '@/services/api'
import { toast } from 'sonner'
import type { TranscriptionResult, OutputFormat, Segment } from '@/types'

export function JobDetailView({ taskId }: { taskId: string }) {
  const status = useJobStatus(taskId)
  const setActiveJob = useJobStore((s) => s.setActiveJob)
  const job = useJobStore((s) => s.jobs.find((j) => j.task_id === taskId))

  const [result, setResult] = useState<TranscriptionResult | null>(null)
  const [isLoadingResult, setIsLoadingResult] = useState(false)

  useEffect(() => {
    if (status.isCompleted && !result) {
      setIsLoadingResult(true)
      getTaskResult(taskId)
        .then((res: TranscriptionResult) => setResult(res))
        .catch(() => toast.error('Failed to load transcription result'))
        .finally(() => setIsLoadingResult(false))
    }
  }, [status.isCompleted, taskId, result])

  const handleDownload = (format: OutputFormat) => {
    if (!result) return
    const blob = generateBlob(result, format)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${job?.filename ?? 'transcription'}.${format === 'json' ? 'json' : format}`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    toast.success(`Downloaded ${format.toUpperCase()}`)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="outline" size="sm" onClick={() => setActiveJob(null)}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back
        </Button>
        <h1 className="text-2xl font-bold tracking-tight">Job Details</h1>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg">{job?.filename ?? 'Unknown file'}</CardTitle>
            <StatusBadge status={status.status} />
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div>
              <p className="text-muted-foreground">Model</p>
              <p className="font-medium">{job?.model ?? '-'}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Formats</p>
              <p className="font-medium">{(job?.output_formats ?? []).join(', ').toUpperCase()}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Created</p>
              <p className="font-medium">
                {job?.created_at ? new Date(job.created_at).toLocaleString() : '-'}
              </p>
            </div>
            <div>
              <p className="text-muted-foreground">Completed</p>
              <p className="font-medium">
                {job?.completed_at ? new Date(job.completed_at).toLocaleString() : '-'}
              </p>
            </div>
          </div>

          {status.status === 'processing' && (
            <div className="space-y-1">
              <div className="flex justify-between text-xs text-muted-foreground">
                <span>Progress</span>
                <span>{(status.progress * 100).toFixed(0)}%</span>
              </div>
              <Progress value={status.progress * 100} max={100} />
            </div>
          )}

          {status.isFailed && status.errorMessage && (
            <div className="flex items-start gap-3 rounded-lg border border-destructive/50 bg-destructive/10 p-4 text-destructive">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <p className="font-semibold">Transcription failed</p>
                <p className="text-sm">{status.errorMessage}</p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {status.isCompleted && (
        <>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Download Results</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap gap-3">
                {(job?.output_formats ?? []).map((fmt: OutputFormat) => (
                  <Button
                    key={fmt}
                    variant="outline"
                    size="sm"
                    onClick={() => handleDownload(fmt)}
                    disabled={isLoadingResult || !result}
                  >
                    <FormatIcon format={fmt} className="mr-2 h-4 w-4" />
                    {fmt.toUpperCase()}
                  </Button>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card className="flex flex-col">
            <CardHeader>
              <CardTitle className="text-base">Transcript Preview</CardTitle>
            </CardHeader>
            <CardContent className="flex-1">
              {isLoadingResult ? (
                <p className="text-sm text-muted-foreground">Loading result…</p>
              ) : result ? (
                <ScrollArea className="h-96 rounded-md border bg-muted/30 p-4">
                  <pre className="whitespace-pre-wrap font-mono text-sm leading-relaxed text-foreground">
                    {result.text}
                  </pre>
                </ScrollArea>
              ) : (
                <p className="text-sm text-muted-foreground">No result available.</p>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, 'default' | 'secondary' | 'success' | 'destructive' | 'warning'> = {
    pending: 'secondary',
    queued: 'secondary',
    processing: 'default',
    completed: 'success',
    failed: 'destructive',
    cancelled: 'warning',
    recovering: 'warning',
  }
  return <Badge variant={map[status] || 'secondary'}>{status}</Badge>
}

function FormatIcon({ format, className }: { format: OutputFormat; className?: string }) {
  switch (format) {
    case 'txt':
      return <FileText className={className} />
    case 'json':
      return <FileJson className={className} />
    case 'srt':
      return <Subtitles className={className} />
    case 'vtt':
      return <Globe className={className} />
    default:
      return <FileText className={className} />
  }
}

function generateBlob(result: TranscriptionResult, format: OutputFormat): Blob {
  switch (format) {
    case 'json':
      return new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' })
    case 'txt':
      return new Blob([result.text], { type: 'text/plain' })
    case 'srt':
      return new Blob([toSrt(result.segments)], { type: 'text/plain' })
    case 'vtt':
      return new Blob([toVtt(result.segments)], { type: 'text/vtt' })
    default:
      return new Blob([result.text], { type: 'text/plain' })
  }
}

function toSrt(segments: Segment[]): string {
  return segments
    .map((seg, i) => {
      const start = formatTimestamp(Number(seg.start ?? 0))
      const end = formatTimestamp(Number(seg.end ?? 0))
      const text = String(seg.text ?? '').trim()
      return `${i + 1}\n${start} --> ${end}\n${text}\n`
    })
    .join('\n')
}

function toVtt(segments: Segment[]): string {
  const body = segments
    .map((seg) => {
      const start = formatTimestamp(Number(seg.start ?? 0), true)
      const end = formatTimestamp(Number(seg.end ?? 0), true)
      const text = String(seg.text ?? '').trim()
      return `${start} --> ${end}\n${text}`
    })
    .join('\n\n')
  return `WEBVTT\n\n${body}\n`
}

function formatTimestamp(seconds: number, vtt = false): string {
  const hrs = Math.floor(seconds / 3600)
  const mins = Math.floor((seconds % 3600) / 60)
  const secs = Math.floor(seconds % 60)
  const ms = Math.floor((seconds % 1) * (vtt ? 1000 : 1000))
  const sep = vtt ? '.' : ','
  const pad = (n: number, len = 2) => String(n).padStart(len, '0')
  const msPad = vtt ? 3 : 3
  return `${pad(hrs)}:${pad(mins)}:${pad(secs)}${sep}${pad(ms, msPad)}`
}
