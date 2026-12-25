from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    it_ai_endpoint = fields.Char(
        string="Địa chỉ máy chủ AI (Endpoint)",
        config_parameter="it_solution_crm.ai_endpoint",
    )
    it_ai_api_key = fields.Char(
        string="Khóa API trí tuệ nhân tạo",
        config_parameter="it_solution_crm.ai_api_key",
    )
    it_ai_model = fields.Char(
        string="Mô hình AI sử dụng",
        config_parameter="it_solution_crm.ai_model",
        default="gpt-4o-mini",
    )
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
