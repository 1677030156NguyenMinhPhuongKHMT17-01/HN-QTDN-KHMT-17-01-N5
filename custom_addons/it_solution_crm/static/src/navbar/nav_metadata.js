export const PRIMARY_APP_ORDER = {
    "it_solution_crm.menu_qlkh_root": 1,
    "it_solution_crm.menu_qlcv_root": 2,
    "nhan_su.menu_root": 3,
};

export const APP_META = {
    "it_solution_crm.menu_qlkh_root": {
        shortName: "QLKH",
        icon: "bar_chart",
        tone: "ocean",
        tag: "Khách hàng",
        desc: "Phễu cơ hội, phiên tư vấn, chấm điểm A/B/C và AI",
    },
    "it_solution_crm.menu_qlcv_root": {
        shortName: "QLCV",
        icon: "assignment",
        tone: "cyan",
        tag: "Dự án",
        desc: "Dự án tư vấn CNTT, bảng công việc kỹ thuật & cảnh báo SLA",
    },
    "nhan_su.menu_root": {
        shortName: "QLNS",
        icon: "group",
        tone: "emerald",
        tag: "Nhân sự",
        desc: "Danh bạ nhân sự, lịch sử công tác & chứng chỉ CNTT",
    },
    "base.menu_administration": {
        shortName: "Cài đặt",
        icon: "settings",
        tone: "slate",
        tag: "Quản trị",
        desc: "Cấu hình hệ thống, phân quyền người dùng & tích hợp",
    },
};

export const DEFAULT_APP_META = {
    shortName: "",
    icon: "apps",
    tone: "slate",
    tag: "",
    desc: "Mở phân hệ trong hệ thống",
};

export const SECTION_META = {
    "it_solution_crm.menu_qlkh_business": {
        icon: "business",
        tone: "ocean",
        desc: "Hồ sơ 360°, quy trình bán hàng & phân bổ tải",
    },
    "it_solution_crm.menu_qlkh_care_group": {
        icon: "support_agent",
        tone: "cyan",
        desc: "Cuộc gọi, lịch chăm sóc định kỳ, email & khiếu nại",
    },
    "it_solution_crm.menu_qlkh_ai_group": {
        icon: "wand_stars",
        tone: "violet",
        desc: "Phân tích nhu cầu & hỏi đáp dữ liệu đa phân hệ",
    },
    "it_solution_crm.menu_qlkh_reports_group": {
        icon: "bar_chart",
        tone: "amber",
        desc: "Đo lường hiệu suất tư vấn & chuyển đổi cơ hội",
    },
    "it_solution_crm.menu_qlcv_tasks_group": {
        icon: "checklist",
        tone: "cyan",
        desc: "Quản lý đầu việc kỹ thuật và theo dõi hạn SLA",
    },
    "it_solution_crm.menu_it_solution_reports_root": {
        icon: "area_chart",
        tone: "amber",
        desc: "Theo dõi năng suất dự án và tuân thủ cam kết SLA",
    },
    "it_solution_crm.menu_qlns_records_group": {
        icon: "badge",
        tone: "emerald",
        desc: "Quá trình công tác và chứng chỉ chuyên môn CNTT",
    },
    "nhan_su.menu_danh_muc_chung": {
        icon: "folder",
        tone: "slate",
        desc: "Thiết lập dữ liệu nền tảng cho cơ cấu tổ chức",
    },
    "base.menu_users": {
        icon: "group",
        tone: "ocean",
        desc: "Quản lý người dùng, nhóm quyền và công ty",
    },
    "base.menu_translation": {
        icon: "public",
        tone: "cyan",
        desc: "Quản lý ngôn ngữ và bản dịch hệ thống",
    },
    "base.menu_custom": {
        icon: "build",
        tone: "amber",
        desc: "Công cụ cấu hình kỹ thuật hệ thống",
    },
    "base.menu_config": {
        icon: "tune",
        tone: "slate",
        desc: "Thiết lập chung và tùy chọn hệ thống",
    },
};

export const DEFAULT_SECTION_META = {
    icon: "folder",
    tone: "slate",
    desc: "",
};

export const MENU_ITEM_META = {
    "it_solution_crm.menu_qlkh_overview": {
        icon: "grid_view",
        tone: "ocean",
        badge: "",
        desc: "Bảng điều khiển chỉ số & cân bằng tải QLKH",
    },
    "it_solution_crm.menu_qlkh_customers": {
        icon: "badge",
        tone: "emerald",
        badge: "360°",
        desc: "Thông tin chi tiết, mua hàng, chăm sóc, lịch hẹn & công việc",
    },
    "it_solution_crm.menu_qlkh_pipeline": {
        icon: "view_column",
        tone: "ocean",
        badge: "6 bước",
        desc: "Bảng Kanban kéo thả cơ hội qua 6 giai đoạn bán hàng",
    },
    "it_solution_crm.menu_qlkh_purchases": {
        icon: "receipt_long",
        tone: "emerald",
        badge: "",
        desc: "Theo dõi hợp đồng đã ký, giá trị & thời hạn bảo hành",
    },
    "it_solution_crm.menu_qlkh_care_activities": {
        icon: "phone_in_talk",
        tone: "cyan",
        badge: "CSKH",
        desc: "Ghi nhận cuộc gọi, gửi email & lịch sử chăm sóc khách hàng",
    },
    "it_solution_crm.menu_qlkh_care_calendar": {
        icon: "calendar_today",
        tone: "ocean",
        badge: "Hẹn",
        desc: "Lịch nhắc gọi lại và lịch chăm sóc khách hàng định kỳ",
    },
    "it_solution_crm.menu_qlkh_tickets": {
        icon: "warning",
        tone: "rose",
        badge: "SLA",
        desc: "Tiếp nhận, xử lý khiếu nại và đánh giá CSAT khách hàng",
    },
    "it_solution_crm.menu_it_customer_analytics": {
        icon: "leaderboard",
        tone: "violet",
        badge: "VIP",
        desc: "Phân loại VIP, mới/cũ, tỷ lệ chuyển đổi, dự báo & rời bỏ",
    },
    "it_solution_crm.menu_qlkh_consultations": {
        icon: "forum",
        tone: "cyan",
        badge: "",
        desc: "Lịch sử khảo sát, ghi chú & kết quả buổi tư vấn",
    },
    "it_solution_crm.menu_qlkh_lead_distribution": {
        icon: "tune",
        tone: "emerald",
        badge: "Tự động",
        desc: "Chấm điểm A/B/C & cân bằng tải kinh doanh – kỹ thuật",
    },
    "it_solution_crm.menu_qlkh_ai": {
        icon: "wand_stars",
        tone: "violet",
        badge: "AI",
        desc: "Trích xuất yêu cầu CNTT & gợi ý gói giải pháp tự động",
    },
    "it_solution_crm.menu_qlkh_ai_chat": {
        icon: "chat_bubble",
        tone: "ocean",
        badge: "Trực tiếp",
        desc: "Hội thoại trực tiếp về cơ hội, SLA và nhân sự",
    },
    "it_solution_crm.menu_qlkh_ai_history": {
        icon: "assignment_turned_in",
        tone: "emerald",
        badge: "",
        desc: "Tra cứu các cơ hội đã được AI đánh giá và lưu kết quả",
    },
    "it_solution_crm.menu_it_consultation_report": {
        icon: "show_chart",
        tone: "emerald",
        badge: "",
        desc: "So sánh tỷ lệ chuyển đổi và năng suất tư vấn viên",
    },
    "it_solution_crm.menu_it_solution_crm_report": {
        icon: "pie_chart",
        tone: "amber",
        badge: "",
        desc: "Phân tích doanh thu kỳ vọng, phễu giai đoạn & hạng A/B/C",
    },
    "it_solution_crm.menu_qlkh_audit": {
        icon: "description",
        tone: "slate",
        badge: "",
        desc: "Theo dõi nhật ký thao tác hệ thống",
    },
    "it_solution_crm.menu_qlcv_overview": {
        icon: "grid_view",
        tone: "cyan",
        badge: "",
        desc: "Bảng điều khiển dự án, tiến độ & cảnh báo SLA",
    },
    "it_solution_crm.menu_qlcv_projects": {
        icon: "business",
        tone: "cyan",
        badge: "",
        desc: "Danh sách toàn bộ dự án tư vấn & triển khai CNTT",
    },
    "it_solution_crm.menu_qlcv_tasks": {
        icon: "assignment",
        tone: "ocean",
        badge: "",
        desc: "Danh sách đầu việc kỹ thuật được giao trực tiếp cho bạn",
    },
    "it_solution_crm.menu_qlcv_tasks_manager": {
        icon: "schedule",
        tone: "rose",
        badge: "SLA",
        desc: "Toàn bộ đầu việc kỹ thuật, tiến độ & cảnh báo trễ hạn",
    },
    "it_solution_crm.menu_qlcv_task_groups": {
        icon: "group",
        tone: "cyan",
        badge: "Nhóm",
        desc: "Quản lý nhóm chuyên môn, trưởng nhóm & năng suất thực hiện",
    },
    "it_solution_crm.menu_qlcv_calendar": {
        icon: "calendar_today",
        tone: "ocean",
        badge: "Lịch",
        desc: "Theo dõi công việc theo ngày, tuần, tháng và hạn hoàn thành",
    },
    "it_solution_crm.menu_qlcv_gantt": {
        icon: "view_timeline",
        tone: "violet",
        badge: "Gantt",
        desc: "Biểu đồ tiến độ thời gian, mốc hiện tại & cảnh báo hạn",
    },
    "it_solution_crm.menu_qlcv_performance": {
        icon: "leaderboard",
        tone: "emerald",
        badge: "KPI",
        desc: "Thống kê công việc giao, hoàn thành, quá hạn & tỷ lệ theo nhân viên",
    },
    "it_solution_crm.menu_it_solution_task_report": {
        icon: "bar_chart",
        tone: "cyan",
        badge: "",
        desc: "Thống kê khối lượng đầu việc theo dự án và kỹ sư",
    },
    "it_solution_crm.menu_it_solution_sla_report": {
        icon: "warning",
        tone: "rose",
        badge: "SLA",
        desc: "Tỷ lệ hoàn thành đúng hạn & phân tích quá hạn SLA",
    },
    "it_solution_crm.menu_qlcv_audit": {
        icon: "description",
        tone: "slate",
        badge: "",
        desc: "Theo dõi nhật ký thao tác hệ thống",
    },
    "it_solution_crm.menu_qlns_overview": {
        icon: "grid_view",
        tone: "emerald",
        badge: "",
        desc: "Tổng quan nhân sự & chứng chỉ CNTT",
    },
    "nhan_su.menu_nhan_vien": {
        icon: "group",
        tone: "emerald",
        badge: "",
        desc: "Danh bạ hồ sơ nhân sự và tài khoản liên kết",
    },
    "nhan_su.menu_lich_su_cong_tac": {
        icon: "work",
        tone: "ocean",
        badge: "",
        desc: "Quá trình bổ nhiệm, luân chuyển phòng ban & kiêm nhiệm",
    },
    "nhan_su.menu_danh_sach_chung_chi_bang_cap": {
        icon: "school",
        tone: "emerald",
        badge: "",
        desc: "Danh sách chứng chỉ, bằng cấp CNTT đã cấp cho nhân sự",
    },
    "nhan_su.menu_don_vi": {
        icon: "business",
        tone: "ocean",
        badge: "",
        desc: "Cơ cấu phòng ban và trung tâm chuyên môn",
    },
    "nhan_su.menu_chuc_vu": {
        icon: "badge",
        tone: "amber",
        badge: "",
        desc: "Danh sách vị trí quản lý, kinh doanh và kỹ sư giải pháp",
    },
    "nhan_su.menu_chung_chi_bang_cap": {
        icon: "article",
        tone: "violet",
        badge: "",
        desc: "Chuẩn hóa nhóm chứng chỉ chuyên môn và học vị",
    },
    "base_setup.menu_config": {
        icon: "settings",
        tone: "slate",
        badge: "",
        desc: "Cấu hình chung toàn hệ thống Odoo",
    },
};

export const DEFAULT_ITEM_META = {
    icon: "article",
    tone: "slate",
    badge: "",
    desc: "",
};

export function getNavAppMeta(app) {
    return APP_META[app?.xmlid] || DEFAULT_APP_META;
}

export function getNavSectionMeta(section) {
    return SECTION_META[section?.xmlid] || DEFAULT_SECTION_META;
}

export function getNavItemMeta(item) {
    return MENU_ITEM_META[item?.xmlid] || DEFAULT_ITEM_META;
}

export function isPrimaryApp(app) {
    return Boolean(app?.xmlid && PRIMARY_APP_ORDER[app.xmlid]);
}

export function getAppOrder(app) {
    return PRIMARY_APP_ORDER[app?.xmlid] || 999;
}

export function treeContainsAction(node, actionId) {
    if (!node || !actionId) {
        return false;
    }
    if (node.actionID === actionId) {
        return true;
    }
    return (node.childrenTree || []).some((child) =>
        treeContainsAction(child, actionId)
    );
}

export function findActiveMenuPath(tree, actionId) {
    if (!tree || !actionId) {
        return [];
    }
    for (const child of tree.childrenTree || []) {
        if (child.actionID === actionId) {
            return [child];
        }
        if (child.childrenTree && child.childrenTree.length) {
            const subPath = findActiveMenuPath(child, actionId);
            if (subPath.length) {
                return [child, ...subPath];
            }
        }
    }
    return [];
}

