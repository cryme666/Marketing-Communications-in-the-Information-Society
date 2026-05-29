from __future__ import annotations

import config
from database.db import Database


async def build_general_report(db: Database) -> str:
    total = await db.get_total_users()
    active_7 = await db.get_active_users(7)
    active_30 = await db.get_active_users(30)
    averages = await db.get_average_scores_by_test()
    top = await db.get_top_results(5)

    lines = [
        "<b>Загальна аналітика</b>",
        f"Користувачів: {total}",
        f"Активних за 7 днів: {active_7}",
        f"Активних за 30 днів: {active_30}",
        "",
        "<b>Середній бал по тестах:</b>",
    ]
    if averages:
        for name, avg, count in averages:
            lines.append(f"• {name}: {avg}% ({count} спроб)")
    else:
        lines.append("• Немає даних")

    lines.append("")
    lines.append("<b>Топ-5 результатів:</b>")
    if top:
        for index, (user, test_name, score, completed_at) in enumerate(top, start=1):
            lines.append(f"{index}. @{user} — {test_name}: {score}% ({completed_at})")
    else:
        lines.append("• Немає даних")

    return "\n".join(lines)


async def build_class_report(db: Database, class_id: int, class_name: str) -> str:
    member_count, sessions = await db.get_class_analytics(class_id)
    lines = [
        f"<b>Клас: {class_name}</b>",
        f"Учнів: {member_count}",
        "",
        "<b>Групові сесії:</b>",
    ]
    if sessions:
        for test_name, avg, completed, total in sessions:
            percent = round((completed / total) * 100, 1) if total else 0
            lines.append(
                f"• {test_name}: avg {avg}%, завершили {completed}/{total} ({percent}%)"
            )
    else:
        lines.append("• Ще немає групових сесій")
    return "\n".join(lines)


async def build_admin_analytics(
    db: Database, user_id: int, is_superadmin: bool
) -> str:
    parts = [await build_general_report(db)]
    classes = await db.get_classes_for_admin(user_id, is_superadmin)
    if classes:
        parts.append("")
        parts.append("<b>Аналітика по класах:</b>")
        for cls in classes[:5]:
            parts.append("")
            parts.append(await build_class_report(db, cls.id, cls.name))
    return "\n".join(parts)


def _format_member_label(username: str | None, chat_id: str) -> str:
    if username:
        return f"@{username}"
    return f"ID {chat_id}"


async def build_scheduled_completion_report(db: Database, scheduled_id: int) -> str | None:
    scheduled = await db.get_scheduled_test(scheduled_id)
    if not scheduled:
        return None

    members = await db.get_scheduled_test_member_results(scheduled_id)
    submitted = [m for m in members if m.score_percent is not None]
    missed = [m for m in members if m.score_percent is None]

    if submitted:
        average = round(sum(m.score_percent for m in submitted) / len(submitted), 2)
    else:
        average = 0.0

    lines = [
        "<b>Груповий тест завершено</b>",
        "",
        f"Тест: «{scheduled.test_name}»",
        f"Клас: {scheduled.class_name}",
        f"Сесія ID: {scheduled.id}",
        "",
        f"<b>Здали:</b> {len(submitted)}/{len(members)}",
        f"<b>Середній бал:</b> {average}%",
    ]

    if submitted:
        lines.append("")
        lines.append("<b>Результати:</b>")
        for index, member in enumerate(submitted, start=1):
            label = _format_member_label(member.username, member.chat_id)
            lines.append(f"{index}. {label} — {member.score_percent}%")

    if missed:
        lines.append("")
        lines.append("<b>Не здали:</b>")
        for member in missed:
            label = _format_member_label(member.username, member.chat_id)
            lines.append(f"• {label}")

    return "\n".join(lines)
