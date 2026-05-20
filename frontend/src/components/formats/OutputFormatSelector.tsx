import { Checkbox } from '@/components/ui/checkbox'
import { useDashboardStore } from '@/store/jobStore'
import type { OutputFormat } from '@/types'

const FORMATS: { value: OutputFormat; label: string; description: string }[] = [
  { value: 'txt', label: 'Plain Text', description: 'Clean transcript without timestamps' },
  { value: 'srt', label: 'SRT', description: 'SubRip subtitle format for video players' },
  { value: 'vtt', label: 'VTT', description: 'WebVTT format for web-based captions' },
  { value: 'json', label: 'JSON', description: 'Full structured output with segments and metadata' },
]

export function OutputFormatSelector() {
  const outputFormats = useDashboardStore((s) => s.outputFormats)
  const toggleOutputFormat = useDashboardStore((s) => s.toggleOutputFormat)

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {FORMATS.map((fmt) => {
        const checked = outputFormats.includes(fmt.value)
        return (
          <div
            key={fmt.value}
            className={`flex items-start gap-3 rounded-lg border p-4 transition-colors ${
              checked ? 'border-primary bg-primary/5' : 'border-border bg-card'
            }`}
          >
            <Checkbox
              checked={checked}
              onChange={() => toggleOutputFormat(fmt.value)}
              label={fmt.label}
            />
            <div className="-mt-0.5">
              <p className="text-sm font-medium">{fmt.label}</p>
              <p className="text-xs text-muted-foreground">{fmt.description}</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}
