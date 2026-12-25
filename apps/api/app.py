"""English-to-regional-languages evaluation API."""
import logging
import os
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

MODEL_ID = "facebook/nllb-200-distilled-600M"
SOURCE_CODE = "eng_Latn"
ENGLISH = {"name": "English", "native": "English", "code": "en"}
LANGUAGES = {
    "npi_Deva": {"name": "Nepali", "native": "नेपाली", "code": "ne"},
    "mai_Deva": {"name": "Maithili", "native": "मैथिली", "code": "mai"},
    "bho_Deva": {"name": "Bhojpuri", "native": "भोजपुरी", "code": "bho"},
    "awa_Deva": {"name": "Awadhi", "native": "अवधी", "code": "awa"},
    "mag_Deva": {"name": "Magahi", "native": "मगही", "code": "mag"},
    "sat_Beng": {"name": "Santali (Bengali script)", "native": "সাঁওতালি", "code": "sat"},
}
Target = Literal[tuple(LANGUAGES)]
log = logging.getLogger(__name__)

app = FastAPI(
    title="Nepal Language Translation API",
    description="English to regional-language translation. Non-commercial evaluation.",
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
    text: str = Field(
        min_length=1, max_length=1000,
        description="English source text",
        examples=["I am going to school."],
    )
    targets: list[Target] = Field(
        min_length=1, max_length=len(LANGUAGES),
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
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            requested = os.getenv("TRANSLATOR_DEVICE", "auto")
            device = ("cuda" if torch.cuda.is_available() else "cpu") if requested == "auto" else requested
            if device not in ("cpu", "cuda", "mps"):
                raise ValueError("TRANSLATOR_DEVICE must be auto, cpu, cuda or mps")
            model_path = os.getenv(self.path_env, self.model_id)
            tokenizer = AutoTokenizer.from_pretrained(model_path, src_lang=self.default_source)
            for code in self.language_codes:
                if tokenizer.convert_tokens_to_ids(code) in (None, tokenizer.unk_token_id):
                    raise RuntimeError(f"Checkpoint lacks required token: {code}")
            dtype = torch.float16 if device == "cuda" else torch.float32
            model = AutoModelForSeq2SeqLM.from_pretrained(model_path, torch_dtype=dtype)
            model.to(device).eval()
            self._tokenizer, self._model, self._torch, self._device = tokenizer, model, torch, device
            self.state = "ready"
        except Exception:
            self.state = "error"
            raise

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


engine = NLLBEngine()

def translate_english(text: str, targets: list[str]) -> list[dict]:
    return [{**item, "model": MODEL_ID} for item in engine.translate(text, targets, SOURCE_CODE)]


@app.get("/api/status", tags=["Model"], summary="Get model status and supported languages")
def status():
    return {
        "state": engine.state,
        "model": MODEL_ID,
        "license": "CC BY-NC 4.0",
        "mode": "non-commercial evaluation",
        "languages": LANGUAGES,
        "source_languages": {SOURCE_CODE: ENGLISH},
        "target_languages": LANGUAGES,
        "max_targets": len(LANGUAGES),
    }


@app.post(
    "/api/translate",
    tags=["Translation"],
    summary="Translate English into selected regional languages",
    description="English is the only source.",
)
def translate(request: TranslateRequest):
    try:
        return {"source": SOURCE_CODE, "model": MODEL_ID,
                "translations": translate_english(request.text, request.targets)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        log.exception("Translation failed")
        raise HTTPException(503, "Model unavailable or inference failed. Check model files, dependencies, memory and server logs. No translation was generated.") from exc
