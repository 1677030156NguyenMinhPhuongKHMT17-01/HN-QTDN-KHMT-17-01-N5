# -*- coding: utf-8 -*-
{
    'name': "Quản lý nhân sự",

    'summary': """
        Quản lý hồ sơ nhân viên, đơn vị, chức vụ, lịch sử công tác và chứng chỉ chuyên môn""",

    'description': """
        Phân hệ Quản lý nhân sự (QLNS) dùng để quản lý tập trung thông tin nhân viên,
        cơ cấu phòng ban, chức danh, quá trình công tác và bằng cấp/chứng chỉ.
    """,

    'author': "Nhóm sinh viên FIT-DNU",
    'website': "https://dainam.edu.vn",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/20.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Human Resources',
    'version': '20.0.1.0.0',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['base'],

    # always loaded
    'data': [
        'security/ir.access.csv',
        'views/chuc_vu.xml',
        'views/don_vi.xml',
        'views/nhan_vien.xml',
        'views/lich_su_cong_tac.xml',
        'views/chung_chi_bang_cap.xml',
        'views/danh_sach_chung_chi_bang_cap.xml',
        'views/menu.xml',
    ],
    # only loaded in demonstration mode
    'application': True,
}
