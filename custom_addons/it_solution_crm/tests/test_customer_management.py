from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase


class TestCustomerManagement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_user = cls.env.ref("base.group_user")
        user_group = cls.env.ref("it_solution_crm.group_it_solution_user")
        manager_group = cls.env.ref("it_solution_crm.group_it_solution_manager")

        cls.sales_a = cls.env["res.users"].create(
            {
                "name": "Kinh doanh Test A",
                "login": "cm.sales.a@test.local",
                "email": "cm.sales.a@test.local",
                "group_ids": [(6, 0, [base_user.id, user_group.id])],
            }
        )
        cls.sales_b = cls.env["res.users"].create(
            {
                "name": "Kinh doanh Test B",
                "login": "cm.sales.b@test.local",
                "email": "cm.sales.b@test.local",
                "group_ids": [(6, 0, [base_user.id, user_group.id])],
            }
        )
        cls.manager = cls.env["res.users"].create(
            {
                "name": "Quản lý Test CM",
                "login": "cm.manager@test.local",
                "email": "cm.manager@test.local",
                "group_ids": [(6, 0, [base_user.id, manager_group.id])],
            }
        )

    def test_customer_360_profile_vip_lifecycle_and_churn_risk(self):
        today = fields.Date.context_today(self.env.user)
        partner = self.env["res.partner"].create(
            {
                "name": "Công ty Kiểm thử 360 VIP",
                "is_company": True,
                "is_it_customer": True,
                "email": "vip360@test.local",
                "phone": "0909888777",
                "account_manager_id": self.sales_a.id,
                "customer_since": today - timedelta(days=5),
                "next_care_date": today + timedelta(days=20),
            }
        )
        self.assertEqual(partner.customer_tier, "prospect")
        self.assertEqual(partner.customer_lifecycle, "prospect")

        # Recent first purchase -> New customer & Loyal tier
        p1 = self.env["it.customer.purchase"].create(
            {
                "partner_id": partner.id,
                "purchase_date": today,
                "solution_type": "network",
                "summary": "Gói hạ tầng Wi-Fi 6 đợt 1",
                "amount": 180000000.0,
                "salesperson_id": self.sales_a.id,
            }
        )
        self.assertTrue(p1.name.startswith("DHIT/"))
        self.assertEqual(partner.customer_lifecycle, "new")
        self.assertEqual(partner.customer_tier, "loyal")

        # Second purchase -> Returning customer & VIP tier (>= 300M total)
        self.env["it.customer.purchase"].create(
            {
                "partner_id": partner.id,
                "purchase_date": today - timedelta(days=60),
                "solution_type": "server",
                "summary": "Gói máy chủ mở rộng",
                "amount": 160000000.0,
                "salesperson_id": self.sales_a.id,
            }
        )
        self.assertEqual(partner.customer_lifecycle, "returning")
        self.assertEqual(partner.customer_tier, "vip")
        self.assertAlmostEqual(partner.it_total_spent, 340000000.0)

        # Open critical ticket + negative care feedback -> High churn risk
        self.env["it.customer.ticket"].create(
            {
                "partner_id": partner.id,
                "title": "Sự cố mất kết nối máy chủ",
                "ticket_type": "technical_issue",
                "severity": "critical",
                "csat_score": "1",
                "description": "Khách phản ánh không truy cập được ứng dụng.",
                "owner_id": self.sales_a.id,
            }
        )
        care = self.env["it.customer.care"].create(
            {
                "subject": "Gọi xử lý sự cố khẩn",
                "partner_id": partner.id,
                "owner_id": self.sales_a.id,
                "care_type": "call",
                "customer_sentiment": "negative",
                "state": "planned",
                "scheduled_at": fields.Datetime.now() - timedelta(days=2),
            }
        )
        care.action_complete()
        partner.write({"next_care_date": today - timedelta(days=5)})
        self.assertEqual(partner.churn_risk_level, "high")
        self.assertGreaterEqual(partner.churn_risk_score, 60)

    def test_sales_pipeline_six_stages_and_kanban_drag_drop(self):
        self.env["crm.lead"]._ensure_pipeline_stages()
        stage_1 = self.env.ref("crm.stage_lead1")
        stage_2 = self.env.ref("it_solution_crm.stage_it_contacted")
        stage_3 = self.env.ref("crm.stage_lead2")
        stage_4 = self.env.ref("crm.stage_lead3")
        stage_won = self.env.ref("crm.stage_lead4")
        stage_lost = self.env.ref("it_solution_crm.stage_it_lost")

        self.assertEqual(stage_1.name, "Khách hàng tiềm năng")
        self.assertEqual(stage_2.name, "Đã liên hệ")
        self.assertEqual(stage_3.name, "Đang tư vấn")
        self.assertEqual(stage_4.name, "Đang đàm phán")
        self.assertEqual(stage_won.name, "Thành công")
        self.assertEqual(stage_lost.name, "Thất bại")
        self.assertTrue(stage_won.is_won)
        self.assertTrue(stage_lost.fold)

        partner = self.env["res.partner"].create(
            {"name": "Khách hàng Pipeline 6 Bước", "is_company": True}
        )
        lead = (
            self.env["crm.lead"]
            .with_user(self.sales_a)
            .create(
                {
                    "name": "Triển khai mạng & Camera 6 bước",
                    "type": "opportunity",
                    "partner_id": partner.id,
                    "user_id": self.sales_a.id,
                    "solution_type": "network",
                    "expected_revenue": 240000000.0,
                    "site_survey_required": True,
                }
            )
        )
        self.assertEqual(lead.stage_id, stage_1)
        self.assertTrue(partner.is_it_customer)

        lead.with_user(self.sales_a).write({"stage_id": stage_2.id})
        self.assertEqual(lead.consulting_state, "qualified")

        lead.with_user(self.sales_a).write({"stage_id": stage_3.id})
        self.assertEqual(lead.consulting_state, "survey")

        lead.with_user(self.sales_a).write({"stage_id": stage_4.id})
        self.assertEqual(lead.consulting_state, "approval")

        lead.with_user(self.sales_a).write({"stage_id": stage_won.id})
        self.assertEqual(lead.consulting_state, "won")
        self.assertEqual(lead.probability, 100)
        won_purchase = self.env["it.customer.purchase"].search(
            [("lead_id", "=", lead.id)]
        )
        self.assertEqual(len(won_purchase), 1)
        self.assertAlmostEqual(won_purchase.amount, 240000000.0)

        lead.with_user(self.sales_a).write({"stage_id": stage_lost.id})
        self.assertEqual(lead.consulting_state, "lost")
        self.assertEqual(lead.probability, 0)

    def test_customer_care_calls_periodic_callbacks_and_email(self):
        today = fields.Date.context_today(self.env.user)
        now = fields.Datetime.now()
        partner = self.env["res.partner"].create(
            {
                "name": "Khách hàng Chăm sóc CSKH",
                "is_company": True,
                "is_it_customer": True,
                "email": "care@test.local",
                "account_manager_id": self.sales_a.id,
                "care_cycle_days": 30,
                "next_care_date": today + timedelta(days=1),
            }
        )

        # Callback reminder cron (idempotent)
        cb = self.env["it.customer.care"].with_user(self.sales_a).create(
            {
                "subject": "Gọi lại báo giá tháng 12",
                "partner_id": partner.id,
                "owner_id": self.sales_a.id,
                "care_type": "callback",
                "scheduled_at": now + timedelta(hours=2),
                "callback_at": now + timedelta(hours=2),
                "call_result": "callback_requested",
                "state": "planned",
            }
        )
        self.env["it.customer.care"]._cron_remind_callbacks()
        self.env["it.customer.care"]._cron_remind_callbacks()
        self.assertTrue(cb.callback_reminded)
        self.assertEqual(len(cb.activity_ids), 1)

        # Periodic care cron + completion auto-schedules next cycle
        self.env["it.customer.care"]._cron_schedule_periodic_care()
        self.env["it.customer.care"]._cron_schedule_periodic_care()
        periodic = self.env["it.customer.care"].search(
            [("partner_id", "=", partner.id), ("care_type", "=", "periodic_care")]
        )
        self.assertEqual(len(periodic), 1)
        periodic.with_user(self.sales_a).action_complete()
        self.assertEqual(periodic.state, "done")
        next_periodic = self.env["it.customer.care"].search(
            [
                ("partner_id", "=", partner.id),
                ("care_type", "=", "periodic_care"),
                ("state", "=", "planned"),
            ]
        )
        self.assertEqual(len(next_periodic), 1)

        # Care email validation + send + chatter log + mail.mail queue
        email_care = self.env["it.customer.care"].with_user(self.sales_a).create(
            {
                "subject": "Thư hỏi thăm định kỳ",
                "partner_id": partner.id,
                "owner_id": self.sales_a.id,
                "care_type": "email",
                "email_to": False,
                "summary": False,
            }
        )
        email_care.write({"email_to": " ", "email_body": False, "summary": False})
        with self.assertRaises(UserError):
            email_care.action_send_care_email()

        email_care.write(
            {
                "email_to": "care@test.local",
                "email_subject": "Báo cáo định kỳ hệ thống Wi-Fi",
                "email_body": "<p>Hệ thống hoạt động ổn định.</p>",
            }
        )
        email_care.action_send_care_email()
        self.assertEqual(email_care.state, "done")
        self.assertTrue(email_care.email_sent_at)
        queued_mail = self.env["mail.mail"].sudo().search(
            [("model", "=", "it.customer.care"), ("res_id", "=", email_care.id)]
        )
        self.assertEqual(len(queued_mail), 1)

        # Calendar meeting link
        email_care.action_create_calendar_meeting()
        self.assertTrue(email_care.calendar_event_id)

    def test_customer_tickets_workflow_sla_and_churn_impact(self):
        partner = self.env["res.partner"].create(
            {
                "name": "Khách hàng Khiếu nại SLA",
                "is_company": True,
                "is_it_customer": True,
                "account_manager_id": self.sales_a.id,
            }
        )
        ticket = (
            self.env["it.customer.ticket"]
            .with_user(self.sales_a)
            .create(
                {
                    "title": "Camera mất tín hiệu khu B",
                    "partner_id": partner.id,
                    "owner_id": self.sales_a.id,
                    "ticket_type": "complaint",
                    "severity": "critical",
                    "description": "4 camera mất hình từ sáng.",
                }
            )
        )
        self.assertTrue(ticket.name.startswith("KNPH/"))
        self.assertTrue(ticket.sla_deadline)
        self.assertEqual(partner.it_open_ticket_count, 1)

        ticket.action_start_processing()
        self.assertEqual(ticket.state, "in_progress")
        ticket.action_wait_customer()
        self.assertEqual(ticket.state, "waiting_customer")

        with self.assertRaises(UserError):
            ticket.action_resolve()

        ticket.write(
            {
                "resolution_note": "Đã thay bộ nguồn switch PoE mới và kiểm tra ổn định.",
                "csat_score": "5",
            }
        )
        ticket.action_resolve()
        self.assertEqual(ticket.state, "resolved")
        self.assertTrue(ticket.resolved_at)
        ticket.action_close()
        self.assertEqual(ticket.state, "closed")
        self.assertEqual(partner.it_open_ticket_count, 0)

    def test_customer_analytics_summary_rbac_and_views(self):
        p_a = self.env["res.partner"].create(
            {
                "name": "Khách riêng Sales A",
                "is_company": True,
                "is_it_customer": True,
                "account_manager_id": self.sales_a.id,
                "is_vip_manual": True,
            }
        )
        p_b = self.env["res.partner"].create(
            {
                "name": "Khách riêng Sales B",
                "is_company": True,
                "is_it_customer": True,
                "account_manager_id": self.sales_b.id,
                "is_vip_manual": True,
            }
        )
        ticket_b = self.env["it.customer.ticket"].with_user(self.sales_b).create(
            {
                "title": "Phiếu riêng Sales B",
                "partner_id": p_b.id,
                "owner_id": self.sales_b.id,
                "description": "Nội dung riêng tư của B.",
            }
        )

        # Sales A cannot read Sales B's ticket (RBAC isolation)
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.env["it.customer.ticket"].with_user(self.sales_a).browse(
                ticket_b.id
            ).read(["title"])

        summary_a = (
            self.env["res.partner"]
            .with_user(self.sales_a)
            ._get_customer_analytics_summary({})
        )
        self.assertFalse(summary_a["user"]["is_manager"])
        vip_ids_a = [row["id"] for row in summary_a["vip_customers"]]
        self.assertIn(p_a.id, vip_ids_a)
        self.assertNotIn(p_b.id, vip_ids_a)

        summary_mgr = (
            self.env["res.partner"]
            .with_user(self.manager)
            ._get_customer_analytics_summary({})
        )
        self.assertTrue(summary_mgr["user"]["is_manager"])
        self.assertEqual(len(summary_mgr["pipeline_funnel"]), 6)
        self.assertEqual(len(summary_mgr["revenue_forecast_months"]), 3)
        summary_mgr_filtered = (
            self.env["res.partner"]
            .with_user(self.manager)
            ._get_customer_analytics_summary({"search": "Khách riêng"})
        )
        vip_ids_mgr = [row["id"] for row in summary_mgr_filtered["vip_customers"]]
        self.assertIn(p_a.id, vip_ids_mgr)
        self.assertIn(p_b.id, vip_ids_mgr)

        # Verify custom XML views render cleanly
        for model_name, view_xmlid, vtype in [
            ("res.partner", "it_solution_crm.view_it_customer_360_form", "form"),
            ("res.partner", "it_solution_crm.view_it_customer_kanban", "kanban"),
            ("res.partner", "it_solution_crm.view_it_customer_list", "list"),
            ("it.customer.purchase", False, "form"),
            ("it.customer.purchase", False, "list"),
            ("it.customer.care", False, "kanban"),
            ("it.customer.care", False, "calendar"),
            ("it.customer.care", False, "form"),
            ("it.customer.ticket", False, "kanban"),
            ("it.customer.ticket", False, "form"),
        ]:
            vid = self.env.ref(view_xmlid).id if view_xmlid else False
            rendered = self.env[model_name].get_view(view_id=vid, view_type=vtype)
            self.assertIn("arch", rendered)

    def test_demo_customer_management_seeding_idempotent_and_preserves_100(self):
        it_customers = self.env["res.partner"].search_count([("is_it_customer", "=", True)])
        purchases = self.env["it.customer.purchase"].search_count([])
        cares = self.env["it.customer.care"].search_count([])
        tickets = self.env["it.customer.ticket"].search_count([])
        stages = self.env["crm.stage"].search_count([])

        self.assertGreaterEqual(it_customers, 100)
        self.assertGreaterEqual(purchases, 20)
        self.assertGreaterEqual(cares, 25)
        self.assertGreaterEqual(tickets, 10)
        self.assertEqual(stages, 6)

        analytics = self.env["res.partner"]._get_customer_analytics_summary({})
        self.assertGreater(analytics["kpis"]["vip_count"], 0)
        self.assertGreater(analytics["kpis"]["new_customers"], 0)
        self.assertGreater(analytics["kpis"]["returning_customers"], 0)
        self.assertGreater(analytics["kpis"]["high_churn_count"], 0)
        self.assertTrue(analytics["churn_watchlist"])

        # Re-run demo seeding and verify idempotency + exact 100 invariants
        self.env["crm.lead"]._create_it_solution_demo_data()
        self.assertEqual(self.env["it.customer.purchase"].search_count([]), purchases)
        self.assertEqual(self.env["it.customer.care"].search_count([]), cares)
        self.assertEqual(self.env["it.customer.ticket"].search_count([]), tickets)
        self.assertEqual(
            self.env["crm.lead"].search_count(
                [("type", "=", "opportunity"), ("solution_type", "!=", False)]
            ),
            100,
        )
        self.assertEqual(self.env["it.consultation.session"].search_count([]), 100)
        self.assertEqual(
            self.env["project.task"].search_count([("it_task_kind", "!=", False)]),
            100,
        )
        self.assertEqual(
            self.env["project.project"].search_count(
                [("is_it_consulting_project", "=", True)]
            ),
            100,
        )
