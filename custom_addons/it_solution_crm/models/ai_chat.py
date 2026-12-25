import json
import unicodedata

import requests
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ItSolutionAiChatMessage(models.Model):
    _name = "it.solution.ai.chat.message"
    _description = "Lịch sử hội thoại trợ lý AI"
    _order = "id asc"

    user_id = fields.Many2one(
        "res.users",
        string="Người dùng",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        ondelete="cascade",
    )
    role = fields.Selection(
        [
            ("user", "Người dùng"),
            ("assistant", "Trợ lý AI"),
        ],
        string="Vai trò",
        required=True,
        default="user",
    )
    content = fields.Text("Nội dung", required=True)
    provider_status = fields.Selection(
        [
            ("local", "Dữ liệu nội bộ"),
            ("success", "AI kết nối ngoài"),
            ("failed", "Kết nối ngoài lỗi - dùng dữ liệu nội bộ"),
        ],
        string="Nguồn trả lời",
        default="local",
    )
    links_json = fields.Text("Liên kết bản ghi")

    def _serialize_message(self):
        self.ensure_one()
        provider_labels = dict(self._fields["provider_status"].selection)
        links = []
        if self.links_json:
            try:
                parsed = json.loads(self.links_json)
                if isinstance(parsed, list):
                    links = parsed
            except (TypeError, ValueError):
                links = []
        timestamp = ""
        if self.create_date:
            local_dt = fields.Datetime.context_timestamp(self, self.create_date)
            timestamp = local_dt.strftime("%H:%M")
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content or "",
            "provider_status": self.provider_status or "local",
            "provider_label": provider_labels.get(
                self.provider_status, "Dữ liệu nội bộ"
            ),
            "links": links,
            "created_at": timestamp,
        }

    @api.model
    def _get_user_history(self, limit=40):
        records = self.search(
            [("user_id", "=", self.env.uid)],
            order="id desc",
            limit=limit,
        )
        chat_helper = self.env["it.solution.ai.chat"]
        return {
            "messages": [item._serialize_message() for item in reversed(records)],
            "quick_prompts": chat_helper._quick_prompts(),
            "user_name": self.env.user.name,
            "provider_configured": chat_helper._is_llm_configured(),
        }

    @api.model
    def _record_exchange(self, question):
        clean_question = (question or "").strip()
        if not clean_question:
            raise UserError(_("Hãy nhập câu hỏi cần tra cứu."))
        if len(clean_question) > 2000:
            raise UserError(_("Câu hỏi vượt quá 2000 ký tự, vui lòng rút gọn."))

        recent = self.search(
            [("user_id", "=", self.env.uid)],
            order="id desc",
            limit=6,
        )
        history_messages = [
            {"role": item.role, "content": item.content or ""}
            for item in reversed(recent)
        ]

        chat_helper = self.env["it.solution.ai.chat"]
        result = chat_helper._answer_question(
            clean_question, history_messages=history_messages
        )
        created = self.create(
            [
                {
                    "user_id": self.env.uid,
                    "role": "user",
                    "content": clean_question,
                    "provider_status": "local",
                },
                {
                    "user_id": self.env.uid,
                    "role": "assistant",
                    "content": result["text"],
                    "provider_status": result["provider_status"],
                    "links_json": json.dumps(result["links"], ensure_ascii=False),
                },
            ]
        )
        return {
            "user_message": created[0]._serialize_message(),
            "assistant_message": created[1]._serialize_message(),
            "provider_configured": chat_helper._is_llm_configured(),
            "quick_prompts": chat_helper._quick_prompts(),
        }

    @api.model
    def _clear_user_history(self):
        records = self.search([("user_id", "=", self.env.uid)])
        records.unlink()
        return self._get_user_history()


class ItSolutionAiChat(models.TransientModel):
    _name = "it.solution.ai.chat"
    _description = "Trợ lý AI hỏi nhanh dữ liệu QLKH và QLCV"

    question = fields.Char("Câu hỏi")
    answer = fields.Html("Câu trả lời", readonly=True)
    conversation_html = fields.Html("Lịch sử hội thoại", readonly=True)
    provider_status = fields.Selection(
        [
            ("local", "Dữ liệu nội bộ"),
            ("success", "AI kết nối ngoài"),
            ("failed", "Kết nối ngoài lỗi - dùng dữ liệu nội bộ"),
        ],
        string="Nguồn trả lời",
        default="local",
        readonly=True,
    )
    context_json = fields.Text("Ngữ cảnh nghiệp vụ đã dùng", readonly=True)
    message_count = fields.Integer("Số câu đã hỏi", default=0, readonly=True)

    def _compute_display_name(self):
        for record in self:
            record.display_name = _("Trợ lý AI hỏi nhanh")

    def _config_param(self, key):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_str("it_solution_crm.%s" % key)
        )

    @api.model
    def _is_llm_configured(self):
        return bool(self._config_param("ai_endpoint") and self._config_param("ai_api_key"))

    @api.model
    def _quick_prompts(self):
        prompts = [
            "Công việc nào đang quá hạn?",
            "Tiến độ dự án CNTT?",
            "Công việc của tôi?",
        ]
        if self.env["crm.lead"].has_access("read"):
            prompts.extend(
                [
                    "Khách hàng nào tiềm năng nhất?",
                    "Hồ sơ nào đang chờ phê duyệt?",
                    "Tổng doanh thu kỳ vọng?",
                ]
            )
        if self.env["nhan_vien"].has_access("read"):
            prompts.append("Danh sách nhân sự?")
        return prompts

    @staticmethod
    def _normalize(text):
        value = unicodedata.normalize("NFD", (text or "").lower())
        return "".join(char for char in value if unicodedata.category(char) != "Mn")

    @staticmethod
    def _selection_label(record, field_name, value):
        return dict(record._fields[field_name].selection).get(
            value, value or "Chưa xác định"
        )

    @staticmethod
    def _format_money(amount):
        return ("{:,.0f}".format(amount or 0)).replace(",", ".")

    def _build_business_context(self):
        leads = self.env["crm.lead"]
        if leads.has_access("read"):
            leads = leads.search(
                [("type", "=", "opportunity"), ("solution_type", "!=", False)],
                order="write_date desc",
            )

        tasks = self.env["project.task"]
        if tasks.has_access("read"):
            tasks = tasks.search(
                [("it_task_kind", "!=", False)],
                order="date_deadline asc, id desc",
            )

        projects = self.env["project.project"]
        if projects.has_access("read"):
            projects = projects.search(
                [("is_it_consulting_project", "=", True)],
                order="write_date desc, id desc",
            )

        sessions = self.env["it.consultation.session"]
        if sessions.has_access("read"):
            sessions = sessions.search([], order="consulted_at desc, id desc")

        employees = self.env["nhan_vien"]
        if employees.has_access("read"):
            employees = employees.search([], order="id desc")

        state_counts = {}
        grade_counts = {}
        sales_workload_map = {}
        for lead in leads:
            label = self._selection_label(
                lead, "consulting_state", lead.consulting_state
            )
            state_counts[label] = state_counts.get(label, 0) + 1
            grade_label = self._selection_label(lead, "lead_grade", lead.lead_grade)
            grade_counts[grade_label] = grade_counts.get(grade_label, 0) + 1
            if lead.consulting_state not in ("won", "lost"):
                sales_key = lead.user_id.display_name or "Chưa phân công"
                row = sales_workload_map.setdefault(
                    sales_key,
                    {"name": sales_key, "open_count": 0, "hot_count": 0, "revenue": 0.0},
                )
                row["open_count"] += 1
                if lead.lead_grade == "hot":
                    row["hot_count"] += 1
                row["revenue"] += lead.expected_revenue or 0.0

        top_potential_leads = leads.filtered(
            lambda item: item.consulting_state not in ("won", "lost")
        ).sorted(
            key=lambda item: (item.lead_score or 0.0, item.expected_revenue or 0.0),
            reverse=True,
        )[:8]

        task_counts = {}
        sla_counts = {}
        for task in tasks:
            status_label = self._selection_label(task, "it_status", task.it_status)
            sla_label = self._selection_label(task, "sla_status", task.sla_status)
            task_counts[status_label] = task_counts.get(status_label, 0) + 1
            sla_counts[sla_label] = sla_counts.get(sla_label, 0) + 1

        overdue_tasks = tasks.filtered(lambda item: item.sla_status == "overdue")[:8]
        all_my_tasks = tasks.filtered(
            lambda item: self.env.uid in item.user_ids.ids
            and item.it_status not in ("done", "cancelled")
        )
        my_tasks = all_my_tasks[:8]
        all_pending_approvals = leads.filtered(
            lambda item: item.approval_state == "pending"
        )
        pending_approvals = all_pending_approvals[:8]

        employee_rows = []
        for emp in employees[:20]:
            latest_history = emp.lich_su_cong_tac_ids[:1]
            unit_role = ""
            if latest_history:
                parts = [
                    p
                    for p in (
                        latest_history.chuc_vu_id.ten_chuc_vu,
                        latest_history.don_vi_id.ten_don_vi,
                    )
                    if p
                ]
                unit_role = " - ".join(parts)
            employee_rows.append(
                {
                    "id": emp.id,
                    "name": emp.ho_va_ten or emp.display_name,
                    "code": emp.ma_dinh_danh or "",
                    "email": emp.email or "",
                    "user_name": emp.user_id.display_name or "",
                    "unit_role": unit_role,
                }
            )

        return {
            "generated_at": fields.Datetime.to_string(fields.Datetime.now()),
            "summary": {
                "opportunity_count": len(leads),
                "expected_revenue": sum(leads.mapped("expected_revenue")),
                "project_count": len(projects),
                "task_count": len(tasks),
                "my_open_task_count": len(all_my_tasks),
                "pending_approval_count": len(all_pending_approvals),
                "consultation_count": len(sessions),
                "completed_consultation_count": len(
                    sessions.filtered(lambda s: s.state == "done")
                ),
                "purchased_consultation_count": len(
                    sessions.filtered(lambda s: s.purchase_outcome == "ordered")
                ),
                "employee_count": len(employees),
                "opportunity_states": state_counts,
                "grade_counts": grade_counts,
                "task_states": task_counts,
                "sla_states": sla_counts,
            },
            "pending_approvals": [
                {
                    "id": lead.id,
                    "opportunity": lead.name,
                    "customer": lead.partner_id.display_name,
                    "manager": lead.manager_user_id.display_name,
                }
                for lead in pending_approvals
            ],
            "overdue_tasks": [
                {
                    "id": task.id,
                    "task": task.name,
                    "opportunity": task.crm_lead_id.name,
                    "assignees": ", ".join(task.user_ids.mapped("name")),
                    "deadline": fields.Date.to_string(
                        fields.Datetime.to_datetime(task.date_deadline).date()
                    )
                    if task.date_deadline
                    else "",
                }
                for task in overdue_tasks
            ],
            "my_tasks": [
                {
                    "id": task.id,
                    "task": task.name,
                    "status": self._selection_label(task, "it_status", task.it_status),
                    "sla": self._selection_label(task, "sla_status", task.sla_status),
                    "deadline": fields.Date.to_string(
                        fields.Datetime.to_datetime(task.date_deadline).date()
                    )
                    if task.date_deadline
                    else "",
                }
                for task in my_tasks
            ],
            "projects": [
                {
                    "id": proj.id,
                    "name": proj.name,
                    "customer": proj.partner_id.display_name or "",
                    "progress": round(proj.completion_rate or 0.0, 1),
                    "task_count": proj.it_task_total,
                    "done_count": proj.it_task_done,
                    "overdue_count": proj.it_task_overdue,
                    "members": ", ".join(proj.team_member_ids.mapped("name")),
                }
                for proj in projects[:10]
            ],
            "opportunities": [
                {
                    "id": lead.id,
                    "name": lead.name,
                    "customer": lead.partner_id.display_name,
                    "state": self._selection_label(
                        lead, "consulting_state", lead.consulting_state
                    ),
                    "solution_type": self._selection_label(
                        lead, "solution_type", lead.solution_type
                    ),
                    "expected_revenue": lead.expected_revenue,
                    "lead_score": round(lead.lead_score or 0.0, 1),
                    "lead_grade": self._selection_label(
                        lead, "lead_grade", lead.lead_grade
                    ),
                    "salesperson": lead.user_id.display_name,
                    "presales": lead.presales_user_id.display_name,
                    "manager": lead.manager_user_id.display_name,
                }
                for lead in leads[:12]
            ],
            "top_potential_leads": [
                {
                    "id": lead.id,
                    "name": lead.name,
                    "customer": lead.partner_id.display_name,
                    "score": round(lead.lead_score or 0.0, 1),
                    "grade": self._selection_label(lead, "lead_grade", lead.lead_grade),
                    "expected_revenue": lead.expected_revenue,
                    "salesperson": lead.user_id.display_name,
                }
                for lead in top_potential_leads
            ],
            "sales_workload": sorted(
                sales_workload_map.values(),
                key=lambda item: (-item["open_count"], item["name"]),
            ),
            "sessions": [
                {
                    "id": sess.id,
                    "name": sess.name,
                    "customer": sess.partner_id.display_name or "",
                    "consultant": sess.consultant_user_id.display_name or "",
                    "result": self._selection_label(
                        sess, "outcome", sess.outcome
                    ),
                    "purchase_outcome": self._selection_label(
                        sess, "purchase_outcome", sess.purchase_outcome
                    ),
                }
                for sess in sessions[:6]
            ],
            "employees": employee_rows,
        }

    def _find_mentioned_opportunity(self, question, opportunities):
        normalized_question = self._normalize(question)
        for opportunity in opportunities:
            candidates = (opportunity["name"], opportunity["customer"])
            for candidate in candidates:
                normalized_candidate = self._normalize(candidate)
                important_words = [
                    word
                    for word in normalized_candidate.split()
                    if len(word) >= 5 and word not in ("cong", "demo", "khach", "ty")
                ]
                if any(word in normalized_question for word in important_words):
                    return opportunity
        return False

    def _find_mentioned_employee(self, question, employees):
        normalized_question = self._normalize(question)
        for emp in employees:
            normalized_name = self._normalize(emp["name"])
            if normalized_name and normalized_name in normalized_question:
                return emp
            if emp["code"] and self._normalize(emp["code"]) in normalized_question:
                return emp
        return False

    @staticmethod
    def _make_link(label, res_model, res_id, meta=""):
        return {
            "label": label,
            "res_model": res_model,
            "res_id": res_id,
            "meta": meta,
        }

    def _local_structured_answer(self, question, context):
        normalized = self._normalize(question)
        summary = context["summary"]
        opportunity = self._find_mentioned_opportunity(
            question, context["opportunities"]
        )
        employee = self._find_mentioned_employee(question, context["employees"])

        if opportunity and any(
            phrase in normalized
            for phrase in ("phu trach", "ai lam", "sales", "presales", "trang thai", "chi tiet")
        ):
            lines = [
                "%s đang ở bước %s (giải pháp %s, doanh thu %s)."
                % (
                    opportunity["name"],
                    opportunity["state"],
                    opportunity["solution_type"],
                    self._format_money(opportunity["expected_revenue"]),
                ),
                "- Sales: %s" % (opportunity["salesperson"] or "Chưa phân công"),
                "- Presales: %s" % (opportunity["presales"] or "Chưa phân công"),
                "- Trưởng phòng: %s" % (opportunity["manager"] or "Chưa phân công"),
            ]
            links = [
                self._make_link(
                    opportunity["name"],
                    "crm.lead",
                    opportunity["id"],
                    opportunity["state"],
                )
            ]
            return {"text": "\n".join(lines), "links": links}

        if employee:
            lines = [
                "Nhân sự %s (%s):"
                % (employee["name"], employee["code"] or "Chưa có mã"),
                "- Chức vụ/Đơn vị: %s" % (employee["unit_role"] or "Chưa cập nhật"),
                "- Tài khoản Odoo: %s" % (employee["user_name"] or "Chưa gán"),
                "- Email: %s" % (employee["email"] or "Chưa cập nhật"),
            ]
            links = [
                self._make_link(
                    employee["name"],
                    "nhan_vien",
                    employee["id"],
                    employee["code"],
                )
            ]
            return {"text": "\n".join(lines), "links": links}

        if any(
            phrase in normalized
            for phrase in ("viec cua toi", "cong viec cua toi", "my task", "toi can lam")
        ):
            items = context["my_tasks"]
            total = summary.get("my_open_task_count", len(items))
            header = "Bạn hiện có %s công việc IT đang mở" % total
            header += " (hiển thị %s gần nhất):" % len(items) if total > len(items) else ":"
            lines = [header]
            if not items:
                lines.append("- Không có công việc đang chờ hoặc đang xử lý.")
            for item in items:
                lines.append(
                    "- %s [%s | %s]%s"
                    % (
                        item["task"],
                        item["status"],
                        item["sla"],
                        (" - hạn %s" % item["deadline"]) if item["deadline"] else "",
                    )
                )
            links = [
                self._make_link(item["task"], "project.task", item["id"], item["status"])
                for item in items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "qua han" in normalized or "tre han" in normalized or "sla" in normalized:
            items = context["overdue_tasks"]
            overdue_count = summary["sla_states"].get("Quá hạn", 0)
            lines = ["Có %s công việc quá hạn SLA:" % overdue_count]
            if not items:
                lines.append("- Không có công việc quá hạn.")
            for item in items:
                lines.append(
                    "- %s - %s - hạn %s"
                    % (
                        item["task"],
                        item["assignees"] or "Chưa phân công",
                        item["deadline"] or "Chưa có",
                    )
                )
            links = [
                self._make_link(item["task"], "project.task", item["id"], item["deadline"])
                for item in items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "phe duyet" in normalized or "cho duyet" in normalized:
            items = context["pending_approvals"]
            total = summary.get("pending_approval_count", len(items))
            header = "Có %s cơ hội đang chờ phê duyệt" % total
            header += " (hiển thị %s gần nhất):" % len(items) if total > len(items) else ":"
            lines = [header]
            if not items:
                lines.append("- Không có cơ hội đang chờ phê duyệt.")
            for item in items:
                lines.append(
                    "- %s - người duyệt: %s"
                    % (item["opportunity"], item["manager"] or "Chưa phân công")
                )
            links = [
                self._make_link(
                    item["opportunity"], "crm.lead", item["id"], item["manager"]
                )
                for item in items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "du an" in normalized or "tien do" in normalized or "project" in normalized:
            items = context["projects"]
            total = summary.get("project_count", len(items))
            header = "Hiện có %s dự án tư vấn IT trong phạm vi truy cập" % total
            header += " (hiển thị %s dự án gần nhất):" % len(items) if total > len(items) else ":"
            lines = [header]
            if not items:
                lines.append("- Không có dự án tư vấn IT khả dụng.")
            for item in items:
                lines.append(
                    "- %s: %.0f%% (%s/%s hoàn thành, %s quá hạn)"
                    % (
                        item["name"],
                        item["progress"],
                        item["done_count"],
                        item["task_count"],
                        item["overdue_count"],
                    )
                )
            links = [
                self._make_link(
                    item["name"],
                    "project.project",
                    item["id"],
                    "%.0f%%" % item["progress"],
                )
                for item in items[:6]
            ]
            return {"text": "\n".join(lines), "links": links}

        if any(
            phrase in normalized
            for phrase in ("phan bo", "dong deu", "can bang", "tai sales", "chia khach")
        ):
            workloads = context.get("sales_workload", [])
            lines = ["Tình hình phân bổ cơ hội đang mở theo nhân sự Sales:"]
            if not workloads:
                lines.append("- Chưa có dữ liệu phân bổ khả dụng trong phạm vi truy cập.")
            for row in workloads:
                lines.append(
                    "- %s: %s cơ hội đang mở (%s Hạng A, doanh thu %s)"
                    % (
                        row["name"],
                        row["open_count"],
                        row["hot_count"],
                        self._format_money(row["revenue"]),
                    )
                )
            return {"text": "\n".join(lines), "links": []}

        if any(
            phrase in normalized
            for phrase in ("tiem nang", "cham diem", "hang a", "diem cao")
        ):
            items = context.get("top_potential_leads", [])
            grade_text = ", ".join(
                "%s: %s" % (label, count)
                for label, count in summary.get("grade_counts", {}).items()
            )
            lines = [
                "Top cơ hội tiềm năng đang mở (%s):"
                % (grade_text or "Chưa chấm điểm")
            ]
            if not items:
                lines.append("- Không có cơ hội đang mở khả dụng.")
            for item in items[:6]:
                lines.append(
                    "- %s: %.0fđ (%s) - %s"
                    % (
                        item["name"],
                        item["score"],
                        item["grade"],
                        item["salesperson"] or "Chưa phân công",
                    )
                )
            links = [
                self._make_link(
                    item["name"],
                    "crm.lead",
                    item["id"],
                    "%.0fđ" % item["score"],
                )
                for item in items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "phien tu van" in normalized or "tu van" in normalized or "danh gia" in normalized:
            items = context["sessions"]
            lines = [
                "Có %s phiên tư vấn (%s đã hoàn tất, %s đã đồng ý mua)."
                % (
                    summary["consultation_count"],
                    summary["completed_consultation_count"],
                    summary["purchased_consultation_count"],
                )
            ]
            for item in items[:5]:
                lines.append(
                    "- %s (%s): %s - %s"
                    % (
                        item["name"],
                        item["customer"] or "Khách lẻ",
                        item["result"],
                        item["purchase_outcome"],
                    )
                )
            links = [
                self._make_link(
                    item["name"],
                    "it.consultation.session",
                    item["id"],
                    item["result"],
                )
                for item in items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if any(
            phrase in normalized
            for phrase in ("nhan su", "nhan vien", "hrm", "phong ban")
        ):
            items = context["employees"]
            lines = ["Hiện có %s nhân sự HRM trong hệ thống:" % summary["employee_count"]]
            for item in items[:10]:
                lines.append(
                    "- %s (%s)%s"
                    % (
                        item["name"],
                        item["code"] or "-",
                        (" - %s" % item["unit_role"]) if item["unit_role"] else "",
                    )
                )
            links = [
                self._make_link(item["name"], "nhan_vien", item["id"], item["code"])
                for item in items[:6]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "doanh thu" in normalized or "gia tri" in normalized:
            lines = [
                "Tổng doanh thu kỳ vọng hiện tại là %s trên %s cơ hội."
                % (
                    self._format_money(summary["expected_revenue"]),
                    summary["opportunity_count"],
                )
            ]
            for item in context["opportunities"][:5]:
                lines.append(
                    "- %s: %s (%s)"
                    % (
                        item["name"],
                        self._format_money(item["expected_revenue"]),
                        item["state"],
                    )
                )
            links = [
                self._make_link(
                    item["name"],
                    "crm.lead",
                    item["id"],
                    self._format_money(item["expected_revenue"]),
                )
                for item in context["opportunities"][:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "cong viec" in normalized or "task" in normalized:
            states = ", ".join(
                "%s: %s" % (label, count)
                for label, count in summary["task_states"].items()
            )
            lines = [
                "Có %s công việc IT (%s)." % (summary["task_count"], states or "Chưa có"),
            ]
            source_items = context["overdue_tasks"] or context["my_tasks"]
            links = [
                self._make_link(item["task"], "project.task", item["id"], item.get("deadline", ""))
                for item in source_items[:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        if "co hoi" in normalized or "khach hang" in normalized or "pipeline" in normalized:
            states = ", ".join(
                "%s: %s" % (label, count)
                for label, count in summary["opportunity_states"].items()
            )
            lines = [
                "Có %s cơ hội tư vấn IT (%s)."
                % (summary["opportunity_count"], states or "Chưa có"),
            ]
            links = [
                self._make_link(item["name"], "crm.lead", item["id"], item["state"])
                for item in context["opportunities"][:5]
            ]
            return {"text": "\n".join(lines), "links": links}

        lines = [
            "Tóm tắt nhanh toàn hệ thống:",
            "- QLKH: %s cơ hội (doanh thu kỳ vọng %s), %s phiên tư vấn"
            % (
                summary["opportunity_count"],
                self._format_money(summary["expected_revenue"]),
                summary["consultation_count"],
            ),
            "- QLCV: %s dự án IT, %s công việc (%s quá hạn)"
            % (
                summary["project_count"],
                summary["task_count"],
                summary["sla_states"].get("Quá hạn", 0),
            ),
            "- QLNS: %s nhân viên HRM" % summary["employee_count"],
            "Gợi ý hỏi: 'Công việc nào đang quá hạn?', 'Tiến độ dự án IT?', 'Hồ sơ nào đang chờ phê duyệt?', 'Danh sách nhân sự HRM?'.",
        ]
        return {"text": "\n".join(lines), "links": []}

    def _local_answer(self, question, context):
        structured = self._local_structured_answer(question, context)
        return self._plain_text_to_html(structured["text"])

    def _call_llm(self, question, context, history_messages=None):
        endpoint = self._config_param("ai_endpoint")
        api_key = self._config_param("ai_api_key")
        model = self._config_param("ai_model") or "gpt-4o-mini"
        if not endpoint or not api_key:
            return False

        messages = [
            {
                "role": "system",
                "content": (
                    "Bạn là trợ lý quản trị phòng tư vấn giải pháp IT (QLKH - QLCV - QLNS). "
                    "Chỉ trả lời bằng dữ liệu JSON được cung cấp, không suy đoán. Trả lời "
                    "tiếng Việt ngắn gọn, rõ ý, nêu số liệu và tên bản ghi liên quan."
                ),
            }
        ]
        if history_messages:
            for item in history_messages[-6:]:
                if item.get("role") in ("user", "assistant") and item.get("content"):
                    messages.append(
                        {"role": item["role"], "content": item["content"]}
                    )
        messages.append(
            {
                "role": "user",
                "content": "Câu hỏi: %s\nDữ liệu nghiệp vụ: %s"
                % (question, json.dumps(context, ensure_ascii=False)),
            }
        )

        payload = {
            "model": model,
            "temperature": 0.1,
            "messages": messages,
        }
        response = requests.post(
            endpoint,
            headers={
                "Authorization": "Bearer %s" % api_key,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=25,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("choices", [{}])[0].get("message", {}).get("content")

    @staticmethod
    def _plain_text_to_html(text):
        lines = [line for line in (text or "").split("\n") if line.strip()]
        if not lines:
            return Markup("<p></p>")
        if len(lines) == 1:
            return Markup("<p>%s</p>") % escape(lines[0])
        html_parts = [Markup("<p>%s</p>") % escape(lines[0])]
        bullet_lines = [line[2:] if line.startswith("- ") else line for line in lines[1:]]
        if any(line.startswith("- ") for line in lines[1:]):
            items = Markup("").join(
                Markup("<li>%s</li>") % escape(item) for item in bullet_lines
            )
            html_parts.append(Markup("<ul>%s</ul>") % items)
        else:
            for extra in bullet_lines:
                html_parts.append(Markup("<p>%s</p>") % escape(extra))
        return Markup("").join(html_parts)

    @api.model
    def _answer_question(self, question, history_messages=None):
        context = self._build_business_context()
        local_result = self._local_structured_answer(question, context)
        text = local_result["text"]
        links = local_result["links"]
        provider_status = "local"
        try:
            llm_answer = self._call_llm(
                question, context, history_messages=history_messages
            )
            if llm_answer:
                text = llm_answer.strip()
                provider_status = "success"
        except Exception:
            provider_status = "failed"
        return {
            "text": text,
            "html": self._plain_text_to_html(text),
            "provider_status": provider_status,
            "links": links,
            "context": context,
        }

    def action_ask(self):
        self.ensure_one()
        question = (self.question or "").strip()
        if not question:
            raise UserError(_("Hãy nhập câu hỏi cần tra cứu."))

        result = self._answer_question(question)
        answer = result["html"]

        history = Markup(self.conversation_html or "")
        history += Markup(
            '<div class="o_it_ai_chat_msg_user"><b>Bạn:</b> %s</div>'
        ) % escape(question)
        history += Markup(
            '<div class="o_it_ai_chat_msg_bot"><b>Trợ lý:</b> %s</div>'
        ) % Markup(answer)
        self.write(
            {
                "question": False,
                "answer": answer,
                "conversation_html": history,
                "provider_status": result["provider_status"],
                "context_json": json.dumps(
                    result["context"], ensure_ascii=False, indent=2
                ),
                "message_count": self.message_count + 1,
            }
        )
        return True

    def action_clear(self):
        self.write(
            {
                "question": False,
                "answer": False,
                "conversation_html": False,
                "provider_status": "local",
                "context_json": False,
                "message_count": 0,
            }
        )
        return True
