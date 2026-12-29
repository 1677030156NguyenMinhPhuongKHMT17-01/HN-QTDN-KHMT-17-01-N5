import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase


class FakeResponse:
    def __init__(self, payload=None):
        self.payload = payload or {}

    def raise_for_status(self):
        return True

    def json(self):
        return self.payload


class TestCrmAutomation(TransactionCase):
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
        self.employee = self.env["nhan_vien"].create(
            {
                "ma_dinh_danh": "test-sales-it",
                "ho_ten_dem": "Nguyễn Văn",
                "ten": "Test",
                "ngay_sinh": "1995-01-01",
                "user_id": self.env.user.id,
            }
        )
        self.partner = self.env["res.partner"].create(
            {"name": "Công ty khách hàng kiểm thử"}
        )

    def _create_lead(self):
        return self.env["crm.lead"].create(
            {
                "name": "Triển khai Wi-Fi văn phòng",
                "type": "opportunity",
                "partner_id": self.partner.id,
                "user_id": self.env.user.id,
                "solution_type": "network",
                "requirements_summary": "Wi-Fi ổn định cho 50 nhân viên",
                "presales_user_id": self.env.user.id,
                "manager_user_id": self.env.user.id,
            }
        )

    def test_new_opportunity_creates_initial_contact_task(self):
        lead = self._create_lead()

        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "initial_contact"
        )
        self.assertEqual(len(task), 1)
        self.assertEqual(task.crm_lead_id, lead)
        self.assertEqual(task.partner_id, self.partner)
        self.assertIn(self.env.user, task.user_ids)
        self.assertEqual(lead.hr_employee_id, self.employee)

    def test_survey_trigger_is_idempotent(self):
        lead = self._create_lead()
        survey_at = fields.Datetime.now() + timedelta(days=3)

        lead.write({"site_survey_required": True, "site_survey_at": survey_at})
        lead.write({"site_survey_at": survey_at + timedelta(hours=1)})

        tasks = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "site_survey"
        )
        self.assertEqual(len(tasks), 1)

    def test_quotation_trigger_sets_two_day_follow_up(self):
        lead = self._create_lead()
        sent_at = fields.Datetime.now()

        lead.write({"quotation_sent_at": sent_at})

        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "quotation_followup"
        )
        self.assertEqual(len(task), 1)
        self.assertEqual(
            fields.Datetime.to_datetime(task.date_deadline).date(),
            sent_at.date() + timedelta(days=2),
        )

    def test_full_presales_workflow_creates_expected_tasks(self):
        lead = self._create_lead()

        lead.action_confirm_requirements()
        self.assertEqual(lead.consulting_state, "solution")
        self.assertEqual(
            len(lead.it_task_ids.filtered(lambda task: task.it_task_kind == "solution_design")),
            1,
        )

        lead.solution_summary = "Hai access point Wi-Fi 6 và một gateway quản trị."
        lead.action_submit_for_approval()
        self.assertEqual(lead.approval_state, "pending")

        lead.action_approve_solution()
        self.assertEqual(lead.approval_state, "approved")
        self.assertEqual(
            len(lead.it_task_ids.filtered(lambda task: task.it_task_kind == "quotation")),
            1,
        )

        lead.action_mark_quotation_sent()
        self.assertEqual(lead.consulting_state, "quotation")
        lead.action_confirm_customer_acceptance()
        self.assertEqual(lead.consulting_state, "won")
        self.assertEqual(
            len(lead.it_task_ids.filtered(lambda task: task.it_task_kind == "handover")),
            1,
        )

    def test_completing_survey_creates_solution_design_task(self):
        lead = self._create_lead()
        lead.write(
            {
                "site_survey_required": True,
                "site_survey_at": fields.Datetime.now() + timedelta(days=2),
            }
        )
        lead.action_confirm_requirements()

        survey_task = lead.it_task_ids.filtered(
            lambda task: task.it_task_kind == "site_survey"
        )
        survey_task.action_complete_it_task()

        self.assertEqual(survey_task.it_status, "done")
        self.assertEqual(lead.consulting_state, "solution")
        self.assertEqual(
            len(lead.it_task_ids.filtered(lambda task: task.it_task_kind == "solution_design")),
            1,
        )

    def test_overdue_cron_schedules_one_alert(self):
        lead = self._create_lead()
        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "initial_contact"
        )
        task.date_deadline = fields.Datetime.now() - timedelta(days=1)

        self.env["project.task"]._cron_schedule_overdue_alerts()
        self.env["project.task"]._cron_schedule_overdue_alerts()

        self.assertTrue(task.sla_alerted)
        self.assertEqual(task.sla_status, "overdue")
        activities = task.activity_ids.filtered(
            lambda activity: activity.summary == "Công việc tư vấn IT đã quá hạn"
        )
        self.assertEqual(len(activities), 1)

    def test_ai_analysis_uses_local_fallback_without_api_config(self):
        lead = self._create_lead()
        lead.write(
            {
                "ai_requirement_input": "Khach can Wi-Fi on dinh cho van phong 80 nguoi"
            }
        )

        lead.action_ai_analyze_requirement()

        self.assertEqual(lead.solution_type, "network")
        self.assertEqual(lead.ai_provider_status, "fallback")
        self.assertTrue(lead.site_survey_required)

    def test_ai_analysis_calls_configured_external_api(self):
        lead = self._create_lead()
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.ai_endpoint", "https://ai.example.test/chat")
        params.set_str("it_solution_crm.ai_api_key", "test-key")
        ai_payload = {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"solution_type":"server","requirements_summary":"Server NAS",'
                            '"site_survey_required":true,'
                            '"solution_summary":"<p>NAS + backup</p>",'
                            '"confidence":0.91}'
                        )
                    }
                }
            ]
        }

        with patch(
            "odoo.addons.it_solution_crm.models.crm_lead.requests.post",
            return_value=FakeResponse(ai_payload),
        ) as post:
            lead.action_ai_analyze_requirement()

        self.assertTrue(post.called)
        self.assertEqual(lead.solution_type, "server")
        self.assertEqual(lead.ai_provider_status, "success")
        self.assertAlmostEqual(lead.ai_confidence, 0.91)

    def test_ai_chat_answers_overdue_question_from_live_data(self):
        lead = self._create_lead()
        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "initial_contact"
        )
        task.date_deadline = fields.Datetime.now() - timedelta(days=1)
        chat = self.env["it.solution.ai.chat"].create(
            {"question": "Công việc nào đang quá hạn?"}
        )

        chat.action_ask()

        self.assertEqual(chat.provider_status, "local")
        self.assertIn("quá hạn", chat.answer)
        self.assertIn(task.name, chat.answer)
        self.assertEqual(chat.message_count, 1)

    def test_ai_chat_calls_configured_external_api(self):
        self._create_lead()
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.ai_endpoint", "https://ai.example.test/chat")
        params.set_str("it_solution_crm.ai_api_key", "test-key")
        chat = self.env["it.solution.ai.chat"].create(
            {"question": "Tóm tắt tình hình phòng tư vấn"}
        )
        payload = {
            "choices": [
                {
                    "message": {
                        "content": "Hiện có một cơ hội tư vấn đang được theo dõi."
                    }
                }
            ]
        }

        with patch(
            "odoo.addons.it_solution_crm.models.ai_chat.requests.post",
            return_value=FakeResponse(payload),
        ) as post:
            chat.action_ask()

        self.assertTrue(post.called)
        self.assertEqual(chat.provider_status, "success")
        self.assertIn("một cơ hội", chat.answer)

    def test_google_calendar_sync_posts_site_survey_event(self):
        lead = self._create_lead()
        lead.write(
            {
                "site_survey_required": True,
                "site_survey_at": fields.Datetime.now() + timedelta(days=2),
            }
        )
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.google_access_token", "calendar-token")
        params.set_str("it_solution_crm.google_calendar_id", "primary")

        with patch(
            "odoo.addons.it_solution_crm.models.crm_lead.requests.post",
            return_value=FakeResponse(
                {"id": "event-01", "htmlLink": "https://calendar.example/event-01"}
            ),
        ) as post:
            lead.action_sync_site_survey_calendar()

        self.assertTrue(post.called)
        self.assertEqual(lead.calendar_event_id, "event-01")
        self.assertTrue(lead.calendar_synced_at)

    def test_telegram_notification_is_sent_when_configured(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_str("it_solution_crm.telegram_bot_token", "bot-token")
        params.set_str("it_solution_crm.telegram_chat_id", "chat-01")

        with patch(
            "odoo.addons.it_solution_crm.models.project_task.requests.post",
            return_value=FakeResponse({"ok": True}),
        ) as post:
            lead = self._create_lead()

        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "initial_contact"
        )
        self.assertTrue(post.called)
        self.assertTrue(task.telegram_notified_at)

    def test_solution_summary_write_and_ai_analysis_with_tracking_enabled(self):
        lead = self._create_lead().with_context(tracking_disable=False)
        lead.write(
            {
                "ai_requirement_input": "Văn phòng 80 nhân sự cần nâng cấp Wi-Fi và tách VLAN",
                "solution_summary": "<p>Đề xuất 8 AP Wi-Fi 6 và Switch PoE.</p>",
            }
        )
        self.env.flush_all()
        self.env.cr.precommit.run()

        lead.action_ai_analyze_requirement()
        self.env.flush_all()
        self.env.cr.precommit.run()

        self.assertEqual(lead.solution_type, "network")
        self.assertEqual(lead.ai_provider_status, "fallback")
        self.assertTrue(lead.solution_summary)

    def test_report_views_and_ai_wizard_views_compatible_with_odoo20(self):
        view_ids = (
            self.env["ir.model.data"]
            .sudo()
            .search(
                [
                    ("module", "=", "it_solution_crm"),
                    ("model", "=", "ir.ui.view"),
                ]
            )
            .mapped("res_id")
        )
        views = self.env["ir.ui.view"].browse(view_ids)
        for view in views.filtered(lambda item: item.type in ("graph", "pivot")):
            self.assertNotIn('name="id" type="measure"', view.arch_db or "")

        assistant_view = self.env.ref(
            "it_solution_crm.view_it_solution_ai_assistant_form"
        )
        chat_view = self.env.ref("it_solution_crm.view_it_solution_ai_chat_form")
        for form_view, action_name in (
            (assistant_view, "action_analyze"),
            (chat_view, "action_clear"),
        ):
            self.assertIn("<header>", form_view.arch_db or "")
            self.assertIn(action_name, form_view.arch_db or "")
            self.assertNotIn("<footer", form_view.arch_db or "")

        assistant = self.env["it.solution.ai.assistant"].create(
            {"customer_note": "Cần lắp camera giám sát 16 điểm"}
        )
        self.assertEqual(assistant.display_name, "AI phân tích nhu cầu")
        self.assertIs(assistant.action_analyze(), True)
        self.assertEqual(assistant.solution_type, "camera")

        self._create_lead()
        chat = self.env["it.solution.ai.chat"].create(
            {"question": "Tổng doanh thu kỳ vọng?"}
        )
        self.assertEqual(chat.display_name, "Trợ lý AI hỏi nhanh")
        self.assertIs(chat.action_ask(), True)
        self.assertEqual(chat.message_count, 1)
        self.assertIs(chat.action_clear(), True)
        self.assertEqual(chat.message_count, 0)

    def test_stage_and_task_state_sync(self):
        lead = self._create_lead()
        project = self.env["project.project"].create(
            {
                "name": "Dự án kiểm thử đồng bộ",
                "crm_lead_id": lead.id,
                "is_it_consulting_project": True,
            }
        )
        lead.write(
            {
                "site_survey_required": True,
                "site_survey_at": fields.Datetime.now() + timedelta(days=2),
            }
        )
        survey_task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "site_survey"
        )
        self.assertEqual(survey_task.project_id, project)

        lead.action_confirm_requirements()
        self.assertEqual(lead.stage_id, self.env.ref("crm.stage_lead2"))

        survey_task.action_complete_it_task()
        self.assertEqual(survey_task.it_status, "done")
        self.assertEqual(survey_task.state, "1_done")
        self.assertEqual(lead.stage_id, self.env.ref("crm.stage_lead2"))

        lead.solution_summary = "<p>Phương án Wi-Fi 6 chuẩn.</p>"
        lead.action_submit_for_approval()
        self.assertEqual(lead.stage_id, self.env.ref("crm.stage_lead3"))

        lead.action_approve_solution()
        lead.action_mark_quotation_sent()
        self.assertEqual(lead.stage_id, self.env.ref("crm.stage_lead3"))

        lead.action_confirm_customer_acceptance()
        self.assertEqual(lead.stage_id, self.env.ref("crm.stage_lead4"))

    def test_floating_chatbot_persistent_history_and_queries(self):
        lead = self._create_lead()
        project = self.env["project.project"].create(
            {
                "name": "Dự án chatbot E2E",
                "crm_lead_id": lead.id,
                "is_it_consulting_project": True,
                "team_member_ids": [(4, self.env.user.id)],
            }
        )
        task = lead.it_task_ids.filtered(
            lambda item: item.it_task_kind == "initial_contact"
        )
        task.write(
            {
                "project_id": project.id,
                "date_deadline": fields.Datetime.now() - timedelta(days=1),
            }
        )

        msg_model = self.env["it.solution.ai.chat.message"]
        overdue_res = msg_model._record_exchange("Công việc nào đang quá hạn?")
        self.assertIn("quá hạn", overdue_res["assistant_message"]["content"])
        self.assertTrue(
            any(
                link["res_model"] == "project.task" and link["res_id"] == task.id
                for link in overdue_res["assistant_message"]["links"]
            )
        )

        project_res = msg_model._record_exchange("Tiến độ dự án IT?")
        self.assertIn(project.name, project_res["assistant_message"]["content"])
        self.assertTrue(
            any(
                link["res_model"] == "project.project" and link["res_id"] == project.id
                for link in project_res["assistant_message"]["links"]
            )
        )

        hrm_res = msg_model._record_exchange("Danh sách nhân sự HRM?")
        self.assertIn(self.employee.ho_va_ten, hrm_res["assistant_message"]["content"])

        state = msg_model._get_user_history()
        self.assertEqual(len(state["messages"]), 6)

        cleared = msg_model._clear_user_history()
        self.assertEqual(len(cleared["messages"]), 0)

    def test_floating_chatbot_user_isolation_and_rbac(self):
        base_user = self.env.ref("base.group_user")
        presales_group = self.env.ref("it_solution_crm.group_it_solution_presales")
        user_group = self.env.ref("it_solution_crm.group_it_solution_user")
        sales_user = self.env["res.users"].create(
            {
                "name": "Chatbot Sales Test",
                "login": "chatbot.sales@test.local",
                "group_ids": [(6, 0, [base_user.id, user_group.id])],
            }
        )
        presales_user = self.env["res.users"].create(
            {
                "name": "Chatbot Presales Test",
                "login": "chatbot.presales@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )
        allowed_project = self.env["project.project"].create(
            {
                "name": "Dự án Presales được xem",
                "is_it_consulting_project": True,
                "privacy_visibility": "followers",
                "team_member_ids": [(4, presales_user.id)],
            }
        )
        hidden_project = self.env["project.project"].create(
            {
                "name": "Dự án bí mật không được xem",
                "is_it_consulting_project": True,
                "privacy_visibility": "followers",
            }
        )

        self.env.invalidate_all()
        sales_msg_model = self.env["it.solution.ai.chat.message"].with_user(sales_user)
        sales_res = sales_msg_model._record_exchange("Tổng doanh thu kỳ vọng?")
        sales_msg_id = sales_res["assistant_message"]["id"]

        self.env.invalidate_all()
        presales_msg_model = self.env["it.solution.ai.chat.message"].with_user(
            presales_user
        )
        presales_state_before = presales_msg_model._get_user_history()
        self.assertEqual(presales_state_before["messages"], [])
        with self.assertRaises(AccessError):
            presales_msg_model.browse(sales_msg_id).read(["content"])

        presales_res = presales_msg_model._record_exchange("Tiến độ dự án IT?")
        answer_text = presales_res["assistant_message"]["content"]
        self.assertIn(allowed_project.name, answer_text)
        self.assertNotIn(hidden_project.name, answer_text)

    def test_demo_data_scales_to_100_per_module_idempotently(self):
        def collect_counts():
            return {
                "employees": self.env["nhan_vien"].search_count(
                    [("ma_dinh_danh", "!=", "test-sales-it")]
                ),
                "work_histories": self.env["lich_su_cong_tac"].search_count(
                    [("nhan_vien_id.ma_dinh_danh", "!=", "test-sales-it")]
                ),
                "cert_records": self.env["danh_sach_chung_chi_bang_cap"].search_count(
                    [("nhan_vien_id.ma_dinh_danh", "!=", "test-sales-it")]
                ),
                "opportunities": self.env["crm.lead"].search_count(
                    [("type", "=", "opportunity"), ("solution_type", "!=", False)]
                ),
                "consultations": self.env["it.consultation.session"].search_count([]),
                "projects": self.env["project.project"].search_count(
                    [("is_it_consulting_project", "=", True)]
                ),
                "tasks": self.env["project.task"].search_count(
                    [("it_task_kind", "!=", False)]
                ),
            }

        expected = {key: 100 for key in collect_counts()}
        self.assertEqual(collect_counts(), expected)

        self.env["crm.lead"]._create_it_solution_demo_data()
        self.assertEqual(collect_counts(), expected)

        all_projects = self.env["project.project"].search(
            [("is_it_consulting_project", "=", True)]
        )
        self.assertTrue(
            all(proj.privacy_visibility == "followers" for proj in all_projects)
        )

        presales_user = self.env["res.users"].search(
            [("login", "=", "demo.presales@itsolution.local")], limit=1
        )
        self.assertTrue(presales_user)
        presales_projects = self.env["project.project"].with_user(
            presales_user
        ).search_count([("is_it_consulting_project", "=", True)])
        self.assertGreater(presales_projects, 0)
        self.assertLess(presales_projects, 100)

    def test_lead_potential_auto_scoring_and_grades(self):
        cold_partner = self.env["res.partner"].create(
            {"name": "Khách hàng cá nhân khởi đầu", "is_company": False}
        )
        cold_lead = self.env["crm.lead"].create(
            {
                "name": "Cơ hội nhỏ - Nhu cầu sơ bộ",
                "type": "opportunity",
                "partner_id": cold_partner.id,
                "user_id": self.env.user.id,
                "presales_user_id": self.env.user.id,
                "solution_type": "other",
                "expected_revenue": 0,
                "requirements_summary": "Hỏi thêm",
            }
        )
        self.assertLess(cold_lead.lead_score, 50.0)
        self.assertEqual(cold_lead.lead_grade, "cold")

        vip_partner = self.env["res.partner"].create(
            {
                "name": "Công ty Cổ phần VIP Hạ Tầng",
                "is_company": True,
                "phone": "02899998888",
            }
        )
        hot_lead = self.env["crm.lead"].create(
            {
                "name": "Cơ hội trọng điểm - Server & NAS VIP",
                "type": "opportunity",
                "partner_id": vip_partner.id,
                "user_id": self.env.user.id,
                "presales_user_id": self.env.user.id,
                "solution_type": "server",
                "expected_revenue": 320000000,
                "requirements_summary": "Triển khai hệ thống máy chủ ảo hóa và NAS backup cho 150 nhân viên.",
                "consulting_state": "quotation",
                "ai_provider_status": "success",
                "ai_confidence": 0.92,
            }
        )
        self.env["it.consultation.session"].create(
            {
                "lead_id": hot_lead.id,
                "consultant_user_id": self.env.user.id,
                "channel": "onsite",
                "duration_minutes": 45,
                "customer_need": "Cần kiến trúc HA và sao lưu 3-2-1.",
                "advice_summary": "Đã chốt cấu hình 2 node server + NAS RAID6.",
                "outcome": "successful",
                "purchase_outcome": "ordered",
                "customer_rating": "5",
                "state": "done",
            }
        )
        self.assertGreaterEqual(hot_lead.lead_score, 75.0)
        self.assertEqual(hot_lead.lead_grade, "hot")
        self.assertIn("Tổng điểm:", hot_lead.lead_score_summary)

        hot_lead.consulting_state = "lost"
        self.assertLessEqual(hot_lead.lead_score, 30.0)
        self.assertEqual(hot_lead.lead_grade, "cold")

    def test_balanced_lead_auto_assignment_on_create_and_wizard(self):
        base_user = self.env.ref("base.group_user")
        user_group = self.env.ref("it_solution_crm.group_it_solution_user")
        presales_group = self.env.ref("it_solution_crm.group_it_solution_presales")

        sales_pool = self.env["crm.lead"]._get_eligible_sales_users()
        self.assertGreaterEqual(len(sales_pool), 3)

        auto_leads = self.env["crm.lead"].create(
            [
                {
                    "name": "Lead tự phân bổ #%s" % idx,
                    "type": "opportunity",
                    "partner_id": self.partner.id,
                    "solution_type": "network",
                    "expected_revenue": 160000000,
                    "requirements_summary": "Cần lắp đặt Wi-Fi 6 cho tòa nhà văn phòng 6 tầng.",
                }
                for idx in range(len(sales_pool))
            ]
        )
        for lead in auto_leads:
            self.assertTrue(lead.user_id)
            self.assertTrue(lead.presales_user_id)
            self.assertTrue(lead.auto_assigned_at)
            self.assertIn("Phân bổ đồng đều", lead.assignment_note)
            init_task = lead.it_task_ids.filtered(
                lambda item: item.it_task_kind == "initial_contact"
            )
            self.assertEqual(init_task.user_ids, lead.user_id)

        s1, s2, s3 = [
            self.env["res.users"].create(
                {
                    "name": "Sales Balance %s" % i,
                    "login": "sales.balance.%s@test.local" % i,
                    "group_ids": [(6, 0, [base_user.id, user_group.id])],
                }
            )
            for i in range(1, 4)
        ]
        p1, p2 = [
            self.env["res.users"].create(
                {
                    "name": "Presales Balance %s" % i,
                    "login": "presales.balance.%s@test.local" % i,
                    "group_ids": [(6, 0, [base_user.id, presales_group.id])],
                }
            )
            for i in range(1, 3)
        ]
        for idx in range(6):
            self.env["crm.lead"].create(
                {
                    "name": "Lead lệch tải #%s" % idx,
                    "type": "opportunity",
                    "partner_id": self.partner.id,
                    "user_id": s1.id,
                    "presales_user_id": p1.id,
                    "solution_type": "server" if idx < 3 else "device",
                    "expected_revenue": 280000000 if idx < 3 else 20000000,
                    "consulting_state": "quotation" if idx < 3 else "new",
                    "ai_provider_status": "success" if idx < 3 else "none",
                    "ai_confidence": 0.9 if idx < 3 else 0.0,
                }
            )

        wizard = self.env["it.lead.distribution.wizard"].create(
            {
                "scope": "open_rebalance",
                "strategy": "stratified",
                "assign_sales": True,
                "sales_user_ids": [(6, 0, [s1.id, s2.id, s3.id])],
                "assign_presales": True,
                "presales_user_ids": [(6, 0, [p1.id, p2.id])],
            }
        )
        wizard.action_run_distribution()

        open_domain = [
            ("type", "=", "opportunity"),
            ("solution_type", "!=", False),
            ("consulting_state", "not in", ("won", "lost")),
        ]
        sales_counts = [
            self.env["crm.lead"].search_count(open_domain + [("user_id", "=", u.id)])
            for u in (s1, s2, s3)
        ]
        hot_counts = [
            self.env["crm.lead"].search_count(
                open_domain + [("user_id", "=", u.id), ("lead_grade", "=", "hot")]
            )
            for u in (s1, s2, s3)
        ]
        presales_counts = [
            self.env["crm.lead"].search_count(
                open_domain + [("presales_user_id", "=", u.id)]
            )
            for u in (p1, p2)
        ]
        self.assertLessEqual(max(sales_counts) - min(sales_counts), 1)
        self.assertLessEqual(max(hot_counts) - min(hot_counts), 1)
        self.assertLessEqual(max(presales_counts) - min(presales_counts), 1)
        self.assertGreater(wizard.assigned_count, 0)
        self.assertIn("Chênh lệch", wizard.distribution_html)

        with self.assertRaises(AccessError):
            self.env["crm.lead"].with_user(s1).browse(auto_leads[0].id).action_auto_assign_lead()

    def test_chatbot_answers_lead_scoring_and_distribution_queries(self):
        msg_model = self.env["it.solution.ai.chat.message"]
        score_res = msg_model._record_exchange("Khách hàng nào tiềm năng nhất?")
        self.assertIn("Top cơ hội tiềm năng đang mở", score_res["assistant_message"]["content"])
        self.assertTrue(
            any(
                link["res_model"] == "crm.lead"
                for link in score_res["assistant_message"]["links"]
            )
        )

        dist_res = msg_model._record_exchange("Phân bổ khách hàng theo nhân sự?")
        self.assertIn(
            "Tình hình phân bổ cơ hội đang mở theo nhân sự Sales",
            dist_res["assistant_message"]["content"],
        )

    def test_dashboard_summary_and_readable_operation_log(self):
        base_user = self.env.ref("base.group_user")
        user_group = self.env.ref("it_solution_crm.group_it_solution_user")
        presales_group = self.env.ref("it_solution_crm.group_it_solution_presales")

        sales_a = self.env["res.users"].create(
            {
                "name": "Sales Dashboard A",
                "login": "sales.dash.a@test.local",
                "group_ids": [(6, 0, [base_user.id, user_group.id])],
            }
        )
        sales_b = self.env["res.users"].create(
            {
                "name": "Sales Dashboard B",
                "login": "sales.dash.b@test.local",
                "group_ids": [(6, 0, [base_user.id, user_group.id])],
            }
        )
        presales_u = self.env["res.users"].create(
            {
                "name": "Presales Dashboard",
                "login": "presales.dash@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )

        lead_a = self.env["crm.lead"].create(
            {
                "name": "Cơ hội riêng Sales A",
                "type": "opportunity",
                "partner_id": self.partner.id,
                "user_id": sales_a.id,
                "presales_user_id": presales_u.id,
                "solution_type": "network",
                "expected_revenue": 280000000,
                "consulting_state": "approval",
            }
        )
        lead_b = self.env["crm.lead"].create(
            {
                "name": "Cơ hội riêng Sales B",
                "type": "opportunity",
                "partner_id": self.partner.id,
                "user_id": sales_b.id,
                "presales_user_id": presales_u.id,
                "solution_type": "server",
                "expected_revenue": 120000000,
                "consulting_state": "new",
            }
        )

        summary_mgr = self.env["crm.lead"]._get_dashboard_summary()
        self.assertTrue(summary_mgr["user"]["is_manager"])
        self.assertTrue(summary_mgr["user"]["can_distribute"])
        self.assertEqual(len(summary_mgr["pipeline_stages"]), 8)
        self.assertEqual(len(summary_mgr["grade_breakdown"]), 3)
        self.assertGreaterEqual(summary_mgr["kpis"]["open_leads"], 2)

        summary_a = self.env["crm.lead"].with_user(sales_a)._get_dashboard_summary()
        self.assertFalse(summary_a["user"]["is_manager"])
        self.assertFalse(summary_a["user"]["can_distribute"])
        top_ids_a = [row["id"] for row in summary_a["top_leads"]]
        self.assertIn(lead_a.id, top_ids_a)
        self.assertNotIn(lead_b.id, top_ids_a)
        self.assertLessEqual(len(summary_a["sales_workload"]), 1)

        summary_p = self.env["crm.lead"].with_user(presales_u)._get_dashboard_summary()
        self.assertFalse(summary_p["user"]["is_manager"])
        self.assertTrue(summary_p["user"]["can_read_task"])

        self.env["it.operation.log"].log(
            lead_a,
            "update",
            {
                "event": "balanced_assign",
                "user_id": sales_a.id,
                "presales_user_id": presales_u.id,
                "lead_score": 82.0,
                "lead_grade": "hot",
                "strategy": "stratified",
            },
        )
        log_rec = self.env["it.operation.log"].search(
            [("model_name", "=", "crm.lead"), ("record_id", "=", lead_a.id)],
            order="id desc",
            limit=1,
        )
        self.assertEqual(log_rec.model_label, "Khách hàng & Cơ hội")
        self.assertIn("Phân bổ tự động", log_rec.detail_summary)
        self.assertIn("82đ (Hạng A)", log_rec.detail_summary)
        self.assertIn("Sales Dashboard A", log_rec.detail_summary)
        self.assertNotIn("{", log_rec.detail_summary)
        self.assertIn("balanced_assign", log_rec.detail)

        menu_overview = self.env.ref("it_solution_crm.menu_qlkh_overview")
        menu_reports = self.env.ref("it_solution_crm.menu_qlkh_reports_group")
        menu_crm_report = self.env.ref("it_solution_crm.menu_it_solution_crm_report")
        self.assertEqual(
            menu_overview.action,
            self.env.ref("it_solution_crm.action_it_solution_dashboard"),
        )
        self.assertEqual(menu_crm_report.parent_id, menu_reports)

    def test_ui_ux_pro_max_views_and_log_display_name(self):
        lead = self._create_lead()
        log_model = self.env["it.operation.log"]
        self.assertEqual(log_model._rec_name, "record_name")

        log_model.log(lead, "update", {"access_token": False, "stage_id": 1})
        latest_log = log_model.search(
            [("model_name", "=", "crm.lead"), ("record_id", "=", lead.id)],
            order="id desc",
            limit=1,
        )
        self.assertEqual(latest_log.display_name, latest_log.record_name)
        self.assertIn("Mã truy cập portal: Trống", latest_log.detail_summary)
        self.assertIn("Giai đoạn Kanban: 1", latest_log.detail_summary)

        wizard = self.env["it.lead.distribution.wizard"].create({})
        self.assertIn("table-responsive", wizard.distribution_html)
        self.assertIn("bg-danger-subtle", wizard.distribution_html)

        chat = self.env["it.solution.ai.chat"].create({"question": "Tiến độ dự án IT?"})
        chat.action_ask()
        self.assertIn("o_it_ai_chat_msg_user", chat.conversation_html)
        self.assertIn("o_it_ai_chat_msg_bot", chat.conversation_html)

        view_specs = [
            ("nhan_vien", "kanban"),
            ("nhan_vien", "form"),
            ("don_vi", "form"),
            ("chuc_vu", "form"),
            ("chung_chi_bang_cap", "form"),
            ("lich_su_cong_tac", "form"),
            ("danh_sach_chung_chi_bang_cap", "form"),
            ("it.solution.ai.assistant", "form"),
            ("it.solution.ai.chat", "form"),
            ("it.lead.distribution.wizard", "form"),
            ("it.operation.log", "form"),
            ("crm.lead", "form"),
            ("project.task", "form"),
        ]
        for model_name, view_type in view_specs:
            rendered = self.env[model_name].get_view(view_type=view_type)
            self.assertIn("arch", rendered)

    def test_qlcv_and_qlns_dashboards_and_menus(self):
        base_user = self.env.ref("base.group_user")
        presales_group = self.env.ref("it_solution_crm.group_it_solution_presales")
        presales_a = self.env["res.users"].create(
            {
                "name": "Presales Dash A",
                "login": "presales.dash.a@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )
        presales_b = self.env["res.users"].create(
            {
                "name": "Presales Dash B",
                "login": "presales.dash.b@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )
        task_a = self.env["project.task"].create(
            {
                "name": "Khảo sát riêng Presales A",
                "it_task_kind": "site_survey",
                "user_ids": [(6, 0, [presales_a.id])],
            }
        )
        task_b = self.env["project.task"].create(
            {
                "name": "Khảo sát riêng Presales B",
                "it_task_kind": "solution_design",
                "user_ids": [(6, 0, [presales_b.id])],
            }
        )

        qlcv_mgr = self.env["project.task"]._get_qlcv_dashboard_summary()
        self.assertTrue(qlcv_mgr["user"]["is_manager"])
        self.assertGreaterEqual(qlcv_mgr["kpis"]["open_tasks"], 2)
        self.assertEqual(len(qlcv_mgr["sla_breakdown"]), 4)
        self.assertEqual(len(qlcv_mgr["kind_breakdown"]), 8)

        qlcv_a = self.env["project.task"].with_user(presales_a)._get_qlcv_dashboard_summary()
        self.assertFalse(qlcv_a["user"]["is_manager"])
        task_ids_a = [row["id"] for row in qlcv_a["priority_tasks"]]
        self.assertIn(task_a.id, task_ids_a)
        self.assertNotIn(task_b.id, task_ids_a)
        self.assertEqual(len(qlcv_a["assignee_workload"]), 1)

        qlns = self.env["crm.lead"]._get_qlns_dashboard_summary()
        self.assertGreaterEqual(qlns["kpis"]["employee_total"], 100)
        self.assertGreaterEqual(qlns["kpis"]["unit_total"], 1)
        self.assertTrue(qlns["linked_employees"])

        menu_qlcv_overview = self.env.ref("it_solution_crm.menu_qlcv_overview")
        menu_qlns_overview = self.env.ref("it_solution_crm.menu_qlns_overview")
        menu_qlcv_tasks_group = self.env.ref("it_solution_crm.menu_qlcv_tasks_group")
        menu_qlns_records_group = self.env.ref("it_solution_crm.menu_qlns_records_group")
        self.assertEqual(
            menu_qlcv_overview.action,
            self.env.ref("it_solution_crm.action_it_solution_qlcv_dashboard"),
        )
        self.assertEqual(
            menu_qlns_overview.action,
            self.env.ref("it_solution_crm.action_it_solution_qlns_dashboard"),
        )
        self.assertEqual(
            self.env.ref("it_solution_crm.menu_qlcv_tasks").parent_id,
            menu_qlcv_tasks_group,
        )
        self.assertEqual(
            self.env.ref("nhan_su.menu_lich_su_cong_tac").parent_id,
            menu_qlns_records_group,
        )

    def test_vietnamese_localization_messages_and_locale(self):
        admin_user = self.env.ref("base.user_admin")
        company = self.env.ref("base.main_company")
        admin_user.write({"name": "Mitchell Admin", "lang": "en_US", "tz": "UTC"})
        company.write({"name": "YourCompany"})

        result = self.env["crm.lead"]._apply_vietnamese_locale()
        self.assertTrue(result)

        vi_lang = (
            self.env["res.lang"]
            .with_context(active_test=False)
            .search([("code", "=", "vi_VN")], limit=1)
        )
        if vi_lang:
            self.assertTrue(vi_lang.active)
        vnd = self.env.ref("base.VND")
        self.assertTrue(vnd.active)
        self.assertEqual(company.currency_id, vnd)
        self.assertEqual(company.name, "Công ty Giải pháp CNTT")
        self.assertEqual(admin_user.name, "Quản trị hệ thống")
        self.assertEqual(admin_user.lang, "vi_VN")
        self.assertEqual(admin_user.tz, "Asia/Ho_Chi_Minh")

        empty_lead = (
            self.env["crm.lead"]
            .with_context(skip_auto_assign=True)
            .create(
                {
                    "name": "Kiểm thử thông báo tiếng Việt",
                    "partner_name": "Công ty Kiểm thử",
                }
            )
        )
        with self.assertRaisesRegex(
            UserError,
            "Vui lòng nhập nội dung nhu cầu khách hàng để AI phân tích.",
        ):
            empty_lead.action_ai_analyze_requirement()

        calendar_lead = self._create_lead()
        calendar_lead.write(
            {
                "site_survey_required": True,
                "site_survey_at": fields.Datetime.now() + timedelta(days=2),
            }
        )
        self.env["ir.config_parameter"].sudo().set_str(
            "it_solution_crm.google_access_token", ""
        )
        with self.assertRaisesRegex(
            UserError,
            "Chưa cấu hình mã truy cập Google Calendar.",
        ):
            calendar_lead.action_sync_site_survey_calendar()

    def test_demo_dataset_quality_and_completeness(self):
        leads = self.env["crm.lead"].search(
            [("type", "=", "opportunity"), ("solution_type", "!=", False)]
        )
        self.assertEqual(len(leads), 100)
        self.assertTrue(all(lead.source_id for lead in leads))
        self.assertTrue(all(lead.email_from for lead in leads))
        self.assertTrue(all(lead.partner_id.email for lead in leads))
        self.assertFalse(any("Demo #" in (lead.name or "") for lead in leads))

        tasks = self.env["project.task"].search([("it_task_kind", "!=", False)])
        self.assertEqual(len(tasks), 100)
        self.assertFalse(any("Demo #" in (task.name or "") for task in tasks))

        summary = self.env["crm.lead"]._source_effort_summary()
        for period_key in ("all", "quarter"):
            rows = summary[period_key]
            self.assertGreaterEqual(len(rows), 4)
            self.assertFalse(any(row["name"] == "Chưa ghi nguồn" for row in rows))
            self.assertTrue(any(row["hours"] > 0 for row in rows))
            self.assertTrue(any((row["per_win"] or 0) > 0 for row in rows))

        alerts = leads._quotation_alerts()
        self.assertGreaterEqual(len(alerts), 3)

        lost_stage = self.env.ref("it_solution_crm.stage_it_lost")
        self.assertTrue(lost_stage.fold)
        lost_leads = leads.filtered(lambda item: item.consulting_state == "lost")
        self.assertTrue(lost_leads)
        self.assertTrue(all(item.stage_id == lost_stage for item in lost_leads))
        self.assertTrue(all(item.date_closed for item in lost_leads))

        open_cold_leads = leads.filtered(
            lambda item: item.consulting_state not in ("won", "lost")
            and item.lead_grade == "cold"
        )
        self.assertGreaterEqual(len(open_cold_leads), 5)

        ai_leads = leads.filtered(
            lambda item: item.ai_provider_status in ("success", "fallback")
        )
        self.assertTrue(ai_leads)
        self.assertTrue(all((item.ai_requirement_input or "").strip() for item in ai_leads))

        docs = self.env["it.customer.document"].search([])
        self.assertGreaterEqual(len(docs), 10)
        self.assertTrue({"solution", "quote", "acceptance"}.issubset(set(docs.mapped("kind"))))

        sessions = self.env["it.consultation.session"].search([])
        self.assertEqual(len(sessions), 100)
        self.assertIn("done", set(sessions.mapped("state")))
        self.assertIn("draft", set(sessions.mapped("state")))

        doc_count_before = len(docs)
        self.env["crm.lead"]._create_it_solution_demo_data()
        self.assertEqual(self.env["it.customer.document"].search_count([]), doc_count_before)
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




