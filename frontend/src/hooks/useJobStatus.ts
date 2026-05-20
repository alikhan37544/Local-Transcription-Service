import { useEffect, useRef, useState, useCallback } from 'react'
import { getTaskStatus } from '@/services/api'
import { useJobStore } from '@/store/jobStore'
import type { TaskStatus } from '@/types'

interface JobStatusState {
  status: TaskStatus
  progress: number
  errorMessage?: string
  isLoading: boolean
  isCompleted: boolean
  isFailed: boolean
}

const POLL_INTERVAL_MS = 2000

export function useJobStatus(taskId: string | null) {
  const [state, setState] = useState<JobStatusState>({
    status: 'pending',
    progress: 0,
    isLoading: !!taskId,
    isCompleted: false,
    isFailed: false,
  })

  const updateJob = useJobStore((s) => s.updateJob)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const abortRef = useRef(false)

  const clearTimer = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current)
      timerRef.current = null
    }
  }, [])

  const poll = useCallback(async () => {
    if (!taskId || abortRef.current) return

    try {
      const data = await getTaskStatus(taskId)
      const isCompleted = data.status === 'completed'
      const isFailed = data.status === 'failed' || data.status === 'cancelled'

      setState({
        status: data.status,
        progress: data.progress,
        errorMessage: data.error_message,
        isLoading: !isCompleted && !isFailed,
        isCompleted,
        isFailed,
      })

      updateJob(taskId, {
        status: data.status,
        progress: data.progress,
        error_message: data.error_message,
        completed_at: data.completed_at,
      })

      if (isCompleted || isFailed) {
        clearTimer()
      }
    } catch {
      // Network errors are retried silently; toast on repeated failures could be added here
    }
  }, [taskId, updateJob, clearTimer])

  useEffect(() => {
    abortRef.current = false

    if (!taskId) {
      setState({
        status: 'pending',
        progress: 0,
        isLoading: false,
        isCompleted: false,
        isFailed: false,
      })
      return
    }

    setState((s) => ({ ...s, isLoading: true }))
    poll()
    timerRef.current = setInterval(poll, POLL_INTERVAL_MS)

    return () => {
      abortRef.current = true
      clearTimer()
    }
  }, [taskId, poll, clearTimer])

  return state
}
