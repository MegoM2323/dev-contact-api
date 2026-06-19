"""HTML-шаблоны писем (владельцу и копия пользователю)."""
from datetime import datetime

from jinja2 import Environment, select_autoescape

_env = Environment(autoescape=select_autoescape(["html", "xml"]))

_OWNER_TEMPLATE = _env.from_string(
    """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; color: #1a1a1a;">
  <h2 style="color:#2563eb;">Новое обращение с лендинга</h2>
  <table style="border-collapse: collapse;">
    <tr><td style="padding:4px 12px;"><b>Имя</b></td><td style="padding:4px 12px;">{{ name }}</td></tr>
    <tr><td style="padding:4px 12px;"><b>Email</b></td><td style="padding:4px 12px;">{{ email }}</td></tr>
    <tr><td style="padding:4px 12px;"><b>Телефон</b></td><td style="padding:4px 12px;">{{ phone }}</td></tr>
    <tr><td style="padding:4px 12px;"><b>Тональность</b></td><td style="padding:4px 12px;">{{ sentiment }}</td></tr>
    <tr><td style="padding:4px 12px;"><b>Категория</b></td><td style="padding:4px 12px;">{{ category }}</td></tr>
  </table>
  <h3>Комментарий</h3>
  <p style="background:#f3f4f6; padding:12px; border-radius:6px;">{{ comment }}</p>
  <p style="color:#6b7280; font-size:12px;">Заявка {{ request_id }} · {{ received_at }}</p>
</body>
</html>"""
)

_COPY_TEMPLATE = _env.from_string(
    """\
<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; color: #1a1a1a;">
  <h2 style="color:#2563eb;">Спасибо за обращение!</h2>
  <p>Здравствуйте, {{ name }}! Ваше сообщение получено, я свяжусь с вами в ближайшее время.</p>
  <h3>Копия вашего сообщения</h3>
  <p style="background:#f3f4f6; padding:12px; border-radius:6px;">{{ comment }}</p>
  <p style="color:#6b7280; font-size:12px;">Идентификатор обращения: {{ request_id }}</p>
</body>
</html>"""
)


def render_owner_email(**ctx: object) -> str:
    return _OWNER_TEMPLATE.render(**ctx)


def render_copy_email(**ctx: object) -> str:
    return _COPY_TEMPLATE.render(**ctx)
