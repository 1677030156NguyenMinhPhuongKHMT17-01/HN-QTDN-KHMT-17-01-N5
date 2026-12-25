import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionCustomerAnalytics extends Component {
    static template = "it_solution_crm.CustomerAnalytics";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            error: "",
            careNotice: "",
            quickCarePartnerId: 0,
            tier: "",
            risk: "",
            industry: "",
            search: "",
            data: null,
        });

        onWillStart(async () => {
            await this.loadAnalytics();
        });
    }

    async loadAnalytics() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const payload = await this.mutex.exec(() =>
                rpc("/it_solution_crm/qlkh/analytics", {
                    filters: {
                        tier: this.state.tier,
                        risk: this.state.risk,
                        industry: this.state.industry,
                        search: this.state.search,
                    },
                })
            );
            this.state.data = payload || null;
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tải dữ liệu phân tích khách hàng.";
        } finally {
            this.state.loading = false;
        }
    }

    onFilterChange() {
        this.loadAnalytics();
    }

    onSearchKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.loadAnalytics();
        }
    }

    resetFilters() {
        this.state.tier = "";
        this.state.risk = "";
        this.state.industry = "";
        this.state.search = "";
        this.loadAnalytics();
    }

    formatNumber(val) {
        return Math.round(Number(val || 0)).toLocaleString("vi-VN");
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

    getTierClass(tier) {
        const map = {
            vip: "is-vip",
            loyal: "is-loyal",
            standard: "is-standard",
            prospect: "is-prospect",
        };
        return map[tier] || "is-prospect";
    }

    getRiskClass(level) {
        const map = {
            high: "is-high",
            medium: "is-medium",
            low: "is-low",
        };
        return map[level] || "is-low";
    }

    async openCustomer360(partnerId, ev) {
        if (ev) {
            ev.stopPropagation();
        }
        if (!partnerId) {
            return;
        }
        const action = await this.orm.call(
            "res.partner",
            "action_open_customer_360",
            [[partnerId]]
        );
        if (action) {
            this.action.doAction(action);
        }
    }

    async scheduleQuickCare(customer, ev) {
        if (ev) {
            ev.stopPropagation();
        }
        if (!customer || !customer.id || this.state.quickCarePartnerId) {
            return;
        }
        this.state.quickCarePartnerId = customer.id;
        this.state.error = "";
        this.state.careNotice = "";
        try {
            const res = await this.mutex.exec(() =>
                rpc("/it_solution_crm/qlkh/quick_care", {
                    partner_id: customer.id,
                    care_type: "callback",
                    subject: `Liên hệ giữ chân khách hàng - ${customer.name}`,
                })
            );
            this.state.careNotice = `Đã tạo lịch nhắc gọi lại ${res?.care_name || ""} cho ${customer.name}.`;
            await this.loadAnalytics();
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tạo lịch chăm sóc nhanh.";
        } finally {
            this.state.quickCarePartnerId = 0;
        }
    }

    openActionXmlId(xmlId) {
        if (!xmlId) {
            return;
        }
        this.action.doAction(xmlId);
    }

    openCustomersByFilter(filterName) {
        const ctx = filterName ? { [`search_default_${filterName}`]: 1 } : {};
        this.action.doAction("it_solution_crm.action_it_customer_360", {
            additionalContext: ctx,
        });
    }
}

registry
    .category("actions")
    .add("it_solution_crm.customer_analytics", ItSolutionCustomerAnalytics);
