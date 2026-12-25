from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase


class TestTaskManagement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_user = cls.env.ref("base.group_user")
        presales_group = cls.env.ref("it_solution_crm.group_it_solution_presales")
        manager_group = cls.env.ref("it_solution_crm.group_it_solution_manager")

        cls.leader_user = cls.env["res.users"].create(
            {
                "name": "Trưởng nhóm Test",
                "login": "tm.leader@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )
        cls.collab_user = cls.env["res.users"].create(
            {
                "name": "Phối hợp Test",
                "login": "tm.collab@test.local",
                "group_ids": [(6, 0, [base_user.id, presales_group.id])],
            }
        )
        cls.manager_user = cls.env["res.users"].create(
            {
                "name": "Quản lý Test",
                "login": "tm.manager@test.local",
                "group_ids": [(6, 0, [base_user.id, manager_group.id])],
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Khách hàng Test QLCV", "is_company": True}
        )
        cls.project = cls.env["project.project"].create(
            {
                "name": "Dự án Test QLCV",
                "is_it_consulting_project": True,
                "privacy_visibility": "followers",
                "team_member_ids": [
                    (
                        6,
                        0,
                        [
                            cls.leader_user.id,
                            cls.collab_user.id,
                            cls.manager_user.id,
                        ],
                    )
                ],
            }
        )
        cls.task_group = cls.env["it.task.group"].create(
            {
                "name": "Nhóm Triển khai Test",
                "code": "GRP-TEST-01",
                "leader_id": cls.leader_user.id,
                "member_ids": [(6, 0, [cls.leader_user.id, cls.collab_user.id])],
            }
        )

    def _create_task(self, **extra):
        today = fields.Date.context_today(self.env["project.task"])
        vals = {
            "name": "Công việc kiểm thử QLCV",
            "project_id": self.project.id,
            "partner_id": self.partner.id,
            "it_task_kind": "site_survey",
            "task_group_id": self.task_group.id,
            "approver_id": self.manager_user.id,
            "date_deadline": fields.Datetime.to_datetime(today + timedelta(days=4)),
        }
        vals.update(extra)
        return self.env["project.task"].create(vals)

    def test_kanban_five_columns_and_drag_drop(self):
        task = self._create_task()
        expanded = self.env["project.task"]._expand_kanban_board_status([], [])
        self.assertEqual(
            expanded,
            ["todo", "in_progress", "waiting_approval", "done", "overdue"],
        )
        self.assertEqual(task.kanban_board_status, "todo")

        task.write({"kanban_board_status": "in_progress"})
        self.assertEqual(task.it_status, "in_progress")
        self.assertEqual(task.kanban_board_status, "in_progress")
        self.assertGreaterEqual(task.progress_percent, 25)

        task.write({"kanban_board_status": "waiting_approval"})
        self.assertEqual(task.it_status, "waiting_approval")
        self.assertEqual(task.state, "04_waiting_normal")
        self.assertEqual(task.kanban_board_status, "waiting_approval")

        task.write({"kanban_board_status": "done"})
        self.assertEqual(task.it_status, "done")
        self.assertEqual(task.state, "1_done")
        self.assertEqual(task.progress_percent, 100)
        self.assertEqual(task.kanban_board_status, "done")

        task.write({"kanban_board_status": "overdue"})
        self.assertEqual(task.sla_status, "overdue")
        self.assertEqual(task.kanban_board_status, "overdue")

        # Dragging back from Overdue extends deadline out of the past so it stays in progress.
        today = fields.Date.context_today(task)
        task.write({"kanban_board_status": "in_progress"})
        self.assertEqual(task.it_status, "in_progress")
        self.assertEqual(task.kanban_board_status, "in_progress")
        self.assertGreaterEqual(
            fields.Datetime.to_datetime(task.date_deadline).date(),
            today,
        )

    def test_task_group_responsible_collaborator_sync_and_rbac(self):
        task = self._create_task()
        self.assertEqual(task.responsible_user_id, self.leader_user)
        self.assertIn(self.collab_user, task.collaborator_ids)
        self.assertIn(self.leader_user, task.user_ids)
        self.assertIn(self.collab_user, task.user_ids)

        self.task_group._compute_group_metrics()
        self.assertEqual(self.task_group.member_count, 2)
        self.assertEqual(self.task_group.task_total, 1)
        self.assertEqual(self.task_group.task_open, 1)
        self.assertEqual(self.task_group.task_done, 0)
        action = self.task_group.action_view_group_tasks()
        self.assertEqual(action["res_model"], "project.task")

        self.env.invalidate_all()
        collab_task = self.env["project.task"].with_user(self.collab_user).browse(task.id)
        collab_task.action_start_it_task()
        self.assertEqual(collab_task.it_status, "in_progress")

    def test_approval_workflow_and_manager_permission(self):
        task = self._create_task(
            responsible_user_id=self.leader_user.id,
            collaborator_ids=[(6, 0, [self.collab_user.id])],
        )
        task.action_start_it_task()
        task.action_submit_task_approval()
        self.assertEqual(task.it_status, "waiting_approval")
        self.assertEqual(task.kanban_board_status, "waiting_approval")

        self.env.invalidate_all()
        with self.assertRaises(UserError):
            self.env["project.task"].with_user(self.collab_user).browse(
                task.id
            ).action_approve_it_task()

        self.env.invalidate_all()
        mgr_task = self.env["project.task"].with_user(self.manager_user).browse(task.id)
        mgr_task.approval_note = "Cần bổ sung sơ đồ chi tiết."
        mgr_task.action_request_task_revision()
        self.assertEqual(mgr_task.it_status, "in_progress")
        self.assertLessEqual(mgr_task.progress_percent, 75)

        mgr_task.action_submit_task_approval()
        mgr_task.action_approve_it_task()
        self.assertEqual(mgr_task.it_status, "done")
        self.assertEqual(mgr_task.progress_percent, 100)

    def test_subtask_generation_progress_and_100_task_invariant(self):
        top_count_before = self.env["project.task"].search_count(
            [("it_task_kind", "!=", False)]
        )
        task = self._create_task(it_task_kind="solution_design")
        self.assertEqual(
            self.env["project.task"].search_count([("it_task_kind", "!=", False)]),
            top_count_before + 1,
        )

        task.action_generate_standard_subtasks()
        self.assertEqual(task.subtask_count, 3)
        task.action_generate_standard_subtasks()
        self.assertEqual(task.subtask_count, 3)

        self.assertTrue(all(not sub.it_task_kind for sub in task.child_ids))
        self.assertEqual(
            self.env["project.task"].search_count([("it_task_kind", "!=", False)]),
            top_count_before + 1,
        )

        task.child_ids[:2].write({"state": "1_done", "it_status": "done"})
        self.assertEqual(task.progress_percent, 67)

    def test_due_soon_alert_cron_idempotency(self):
        today = fields.Date.context_today(self.env["project.task"])
        task = self._create_task(
            date_deadline=fields.Datetime.to_datetime(today + timedelta(days=1))
        )
        self.assertEqual(task.deadline_alert_level, "due_soon")
        self.assertFalse(task.due_soon_alerted)

        self.env["project.task"]._cron_schedule_due_soon_alerts()
        self.assertTrue(task.due_soon_alerted)
        soon_acts = task.activity_ids.filtered(
            lambda a: "sắp đến hạn" in (a.summary or "").lower()
        )
        self.assertEqual(len(soon_acts), 1)

        self.env["project.task"]._cron_schedule_due_soon_alerts()
        soon_acts_after = task.activity_ids.filtered(
            lambda a: "sắp đến hạn" in (a.summary or "").lower()
        )
        self.assertEqual(len(soon_acts_after), 1)

    def test_gantt_performance_endpoints_and_views(self):
        task = self._create_task(
            responsible_user_id=self.leader_user.id,
            collaborator_ids=[(6, 0, [self.collab_user.id])],
        )
        task.action_complete_it_task()

        self.env.invalidate_all()
        gantt_mgr = (
            self.env["project.task"]
            .with_user(self.manager_user)
            ._get_gantt_timeline_data({"scale": "week", "group_id": self.task_group.id})
        )
        self.assertGreaterEqual(gantt_mgr["kpis"]["total"], 1)
        self.assertTrue(any(r["id"] == task.id for r in gantt_mgr["tasks"]))
        self.assertEqual(len(gantt_mgr["range"]["columns"]), 28)

        perf_mgr = (
            self.env["project.task"]
            .with_user(self.manager_user)
            ._get_employee_performance_summary({"period": "all", "group_id": self.task_group.id})
        )
        self.assertGreaterEqual(perf_mgr["kpis"]["done_total"], 1)
        self.assertTrue(any(e["user_id"] == self.leader_user.id for e in perf_mgr["employees"]))

        self.env.invalidate_all()
        perf_user = (
            self.env["project.task"]
            .with_user(self.leader_user)
            ._get_employee_performance_summary({"period": "all"})
        )
        self.assertEqual(len(perf_user["employees"]), 1)
        self.assertEqual(perf_user["employees"][0]["user_id"], self.leader_user.id)

        hidden_project = self.env["project.project"].create(
            {
                "name": "Dự án riêng Test",
                "is_it_consulting_project": True,
                "privacy_visibility": "followers",
                "team_member_ids": [(6, 0, [self.collab_user.id])],
            }
        )
        other_task = self.env["project.task"].create(
            {
                "name": "Việc riêng cộng tác viên khác",
                "project_id": hidden_project.id,
                "it_task_kind": "site_survey",
                "user_ids": [(6, 0, [self.collab_user.id])],
            }
        )
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.env["project.task"].with_user(self.leader_user).browse(other_task.id).read(["name"])

        kanban_ref = self.env.ref("it_solution_crm.view_it_solution_task_kanban")
        cal_ref = self.env.ref("it_solution_crm.view_it_solution_task_calendar")
        self.assertIn("kanban_board_status", self.env["project.task"].get_view(view_id=kanban_ref.id, view_type="kanban")["arch"])
        self.assertIn("planned_date_start", self.env["project.task"].get_view(view_id=cal_ref.id, view_type="calendar")["arch"])
        for vt in ("kanban", "list", "form"):
            self.assertIn("arch", self.env["it.task.group"].get_view(view_type=vt))
