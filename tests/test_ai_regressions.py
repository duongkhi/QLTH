# tests/test_ai_regressions.py
from types import SimpleNamespace

import ai_client
import finance_agent
from ui import journal_admin_ui


class _FakeModels:
    def __init__(self, text="Ket qua"):
        self.text = text
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            text=self.text,
            function_calls=[],
            candidates=[],
        )


class _FakeClient:
    def __init__(self, text="Ket qua"):
        self.models = _FakeModels(text)


def test_gemini_works_without_nvidia(monkeypatch):
    fake_client = _FakeClient('{"ok": true}')
    created = {}
    monkeypatch.setattr(ai_client.st, "secrets", {"GEMINI_API_KEY": "test-gemini"})
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_client, "_GEMINI_AVAILABLE", True)
    def fake_genai_client(api_key):
        created["api_key"] = api_key
        return fake_client

    monkeypatch.setattr(ai_client.genai, "Client", fake_genai_client)
    ai_client.get_client.cache_clear()
    ai_client.get_gemini_client.cache_clear()

    assert ai_client.get_client() is None
    assert ai_client.get_gemini_client() is fake_client
    text, model = ai_client.generate_gemini_text_real("Hello")
    assert text == '{"ok": true}'
    assert model == "gemini-3.8-flash"
    assert created["api_key"] == "test-gemini"
    ai_client.get_gemini_client.cache_clear()


def test_finance_chat_uses_gemini_contents_and_config(monkeypatch):
    fake_client = _FakeClient("Tra loi tai chinh")
    monkeypatch.setattr(finance_agent, "get_gemini_client", lambda: fake_client)
    monkeypatch.setattr(finance_agent, "get_ai_settings", lambda: {})

    answer, status = finance_agent.chat_with_finance_ai("Tong quan")
    assert answer == "Tra loi tai chinh"
    assert status is None
    call = fake_client.models.calls[0]
    assert call["model"]
    assert isinstance(call["contents"], list)
    assert call["config"] is not None


def test_image_ocr_uses_multimodal_and_correct_mime(monkeypatch):
    captured = {}

    def fake_generate(prompt, image_bytes, mime_type):
        captured.update(prompt=prompt, image_bytes=image_bytes, mime_type=mime_type)
        return "Van ban OCR", "gemini-test"

    monkeypatch.setattr(
        journal_admin_ui, "generate_gemini_with_file_real", fake_generate
    )
    result = journal_admin_ui._extract_text_from_image_bytes(b"image", "scan.jpg")
    assert result == "Van ban OCR"
    assert captured["image_bytes"] == b"image"
    assert captured["mime_type"] == "image/jpeg"
