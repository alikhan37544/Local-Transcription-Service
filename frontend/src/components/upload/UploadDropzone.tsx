import React, { useCallback, useState } from 'react'
import { Upload, X, Check } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useUpload } from '@/hooks/useUpload'
import { useDashboardStore } from '@/store/jobStore'
import { Button } from '@/components/ui/button'

export function UploadDropzone() {
  const { upload, isUploading } = useUpload()
  const uploadedFile = useDashboardStore((s) => s.uploadedFile)
  const setUploadedFile = useDashboardStore((s) => s.setUploadedFile)
  const [isDragging, setIsDragging] = useState(false)

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setIsDragging(false)
      const file = e.dataTransfer.files[0]
      if (file) upload(file)
    },
    [upload]
  )

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (file) upload(file)
      e.target.value = ''
    },
    [upload]
  )

  const clearFile = useCallback(() => {
    setUploadedFile(null)
  }, [setUploadedFile])

  if (uploadedFile) {
    return (
      <div className="flex items-center justify-between rounded-lg border bg-card p-4 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
            <Check className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-medium">{uploadedFile.filename}</p>
            <p className="text-xs text-muted-foreground">
              {(uploadedFile.file_size_bytes / 1024 / 1024).toFixed(2)} MB
              {uploadedFile.duration_seconds ? ` · ${uploadedFile.duration_seconds.toFixed(1)}s` : ''}
            </p>
          </div>
        </div>
        <Button variant="ghost" size="icon" onClick={clearFile}>
          <X className="h-4 w-4" />
        </Button>
      </div>
    )
  }

  return (
    <div
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={cn(
        'flex flex-col items-center justify-center rounded-lg border-2 border-dashed p-10 transition-colors',
        isDragging
          ? 'border-primary bg-primary/5'
          : 'border-border bg-card hover:border-muted-foreground/50 hover:bg-accent/50'
      )}
    >
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-secondary">
        <Upload className="h-8 w-8 text-muted-foreground" />
      </div>
      <p className="mt-4 text-sm font-medium">
        {isDragging ? 'Drop your file here' : 'Drag & drop an audio/video file'}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">
        Supports WAV, MP3, M4A, FLAC, OGG, AAC, WMA (max 500MB)
      </p>
      <label className="mt-4">
        <input type="file" className="sr-only" accept=".wav,.mp3,.m4a,.flac,.ogg,.aac,.wma" onChange={handleFileInput} />
        <Button variant="outline" size="sm" disabled={isUploading} asChild>
          <span>{isUploading ? 'Uploading…' : 'Browse files'}</span>
        </Button>
      </label>
    </div>
  )
}
