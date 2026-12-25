from datetime import timedelta

import requests
from odoo.tools.mail import html2plaintext

from odoo import _, fields, models
from odoo.exceptions import UserError


DOCUMENT_TYPES = [
    ("solution", "Phương án kỹ thuật"), ("quote", "Báo giá"), ("acceptance", "Biên bản nghiệm thu"),
]


class CustomerDocument(models.Model):
    _name = "it.customer.document"
    _description = "Phiên bản tài liệu cho khách hàng"
    _order = "id desc"

    lead_id = fields.Many2one("crm.lead", required=True, index=True, ondelete="cascade")
    partner_id = fields.Many2one("res.partner", required=True, ondelete="restrict")
    kind = fields.Selection(DOCUMENT_TYPES, string="Tài liệu", required=True)
    version = fields.Integer("Phiên bản", required=True)
    content = fields.Text("Nội dung", required=True)
    amount = fields.Monetary("Giá báo")
    currency_id = fields.Many2one("res.currency", required=True)
    viewed_at = fields.Datetime("Khách mở báo giá lúc")
    response = fields.Selection([("confirmed", "Đã xác nhận"), ("revision", "Yêu cầu chỉnh sửa")], string="Phản hồi")
    note = fields.Text("Ý kiến khách hàng")
    responded_at = fields.Datetime("Phản hồi lúc")
    _version_unique = models.Constraint("UNIQUE(lead_id, kind, version)", "Phiên bản đã tồn tại.")


class CrmLead(models.Model):
    _inherit = "crm.lead"

    customer_portal_enabled = fields.Boolean("Chia sẻ hồ sơ với khách hàng", copy=False, tracking=True)
    document_kind = fields.Selection(DOCUMENT_TYPES, string="Loại tài liệu", default="solution", copy=False)
    document_content = fields.Text("Nội dung gửi khách", copy=False)
    document_amount = fields.Monetary("Giá trị báo giá", currency_field="company_currency", copy=False)
    customer_document_ids = fields.One2many("it.customer.document", "lead_id", string="Tài liệu đã phát hành")
    forecast_percent = fields.Integer("Khả năng chốt ước tính (%)", readonly=True, copy=False)
    forecast_summary = fields.Text("Căn cứ và bước tiếp theo", readonly=True, copy=False)
    forecast_contact = fields.Date("Ngày nên liên hệ", readonly=True, copy=False)
    forecast_at = fields.Datetime("Cập nhật dự báo", readonly=True, copy=False)

    def action_publish_customer_document(self):
        self.ensure_one()
        self.check_access("write")
        self.lock_for_update()
        if not self.customer_portal_enabled or not self.partner_id:
            raise UserError(_("Chọn khách hàng và bật chia sẻ hồ sơ trước khi phát hành."))
        if not self.document_kind or not (self.document_content or "").strip():
            raise UserError(_("Nhập loại và nội dung tài liệu cần gửi."))
        if self.document_kind == "quote" and self.document_amount <= 0:
            raise UserError(_("Nhập giá trị báo giá lớn hơn 0."))
        Document = self.env["it.customer.document"].sudo()
        last = Document.search([("lead_id", "=", self.id), ("kind", "=", self.document_kind)], limit=1)
        Document.create({
            "lead_id": self.id, "partner_id": self.partner_id.id, "kind": self.document_kind,
            "version": last.version + 1, "content": self.document_content.strip(),
            "amount": self.document_amount if self.document_kind == "quote" else 0,
            "currency_id": self.company_currency.id,
        })
        self.write({"document_content": False, "document_amount": 0})
        return True

    def action_forecast_close(self):
        self.ensure_one()
        self.check_access("write")
        today = fields.Date.context_today(self)
        closed = self.with_context(active_test=False).search([
            ("id", "!=", self.id), ("type", "=", "opportunity"),
            ("solution_type", "=", self.solution_type), ("company_id", "=", self.company_id.id),
            "|", ("consulting_state", "in", ["won", "lost"]), ("won_status", "in", ["won", "lost"]),
        ])
        # Smoothed observed win rate for comparable contracts; sparse histories approach 50%.
        wins = sum((lead.won_status if lead.won_status != "pending" else lead.consulting_state) == "won" for lead in closed)
        base = 100 * (wins + 2) / (len(closed) + 4)
        score = 0.65 * base + 0.35 * self.lead_score
        sessions = self.consultation_session_ids.filtered(lambda s: s.state == "done")
        tasks = self.it_task_ids.filtered(lambda t: t.it_status != "cancelled" and t.it_task_kind != "handover")
        done = len(tasks.filtered(lambda t: t.it_status == "done"))
        if tasks:
            score += 10 * (done / len(tasks) - 0.5)
        latest = sessions[:1]
        documents = self.customer_document_ids.filtered(lambda d: d.partner_id == self.partner_id)
        quote = documents.filtered(lambda d: d.kind == "quote")[:1]
        evidence = [f"Hồ sơ cùng nhóm giải pháp: {wins}/{len(closed)} thắng. Điểm tiềm năng: {self.lead_score:.0f}.",
                    f"Đã tư vấn {len(sessions)} lần, hoàn thành {done}/{len(tasks)} công việc."]
        risk = "Chưa ghi nhận phản đối cụ thể; cần xác minh ngân sách và người ra quyết định."
        action = "Liên hệ khách để thống nhất bước tiếp theo."
        contact = today + timedelta(days=2)
        if latest:
            evidence.append(f"Kết quả phiên gần nhất: {dict(latest._fields['outcome'].selection)[latest.outcome]}.")
            if latest.feedback_note:
                evidence.append(f"Phản hồi gần nhất: {latest.feedback_note}")
            if latest.outcome in ("no_response", "unsuitable") or latest.purchase_outcome == "rejected" or latest.customer_rating in ("1", "2"):
                score -= 15
                risk = "Phiên gần nhất ghi nhận phản hồi bất lợi hoặc chưa liên hệ được."
                action = "Xác minh trở ngại và thống nhất điều chỉnh với khách."
                contact = today
            elif latest.outcome == "successful":
                score += 6
        messages = self.message_ids.filtered(
            lambda msg: self.partner_id and msg.author_id == self.partner_id and msg.message_type in ("comment", "email")
        )[:5]
        if messages:
            evidence.append(f"Trao đổi gần nhất từ khách: {html2plaintext(messages[0].body or '')[:400]}")
        if quote:
            evidence.append(f"Báo giá v{quote.version}: {quote.amount:,.2f} {quote.currency_id.name}.")
            if self.expected_revenue and quote.currency_id == self.company_currency and quote.amount > self.expected_revenue:
                risk += " Báo giá vượt doanh thu dự kiến của hồ sơ; cần hỏi lại ngân sách."
                score -= 5
            if quote.viewed_at and not quote.response:
                elapsed = (today - fields.Datetime.context_timestamp(self, quote.viewed_at).date()).days
                evidence.append(f"Khách đã mở báo giá {elapsed} ngày trước, chưa phản hồi trên cổng.")
                if elapsed >= 3:
                    action, contact = "Gọi lại để trao đổi về báo giá đã xem.", today
                    score -= 5
        if documents and documents[0].response == "revision":
            risk, action, contact = "Khách yêu cầu chỉnh sửa tài liệu.", "Trao đổi về nội dung cần sửa và gửi phiên bản mới.", today
            score -= 12
        if latest.next_action_at:
            contact = max(today, fields.Datetime.context_timestamp(self, latest.next_action_at).date())
        result = self.won_status if self.won_status != "pending" else self.consulting_state
        if result in ("won", "lost"):
            score, contact = (100 if result == "won" else 0), False
            evidence.append("Hồ sơ đã đóng theo kết quả thực tế.")
        else:
            score = max(1, min(99, score))
            evidence.extend([f"Rủi ro: {risk}", f"Việc tiếp theo: {action}"])
            chat = self.env["it.solution.ai.chat"]
            if chat._is_llm_configured():
                try:
                    insight = chat._call_llm(
                        "Phân tích các dấu hiệu khách có thể từ chối và đề xuất một việc cụ thể. "
                        "Nhận xét theo bằng chứng. Giữ nguyên xác suất ước tính và ngày hẹn.",
                        {"du_bao": round(score), "can_cu": evidence, "ngay_lien_he": str(contact),
                         "lich_su_khach": [html2plaintext(msg.body or "")[:400] for msg in messages],
                         "phan_hoi_tu_van": [s.feedback_note[:400] for s in sessions[:5] if s.feedback_note]},
                    )
                except (requests.RequestException, ValueError, KeyError, IndexError, AttributeError):
                    insight = False
                evidence.append(f"Trợ lý AI: {insight}" if insight else "API chưa trả lời; đang hiển thị phân tích nội bộ.")
        self.write({"forecast_percent": round(score), "forecast_summary": "\n".join(evidence),
                    "forecast_contact": contact, "forecast_at": fields.Datetime.now()})
        return True
