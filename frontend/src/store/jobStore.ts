import { create } from 'zustand'
import { type JobSummary, type OutputFormat, type TranscriptionModel } from '@/types'

interface DashboardState {
  uploadedFile: {
    file_id: string
    filename: string
    file_size_bytes: number
    duration_seconds: number | null
  } | null
  selectedModel: TranscriptionModel | null
  outputFormats: OutputFormat[]
  setUploadedFile: (file: DashboardState['uploadedFile']) => void
  setSelectedModel: (model: TranscriptionModel | null) => void
  toggleOutputFormat: (format: OutputFormat) => void
  setOutputFormats: (formats: OutputFormat[]) => void
  resetDashboard: () => void
}

export const useDashboardStore = create<DashboardState>((set) => ({
  uploadedFile: null,
  selectedModel: null,
  outputFormats: ['txt', 'srt', 'vtt', 'json'],
  setUploadedFile: (file) => set({ uploadedFile: file }),
  setSelectedModel: (model) => set({ selectedModel: model }),
  toggleOutputFormat: (format) =>
    set((state) => {
      const exists = state.outputFormats.includes(format)
      const next = exists
        ? state.outputFormats.filter((f) => f !== format)
        : [...state.outputFormats, format]
      return { outputFormats: next }
    }),
  setOutputFormats: (formats) => set({ outputFormats: formats }),
  resetDashboard: () =>
    set({
      uploadedFile: null,
      selectedModel: null,
      outputFormats: ['txt', 'srt', 'vtt', 'json'],
    }),
}))

interface JobStore {
  jobs: JobSummary[]
  activeJobId: string | null
  isLoadingList: boolean
  setJobs: (jobs: JobSummary[]) => void
  addJob: (job: JobSummary) => void
  updateJob: (taskId: string, patch: Partial<JobSummary>) => void
  setActiveJob: (taskId: string | null) => void
  setLoadingList: (loading: boolean) => void
}

export const useJobStore = create<JobStore>((set) => ({
  jobs: [],
  activeJobId: null,
  isLoadingList: false,
  setJobs: (jobs) => set({ jobs }),
  addJob: (job) =>
    set((state) => ({
      jobs: [job, ...state.jobs],
      activeJobId: job.task_id,
    })),
  updateJob: (taskId, patch) =>
    set((state) => ({
      jobs: state.jobs.map((j) => (j.task_id === taskId ? { ...j, ...patch } : j)),
    })),
  setActiveJob: (taskId) => set({ activeJobId: taskId }),
  setLoadingList: (loading) => set({ isLoadingList: loading }),
}))
