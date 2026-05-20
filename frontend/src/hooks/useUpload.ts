import { useState, useCallback } from 'react'
import { toast } from 'sonner'
import { uploadFile as uploadFileApi } from '@/services/api'
import { useDashboardStore } from '@/store/jobStore'

const MAX_FILE_SIZE = 500 * 1024 * 1024
const ALLOWED_EXTENSIONS = new Set(['.wav', '.mp3', '.m4a', '.flac', '.ogg', '.aac', '.wma'])

export function useUpload() {
  const [isUploading, setIsUploading] = useState(false)
  const setUploadedFile = useDashboardStore((s) => s.setUploadedFile)

  const validateFile = useCallback((file: File): string | null => {
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    if (!ALLOWED_EXTENSIONS.has(ext)) {
      return `Unsupported format: ${ext}. Allowed: ${[...ALLOWED_EXTENSIONS].join(', ')}`
    }
    if (file.size > MAX_FILE_SIZE) {
      return `File too large: ${(file.size / 1024 / 1024).toFixed(1)}MB (max: ${MAX_FILE_SIZE / 1024 / 1024}MB)`
    }
    return null
  }, [])

  const upload = useCallback(
    async (file: File) => {
      const error = validateFile(file)
      if (error) {
        toast.error(error)
        return null
      }

      setIsUploading(true)
      try {
        const response = await uploadFileApi(file)
        setUploadedFile({
          file_id: response.file_id,
          filename: response.filename,
          file_size_bytes: response.file_size_bytes,
          duration_seconds: response.duration_seconds,
        })
        toast.success('File uploaded successfully')
        return response
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Upload failed'
        toast.error(message)
        return null
      } finally {
        setIsUploading(false)
      }
    },
    [validateFile, setUploadedFile]
  )

  return { upload, isUploading, validateFile }
}
