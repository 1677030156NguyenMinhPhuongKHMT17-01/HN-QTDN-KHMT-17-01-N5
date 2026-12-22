import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionQlnsDashboard extends Component {
    static template = "it_solution_crm.QlnsDashboard";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            error: "",
            lastUpdated: "",
            activeDimTab: "unit",
            data: null,
        });

        onWillStart(async () => {
            await this.loadDashboard();
        });
    }

    async loadDashboard() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const payload = await this.mutex.exec(() =>
                rpc("/it_solution_crm/dashboard/qlns", {})
            );
            this.state.data = payload || null;
            this.state.lastUpdated = new Date().toLocaleTimeString("vi-VN", {
                hour: "2-digit",
                minute: "2-digit",
            });
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tải dữ liệu nhân sự. Vui lòng thử lại.";
        } finally {
            this.state.loading = false;
        }
    }

    refreshDashboard() {
        this.loadDashboard();
    }

    setDimTab(tab) {
        this.state.activeDimTab = tab;
    }

    get activeDimRows() {
        const d = this.state.data;
        if (!d) {
            return [];
        }
        if (this.state.activeDimTab === "cert") {
            return d.cert_breakdown || [];
        }
        if (this.state.activeDimTab === "hometown") {
            return d.hometown_breakdown || [];
        }
        return d.unit_breakdown || [];
    }

    formatNumber(val) {
        return Math.round(Number(val || 0)).toLocaleString("vi-VN");
    }

    openActionXmlId(xmlId) {
        if (!xmlId) {
            return;
        }
        this.action.doAction(xmlId);
    }

    openEmployeesByDomain(title, domain = []) {
        if (!this.state.data?.user?.can_read_employee) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "nhan_vien",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain,
        });
    }

    openRecord(resModel, resId) {
        if (!resId) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            res_id: resId,
            views: [[false, "form"]],
        });
    }
}

registry
    .category("actions")
    .add("it_solution_crm.qlns_dashboard", ItSolutionQlnsDashboard);
