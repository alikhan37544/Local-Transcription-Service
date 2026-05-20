import os
import gc
import json
import time
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List, Type

import torch

logger = logging.getLogger(__name__)


def _get_audio_duration(audio_path: str) -> float:
    backends = []
    try:
        import librosa
        backends.append(lambda: float(librosa.get_duration(path=audio_path)))
    except ImportError:
        pass
    try:
        import soundfile as sf
        backends.append(lambda: float(sf.info(audio_path).duration))
    except ImportError:
        pass
    try:
        import torchaudio
        backends.append(
            lambda: float(torchaudio.info(audio_path).num_frames)
            / float(torchaudio.info(audio_path).sample_rate)
        )
    except ImportError:
        pass
    for backend in backends:
        try:
            return backend()
        except Exception:
            continue
    return 0.0


# ============================================================================
# OutputFormatter
# ============================================================================

class OutputFormatter:
    SUPPORTED_FORMATS = ("json", "txt", "srt", "vtt")

    @staticmethod
    def format_timestamp(seconds: float, vtt: bool = False) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int(round((seconds - int(seconds)) * 1000))
        if millis >= 1000:
            millis = 999
        separator = "." if vtt else ","
        return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"

    @staticmethod
    def to_srt(segments: List[dict]) -> str:
        entries = []
        for i, seg in enumerate(segments, 1):
            start = OutputFormatter.format_timestamp(seg["start"])
            end = OutputFormatter.format_timestamp(seg["end"])
            text = seg["text"].strip()
            entries.append(f"{i}\n{start} --> {end}\n{text}\n")
        return "\n".join(entries)

    @staticmethod
    def to_vtt(segments: List[dict]) -> str:
        body_entries = []
        for seg in segments:
            start = OutputFormatter.format_timestamp(seg["start"], vtt=True)
            end = OutputFormatter.format_timestamp(seg["end"], vtt=True)
            text = seg["text"].strip()
            body_entries.append(f"{start} --> {end}\n{text}")
        body = "\n\n".join(body_entries)
        return f"WEBVTT\n\n{body}\n"

    @staticmethod
    def save(
        task_id: str,
        result: dict,
        formats: List[str],
        output_dir: str = "/data/results",
    ) -> Dict[str, str]:
        task_dir = os.path.join(output_dir, task_id)
        os.makedirs(task_dir, exist_ok=True)

        saved: Dict[str, str] = {}

        if "json" in formats:
            path = os.path.join(task_dir, f"{task_id}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            saved["json"] = path

        if "txt" in formats:
            path = os.path.join(task_dir, f"{task_id}.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(result.get("text", ""))
            saved["txt"] = path

        segments = result.get("segments", [])
        if not segments and result.get("text"):
            segments = [{
                "id": 0,
                "start": 0.0,
                "end": result.get("duration", 0.0),
                "text": result["text"],
            }]

        if "srt" in formats:
            path = os.path.join(task_dir, f"{task_id}.srt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(OutputFormatter.to_srt(segments))
            saved["srt"] = path

        if "vtt" in formats:
            path = os.path.join(task_dir, f"{task_id}.vtt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(OutputFormatter.to_vtt(segments))
            saved["vtt"] = path

        return saved


# ============================================================================
# ModelLoader — Abstract Base
# ============================================================================

class ModelLoader(ABC):
    def __init__(self, model_id: str, device: str = "cuda", cache_dir: str = "/models"):
        self.model_id = model_id
        self.device = device
        self.cache_dir = cache_dir
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @abstractmethod
    def load(self):
        ...

    @abstractmethod
    def unload(self):
        ...

    @abstractmethod
    def transcribe(self, audio_path: str, **kwargs) -> dict:
        ...

    @staticmethod
    def _standardize(
        text: str,
        segments: list,
        language: str = "unknown",
        language_probability: float = 0.0,
        duration: float = 0.0,
        processing_time_sec: float = 0.0,
        model: str = "",
        word_timestamps: bool = False,
    ) -> dict:
        return {
            "text": text.strip(),
            "segments": segments,
            "language": language,
            "language_probability": round(language_probability, 3),
            "duration": round(duration, 3),
            "duration_after_vad": round(duration, 3),
            "processing_time_sec": round(processing_time_sec, 2),
            "model": model,
            "word_timestamps": word_timestamps,
        }


# ============================================================================
# Whisper — faster-whisper
# ============================================================================

class WhisperFasterWhisperLoader(ModelLoader):
    def load(self):
        if self._loaded:
            return

        from faster_whisper import WhisperModel

        logger.info("loading_faster_whisper", model=self.model_id, device=self.device)

        self._model = WhisperModel(
            self.model_id,
            device=self.device,
            compute_type="int8",
            download_root=self.cache_dir,
            cpu_threads=4,
            num_workers=2,
        )
        self._loaded = True
        logger.info("faster_whisper_loaded")

    def unload(self):
        if hasattr(self, "_model") and self._model is not None:
            del self._model
            self._model = None
        self._loaded = False
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
        logger.info("faster_whisper_unloaded")

    def transcribe(self, audio_path: str, **kwargs) -> dict:
        if not self._loaded or not hasattr(self, "_model"):
            raise RuntimeError("faster-whisper model not loaded; call load() first")

        start = time.time()

        language_in = kwargs.get("language", "auto")
        language_code = None if language_in == "auto" else language_in

        segments_result, info = self._model.transcribe(
            audio_path,
            language=language_code,
            task=kwargs.get("task_type", "transcribe"),
            beam_size=5,
            best_of=5,
            patience=1.0,
            temperature=kwargs.get("temperature", 0.0),
            compression_ratio_threshold=2.4,
            log_prob_threshold=-1.0,
            no_speech_threshold=0.6,
            condition_on_previous_text=True,
            word_timestamps=kwargs.get("word_timestamps", False),
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 500,
                "max_speech_duration_s": 30,
            },
        )

        segments = []
        full_text = []
        want_words = kwargs.get("word_timestamps", False)

        for seg in segments_result:
            seg_dict = {
                "id": seg.id,
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "text": seg.text.strip(),
                "words": [
                    {
                        "word": w.word,
                        "start": round(w.start, 3),
                        "end": round(w.end, 3),
                        "probability": round(w.probability, 3),
                    }
                    for w in (seg.words or [])
                ]
                if want_words
                else [],
            }
            segments.append(seg_dict)
            full_text.append(seg.text.strip())

        elapsed = time.time() - start

        return self._standardize(
            text=" ".join(full_text),
            segments=segments,
            language=info.language,
            language_probability=info.language_probability,
            duration=info.duration,
            processing_time_sec=elapsed,
            model=self.model_id,
            word_timestamps=want_words,
        )


# ============================================================================
# Canary Qwen — NeMo ASR
# ============================================================================

class CanaryQwenLoader(ModelLoader):
    def load(self):
        if self._loaded:
            return

        try:
            import nemo.collections.asr as nemo_asr
        except ImportError:
            raise RuntimeError(
                "nemo_toolkit[asr] is required for canary-qwen-2.5b. "
                "Install with: pip install nemo_toolkit[asr]"
            )

        logger.info("loading_canary_qwen", model=self.model_id)

        self._model = nemo_asr.models.ASRModel.from_pretrained(self.model_id)
        self._model = self._model.cuda()
        self._model.eval()
        self._loaded = True
        logger.info("canary_qwen_loaded")

    def unload(self):
        if hasattr(self, "_model") and self._model is not None:
            try:
                self._model.cpu()
            except Exception:
                pass
            del self._model
            self._model = None
        self._loaded = False
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
        logger.info("canary_qwen_unloaded")

    def transcribe(self, audio_path: str, **kwargs) -> dict:
        if not self._loaded or not hasattr(self, "_model"):
            raise RuntimeError("Canary Qwen model not loaded; call load() first")

        start = time.time()

        results = self._model.transcribe(
            audio=[audio_path],
            batch_size=1,
            verbose=False,
        )

        elapsed = time.time() - start
        duration = _get_audio_duration(audio_path)

        text, segments = self._parse_neMo_output(results)

        return self._standardize(
            text=text,
            segments=segments,
            language="en",
            duration=duration,
            processing_time_sec=elapsed,
            model=self.model_id,
        )

    @staticmethod
    def _parse_neMo_output(results) -> tuple:
        if not results:
            return "", []

        if isinstance(results, list):
            result = results[0]
        else:
            result = results

        if isinstance(result, str):
            return result, []

        if hasattr(result, "text"):
            text = result.text
            segments = []
            if hasattr(result, "segments"):
                for i, s in enumerate(result.segments):
                    seg_start = getattr(s, "start", 0.0)
                    seg_end = getattr(s, "end", 0.0)
                    seg_text = getattr(s, "text", "")
                    if isinstance(seg_text, str):
                        seg_text = seg_text.strip()
                    else:
                        seg_text = str(seg_text)
                    segments.append({
                        "id": i,
                        "start": round(float(seg_start), 3),
                        "end": round(float(seg_end), 3),
                        "text": seg_text,
                        "words": [],
                    })
            return text, segments

        if isinstance(result, dict):
            text = result.get("text", "")
            segments = result.get("segments", [])
            return text, segments

        return str(result), []


# ============================================================================
# Oriserve Hinglish — HuggingFace Transformers pipeline
# ============================================================================

class OriserveHinglishLoader(ModelLoader):
    def load(self):
        if self._loaded:
            return

        from transformers import pipeline

        logger.info("loading_oriserve_hinglish", model=self.model_id)

        self._pipe = pipeline(
            "automatic-speech-recognition",
            model=self.model_id,
            device=0 if self.device == "cuda" else -1,
            torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            model_kwargs={"cache_dir": self.cache_dir},
        )
        self._loaded = True
        logger.info("oriserve_hinglish_loaded")

    def unload(self):
        if hasattr(self, "_pipe") and self._pipe is not None:
            try:
                if hasattr(self._pipe, "model") and self._pipe.model is not None:
                    self._pipe.model.cpu()
                    del self._pipe.model
            except Exception:
                pass
            del self._pipe
            self._pipe = None
        self._loaded = False
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
        logger.info("oriserve_hinglish_unloaded")

    def transcribe(self, audio_path: str, **kwargs) -> dict:
        if not self._loaded or not hasattr(self, "_pipe"):
            raise RuntimeError("Oriserve Hinglish model not loaded; call load() first")

        start = time.time()
        want_timestamps = kwargs.get("word_timestamps", False)

        generate_kwargs = {
            "task": kwargs.get("task_type", "transcribe"),
        }
        language_in = kwargs.get("language", "auto")
        if language_in != "auto":
            generate_kwargs["language"] = language_in

        result = self._pipe(
            audio_path,
            return_timestamps=want_timestamps,
            generate_kwargs=generate_kwargs,
        )

        elapsed = time.time() - start
        duration = _get_audio_duration(audio_path)

        if isinstance(result, dict):
            text = result.get("text", "")
            chunks = result.get("chunks", [])
        else:
            text = str(result)
            chunks = []

        segments = []
        if chunks:
            for i, chunk in enumerate(chunks):
                ts = chunk.get("timestamp", (0.0, 0.0))
                if ts is None:
                    ts = (0.0, 0.0)
                start_t = float(ts[0]) if len(ts) > 0 else 0.0
                end_t = float(ts[1]) if len(ts) > 1 else start_t
                segments.append({
                    "id": i,
                    "start": round(start_t, 3),
                    "end": round(end_t, 3),
                    "text": chunk.get("text", "").strip(),
                    "words": [],
                })

        return self._standardize(
            text=text,
            segments=segments,
            language=language_in if language_in != "auto" else "unknown",
            duration=duration,
            processing_time_sec=elapsed,
            model=self.model_id,
            word_timestamps=want_timestamps,
        )


# ============================================================================
# IndicConformer — NeMo EncDecCTCModel  (CPU only)
# ============================================================================

class IndicConformerLoader(ModelLoader):
    def __init__(self, model_id: str, device: str = "cpu", cache_dir: str = "/models"):
        super().__init__(model_id, "cpu", cache_dir)

    def load(self):
        if self._loaded:
            return

        try:
            import nemo.collections.asr as nemo_asr
        except ImportError:
            raise RuntimeError(
                "nemo_toolkit[asr] is required for indic-conformer-600m. "
                "Install with: pip install nemo_toolkit[asr]"
            )

        logger.info("loading_indic_conformer_cpu", model=self.model_id)

        saved_cuda_visible = os.environ.get("CUDA_VISIBLE_DEVICES", "0")
        os.environ["CUDA_VISIBLE_DEVICES"] = ""

        try:
            self._model = nemo_asr.models.EncDecCTCModel.from_pretrained(
                self.model_id,
                map_location="cpu",
            )
            self._model = self._model.cpu()
            self._model.eval()
        finally:
            os.environ["CUDA_VISIBLE_DEVICES"] = saved_cuda_visible

        self._loaded = True
        logger.info("indic_conformer_cpu_loaded")

    def unload(self):
        if hasattr(self, "_model") and self._model is not None:
            del self._model
            self._model = None
        self._loaded = False
        gc.collect()
        logger.info("indic_conformer_cpu_unloaded")

    def transcribe(self, audio_path: str, **kwargs) -> dict:
        if not self._loaded or not hasattr(self, "_model"):
            raise RuntimeError("IndicConformer model not loaded; call load() first")

        start = time.time()

        results = self._model.transcribe(
            [audio_path],
            batch_size=1,
            verbose=False,
        )

        elapsed = time.time() - start
        duration = _get_audio_duration(audio_path)

        if isinstance(results, list) and len(results) > 0:
            text = results[0] if isinstance(results[0], str) else str(results[0])
        else:
            text = str(results)

        return self._standardize(
            text=text,
            segments=[],
            language="hi",
            duration=duration,
            processing_time_sec=elapsed,
            model=self.model_id,
        )


# ============================================================================
# TranscriptionEngine — Orchestrator
# ============================================================================

class TranscriptionEngine:
    LOADER_REGISTRY: Dict[str, Type[ModelLoader]] = {
        "whisper-large-v3-turbo": WhisperFasterWhisperLoader,
        "canary-qwen-2.5b": CanaryQwenLoader,
        "oriserve-hinglish-prime": OriserveHinglishLoader,
        "indic-conformer-600m": IndicConformerLoader,
    }

    GPU_MODELS = frozenset({
        "whisper-large-v3-turbo",
        "canary-qwen-2.5b",
        "oriserve-hinglish-prime",
    })

    CPU_MODELS = frozenset({
        "indic-conformer-600m",
    })

    def __init__(self, model_ids: Dict[str, str], cache_dir: str = "/models"):
        self.model_ids = model_ids
        self.cache_dir = cache_dir
        self.loaders: Dict[str, ModelLoader] = {}
        self.current_model: Optional[str] = None

    def _model_id_for(self, model_name: str) -> str:
        return self.model_ids.get(model_name, model_name)

    @staticmethod
    def _is_gpu_model(model_name: str) -> bool:
        return model_name in TranscriptionEngine.GPU_MODELS

    def _ensure_loader(self, model_name: str) -> ModelLoader:
        if model_name not in self.loaders:
            loader_cls = self.LOADER_REGISTRY.get(model_name)
            if loader_cls is None:
                raise ValueError(f"Unknown model: {model_name}")

            model_id = self._model_id_for(model_name)
            device = "cuda" if self._is_gpu_model(model_name) else "cpu"
            self.loaders[model_name] = loader_cls(model_id, device, self.cache_dir)
        return self.loaders[model_name]

    def _unload_current(self):
        if self.current_model is not None and self.current_model in self.loaders:
            loader = self.loaders[self.current_model]
            if loader.is_loaded:
                logger.info("switching_model", from_model=self.current_model)
                loader.unload()
        self.current_model = None

    def load_for_task(self, model_name: str):
        loader = self._ensure_loader(model_name)

        if loader.is_loaded and self.current_model == model_name:
            return

        self._unload_current()

        if self._is_gpu_model(model_name):
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.synchronize()

        loader.load()
        self.current_model = model_name
        logger.info("model_switched", to=model_name)

    def transcribe(self, audio_path: str, model_name: str, **kwargs) -> dict:
        self.load_for_task(model_name)
        loader = self.loaders[model_name]
        return loader.transcribe(audio_path, **kwargs)

    def shutdown(self):
        logger.info("engine_shutdown")
        for name, loader in list(self.loaders.items()):
            if loader.is_loaded:
                logger.info("unloading_model", model=name)
                loader.unload()
        self.loaders.clear()
        self.current_model = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
        logger.info("engine_shutdown_complete")
