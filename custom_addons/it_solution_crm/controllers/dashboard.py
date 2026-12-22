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

    @http.route(
        "/it_solution_crm/dashboard/qlcv",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_qlcv(self):
        return request.env["project.task"]._get_qlcv_dashboard_summary()

    @http.route(
        "/it_solution_crm/dashboard/qlns",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_qlns(self):
        return request.env["crm.lead"]._get_qlns_dashboard_summary()
