import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionQlcvDashboard extends Component {
    static template = "it_solution_crm.QlcvDashboard";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            error: "",
            lastUpdated: "",
            activeChartTab: "sla",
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
                rpc("/it_solution_crm/dashboard/qlcv", {})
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
                "Không thể tải dữ liệu QLCV. Vui lòng thử lại.";
        } finally {
            this.state.loading = false;
        }
    }

    refreshDashboard() {
        this.loadDashboard();
    }

    setChartTab(tab) {
        this.state.activeChartTab = tab;
    }

    formatNumber(val) {
        return Math.round(Number(val || 0)).toLocaleString("vi-VN");
    }

    getSlaToneClass(key) {
        const map = {
            pending: "o_it_dashboard_bar_sky",
            overdue: "o_it_dashboard_bar_rose",
            on_time: "o_it_dashboard_bar_emerald",
            late: "o_it_dashboard_bar_amber",
        };
        return map[key] || "o_it_dashboard_bar_ocean";
    }

    getSlaBadgeClass(key) {
        if (key === "overdue" || key === "late") {
            return "o_it_dashboard_badge_hot";
        }
        if (key === "on_time") {
            return "o_it_dashboard_badge_ok";
        }
        return "o_it_dashboard_badge_cold";
    }

    openActionXmlId(xmlId) {
        if (!xmlId) {
            return;
        }
        this.action.doAction(xmlId);
    }

    openTasksByFilter(title, extraDomain = []) {
        if (!this.state.data?.user?.can_read_task) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "project.task",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain: [["it_task_kind", "!=", false]].concat(extraDomain),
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
    .add("it_solution_crm.qlcv_dashboard", ItSolutionQlcvDashboard);
