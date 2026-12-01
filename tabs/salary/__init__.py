# Tab con bên trong trang Quản trị Lương
from tabs.salary.overview import render_overview
from tabs.salary.editor import render_editor
from tabs.salary.notice import render_notice
from tabs.salary.import_excel import render_import_excel

__all__ = [
    "render_overview",
    "render_editor",
    "render_notice",
    "render_import_excel",
]
