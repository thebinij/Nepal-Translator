"""English-to-regional-languages evaluation API."""
import io
import logging
import os
import wave
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field, field_validator, model_validator

MODEL_ID = "facebook/nllb-200-distilled-600M"
INDIC_MODEL_ID = "ai4bharat/indictrans2-en-indic-dist-200M"
# The checkpoint ships its own Python code, so pin the exact commit that runs.
INDIC_REVISION = "2cfd0a20057756d756bf3e53528f492afc52f91a"
SOURCE_CODE = "eng_Latn"
ENGLISH = {"name": "English", "native": "English", "code": "en"}
LANGUAGES = {
    "npi_Deva": {"name": "Nepali", "native": "नेपाली", "code": "ne"},
    "mai_Deva": {"name": "Maithili", "native": "मैथिली", "code": "mai"},
    "bho_Deva": {"name": "Bhojpuri", "native": "भोजपुरी", "code": "bho"},
    "awa_Deva": {"name": "Awadhi", "native": "अवधी", "code": "awa"},
}
INDIC_LANGUAGES = {
    "npi_Deva": LANGUAGES["npi_Deva"],
    "mai_Deva": LANGUAGES["mai_Deva"],
}
MODELS = {
    "nllb": {
        "name": "NLLB-200 Distilled 600M", "model": MODEL_ID,
        "license": "CC BY-NC 4.0", "license_url": "https://creativecommons.org/licenses/by-nc/4.0/",
        "commercial_use": False, "languages": LANGUAGES,
    },
    "indictrans2": {
        "name": "IndicTrans2 Distilled 200M", "model": INDIC_MODEL_ID,
        "license": "MIT", "license_url": f"https://huggingface.co/{INDIC_MODEL_ID}/blob/{INDIC_REVISION}/LICENSE",
        "commercial_use": True, "languages": INDIC_LANGUAGES,
    },
}
ModelKey = Literal[tuple(MODELS)]
Target = Literal[tuple({**LANGUAGES, **INDIC_LANGUAGES})]
VOICE_REPO = "rhasspy/piper-voices"
VOICE_REVISION = "6f75de497640247e030d7607ac2a5fe335b6f8e9"
# Piper voices. Check a new voice's dataset license before adding it.
VOICES = {
    "en": "en/en_US/ljspeech/medium/en_US-ljspeech-medium",  # public domain
    "ne": "ne/ne_NP/google/medium/ne_NP-google-medium",  # CC BY-SA 4.0
}
# Piper has no Maithili voice. This one is CC BY 4.0, gated, and ships its own code, so pin it.
MAITHILI_REPO = "ai4bharat/vits_rasa_13"
MAITHILI_REVISION = "00b1590501b55708d5d66be51bae336b51bce1d2"
# SYSPIN VITS, MIT. Its character set has no digits, so numbers are not spoken.
BHOJPURI_REPO = "SYSPIN/vits_Bhojpuri_Female"
BHOJPURI_REVISION = "515673623a546c4c43175a33fbecbb022ca127db"
SPEECH_LANGUAGES = (*VOICES, "mai", "bho")
log = logging.getLogger(__name__)

app = FastAPI(
    title="Nepal Language Translation API",
    description="English to regional-language translation. License depends on the chosen model; see /api/status.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


class TranslateRequest(BaseModel):
    source: Literal["eng_Latn"] = Field(
        default="eng_Latn",
        description="English is the only supported source.",
    )
    model: ModelKey = Field(default="nllb", description="Translation model.")
    text: str = Field(
        min_length=1, max_length=1000,
        description="English source text",
        examples=["I am going to school."],
    )
    targets: list[Target] = Field(
        min_length=1, max_length=len({**LANGUAGES, **INDIC_LANGUAGES}),
        description="One or more regional-language targets.",
        examples=[["npi_Deva", "mai_Deva", "bho_Deva", "awa_Deva"]],
    )

    @field_validator("text")
    @classmethod
    def clean_text(cls, text: str) -> str:
        text = text.strip()
        if not text:
            raise ValueError("Enter English text.")
        return text

    @field_validator("targets")
    @classmethod
    def unique_targets(cls, targets: list[Target]) -> list[Target]:
        if len(set(targets)) != len(targets):
            raise ValueError("Select each language only once.")
        return targets

    @model_validator(mode="after")
    def supported_by_model(self):
        unsupported = [t for t in self.targets if t not in MODELS[self.model]["languages"]]
        if unsupported:
            raise ValueError(f"{MODELS[self.model]['name']} does not support: {', '.join(unsupported)}")
        return self


class NLLBEngine:
    """Lazy-loaded sequence-to-sequence checkpoint with serialized inference."""
    def __init__(self, model_id=MODEL_ID, path_env="NLLB_MODEL_PATH",
                 language_codes=None, default_source=SOURCE_CODE):
        self.model_id = model_id
        self.path_env = path_env
        self.language_codes = tuple(language_codes or (SOURCE_CODE, *LANGUAGES))
        self.default_source = default_source
        self._model = None
        self._tokenizer = None
        self._torch = None
        self._device = None
        self._lock = Lock()
        self.state = "not_loaded"

    def _load(self):
        if self._model is not None:
            return
        self.state = "loading"
        try:
            import torch
            requested = os.getenv("TRANSLATOR_DEVICE", "auto")
            device = ("cuda" if torch.cuda.is_available() else "cpu") if requested == "auto" else requested
            if device not in ("cpu", "cuda", "mps"):
                raise ValueError("TRANSLATOR_DEVICE must be auto, cpu, cuda or mps")
            model_path = os.getenv(self.path_env, self.model_id)
            dtype = torch.float16 if device == "cuda" else torch.float32
            tokenizer, model = self._load_checkpoint(model_path, dtype)
            model.to(device).eval()
            self._tokenizer, self._model, self._torch, self._device = tokenizer, model, torch, device
            self.state = "ready"
        except Exception:
            self.state = "error"
            raise

    def _load_checkpoint(self, model_path, dtype):
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_path, src_lang=self.default_source)
        for code in self.language_codes:
            if tokenizer.convert_tokens_to_ids(code) in (None, tokenizer.unk_token_id):
                raise RuntimeError(f"Checkpoint lacks required token: {code}")
        return tokenizer, AutoModelForSeq2SeqLM.from_pretrained(model_path, torch_dtype=dtype)

    def translate(self, text: str, targets: list[str], source: str = SOURCE_CODE) -> list[dict]:
        with self._lock:
            self._load()
            tokenizer, model, torch = self._tokenizer, self._model, self._torch
            # A mutable tokenizer language must be set inside the inference lock.
            tokenizer.src_lang = source
            inputs = tokenizer(text, return_tensors="pt", truncation=False)
            if inputs["input_ids"].shape[1] > 512:
                raise ValueError("Input exceeds 512 model tokens. Shorten the text.")
            inputs = {name: tensor.to(self._device) for name, tensor in inputs.items()}
            results = []
            with torch.inference_mode():
                for target in targets:
                    output = model.generate(
                        **inputs,
                        forced_bos_token_id=tokenizer.convert_tokens_to_ids(target),
                        max_new_tokens=512,
                        num_beams=4, do_sample=False,
                    )
                    translation = tokenizer.batch_decode(output, skip_special_tokens=True)[0].strip()
                    if not translation:
                        raise RuntimeError("The model returned an empty translation.")
                    results.append({"target": target, "text": translation})
            return results


class IndicTransEngine(NLLBEngine):
    """IndicTrans2 needs its own pre- and post-processing around generation."""
    def _load_checkpoint(self, model_path, dtype):
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        options = {"trust_remote_code": True, "revision": INDIC_REVISION}
        return (AutoTokenizer.from_pretrained(model_path, **options),
                AutoModelForSeq2SeqLM.from_pretrained(model_path, torch_dtype=dtype, **options))

    def translate(self, text: str, targets: list[str], source: str = SOURCE_CODE) -> list[dict]:
        with self._lock:
            self._load()
            from IndicTransToolkit.processor import IndicProcessor
            results = []
            for target in targets:
                # The processor queues placeholders; a fresh one cannot leak them after a failure.
                processor = IndicProcessor(inference=True)
                batch = processor.preprocess_batch([text], src_lang=source, tgt_lang=target)
                inputs = self._tokenizer(batch, return_tensors="pt", truncation=False)
                if inputs["input_ids"].shape[1] > 256:
                    raise ValueError("Input exceeds 256 model tokens. Shorten the text.")
                inputs = {name: tensor.to(self._device) for name, tensor in inputs.items()}
                with self._torch.inference_mode():
                    # shortcut: the checkpoint's code cannot read transformers' cache objects, so no KV cache.
                    # Slower on long text; re-enable when the pinned revision supports them.
                    output = self._model.generate(
                        **inputs, max_length=256, num_beams=5, do_sample=False, use_cache=False)
                decoded = self._tokenizer.batch_decode(
                    output, skip_special_tokens=True, clean_up_tokenization_spaces=True)
                translation = processor.postprocess_batch(decoded, lang=target)[0].strip()
                if not translation:
                    raise RuntimeError("The model returned an empty translation.")
                results.append({"target": target, "text": translation})
            return results


engines = {
    "nllb": NLLBEngine(),
    "indictrans2": IndicTransEngine(INDIC_MODEL_ID, "INDICTRANS2_MODEL_PATH"),
}


def translate_english(text: str, targets: list[str], model: str = "nllb") -> list[dict]:
    return [{**item, "model": MODELS[model]["model"]}
            for item in engines[model].translate(text, targets, SOURCE_CODE)]


@app.get("/api/status", tags=["Model"], summary="Get models, licenses and supported languages")
def status():
    models = {
        key: {**{k: v for k, v in info.items() if k != "languages"},
              "state": engines[key].state, "target_languages": info["languages"]}
        for key, info in MODELS.items()
    }
    # Top-level fields describe the default model, for existing API clients.
    return {
        **models["nllb"],
        "mode": "non-commercial evaluation",
        "languages": LANGUAGES,
        "source_languages": {SOURCE_CODE: ENGLISH},
        "max_targets": len(LANGUAGES),
        "speech_languages": SPEECH_LANGUAGES,
        "models": models,
    }


@app.post(
    "/api/translate",
    tags=["Translation"],
    summary="Translate English into selected regional languages",
    description="English is the only source.",
)
def translate(request: TranslateRequest):
    try:
        info = MODELS[request.model]
        return {"source": SOURCE_CODE, "model": info["model"], "license": info["license"],
                "translations": translate_english(request.text, request.targets, request.model)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        log.exception("Translation failed")
        hint = (" IndicTrans2 is gated: accept its terms on Hugging Face and set HF_TOKEN."
                if request.model == "indictrans2" and engines["indictrans2"].state == "error" else "")
        raise HTTPException(503, "Model unavailable or inference failed. Check model files, dependencies, memory and server logs. No translation was generated." + hint) from exc


def write_wav(wav_file, waveform, sample_rate):
    """Write a float tensor in [-1, 1] as 16-bit mono."""
    wav_file.setnchannels(1)
    wav_file.setsampwidth(2)
    wav_file.setframerate(sample_rate)
    wav_file.writeframes((waveform.clamp(-1, 1) * 32767).short().numpy().tobytes())


class BhojpuriVoice:
    def __init__(self):
        from huggingface_hub import hf_hub_download
        from TTS.utils.synthesizer import Synthesizer
        checkpoint, config = (hf_hub_download(BHOJPURI_REPO, name, revision=BHOJPURI_REVISION)
                              for name in ("best_model.pth", "config.json"))
        self.synthesizer = Synthesizer(tts_checkpoint=checkpoint, tts_config_path=config)

    def synthesize_wav(self, text, wav_file):
        import torch
        waveform = torch.as_tensor(self.synthesizer.tts(text), dtype=torch.float32)
        write_wav(wav_file, waveform, self.synthesizer.output_sample_rate)


class MaithiliVoice:
    def __init__(self):
        from transformers import AutoModel, AutoTokenizer
        options = {"trust_remote_code": True, "revision": MAITHILI_REVISION}
        self.tokenizer = AutoTokenizer.from_pretrained(MAITHILI_REPO, **options)
        self.model = AutoModel.from_pretrained(MAITHILI_REPO, **options).eval()

    def synthesize_wav(self, text, wav_file):
        import torch
        input_ids = self.tokenizer(text, return_tensors="pt")["input_ids"]
        with torch.inference_mode():
            waveform = self.model(input_ids, speaker_id=10, emotion_id=0).waveform  # MAI_M, neutral
        write_wav(wav_file, waveform.squeeze(), self.model.config.sampling_rate)


@lru_cache
def load_voice(language):
    if language == "mai":
        return MaithiliVoice()
    if language == "bho":
        return BhojpuriVoice()
    from huggingface_hub import hf_hub_download
    from piper import PiperVoice
    model, config = (hf_hub_download(VOICE_REPO, VOICES[language] + suffix, revision=VOICE_REVISION)
                     for suffix in (".onnx", ".onnx.json"))
    return PiperVoice.load(model, config_path=config)


speech_lock = Lock()  # Piper's phonemizer keeps global state


class SpeechRequest(BaseModel):
    language: Literal[SPEECH_LANGUAGES]
    text: str = Field(min_length=1, max_length=3000)


@app.post("/api/speech", tags=["Speech"], summary="Speak text (WAV)",
          response_class=Response, responses={200: {"content": {"audio/wav": {}}}})
def speech(request: SpeechRequest):
    try:
        audio = io.BytesIO()
        with speech_lock, wave.open(audio, "wb") as wav_file:
            load_voice(request.language).synthesize_wav(request.text, wav_file)
    except Exception as exc:
        log.exception("Speech failed")
        raise HTTPException(503, "Speech engine unavailable.") from exc
    return Response(audio.getvalue(), media_type="audio/wav")
