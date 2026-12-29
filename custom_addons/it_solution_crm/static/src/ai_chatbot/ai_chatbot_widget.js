import { Component, onPatched, onWillStart, proxy, signal } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";

export class AiChatbotWidget extends Component {
    static template = "it_solution_crm.AiChatbotWidget";

    messagesRef = signal.ref();
    inputRef = signal.ref();
    launcherRef = signal.ref();

    setup() {
        this.action = useService("action");
        this.mutex = new Mutex();
        this.shouldScroll = false;
        this.isVisible = Boolean(user.userId && user.isInternalUser);
        this.state = proxy({
            isOpen: false,
            isExpanded: false,
            isLoaded: false,
            isLoading: false,
            canOpenFullPage: false,
            inputText: "",
            messages: [],
            quickPrompts: [],
            providerConfigured: false,
            providerBadge: "",
            userName: user.name || "",
            errorText: "",
        });

        onWillStart(async () => {
            if (this.isVisible) {
                this.state.canOpenFullPage = await user.hasGroup(
                    "it_solution_crm.group_it_solution_user"
                );
            }
        });

        onPatched(() => {
            if (this.shouldScroll) {
                this.shouldScroll = false;
                const container = this.messagesRef();
                if (container) {
                    container.scrollTop = container.scrollHeight;
                }
            }
        });
    }

    async loadHistory() {
        if (!this.isVisible) {
            return;
        }
        try {
            const data = await this.mutex.exec(() =>
                rpc("/it_solution_crm/ai_chat/state", {})
            );
            this.state.messages = data.messages || [];
            this.state.quickPrompts = data.quick_prompts || [];
            this.state.providerConfigured = Boolean(data.provider_configured);
            this.state.providerBadge = data.provider_badge || "";
            this.state.userName = data.user_name || this.state.userName;
            this.state.isLoaded = true;
            this.state.errorText = "";
            this.shouldScroll = true;
        } catch (error) {
            this.state.errorText =
                error?.data?.message ||
                error?.message ||
                "Không thể tải lịch sử hội thoại.";
        }
    }

    async toggleOpen() {
        this.state.isOpen = !this.state.isOpen;
        if (this.state.isOpen) {
            if (!this.state.isLoaded) {
                await this.loadHistory();
            } else {
                this.shouldScroll = true;
            }
            setTimeout(() => {
                this.inputRef()?.focus();
            }, 50);
        }
    }

    closePanel(restoreFocus = false) {
        this.state.isOpen = false;
        if (restoreFocus) {
            setTimeout(() => {
                this.launcherRef()?.focus();
            }, 0);
        }
    }

    onDialogKeydown(ev) {
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.closePanel(true);
        }
    }

    toggleExpanded() {
        this.state.isExpanded = !this.state.isExpanded;
        this.shouldScroll = true;
    }

    onInput(ev) {
        this.state.inputText = ev.target.value;
    }

    onPromptsWheel(ev) {
        const container = ev.currentTarget;
        if (!container || container.scrollWidth <= container.clientWidth) {
            return;
        }
        if (Math.abs(ev.deltaY) > Math.abs(ev.deltaX)) {
            ev.preventDefault();
            container.scrollLeft += ev.deltaY;
        }
    }

    onKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.sendQuestion();
        } else if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.closePanel(true);
        }
    }

    async sendQuestion(presetText = null) {
        const rawText =
            presetText !== null
                ? presetText
                : this.state.inputText || this.inputRef()?.value || "";
        const text = rawText.trim();
        if (!text || this.state.isLoading) {
            return;
        }

        if (presetText === null) {
            this.state.inputText = "";
            const inputEl = this.inputRef();
            if (inputEl) {
                inputEl.value = "";
            }
        }
        this.state.errorText = "";
        this.state.isLoading = true;
        this.shouldScroll = true;

        try {
            const result = await this.mutex.exec(() =>
                rpc("/it_solution_crm/ai_chat/ask", { question: text })
            );
            this.state.messages = [
                ...this.state.messages,
                result.user_message,
                result.assistant_message,
            ];
            this.state.providerConfigured = Boolean(result.provider_configured);
            this.state.providerBadge = result.provider_badge || this.state.providerBadge;
            if (result.quick_prompts) {
                this.state.quickPrompts = result.quick_prompts;
            }
            this.state.isLoaded = true;
            this.shouldScroll = true;
        } catch (error) {
            this.state.errorText =
                error?.data?.message ||
                error?.message ||
                "Không thể kết nối tới trợ lý AI.";
        } finally {
            this.state.isLoading = false;
            setTimeout(() => {
                this.inputRef()?.focus();
            }, 20);
        }
    }

    async clearHistory() {
        if (this.state.isLoading) {
            return;
        }
        this.state.errorText = "";
        this.state.isLoading = true;
        try {
            const data = await this.mutex.exec(() =>
                rpc("/it_solution_crm/ai_chat/clear", {})
            );
            this.state.messages = data.messages || [];
            this.state.providerConfigured = Boolean(data.provider_configured);
            this.state.providerBadge = data.provider_badge || this.state.providerBadge;
            if (data.quick_prompts) {
                this.state.quickPrompts = data.quick_prompts;
            }
        } catch (error) {
            this.state.errorText =
                error?.data?.message ||
                error?.message ||
                "Không thể xóa lịch sử hội thoại.";
        } finally {
            this.state.isLoading = false;
            this.inputRef()?.focus();
        }
    }

    openRecord(link) {
        if (!link?.res_model || !link?.res_id) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: link.res_model,
            res_id: link.res_id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openFullPage() {
        if (!this.state.canOpenFullPage) {
            return;
        }
        this.closePanel();
        this.action.doAction("it_solution_crm.action_it_solution_ai_chat");
    }

    getMessageLines(content) {
        return (content || "")
            .split("\n")
            .filter((line) => line.trim().length > 0);
    }
}

registry.category("main_components").add("it_solution_crm.AiChatbotWidget", {
    Component: AiChatbotWidget,
});
