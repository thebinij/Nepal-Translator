"""Download model weights into HF_HOME."""
from app import SPEECH_LANGUAGES, engines, load_voice

engines["nllb"]._load()  # loading is what guarantees every file the API needs is cached
try:
    engines["indictrans2"]._load()
except OSError as exc:  # gated repo or no access; NLLB still works without it
    print(f"IndicTrans2 not downloaded. Accept its terms on Hugging Face and set HF_TOKEN. {exc}")
for language in SPEECH_LANGUAGES:
    try:
        load_voice(language)
    except OSError as exc:  # the Maithili voice is gated
        print(f"Voice '{language}' not downloaded. Accept its terms on Hugging Face and set HF_TOKEN. {exc}")
print("Models ready.")
