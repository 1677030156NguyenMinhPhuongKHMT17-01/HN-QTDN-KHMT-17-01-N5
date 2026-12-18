from odoo import http
from odoo.http import request


class ItSolutionAiChatController(http.Controller):
    @http.route("/it_solution_crm/ai_chat/state", type="jsonrpc", auth="user", methods=["POST"])
    def ai_chat_state(self):
        return request.env["it.solution.ai.chat.message"]._get_user_history()

    @http.route("/it_solution_crm/ai_chat/ask", type="jsonrpc", auth="user", methods=["POST"])
    def ai_chat_ask(self, question=""):
        return request.env["it.solution.ai.chat.message"]._record_exchange(question)

    @http.route("/it_solution_crm/ai_chat/clear", type="jsonrpc", auth="user", methods=["POST"])
    def ai_chat_clear(self):
        return request.env["it.solution.ai.chat.message"]._clear_user_history()
