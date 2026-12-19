import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SUPERADMIN_HTML_PATH = os.path.join(BASE_DIR, "frontend", "superadmin.html")


def get_super_admin_html():
    if os.path.exists(SUPERADMIN_HTML_PATH):
        with open(SUPERADMIN_HTML_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "<h3 dir='rtl' style='font-family:Tahoma;text-align:center;margin-top:50px;'>فایل frontend/superadmin.html یافت نشد.</h3>"