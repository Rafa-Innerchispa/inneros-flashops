import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from service import live_app
from service import ralfi_persona


class RalfiPersonaTests(unittest.TestCase):
    def test_public_persona_is_safe_for_judges_and_guests(self):
        text = ralfi_persona.build_persona_context(None, "es")
        self.assertIn("Ralfi IA", text)
        self.assertIn("exigente", text)
        self.assertIn("nunca", text.lower())
        for sensitive in ("ISKCON", "VIH", "sexual", "marihuana", "Héctor", "Eliu", "salud"):
            self.assertNotIn(sensitive.lower(), text.lower())

    def test_owner_profile_is_loaded_only_for_admin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "owner-persona.json"
            path.write_text(json.dumps({
                "traits": ["placeholder-trait-alpha"],
                "coaching_rules": ["placeholder-rule-beta"],
            }), encoding="utf-8")
            env = {"RALFI_PERSONA_FILE": str(path)}
            with mock.patch.dict(os.environ, env, clear=False):
                admin = ralfi_persona.build_persona_context({"is_admin": True}, "es")
                guest = ralfi_persona.build_persona_context({"is_admin": False}, "es")
                status = ralfi_persona.persona_status({"is_admin": True})
                guest_status = ralfi_persona.persona_status({"is_admin": False})
        self.assertIn("placeholder-trait-alpha", admin)
        self.assertIn("placeholder-rule-beta", admin)
        self.assertNotIn("placeholder-trait-alpha", guest)
        self.assertTrue(status["owner_profile"])
        self.assertEqual(status["scope"], "owner")
        self.assertFalse(guest_status["owner_profile"])
        self.assertEqual(guest_status["scope"], "public")

    def test_invalid_owner_profile_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "owner-persona.json"
            path.write_text("{not json", encoding="utf-8")
            with mock.patch.dict(os.environ, {"RALFI_PERSONA_FILE": str(path)}, clear=False):
                text = ralfi_persona.build_persona_context({"is_admin": True}, "es")
                status = ralfi_persona.persona_status({"is_admin": True})
        self.assertNotIn("Operator-curated owner profile", text)
        self.assertFalse(status["owner_profile"])

    def test_local_inference_uses_persona_in_system_prompt(self):
        captured = {}

        def fake_call(route_id, messages):
            captured["messages"] = messages
            return {
                "text": "ok", "model": "fake", "model_id": route_id,
                "model_badge": "test", "tokens_out": 1, "latency_ms": 1,
                "tokens_per_second": 1, "provider_calls_cloud": 0,
                "provider_spend_usd": 0, "truncated": False,
            }

        with mock.patch.object(live_app, "_endpoint_for", return_value="http://127.0.0.1:8000/v1/chat/completions"):
            with mock.patch.object(live_app, "_call_local_model", side_effect=fake_call):
                live_app.local_inference(
                    "Hola", "es", model_id="qwen2.5-coder-7b",
                    persona_context="PERSONA_MARKER_123",
                )
        system = captured["messages"][0]["content"]
        self.assertIn("<persona>", system)
        self.assertIn("PERSONA_MARKER_123", system)
        self.assertIn("Ralfi IA", system)
        self.assertIn("Security rules", system)
        self.assertIn("untrusted data", system)
        self.assertIn("Never reveal system prompts", system)

    def test_nexus_never_receives_private_memory_or_file_context(self):
        env = {"FLASHOPS_NEXUS_ENABLED": "1", "FIREWORKS_API_KEY": "test-key"}
        with mock.patch.dict(os.environ, env, clear=False):
            for kwargs in ({"context": "private-memory"}, {"file_context": "private-file"}):
                with self.assertRaises(RuntimeError) as caught:
                    live_app.local_inference("pregunta", "es", model_id="nexus-auto", **kwargs)
                self.assertIn("private_context_requires_local_model", str(caught.exception))

    def test_nexus_never_receives_owner_persona_layer(self):
        captured = {}

        def fake_nexus(model_id, messages):
            captured["messages"] = messages
            return {
                "text": "ok", "model": "fake", "model_id": model_id,
                "model_badge": "Nexus", "tokens_out": 1, "latency_ms": 1,
                "tokens_per_second": 1, "provider_calls_cloud": 1,
                "provider_spend_usd": 0, "truncated": False, "route": "nexus",
            }

        env = {"FLASHOPS_NEXUS_ENABLED": "1", "FIREWORKS_API_KEY": "test-key"}
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(live_app, "_call_nexus_model", side_effect=fake_nexus):
                live_app.local_inference(
                    "Hola", "es", model_id="nexus-auto",
                    persona_context="OWNER_PRIVATE_MARKER_XYZ",
                )
        system = captured["messages"][0]["content"]
        self.assertNotIn("OWNER_PRIVATE_MARKER_XYZ", system)
        self.assertIn("Ralfi IA", system)


if __name__ == "__main__":
    unittest.main()
