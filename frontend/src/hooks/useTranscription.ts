import { useState, useCallback } from 'react'
import { toast } from 'sonner'
import { createTranscription } from '@/services/api'
import { useDashboardStore, useJobStore } from '@/store/jobStore'
import type { TranscriptionRequest } from '@/types'

export function useTranscription() {
  const [isSubmitting, setIsSubmitting] = useState(false)

  const uploadedFile = useDashboardStore((s) => s.uploadedFile)
  const selectedModel = useDashboardStore((s) => s.selectedModel)
  const outputFormats = useDashboardStore((s) => s.outputFormats)
  const resetDashboard = useDashboardStore((s) => s.resetDashboard)
  const addJob = useJobStore((s) => s.addJob)

  const submit = useCallback(async () => {
    if (!uploadedFile) {
      toast.error('Please upload a file first')
      return null
    }
    if (!selectedModel) {
      toast.error('Please select a transcription model')
      return null
    }
    if (outputFormats.length === 0) {
      toast.error('Please select at least one output format')
      return null
    }

    const request: TranscriptionRequest = {
      file_id: uploadedFile.file_id,
      model: selectedModel,
      output_formats: outputFormats,
    }

    setIsSubmitting(true)
    try {
      const response = await createTranscription(request)
      addJob({
        task_id: response.task_id,
        filename: uploadedFile.filename,
        status: response.status,
        progress: response.progress,
        model: selectedModel,
        output_formats: outputFormats,
        created_at: new Date().toISOString(),
      })
      toast.success('Transcription job started')
      resetDashboard()
      return response
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to start transcription'
      toast.error(message)
      return null
    } finally {
      setIsSubmitting(false)
    }
  }, [uploadedFile, selectedModel, outputFormats, addJob, resetDashboard])

  return { submit, isSubmitting }
}
