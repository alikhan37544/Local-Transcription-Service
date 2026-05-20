import { Header } from '@/components/layout/Header'
import { Sidebar } from '@/components/layout/Sidebar'
import { UploadDropzone } from '@/components/upload/UploadDropzone'
import { ModelSelectionPanel } from '@/components/models/ModelSelectionPanel'
import { OutputFormatSelector } from '@/components/formats/OutputFormatSelector'
import { JobDetailView } from '@/components/jobs/JobDetailView'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { useTranscription } from '@/hooks/useTranscription'
import { useJobStore } from '@/store/jobStore'

export function AppShell() {
  const { submit, isSubmitting } = useTranscription()
  const activeJobId = useJobStore((s) => s.activeJobId)

  return (
    <div className="flex h-screen w-full bg-background text-foreground overflow-hidden">
      <Sidebar />
      <div className="flex flex-col flex-1 min-w-0">
        <Header />
        <main className="flex-1 overflow-auto p-6">
          <div className="mx-auto max-w-5xl space-y-8">
            {activeJobId ? (
              <JobDetailView taskId={activeJobId} />
            ) : (
              <DashboardContent onSubmit={submit} isSubmitting={isSubmitting} />
            )}
          </div>
        </main>
      </div>
    </div>
  )
}

function DashboardContent({
  onSubmit,
  isSubmitting,
}: {
  onSubmit: () => Promise<unknown>
  isSubmitting: boolean
}) {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">New Transcription</h1>
        <p className="text-muted-foreground mt-1">
          Upload an audio or video file, choose a model, and select your output formats.
        </p>
      </div>

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">1. Upload File</h2>
        <UploadDropzone />
      </section>

      <Separator />

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">2. Select Model</h2>
        <ModelSelectionPanel />
      </section>

      <Separator />

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">3. Output Formats</h2>
        <OutputFormatSelector />
      </section>

      <Separator />

      <div className="flex justify-end">
        <Button size="lg" onClick={onSubmit} disabled={isSubmitting}>
          {isSubmitting ? 'Starting…' : 'Start Transcription'}
        </Button>
      </div>
    </div>
  )
}
