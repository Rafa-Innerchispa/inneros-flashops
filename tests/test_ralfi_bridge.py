import json
import io
import os
import sys
import types
import unittest
import urllib.error
import zipfile
from unittest import mock

from service import ralfi_bridge


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self, _size):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class RalfiBridgeTests(unittest.TestCase):
    def test_transcribe_prefers_whisper_small(self):
        decoded = b"x" * 16000
        with mock.patch.object(ralfi_bridge.subprocess, "run", return_value=mock.Mock(stdout=decoded)) as run:
            with mock.patch.object(ralfi_bridge.urllib.request, "urlopen",
                                    return_value=FakeResponse({"text": " Hola Ralfi "})) as call:
                result = ralfi_bridge.transcribe(b"clip", "audio/webm")
        self.assertEqual(result["text"], "Hola Ralfi")
        self.assertEqual(result["engine"], "Whisper local · faster-whisper small")
        self.assertTrue(result["local"])
        self.assertEqual(call.call_args.args[0].full_url,
                         "http://127.0.0.1:19001/asr?task=transcribe&language=es&output=json&vad_filter=true&initial_prompt=Ralfi+IA.+InnerOS.+InnerChispa.+PC+Doctor.")
        run.assert_called_once()

    def test_transcribe_falls_back_to_shared_base_engine(self):
        decoded = b"x" * 16000
        with mock.patch.object(ralfi_bridge.subprocess, "run", return_value=mock.Mock(stdout=decoded)):
            calls = [
                urllib.error.URLError("small unavailable"),
                FakeResponse({"text": "Hola"}),
            ]
            with mock.patch.object(ralfi_bridge.urllib.request, "urlopen", side_effect=calls) as call:
                result = ralfi_bridge.transcribe(b"clip", "audio/webm")
        self.assertEqual(result["text"], "Hola")
        self.assertEqual(result["engine"], "Whisper local · faster-whisper base")
        self.assertEqual(len(call.call_args_list), 2)

    def test_transcribe_rejects_bad_audio_without_whisper_call(self):
        with mock.patch.object(ralfi_bridge.urllib.request, "urlopen") as call:
            with self.assertRaises(ValueError):
                ralfi_bridge.transcribe(b"", "audio/webm")
        call.assert_not_called()

    def fake_memory_modules(self, principal, profile, items, seen):
        root = types.ModuleType("raphiia_openai")
        oauth_store = types.ModuleType("raphiia_openai.oauth_store")
        oauth_store.validate_access_token = lambda token: principal
        voice_auth = types.ModuleType("raphiia_openai.voice_auth")
        voice_auth.COL_VOICE_USERS = "voice_users"
        voice_auth._db = lambda: {"voice_users": mock.Mock(
            find_one=lambda *_args, **_kwargs: profile)}
        daily_memory = types.ModuleType("raphiia_openai.daily_memory")
        daily_memory.search_memory = lambda payload: (seen.append(payload) or {"items": items})
        settings = types.ModuleType("raphiia_openai.settings")
        settings.RALFIA_OWNER_ID = "RAFAEL"
        root.oauth_store, root.voice_auth, root.daily_memory, root.settings = (
            oauth_store, voice_auth, daily_memory, settings)
        return {
            "raphiia_openai": root,
            "raphiia_openai.oauth_store": oauth_store,
            "raphiia_openai.voice_auth": voice_auth,
            "raphiia_openai.daily_memory": daily_memory,
            "raphiia_openai.settings": settings,
        }

    def test_memory_requires_memory_scope_and_surface_client(self):
        principal = {"client_id": "wrong-client", "scope": "ralfia:read ralfia:memory:read",
                     "username": "rafagye"}
        modules = self.fake_memory_modules(principal, {"status": "approved", "owner_id": "RAFAEL"}, [], [])
        with mock.patch.dict(os.environ, {"RALFI_SURFACE_CLIENT_ID": "flashops-client"}):
            with mock.patch.dict(sys.modules, modules):
                with self.assertRaises(PermissionError):
                    ralfi_bridge.memory_context("token", "FlashOps")
        principal["client_id"] = "flashops-client"
        principal["scope"] = "ralfia:read"
        with mock.patch.dict(os.environ, {"RALFI_SURFACE_CLIENT_ID": "flashops-client"}):
            with mock.patch.dict(sys.modules, modules):
                with self.assertRaises(PermissionError):
                    ralfi_bridge.memory_context("token", "FlashOps")

    def test_non_owner_never_receives_private_personal_memory(self):
        seen = []
        principal = {"client_id": "flashops-client", "scope": "ralfia:read ralfia:memory:read",
                     "username": "viewer"}
        profile = {"status": "approved", "owner_id": "OTHER"}
        items = [
            {"memory_id": "public", "title": "Public", "body": "safe", "privacy_scope": "PUBLIC"},
            {"memory_id": "private", "title": "Private", "body": "secret", "privacy_scope": "PRIVATE_PERSONAL"},
        ]
        modules = self.fake_memory_modules(principal, profile, items, seen)
        with mock.patch.dict(os.environ, {"RALFI_SURFACE_CLIENT_ID": "flashops-client"}):
            with mock.patch.dict(sys.modules, modules):
                result = ralfi_bridge.memory_context("token", "FlashOps")
        self.assertEqual([source["id"] for source in result["sources"]], ["public"])
        self.assertNotIn("secret", result["context"])
        self.assertNotIn("PRIVATE_PERSONAL", seen[0]["allowed_privacy"])
        self.assertNotIn("owner_id", seen[0])

    def test_approved_owner_with_private_scope_can_read_private_memory(self):
        seen = []
        principal = {"client_id": "flashops-client",
                     "scope": "ralfia:read ralfia:memory:read ralfia:private_memory",
                     "username": "owner"}
        profile = {"status": "approved", "owner_id": "RAFAEL"}
        items = [{"memory_id": "private", "title": "Private", "body": "owner context",
                  "privacy_scope": "PRIVATE_PERSONAL"}]
        modules = self.fake_memory_modules(principal, profile, items, seen)
        with mock.patch.dict(os.environ, {
            "RALFI_SURFACE_CLIENT_ID": "flashops-client",
            "RALFI_ADMIN_USERNAMES": "owner",
        }):
            with mock.patch.dict(sys.modules, modules):
                result = ralfi_bridge.memory_context("token", "FlashOps")
        self.assertEqual(result["sources"][0]["id"], "private")
        self.assertIn("PRIVATE_PERSONAL", seen[0]["allowed_privacy"])
        self.assertEqual(seen[0]["actor"], "RAFAEL")
        self.assertEqual(seen[0]["owner_id"], "RAFAEL")

    def test_extract_text_and_docx_locally(self):
        text = ralfi_bridge.extract_file(b"hola desde un archivo", "text/plain", "nota.txt")
        self.assertEqual(text["text"], "hola desde un archivo")
        self.assertEqual(text["kind"], "Texto")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml",
                             '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                             '<w:body><w:p><w:r><w:t>Hola</w:t></w:r><w:r><w:t> DOCX</w:t></w:r></w:p></w:body></w:document>')
        docx = ralfi_bridge.extract_file(buffer.getvalue(), ralfi_bridge.DOCX_MIME, "informe.docx")
        self.assertEqual(docx["kind"], "DOCX")
        self.assertIn("Hola", docx["text"])
        self.assertIn("DOCX", docx["text"])

    def test_extract_rejects_unsupported_or_binary_files(self):
        with self.assertRaises(ValueError):
            ralfi_bridge.extract_file(b"MZ", "application/x-msdownload", "evil.exe")
        with self.assertRaises(ValueError):
            ralfi_bridge.extract_file(b"texto\x00binario", "text/plain", "bin.txt")


if __name__ == "__main__":
    unittest.main()
