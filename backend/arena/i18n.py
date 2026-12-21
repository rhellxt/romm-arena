"""Localized templates for RomM Arena backend messages."""

from arena.settings_service import get_arena_config


def is_portuguese(accept_language: str | None) -> bool:
    """Return True when the preferred language starts with Portuguese."""
    if not accept_language:
        return False
    first = accept_language.split(",")[0].strip().lower()
    return first.startswith("pt")


def format_password_reset_email(
    username: str,
    reset_url: str,
    expires_minutes: int,
    accept_language: str | None = None,
) -> tuple[str, str]:
    """Return localized (subject, body) for password reset emails."""
    title = get_arena_config().instance_title or "RomM Arena"
    if is_portuguese(accept_language):
        subject = f"Redefina sua senha no {title}"
        body = (
            f"Alguém solicitou a redefinição de senha da sua conta no {title}, "
            f"{username}.\n\n"
            f"Escolha uma nova senha em até {expires_minutes} minutos por este link:\n"
            f"{reset_url}\n\n"
            "Se não foi você, ignore este e-mail e sua senha permanecerá inalterada."
        )
        return subject, body

    subject = f"Reset your {title} password"
    body = (
        f"Someone asked to reset the password of your {title} account, "
        f"{username}.\n\n"
        f"Choose a new one within {expires_minutes} minutes here:\n"
        f"{reset_url}\n\n"
        "If it wasn't you, ignore this email and your password stays as it is."
    )
    return subject, body
