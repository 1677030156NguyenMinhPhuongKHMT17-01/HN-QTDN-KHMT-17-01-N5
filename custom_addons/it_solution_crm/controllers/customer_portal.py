from werkzeug.exceptions import BadRequest, NotFound

from odoo import fields, http
from odoo.http import request


class ConsultingPortal(http.Controller):
    def _leads(self, lead_id=None):
        partner = request.env.user.partner_id
        domain = [("partner_id", "=", partner.id), ("customer_portal_enabled", "=", True),
                  ("type", "=", "opportunity"), ("company_id", "in", [False, request.env.company.id])]
        if lead_id is not None:
            domain.append(("id", "=", lead_id))
        return request.env["crm.lead"].sudo().search(domain)

    @http.route("/my/it-consulting", type="http", auth="user", methods=["GET"])
    def index(self):
        return request.render("it_solution_crm.customer_cases", {"leads": self._leads()})

    def _case(self, lead_id):
        lead = self._leads(lead_id)
        if not lead:
            raise NotFound()
        return lead

    def _documents(self, lead):
        return lead.customer_document_ids.filtered(lambda d: d.partner_id == request.env.user.partner_id)

    @http.route("/my/it-consulting/<int:lead_id>", type="http", auth="user", methods=["GET"])
    def detail(self, lead_id):
        lead = self._case(lead_id)
        return request.render("it_solution_crm.customer_case", {"lead": lead, "docs": self._documents(lead)})

    @http.route("/my/it-consulting/<int:lead_id>/<int:doc_id>", type="http", auth="user", methods=["GET", "POST"])
    def document(self, lead_id, doc_id, decision=None, note="", **kw):
        lead = self._case(lead_id)
        docs = self._documents(lead)
        doc = docs.filtered(lambda d: d.id == doc_id)
        if not doc:
            raise NotFound()
        current = docs.filtered(lambda d: d.kind == doc.kind)[:1] == doc
        if request.httprequest.method == "POST":
            lead.lock_for_update()
            doc.lock_for_update()
            if not current or decision not in ("confirmed", "revision"):
                raise BadRequest()
            if decision == "revision" and not (note or "").strip():
                raise BadRequest("Vui lòng nhập nội dung cần chỉnh sửa.")
            if not doc.response:
                doc.write({"response": decision, "note": (note or "").strip()[:4000],
                           "responded_at": fields.Datetime.now()})
                text = f"{request.env.user.partner_id.name}: {dict(doc._fields['response'].selection)[decision]} · {dict(doc._fields['kind'].selection)[doc.kind]} v{doc.version}. {doc.note or ''}"
                lead.message_post(body=text, subtype_xmlid="mail.mt_note")
                if decision == "revision":
                    task = lead._create_it_task("consultation_followup", f"Xử lý phản hồi - {lead.name}")
                    task.activity_schedule("mail.mail_activity_data_todo", summary="Khách yêu cầu chỉnh sửa",
                                           user_id=lead.user_id.id or lead.create_uid.id)
                    task.message_post(body=text, subtype_xmlid="mail.mt_note")
            return request.redirect(f"/my/it-consulting/{lead.id}/{doc.id}")
        if doc.kind == "quote" and not doc.viewed_at:
            doc.write({"viewed_at": fields.Datetime.now()})
        return request.render("it_solution_crm.customer_document", {"lead": lead, "doc": doc, "current": current})
