import { useState } from 'react'
import { Save, RotateCcw } from 'lucide-react'

export function SettingsPage() {
  const [settings, setSettings] = useState({
    model: 'openai/whisper-large-v3-turbo',
    defaultLanguage: 'auto',
    wordTimestamps: false,
    temperature: 0.0,
    batchSize: 4,
    vramReserve: 2048,
  })

  const handleSave = () => {
    localStorage.setItem('transcription-settings', JSON.stringify(settings))
    alert('Settings saved')
  }

  const handleReset = () => {
    setSettings({
      model: 'openai/whisper-large-v3-turbo',
      defaultLanguage: 'auto',
      wordTimestamps: false,
      temperature: 0.0,
      batchSize: 4,
      vramReserve: 2048,
    })
  }

  return (
    <div className="max-w-2xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white">Settings</h1>
        <p className="text-slate-400 mt-1">Configure transcription defaults</p>
      </div>

      <div className="card space-y-6">
        <h2 className="text-lg font-semibold text-white">Transcription</h2>

        <div>
          <label className="block text-sm text-slate-400 mb-1">Default Model</label>
          <select
            className="input"
            value={settings.model}
            onChange={(e) => setSettings({ ...settings, model: e.target.value })}
          >
            <option value="openai/whisper-large-v3-turbo">Whisper Large V3 Turbo</option>
            <option value="openai/whisper-large-v3">Whisper Large V3</option>
            <option value="openai/whisper-medium">Whisper Medium</option>
          </select>
        </div>

        <div>
          <label className="block text-sm text-slate-400 mb-1">Default Language</label>
          <select
            className="input"
            value={settings.defaultLanguage}
            onChange={(e) => setSettings({ ...settings, defaultLanguage: e.target.value })}
          >
            <option value="auto">Auto-detect</option>
            <option value="en">English</option>
            <option value="es">Spanish</option>
            <option value="fr">French</option>
            <option value="de">German</option>
            <option value="zh">Chinese</option>
          </select>
        </div>

        <div>
          <label className="block text-sm text-slate-400 mb-1">Temperature: {settings.temperature}</label>
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            value={settings.temperature}
            onChange={(e) => setSettings({ ...settings, temperature: parseFloat(e.target.value) })}
            className="w-full"
          />
        </div>

        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={settings.wordTimestamps}
            onChange={(e) => setSettings({ ...settings, wordTimestamps: e.target.checked })}
            className="w-4 h-4 rounded border-slate-600 bg-slate-800 text-primary-600"
          />
          <span className="text-sm text-slate-300">Word-level timestamps</span>
        </label>
      </div>

      <div className="card space-y-6">
        <h2 className="text-lg font-semibold text-white">Performance</h2>

        <div>
          <label className="block text-sm text-slate-400 mb-1">Batch Size</label>
          <input
            type="number"
            className="input"
            min="1"
            max="16"
            value={settings.batchSize}
            onChange={(e) => setSettings({ ...settings, batchSize: parseInt(e.target.value) })}
          />
        </div>

        <div>
          <label className="block text-sm text-slate-400 mb-1">VRAM Reserve (MB)</label>
          <input
            type="number"
            className="input"
            min="512"
            max="8192"
            step="512"
            value={settings.vramReserve}
            onChange={(e) => setSettings({ ...settings, vramReserve: parseInt(e.target.value) })}
          />
          <p className="text-xs text-slate-500 mt-1">Reserve VRAM to prevent OOM errors</p>
        </div>
      </div>

      <div className="flex gap-4">
        <button className="btn-primary flex items-center gap-2" onClick={handleSave}>
          <Save className="w-4 h-4" />
          Save Settings
        </button>
        <button className="btn-secondary flex items-center gap-2" onClick={handleReset}>
          <RotateCcw className="w-4 h-4" />
          Reset
        </button>
      </div>
    </div>
  )
}
