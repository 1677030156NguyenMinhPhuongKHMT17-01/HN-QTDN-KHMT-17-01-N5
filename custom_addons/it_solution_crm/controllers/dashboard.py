from odoo import http
from odoo.http import request


class ItSolutionDashboardController(http.Controller):
    @http.route(
        "/it_solution_crm/dashboard/summary",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_summary(self):
        return request.env["crm.lead"]._get_dashboard_summary()
