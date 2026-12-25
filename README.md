# nepal-regional-language-translator

A translation app for Nepal's regional languages, with the goal of covering every one. It translates from English. Version 1.0.0.

Machine output is unverified. Have a fluent speaker review it.

## Languages

Pick the model in the web app. The languages follow the model.

| Model | Languages |
| --- | --- |
| NLLB-200 Distilled 600M (default) | Nepali, Maithili, Bhojpuri, Awadhi |
| IndicTrans2 Distilled 200M | Nepali, Maithili |

## Run

IndicTrans2 is gated. Accept its terms on the [model page](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M), then run `cp .env.example .env` and set `HF_TOKEN` to a [read token](https://huggingface.co/settings/tokens) from the same account. `.env` is git-ignored. Without a token, only NLLB works.

```sh
docker compose up -d --build
```

- Web: http://localhost:3008
- API docs: http://localhost:8003/docs

The first start downloads about 7 GB of model weights into `./model-cache` (git-ignored). The API starts after the download finishes.

`make models` downloads without starting the app. `make up`, `make down` and `make test` are also available.

## Layout

- `apps/api`: FastAPI translation service
- `apps/web`: React frontend

## Voice

The speaker button plays audio generated on the server's CPU: [Piper](https://github.com/OHF-Voice/piper1-gpl) for English and Nepali, AI4Bharat VITS for Maithili, SYSPIN VITS (through [Coqui TTS](https://github.com/idiap/coqui-ai-TTS), MPL-2.0) for Bhojpuri. The Bhojpuri voice skips digits. Other languages show "Voice unavailable".

The Maithili voice is gated. Accept its terms on the [model page](https://huggingface.co/ai4bharat/vits_rasa_13) with the same account as your `HF_TOKEN`.

| Voice | Dataset license |
| --- | --- |
| `en_US-ljspeech-medium` | Public domain |
| `ne_NP-google-medium` | CC BY-SA 4.0 |
| `ai4bharat/vits_rasa_13` (Maithili, model license) | CC BY 4.0 |
| `SYSPIN/vits_Bhojpuri_Female` (model license) | MIT |

## API

- `GET /api/status`: models, licenses, languages and state
- `POST /api/speech`: `{"language": "ne", "text": "..."}` returns WAV (`en`, `ne`, `mai` or `bho`)
- `POST /api/translate`:

```json
{"model": "indictrans2", "text": "I am going to school.", "targets": ["npi_Deva", "mai_Deva"]}
```

`model` is `nllb` (default) or `indictrans2`.

## Configuration

Set on the `api` service.

| Variable | Purpose |
| --- | --- |
| `TRANSLATOR_DEVICE` | `auto`, `cpu`, `cuda` or `mps` |
| `NLLB_MODEL_PATH` | Local NLLB model directory |
| `INDICTRANS2_MODEL_PATH` | Local IndicTrans2 model directory |
| `HF_TOKEN` | Hugging Face token for the gated IndicTrans2 download |

## License

The code is [MIT](LICENSE). **The model weights have their own licenses.**

| Model | License |
| --- | --- |
| `facebook/nllb-200-distilled-600M` | CC BY-NC 4.0 (non-commercial) |
| `ai4bharat/indictrans2-en-indic-dist-200M` | MIT |

Piper (`piper-tts`) is GPL-3.0-or-later. Its terms apply if you distribute the API image.

Use NLLB only for non-commercial evaluation. For official or commercial deployment, use IndicTrans2.
