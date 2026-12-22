import { proxy, useListener } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { NavBar } from "@web/webclient/navbar/navbar";
import { findActiveMenuPath, getNavAppMeta } from "./nav_metadata";

patch(NavBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.itNavState = proxy({
            activeActionId: this._readCurrentActionId(),
        });
        const syncActiveAction = () => {
            this.itNavState.activeActionId = this._readCurrentActionId();
        };
        useListener(this.env.bus, "ACTION_MANAGER:UI-UPDATED", syncActiveAction);
        useListener(this.env.bus, "MENUS:APP-CHANGED", syncActiveAction);
    },

    _readCurrentActionId() {
        return this.actionService?.currentController?.action?.id || null;
    },

    toggleItMobileSidebar() {
        this.env.bus.trigger("IT_SIDEBAR:TOGGLE_MOBILE");
    },

    getTopbarContext() {
        const app = this.currentApp;
        if (!app) {
            return null;
        }
        const appMeta = getNavAppMeta(app);
        const tree = this.menuService.getMenuAsTree(app.id);
        const trail = findActiveMenuPath(tree, this.itNavState?.activeActionId);
        return {
            app,
            appMeta,
            appLabel: appMeta.shortName || app.name,
            trail,
        };
    },
});
