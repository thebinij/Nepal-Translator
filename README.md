# nepal-regional-language-translator

A translation app for Nepal's regional languages, with the goal of covering every one. It translates from English. Version 1.0.0.

Machine output is unverified. Have a fluent speaker review it.

## Languages

Nepali, Maithili, Bhojpuri, Awadhi, Magahi and Santali (Bengali script).

## Run

```sh
docker compose up -d --build
```

- Web: http://localhost:3008
- API docs: http://localhost:8003/docs

The first start downloads about 5 GB of model weights into `./model-cache` (git-ignored). The API starts after the download finishes.

`make models` downloads without starting the app. `make up`, `make down` and `make test` are also available.

## Layout

- `apps/api`: FastAPI translation service
- `apps/web`: React frontend

## API

- `GET /api/status`: languages and model state
- `POST /api/translate`:

```json
{"text": "I am going to school.", "targets": ["npi_Deva", "mai_Deva"]}
```

## Configuration

Set on the `api` service.

| Variable | Purpose |
| --- | --- |
| `TRANSLATOR_DEVICE` | `auto`, `cpu`, `cuda` or `mps` |
| `NLLB_MODEL_PATH` | Local NLLB model directory |

## License

The code is [MIT](LICENSE). **The model weights are not covered by it.**

| Model | License |
| --- | --- |
| `facebook/nllb-200-distilled-600M` | CC BY-NC 4.0 (non-commercial) |

Commercial use of this project with this model is restricted by its terms.
