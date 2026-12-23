import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionDashboard extends Component {
    static template = "it_solution_crm.ItSolutionDashboard";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            error: "",
            lastUpdated: "",
            effortPeriod: "all",
            activeChartTab: "pipeline",
            activeTeamTab: "sales",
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
                rpc("/it_solution_crm/dashboard/summary", {})
            );
            this.state.data = payload || null;
            const now = new Date();
            this.state.lastUpdated = now.toLocaleTimeString("vi-VN", {
                hour: "2-digit",
                minute: "2-digit",
            });
            if (payload?.user?.is_presales && !payload?.user?.is_manager) {
                this.state.activeTeamTab = "presales";
            }
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tải dữ liệu tổng quan. Vui lòng thử lại.";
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

    setTeamTab(tab) {
        this.state.activeTeamTab = tab;
    }

    get activeTeamRows() {
        const data = this.state.data;
        if (!data) {
            return [];
        }
        return this.state.activeTeamTab === "presales"
            ? data.presales_workload || []
            : data.sales_workload || [];
    }

    get activeTeamGap() {
        const data = this.state.data;
        if (!data) {
            return 0;
        }
        return this.state.activeTeamTab === "presales"
            ? data.presales_gap || 0
            : data.sales_gap || 0;
    }

    formatNumber(val) {
        const num = Number(val || 0);
        return Math.round(num).toLocaleString("vi-VN");
    }

    formatCurrency(val) {
        const num = Number(val || 0);
        if (num >= 1_000_000_000) {
            return `${(num / 1_000_000_000).toFixed(2).replace(".", ",")} tỷ đ`;
        }
        if (num >= 1_000_000) {
            return `${Math.round(num / 1_000_000).toLocaleString("vi-VN")} tr đ`;
        }
        return `${Math.round(num).toLocaleString("vi-VN")} đ`;
    }

    getStageSharePct(count) {
        const total = Number(this.state.data?.kpis?.total_leads || 0);
        if (!total) {
            return "0";
        }
        return ((Number(count || 0) * 100) / total).toFixed(1).replace(/\.0$/, "");
    }

    getMemberGradePct(member, key) {
        const total = Number(member?.total || 0);
        if (!total) {
            return 0;
        }
        return Math.round(((Number(member?.[key] || 0) * 100) / total) * 10) / 10;
    }

    get openSharePct() {
        const total = Number(this.state.data?.kpis?.total_leads || 0);
        const open = Number(this.state.data?.kpis?.open_leads || 0);
        return total ? Math.min(100, Math.round((open * 100) / total)) : 0;
    }

    get hotSharePct() {
        const open = Number(this.state.data?.kpis?.open_leads || 0);
        const hot = Number(this.state.data?.kpis?.hot_open_leads || 0);
        return open ? Math.min(100, Math.round((hot * 100) / open)) : 0;
    }

    getStageToneClass(stageKey) {
        const tones = {
            new: "o_it_dashboard_bar_slate",
            qualified: "o_it_dashboard_bar_sky",
            survey: "o_it_dashboard_bar_indigo",
            solution: "o_it_dashboard_bar_violet",
            approval: "o_it_dashboard_bar_amber",
            quotation: "o_it_dashboard_bar_cyan",
            won: "o_it_dashboard_bar_emerald",
            lost: "o_it_dashboard_bar_rose",
        };
        return tones[stageKey] || "o_it_dashboard_bar_indigo";
    }

    getGradeToneClass(gradeKey) {
        const tones = {
            hot: "o_it_dashboard_badge_hot",
            warm: "o_it_dashboard_badge_warm",
            cold: "o_it_dashboard_badge_cold",
        };
        return tones[gradeKey] || "o_it_dashboard_badge_cold";
    }

    openActionXmlId(xmlId) {
        if (!xmlId) {
            return;
        }
        this.action.doAction(xmlId);
    }

    openLeadsByFilter(title, extraDomain = []) {
        if (!this.state.data?.user?.can_read_lead) {
            return;
        }
        const baseDomain = [
            ["type", "=", "opportunity"],
            ["solution_type", "!=", false],
        ];
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "crm.lead",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain: baseDomain.concat(extraDomain),
            context: {
                default_type: "opportunity",
                default_solution_type: "other",
            },
        });
    }

    openTasks(overdueOnly = false) {
        if (!this.state.data?.user?.can_read_task) {
            return;
        }
        const domain = [
            ["it_task_kind", "!=", false],
            ["it_status", "in", ["pending", "in_progress"]],
        ];
        if (overdueOnly) {
            domain.push(["sla_status", "in", ["overdue", "late"]]);
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: overdueOnly ? "Công việc kỹ thuật quá hạn SLA" : "Công việc kỹ thuật đang mở",
            res_model: "project.task",
            views: [
                [false, "list"],
                [false, "kanban"],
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

registry.category("actions").add("it_solution_crm.dashboard", ItSolutionDashboard);
