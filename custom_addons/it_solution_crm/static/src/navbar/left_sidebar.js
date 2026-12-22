import { Component, onMounted, proxy, useListener } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { WebClient } from "@web/webclient/webclient";
import {
    findActiveMenuPath,
    getAppOrder,
    getNavAppMeta,
    getNavItemMeta,
    getNavSectionMeta,
    isPrimaryApp,
    treeContainsAction,
} from "./nav_metadata";

const COLLAPSE_STORAGE_KEY = "it_solution_sidebar_collapsed";

export class ItLeftSidebar extends Component {
    static template = "it_solution_crm.LeftSidebar";

    setup() {
        this.menuService = useService("menu");
        this.actionService = useService("action");
        let savedCollapsed = false;
        try {
            savedCollapsed =
                window.localStorage.getItem(COLLAPSE_STORAGE_KEY) === "1";
        } catch {
            savedCollapsed = false;
        }
        this.state = proxy({
            activeActionId: this._readCurrentActionId(),
            currentAppId: this._readCurrentAppId(),
            collapsed: savedCollapsed,
            mobileOpen: false,
            expandedApps: {},
            expandedGroups: {},
        });

        onMounted(() => {
            this._syncActiveState();
        });
        useListener(this.env.bus, "ACTION_MANAGER:UI-UPDATED", () =>
            this._syncActiveState()
        );
        useListener(this.env.bus, "MENUS:APP-CHANGED", () =>
            this._syncActiveState()
        );
        useListener(this.env.bus, "IT_SIDEBAR:TOGGLE_MOBILE", () => {
            this.state.mobileOpen = !this.state.mobileOpen;
        });
        useListener(window, "keydown", (ev) => {
            if (ev.key === "Escape" && this.state.mobileOpen) {
                this.state.mobileOpen = false;
            }
        });
    }

    _readCurrentActionId() {
        return this.actionService?.currentController?.action?.id || null;
    }

    _readCurrentAppId() {
        return this.menuService?.getCurrentApp()?.id || null;
    }

    _syncActiveState() {
        const actionId = this._readCurrentActionId();
        const currentApp = this.menuService?.getCurrentApp();
        const appId = currentApp?.id || null;
        this.state.activeActionId = actionId;
        this.state.currentAppId = appId;

        if (appId) {
            this.state.expandedApps[appId] = true;
            const tree = this.menuService.getMenuAsTree(appId);
            const path = findActiveMenuPath(tree, actionId);
            for (const node of path) {
                if (node.childrenTree && node.childrenTree.length) {
                    this.state.expandedGroups[node.id] = true;
                }
            }
        }
    }

    getAppGroups() {
        const apps = (this.menuService.getApps() || [])
            .map((app) => this.menuService.getMenuAsTree(app.id))
            .filter(Boolean);
        const primaryApps = apps
            .filter((app) => isPrimaryApp(app))
            .sort((a, b) => getAppOrder(a) - getAppOrder(b));
        const systemApps = apps.filter((app) => !isPrimaryApp(app));
        return { primaryApps, systemApps };
    }

    getAppMeta(app) {
        return getNavAppMeta(app);
    }

    getGroupMeta(node) {
        return getNavSectionMeta(node);
    }

    getLeafMeta(node) {
        return getNavItemMeta(node);
    }

    getHref(node) {
        if (node?.actionID) {
            return `/odoo/action-${node.actionID}`;
        }
        return `#menu_id=${node?.id || ""}`;
    }

    isAppActive(app) {
        return Boolean(app && this.state.currentAppId === app.id);
    }

    isAppExpanded(app) {
        return Boolean(app && this.state.expandedApps[app.id]);
    }

    isGroupActive(node) {
        return treeContainsAction(node, this.state.activeActionId);
    }

    isGroupExpanded(node) {
        return Boolean(node && this.state.expandedGroups[node.id]);
    }

    isLeafActive(node) {
        return Boolean(
            this.state.activeActionId &&
                node &&
                node.actionID === this.state.activeActionId
        );
    }

    toggleCollapse() {
        this.state.collapsed = !this.state.collapsed;
        try {
            window.localStorage.setItem(
                COLLAPSE_STORAGE_KEY,
                this.state.collapsed ? "1" : "0"
            );
        } catch {
            // Ignore storage access errors in private browsing.
        }
    }

    closeMobile() {
        this.state.mobileOpen = false;
    }

    onToggleButtonClick() {
        if (this.state.mobileOpen) {
            this.closeMobile();
            return;
        }
        this.toggleCollapse();
    }

    onAppClick(appTree) {
        if (!appTree) {
            return;
        }
        if (this.state.collapsed) {
            this.state.collapsed = false;
            try {
                window.localStorage.setItem(COLLAPSE_STORAGE_KEY, "0");
            } catch {
                // Ignore storage access errors.
            }
            this.state.expandedApps[appTree.id] = true;
            if ((!appTree.childrenTree || !appTree.childrenTree.length) && appTree.actionID) {
                this.menuService.selectMenu(appTree);
            }
            return;
        }
        if (appTree.childrenTree && appTree.childrenTree.length) {
            this.state.expandedApps[appTree.id] = !this.state.expandedApps[appTree.id];
            return;
        }
        if (appTree.actionID) {
            this.menuService.selectMenu(appTree);
            this.closeMobile();
        }
    }

    onGroupClick(node) {
        if (!node) {
            return;
        }
        this.state.expandedGroups[node.id] = !this.state.expandedGroups[node.id];
    }

    onLeafClick(node) {
        if (!node) {
            return;
        }
        this.menuService.selectMenu(node);
        this.closeMobile();
    }
}

patch(WebClient, {
    components: {
        ...WebClient.components,
        ItLeftSidebar,
    },
});

