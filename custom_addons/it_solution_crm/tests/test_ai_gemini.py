import os
from unittest.mock import patch

import requests
from odoo.tests.common import TransactionCase


class _FakeGeminiResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self.payload = payload if payload is not None else {}
        self.status_code = status_code
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                "HTTP %s error" % self.status_code,
                response=self,
            )
        return True

    def json(self):
        return self.payload


class TestAiGemini(TransactionCase):
    def setUp(self):
        super().setUp()
        env_patch = patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "",
                "GOOGLE_API_KEY": "",
                "IT_AI_API_KEY": "",
                "OPENAI_API_KEY": "",
                "IT_AI_PROVIDER": "",
                "IT_AI_ENDPOINT": "",
                "IT_AI_MODEL": "",
                "GEMINI_MODEL": "",
            },
        )
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.env.user.write(
            {
                "group_ids": [
                    (4, self.env.ref("it_solution_crm.group_it_solution_manager").id)
                ]
            }
        )
        self.partner = self.env["res.partner"].create(
            {"name": "Công ty Kiểm Thử Gemini"}
        )

    def test_native_gemini_3_flash_chat_and_thought_filtering(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.ai_provider", "gemini")
        params.set_str("it_solution_crm.ai_endpoint", "")
        params.set_str("it_solution_crm.ai_model", "gemini-3-flash-preview")
        params.set_str("it_solution_crm.ai_api_key", "AIzaTestGeminiKey123456789012345678")

        msg_model = self.env["it.solution.ai.chat.message"]
        msg_model.create(
            [
                {
                    "user_id": self.env.uid,
                    "role": "user",
                    "content": "Hệ thống có bao nhiêu dự án?",
                },
                {
                    "user_id": self.env.uid,
                    "role": "assistant",
                    "content": "Hiện có 5 dự án CNTT.",
                },
            ]
        )

        gemini_payload = {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {
                        "role": "model",
                        "parts": [
                            {"thought": True, "text": "Suy luan noi bo..."},
                            {"text": "Hiện có 2 công việc quá hạn SLA cần xử lý."},
                        ],
                    },
                }
            ]
        }

        with patch(
            "odoo.addons.it_solution_crm.models.ai_chat.requests.post",
            return_value=_FakeGeminiResponse(gemini_payload),
        ) as post_mock:
            result = msg_model._record_exchange("Công việc nào đang quá hạn?")

        self.assertTrue(post_mock.called)
        called_url = post_mock.call_args.args[0]
        called_headers = post_mock.call_args.kwargs["headers"]
        called_json = post_mock.call_args.kwargs["json"]

        self.assertEqual(
            called_url,
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent",
        )
        self.assertEqual(
            called_headers.get("x-goog-api-key"),
            "AIzaTestGeminiKey123456789012345678",
        )
        self.assertNotIn("Authorization", called_headers)
        self.assertIn("systemInstruction", called_json)
        self.assertNotIn("temperature", called_json.get("generationConfig", {}))
        self.assertEqual(
            [item["role"] for item in called_json["contents"]],
            ["user", "model", "user"],
        )
        self.assertEqual(
            result["assistant_message"]["content"],
            "Hiện có 2 công việc quá hạn SLA cần xử lý.",
        )
        self.assertEqual(result["assistant_message"]["provider_status"], "success")
        self.assertEqual(result["provider_badge"], "Gemini (gemini-3-flash-preview)")

    def test_native_gemini_31_flash_lite_requirement_analysis(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.ai_provider", "gemini")
        params.set_str(
            "it_solution_crm.ai_endpoint",
            "https://generativelanguage.googleapis.com/v1beta/models",
        )
        params.set_str("it_solution_crm.ai_model", "gemini-3.1-flash-lite")
        params.set_str("it_solution_crm.ai_api_key", "AIzaTestLiteKey1234567890123456789")

        lead = self.env["crm.lead"].create(
            {
                "name": "Triển khai hệ thống Camera kho vận",
                "type": "opportunity",
                "partner_id": self.partner.id,
                "user_id": self.env.uid,
                "ai_requirement_input": "Cần lắp 24 camera AI cho kho hàng và NVR lưu 30 ngày.",
            }
        )
        gemini_payload = {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {
                        "parts": [
                            {"thought": True, "text": "Analyzing camera request"},
                            {
                                "text": (
                                    "```json\n"
                                    '{"solution_type": "camera", '
                                    '"requirements_summary": "24 camera AI và đầu ghi 30 ngày", '
                                    '"site_survey_required": true, '
                                    '"solution_summary": "<p>Đề xuất 24 camera IP và NVR RAID.</p>", '
                                    '"confidence": 0.94}\n'
                                    "```"
                                )
                            },
                        ]
                    },
                }
            ]
        }

        with patch(
            "odoo.addons.it_solution_crm.models.crm_lead.requests.post",
            return_value=_FakeGeminiResponse(gemini_payload),
        ) as post_mock:
            lead.action_ai_analyze_requirement()

        called_url = post_mock.call_args.args[0]
        called_json = post_mock.call_args.kwargs["json"]
        self.assertEqual(
            called_url,
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
        )
        self.assertEqual(
            called_json.get("generationConfig", {}).get("responseMimeType"),
            "application/json",
        )
        self.assertEqual(lead.solution_type, "camera")
        self.assertEqual(lead.ai_provider_status, "success")
        self.assertAlmostEqual(lead.ai_confidence, 0.94)

        wizard = self.env["it.solution.ai.assistant"].create(
            {"customer_note": "Cần tư vấn camera giám sát xưởng sản xuất."}
        )
        with patch(
            "odoo.addons.it_solution_crm.models.crm_lead.requests.post",
            return_value=_FakeGeminiResponse(gemini_payload),
        ):
            wizard.action_analyze()
        self.assertEqual(wizard.solution_type, "camera")
        self.assertEqual(wizard.provider_status, "success")

    def test_gemini_env_key_autodetect_and_legacy_model_upgrade(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.ai_provider", "gemini")
        params.set_str("it_solution_crm.ai_endpoint", "")
        params.set_str("it_solution_crm.ai_api_key", "")
        params.set_str("it_solution_crm.ai_model", "gpt-4o-mini")

        ai_client = self.env["it.solution.ai.client"]
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "AIzaEnvDetectedKey123456789012345678"},
        ):
            cfg = ai_client._get_ai_config()

        self.assertEqual(cfg["mode"], "gemini")
        self.assertEqual(cfg["model"], "gemini-3-flash-preview")
        self.assertEqual(cfg["key_source"], "env")
        self.assertTrue(cfg["configured"])
        self.assertTrue(cfg["env_key_detected"])

        params.set_str(
            "it_solution_crm.ai_endpoint", "https://proxy.example.test/v1/chat/completions"
        )
        params.set_str("it_solution_crm.ai_api_key", "proxy-key")
        openai_cfg = ai_client._get_ai_config()
        self.assertEqual(openai_cfg["mode"], "openai_compatible")
        self.assertEqual(openai_cfg["model"], "gpt-4o-mini")

    def test_res_config_settings_presets_and_connection_test(self):
        settings = self.env["res.config.settings"].create({})
        notif_lite = settings.action_preset_gemini_31_flash_lite()
        self.assertEqual(notif_lite["params"]["type"], "success")
        params = self.env["ir.config_parameter"].sudo()
        self.assertEqual(
            params.get_str("it_solution_crm.ai_model"), "gemini-3.1-flash-lite"
        )

        notif_flash = settings.action_preset_gemini_3_flash()
        self.assertEqual(notif_flash["params"]["type"], "success")
        self.assertEqual(
            params.get_str("it_solution_crm.ai_model"), "gemini-3-flash-preview"
        )

        warning = settings.action_test_ai_connection()
        self.assertEqual(warning["params"]["type"], "warning")

        secret_key = "AIzaSecretMaskCheck12345678901234567"
        settings.write({"it_ai_api_key": secret_key})
        error_resp = _FakeGeminiResponse(
            payload={"error": {"message": "Invalid key %s" % secret_key}},
            status_code=400,
        )
        with patch(
            "odoo.addons.it_solution_crm.models.gemini_protocol.requests.post",
            return_value=error_resp,
        ):
            failed_notif = settings.action_test_ai_connection()
        self.assertEqual(failed_notif["params"]["type"], "danger")
        self.assertNotIn(secret_key, failed_notif["params"]["message"])
        self.assertIn("***", failed_notif["params"]["message"])

        ok_resp = _FakeGeminiResponse(
            payload={
                "candidates": [
                    {"content": {"parts": [{"text": "Kết nối OK"}]}}
                ]
            },
            status_code=200,
        )
        with patch(
            "odoo.addons.it_solution_crm.models.gemini_protocol.requests.post",
            return_value=ok_resp,
        ):
            ok_notif = settings.action_test_ai_connection()
        self.assertEqual(ok_notif["params"]["type"], "success")
        self.assertIn("gemini-3-flash-preview", ok_notif["params"]["message"])
