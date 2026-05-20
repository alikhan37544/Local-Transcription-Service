export type TranscriptionModel =
  | 'canary-qwen-2.5b'
  | 'oriserve-hinglish-prime'
  | 'indic-conformer-600m'
  | 'whisper-large-v3-turbo'

export type OutputFormat = 'srt' | 'vtt' | 'json' | 'txt'

export type TaskStatus =
  | 'pending'
  | 'queued'
  | 'processing'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'recovering'

export interface UploadResponse {
  file_id: string
  filename: string
  file_size_bytes: number
  audio_format: string
  duration_seconds: number | null
  upload_url: string
}

export interface TranscriptionRequest {
  file_id: string
  model: TranscriptionModel
  language?: string
  task_type?: string
  word_timestamps?: boolean
  temperature?: number
  priority?: string
  output_formats: OutputFormat[]
}

export interface TranscriptionResponse {
  task_id: string
  status: TaskStatus
  progress: number
  result_url?: string
  error_message?: string
}

export interface TaskStatusResponse {
  task_id: string
  status: TaskStatus
  progress: number
  worker_id?: string
  attempts: number
  error_message?: string
  created_at: string
  started_at?: string
  completed_at?: string
}

export interface TranscriptionResult {
  task_id: string
  text: string
  segments: Segment[]
  language: string
  duration: number
  word_timestamps?: WordTimestamp[]
}

export interface Segment {
  id: number
  start: number
  end: number
  text: string
  words?: WordTimestamp[]
}

export interface WordTimestamp {
  word: string
  start: number
  end: number
  probability: number
}

export interface TaskListResponse {
  tasks: TaskStatusResponse[]
  total: number
}

export interface JobSummary {
  task_id: string
  filename: string
  status: TaskStatus
  progress: number
  model: TranscriptionModel
  output_formats: OutputFormat[]
  error_message?: string
  created_at: string
  completed_at?: string
}

export interface ModelInfo {
  id: TranscriptionModel
  name: string
  params: string
  pros: string[]
  cons: string[]
  resourceLevel: 'light' | 'moderate' | 'heavy'
  bestFor: string[]
}

export interface WorkerStatus {
  worker_id: string
  status: string
  current_task_id?: string
  gpu_memory_used_mb: number
  gpu_memory_total_mb: number
  tasks_completed: number
  tasks_failed: number
  last_heartbeat: string
  crash_count: number
}
