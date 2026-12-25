from datetime import timedelta
from unittest.mock import patch

from lxml import html

from odoo import fields
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestConsultingPortal(HttpCase):
    def test_customer_journey(self):
        customer = new_test_user(self.env, login="it_portal_customer", groups="base.group_portal")
        outsider = new_test_user(self.env, login="it_portal_other", groups="base.group_portal")
        lead = self.env["crm.lead"].create({
            "name": "Portal quotation QA", "type": "opportunity", "solution_type": "network",
            "partner_id": customer.partner_id.id, "customer_portal_enabled": True,
            "document_kind": "quote", "document_content": "Thiết bị và lắp đặt", "document_amount": 1000,
        })
        lead.action_publish_customer_document()
        doc = lead.customer_document_ids
        case_url = f"/my/it-consulting/{lead.id}"
        doc_url = f"{case_url}/{doc.id}"
        self.authenticate(outsider.login, outsider.login)
        self.assertEqual(self.url_open(doc_url).status_code, 404)
        self.authenticate(customer.login, customer.login)
        self.assertIn(lead.name, self.url_open("/my/it-consulting").text)
        self.assertIn("Tài liệu đã phát hành", self.url_open(case_url).text)
        page = self.url_open(doc_url)
        self.assertIn(doc.content, page.text)
        token = html.fromstring(page.content).xpath("//form//input[@name='csrf_token']/@value")[-1]
        self.env.invalidate_all()
        self.assertTrue(doc.viewed_at)
        doc.viewed_at = fields.Datetime.now() - timedelta(days=3)
        with patch.object(type(self.env["it.solution.ai.chat"]), "_is_llm_configured", return_value=False):
            lead.action_forecast_close()
        self.assertTrue(0 < lead.forecast_percent < 100)
        self.assertIn("Gọi lại", lead.forecast_summary)
        data = {"csrf_token": token, "decision": "revision", "note": "Điều chỉnh số lượng"}
        self.assertEqual(self.url_open(doc_url, data=data).status_code, 200)
        self.env.invalidate_all()
        self.assertEqual(doc.response, "revision")
        task = lead.it_task_ids.filtered(lambda t: t.it_task_kind == "consultation_followup")
        self.assertEqual(len(task.activity_ids), 1)
        self.url_open(doc_url, data=data)
        self.assertEqual(len(task.activity_ids), 1)
        lead.write({"document_content": "Phiên bản điều chỉnh", "document_amount": 800})
        lead.action_publish_customer_document()
        latest = lead.customer_document_ids[:1]
        self.assertEqual(latest.version, 2)
        self.assertEqual(self.url_open(doc_url, data=data).status_code, 400)
        self.assertEqual(self.url_open(f"{case_url}/{latest.id}", data=dict(data, decision="confirmed")).status_code, 200)
        self.env.invalidate_all()
        self.assertEqual(latest.response, "confirmed")
        lead.customer_portal_enabled = False
        self.assertEqual(self.url_open(doc_url).status_code, 404)
