import {
  type UploadResponse,
  type TranscriptionRequest,
  type TranscriptionResponse,
  type TaskStatusResponse,
  type TranscriptionResult,
  type TaskListResponse,
} from '@/types'

const API_BASE = '' // relative paths; Nginx or Vite proxy handles upstream

async function fetchJson<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: 'application/json',
      ...(options?.body ? { 'Content-Type': 'application/json' } : {}),
    },
    ...options,
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new ApiError(res.status, body.detail || res.statusText)
  }

  return res.json() as Promise<T>
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const res = await fetch(`${API_BASE}/api/v1/uploads/`, {
    method: 'POST',
    body: formData,
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new ApiError(res.status, body.detail || res.statusText)
  }

  return res.json()
}

export async function createTranscription(
  request: TranscriptionRequest
): Promise<TranscriptionResponse> {
  return fetchJson<TranscriptionResponse>('/api/v1/transcriptions/', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export async function getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
  return fetchJson<TaskStatusResponse>(`/api/v1/transcriptions/${taskId}`)
}

export async function getTaskResult(taskId: string): Promise<TranscriptionResult> {
  return fetchJson<TranscriptionResult>(`/api/v1/transcriptions/${taskId}/result`)
}

export async function cancelTask(taskId: string): Promise<{ task_id: string; status: string }> {
  return fetchJson<{ task_id: string; status: string }>(`/api/v1/transcriptions/${taskId}`, {
    method: 'DELETE',
  })
}

export async function listTasks(
  limit = 50,
  offset = 0,
  status?: string
): Promise<TaskListResponse> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (status) params.append('status', status)
  return fetchJson<TaskListResponse>(`/api/v1/transcriptions/?${params.toString()}`)
}
