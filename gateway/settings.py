"""The settings a human can change on the website: the rules and the stop button.

They are kept in the database, so a change works at once, without new code."""
from sqlalchemy import select

from gateway.database import Change, Setting
from gateway.rules import DEFAULT_RULES, Rules


def read(session, name, default):
    value = session.scalar(select(Setting.value).where(Setting.name == name))
    return default if value is None else value


def write(session, name, value):
    session.merge(Setting(name=name, value=value))


def get_rules(session):
    return Rules(**read(session, "rules", DEFAULT_RULES.model_dump()))


def as_text(value):
    return ", ".join(value) or "nothing" if isinstance(value, list) else f"{value:,.10g}"


def save_rules(session, new):
    """Saves the rules, and notes each change with its old and new value."""
    old = get_rules(session).model_dump()
    for name, value in new.model_dump().items():
        if value == old[name]:
            continue
        if not isinstance(value, dict):
            session.add(Change(text=f"{name}: {as_text(old[name])} → {as_text(value)}"))
            continue
        for key in value:
            if value[key] != old[name][key]:
                before, after = as_text(old[name][key]), as_text(value[key])
                session.add(Change(text=f"{name}, {key}: {before} → {after}"))
    write(session, "rules", new.model_dump())
    session.commit()


def is_stopped(session):
    return read(session, "stopped", False)


def set_stopped(session, stopped):
    if stopped != is_stopped(session):
        session.add(Change(text="All agents stopped" if stopped else "Agents started again"))
        write(session, "stopped", stopped)
    session.commit()
