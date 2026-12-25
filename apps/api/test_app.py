import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import app

class MockEngine:
    state = "ready"
    def __init__(self):
        self.calls = []
    def translate(self, text, targets, source="eng_Latn"):
        self.calls.append((text, targets, source))
        return [{"target": target, "text": "TEST_STUB_" + target} for target in targets]

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app.app)

    def test_status(self):
        status = self.client.get("/api/status").json()
        self.assertEqual(list(status["source_languages"]), ["eng_Latn"])
        self.assertEqual(len(status["languages"]), 4)
    def test_standard_targets(self):
        mock = MockEngine()
        with patch.dict(app.engines, nllb=mock):
            targets = list(app.LANGUAGES)
            r = self.client.post("/api/translate", json={"text": "Good morning.", "targets": targets})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["source"], "eng_Latn")
            self.assertEqual([x["target"] for x in r.json()["translations"]], targets)
            self.assertEqual(mock.calls, [("Good morning.", targets, "eng_Latn")])

    def test_bidirectional_disabled(self):
        for data in (
            {"source": "npi_Deva", "text": "नमस्कार", "targets": ["hin_Deva"]},
            {"text": "Hi", "targets": ["eng_Latn"]},
            {"text": "Hi", "targets": ["tam_Taml"]},
            {"text": "Hi", "targets": ["thl_Deva"]},
            {"text": "Hi", "targets": ["tamang"]},
        ):
            self.assertEqual(self.client.post("/api/translate", json=data).status_code, 422)

    def test_blank_and_duplicate(self):
        for data in (
            {"text": " ", "targets": ["npi_Deva"]},
            {"text": "Hi", "targets": ["npi_Deva", "npi_Deva"]},
        ):
            self.assertEqual(self.client.post("/api/translate", json=data).status_code, 422)

    def test_base_failure_no_canned_translation(self):
        with patch.object(app.engines["nllb"], "translate", side_effect=RuntimeError("unavailable")):
            r = self.client.post("/api/translate", json={"text":"Hello","targets":["npi_Deva"]})
            self.assertEqual(r.status_code,503)
            self.assertNotIn("translations",r.json())

    def test_model_switching(self):
        mock = MockEngine()
        with patch.dict(app.engines, indictrans2=mock):
            r = self.client.post("/api/translate", json={"model": "indictrans2", "text": "Hi", "targets": ["mai_Deva"]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["model"], r.json()["license"]), (app.INDIC_MODEL_ID, "MIT"))
        self.assertEqual(len(mock.calls), 1)

    def test_target_must_match_model(self):
        for data in (
            {"model": "indictrans2", "text": "Hi", "targets": ["bho_Deva"]},
            {"model": "nllb", "text": "Hi", "targets": ["mag_Deva"]},
            {"model": "madlad", "text": "Hi", "targets": ["npi_Deva"]},
        ):
            self.assertEqual(self.client.post("/api/translate", json=data).status_code, 422)

    def test_status_lists_licenses(self):
        models = self.client.get("/api/status").json()["models"]
        self.assertEqual({k: (m["license"], m["commercial_use"]) for k, m in models.items()},
                         {"nllb": ("CC BY-NC 4.0", False), "indictrans2": ("MIT", True)})
        self.assertEqual(list(models["indictrans2"]["target_languages"]), ["npi_Deva", "mai_Deva"])

    def test_speech(self):
        class Voice:
            def synthesize_wav(self, text, wav_file):
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(22050)
                wav_file.writeframes(b"\0\0")
        with patch.object(app, "load_voice", return_value=Voice()) as load:
            r = self.client.post("/api/speech", json={"language": "ne", "text": "Hi"})
            self.assertEqual((r.status_code, r.content[:4]), (200, b"RIFF"))
            load.side_effect = OSError()
            self.assertEqual(self.client.post("/api/speech", json={"language": "en", "text": "Hi"}).status_code, 503)
        self.assertEqual(self.client.post("/api/speech", json={"language": "awa", "text": "Hi"}).status_code, 422)

    def test_swagger_schema(self):
        schema = self.client.get("/openapi.json").json()
        fields = schema["components"]["schemas"]["TranslateRequest"]["properties"]
        self.assertEqual(fields["source"]["const"], "eng_Latn")
        self.assertEqual(set(fields["targets"]["items"]["enum"]),set(app.LANGUAGES)|set(app.INDIC_LANGUAGES))

if __name__ == "__main__":
    unittest.main()
