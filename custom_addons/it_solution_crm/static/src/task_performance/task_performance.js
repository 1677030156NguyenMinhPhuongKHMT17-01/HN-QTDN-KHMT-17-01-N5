import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionTaskPerformance extends Component {
    static template = "it_solution_crm.TaskPerformance";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            error: "",
            period: "all",
            groupId: "",
            data: null,
        });

        onWillStart(async () => {
            await this.loadPerformance();
        });
    }

    async loadPerformance() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const payload = await this.mutex.exec(() =>
                rpc("/it_solution_crm/qlcv/performance", {
                    filters: {
                        period: this.state.period,
                        group_id: this.state.groupId ? Number(this.state.groupId) : 0,
                    },
                })
            );
            this.state.data = payload || null;
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tải thống kê hiệu suất công việc.";
        } finally {
            this.state.loading = false;
        }
    }

    setPeriod(period) {
        if (this.state.period === period) {
            return;
        }
        this.state.period = period;
        this.loadPerformance();
    }

    onGroupChange() {
        this.loadPerformance();
    }

    getTierClass(tier) {
        const map = {
            excellent: "is-excellent",
            good: "is-good",
            needs_improvement: "is-improve",
        };
        return map[tier] || "is-neutral";
    }

    openEmployeeTasks(emp) {
        if (!emp || !emp.user_id) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: `Công việc của ${emp.name}`,
            res_model: "project.task",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain: [
                ["it_task_kind", "!=", false],
                ["parent_id", "=", false],
                ["user_ids", "in", [emp.user_id]],
            ],
        });
    }

    openGroupTasks(group) {
        if (!group || !group.id) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: `Công việc nhóm: ${group.name}`,
            res_model: "project.task",
            views: [
                [false, "kanban"],
                [false, "list"],
                [false, "form"],
            ],
            domain: [
                ["it_task_kind", "!=", false],
                ["parent_id", "=", false],
                ["task_group_id", "=", group.id],
            ],
        });
    }

    openActionXmlId(xmlId) {
        if (!xmlId) {
            return;
        }
        this.action.doAction(xmlId);
    }
}

registry
    .category("actions")
    .add("it_solution_crm.task_performance", ItSolutionTaskPerformance);
