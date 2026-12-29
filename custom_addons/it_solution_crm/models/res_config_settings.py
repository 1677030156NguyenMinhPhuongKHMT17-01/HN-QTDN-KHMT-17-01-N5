from odoo import _, api, fields, models

from . import gemini_protocol


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    it_ai_provider = fields.Selection(
        [
            (gemini_protocol.PROVIDER_GEMINI, "Google Gemini API"),
            (gemini_protocol.PROVIDER_OPENAI, "OpenAI-compatible / Cổng AI khác"),
        ],
        string="Nhà cung cấp AI",
        config_parameter="it_solution_crm.ai_provider",
        default=gemini_protocol.PROVIDER_GEMINI,
    )
    it_ai_endpoint = fields.Char(
        string="Địa chỉ máy chủ AI (Endpoint)",
        config_parameter="it_solution_crm.ai_endpoint",
        default=gemini_protocol.DEFAULT_GEMINI_BASE_URL,
    )
    it_ai_api_key = fields.Char(
        string="Khóa API trí tuệ nhân tạo",
        config_parameter="it_solution_crm.ai_api_key",
    )
    it_ai_model = fields.Char(
        string="Mô hình AI sử dụng",
        config_parameter="it_solution_crm.ai_model",
        default=gemini_protocol.DEFAULT_GEMINI_MODEL,
    )
    it_ai_env_key_detected = fields.Boolean(
        string="Đã phát hiện khóa API trong biến môi trường",
        compute="_compute_it_ai_env_key_detected",
    )

    def _compute_it_ai_env_key_detected(self):
        detected = gemini_protocol.resolve_ai_config()["env_key_detected"]
        for record in self:
            record.it_ai_env_key_detected = detected

    @api.onchange("it_ai_provider")
    def _onchange_it_ai_provider(self):
        if self.it_ai_provider == gemini_protocol.PROVIDER_GEMINI:
            if (
                not self.it_ai_endpoint
                or "generativelanguage.googleapis.com" not in self.it_ai_endpoint
                or "/openai/" in self.it_ai_endpoint
            ):
                self.it_ai_endpoint = gemini_protocol.DEFAULT_GEMINI_BASE_URL
            if (
                not self.it_ai_model
                or self.it_ai_model in gemini_protocol.LEGACY_OPENAI_MODELS
            ):
                self.it_ai_model = gemini_protocol.DEFAULT_GEMINI_MODEL

    def _apply_gemini_preset(self, model_code, label):
        self.ensure_one()
        params = self.env["ir.config_parameter"].sudo()
        self.write(
            {
                "it_ai_provider": gemini_protocol.PROVIDER_GEMINI,
                "it_ai_endpoint": gemini_protocol.DEFAULT_GEMINI_BASE_URL,
                "it_ai_model": model_code,
            }
        )
        params.set_str("it_solution_crm.ai_provider", gemini_protocol.PROVIDER_GEMINI)
        params.set_str(
            "it_solution_crm.ai_endpoint", gemini_protocol.DEFAULT_GEMINI_BASE_URL
        )
        params.set_str("it_solution_crm.ai_model", model_code)
        if self.it_ai_api_key:
            params.set_str("it_solution_crm.ai_api_key", self.it_ai_api_key.strip())
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Đã áp dụng cấu hình %s") % label,
                "message": _("Nhà cung cấp: Google Gemini API | Mô hình: %s")
                % model_code,
                "type": "success",
                "sticky": False,
            },
        }

    def action_preset_gemini_3_flash(self):
        return self._apply_gemini_preset(
            gemini_protocol.DEFAULT_GEMINI_MODEL,
            "Gemini 3 Flash",
        )

    def action_preset_gemini_31_flash_lite(self):
        return self._apply_gemini_preset(
            gemini_protocol.GEMINI_31_FLASH_LITE_MODEL,
            "Gemini 3.1 Flash-Lite",
        )

    def action_test_ai_connection(self):
        self.ensure_one()
        overrides = {
            "provider": self.it_ai_provider or None,
            "endpoint": self.it_ai_endpoint or None,
            "api_key": self.it_ai_api_key or None,
            "model": self.it_ai_model or None,
        }
        ai_client = self.env["it.solution.ai.client"]
        cfg = ai_client._get_ai_config(overrides=overrides)
        if not cfg["configured"]:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Chưa cấu hình khóa API AI"),
                    "message": _(
                        "Vui lòng nhập Khóa API trí tuệ nhân tạo hoặc đặt biến môi trường GEMINI_API_KEY."
                    ),
                    "type": "warning",
                    "sticky": False,
                },
            }
        try:
            result = ai_client._test_connection(overrides=overrides)
        except Exception as error:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Kiểm tra kết nối AI thất bại"),
                    "message": gemini_protocol.format_ai_error(
                        error, api_key=cfg.get("api_key")
                    ),
                    "type": "danger",
                    "sticky": True,
                },
            }
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Kết nối AI thành công"),
                "message": _("Mô hình: %s | Độ trễ: %sms | Phản hồi: %s")
                % (result["model"], result["latency_ms"], result["reply"]),
                "type": "success",
                "sticky": False,
            },
        }
    it_google_calendar_id = fields.Char(
        string="Mã lịch Google Calendar",
        config_parameter="it_solution_crm.google_calendar_id",
    )
    it_google_access_token = fields.Char(
        string="Mã truy cập Google Calendar",
        config_parameter="it_solution_crm.google_access_token",
    )
    it_telegram_bot_token = fields.Char(
        string="Mã xác thực Bot Telegram",
        config_parameter="it_solution_crm.telegram_bot_token",
    )
    it_telegram_chat_id = fields.Char(
        string="Mã nhóm/hội thoại Telegram",
        config_parameter="it_solution_crm.telegram_chat_id",
    )
    it_auto_assign_leads = fields.Boolean(
        string="Tự động phân bổ nhân viên kinh doanh đồng đều",
        config_parameter="it_solution_crm.auto_assign_leads",
        default=True,
    )
    it_auto_assign_presales = fields.Boolean(
        string="Tự động phân bổ kỹ sư giải pháp đồng đều",
        config_parameter="it_solution_crm.auto_assign_presales",
        default=True,
    )
