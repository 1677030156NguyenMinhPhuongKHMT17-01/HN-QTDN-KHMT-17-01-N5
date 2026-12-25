import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class ItSolutionTaskGantt extends Component {
    static template = "it_solution_crm.TaskGantt";

    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.state = proxy({
            loading: true,
            actingTaskId: 0,
            error: "",
            scale: "week",
            anchorDate: "",
            groupId: "",
            userId: "",
            kanbanStatus: "",
            search: "",
            data: null,
        });

        onWillStart(async () => {
            await this.loadGantt();
        });
    }

    async loadGantt() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const payload = await this.mutex.exec(() =>
                rpc("/it_solution_crm/qlcv/gantt", {
                    filters: {
                        scale: this.state.scale,
                        anchor_date: this.state.anchorDate,
                        group_id: this.state.groupId ? Number(this.state.groupId) : 0,
                        user_id: this.state.userId ? Number(this.state.userId) : 0,
                        kanban_status: this.state.kanbanStatus,
                        search: this.state.search,
                    },
                })
            );
            this.state.data = payload || null;
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể tải dữ liệu biểu đồ Gantt.";
        } finally {
            this.state.loading = false;
        }
    }

    setScale(scale) {
        if (this.state.scale === scale) {
            return;
        }
        this.state.scale = scale;
        this.loadGantt();
    }

    shiftRange(direction) {
        const current = this.state.anchorDate || this.state.data?.range?.anchor || "";
        const base = current ? new Date(current + "T00:00:00") : new Date();
        const stepDays = this.state.scale === "day" ? 7 : this.state.scale === "month" ? 30 : 14;
        base.setDate(base.getDate() + direction * stepDays);
        const yyyy = base.getFullYear();
        const mm = String(base.getMonth() + 1).padStart(2, "0");
        const dd = String(base.getDate()).padStart(2, "0");
        this.state.anchorDate = `${yyyy}-${mm}-${dd}`;
        this.loadGantt();
    }

    resetToday() {
        this.state.anchorDate = "";
        this.loadGantt();
    }

    onFilterChange() {
        this.loadGantt();
    }

    onSearchKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.loadGantt();
        }
    }

    filterByStatus(statusKey) {
        this.state.kanbanStatus =
            this.state.kanbanStatus === statusKey ? "" : statusKey;
        this.loadGantt();
    }

    async triggerTaskAction(taskId, actionName, ev) {
        ev.stopPropagation();
        if (!taskId || this.state.actingTaskId) {
            return;
        }
        this.state.actingTaskId = taskId;
        this.state.error = "";
        try {
            await this.mutex.exec(() =>
                rpc("/it_solution_crm/qlcv/task_action", {
                    task_id: taskId,
                    action: actionName,
                })
            );
            await this.loadGantt();
        } catch (err) {
            this.state.error =
                err?.data?.message ||
                err?.message ||
                "Không thể cập nhật trạng thái công việc.";
        } finally {
            this.state.actingTaskId = 0;
        }
    }

    getBarClass(statusKey) {
        const map = {
            todo: "is-todo",
            in_progress: "is-progress",
            waiting_approval: "is-approval",
            done: "is-done",
            overdue: "is-overdue",
        };
        return map[statusKey] || "is-todo";
    }

    openTask(taskId) {
        if (!taskId) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "project.task",
            res_id: taskId,
            views: [[false, "form"]],
        });
    }

    createNewTask() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Tạo công việc mới",
            res_model: "project.task",
            views: [[false, "form"]],
            context: { default_it_task_kind: "site_survey" },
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
    .add("it_solution_crm.task_gantt", ItSolutionTaskGantt);
