from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Question:
    bot: int
    chat: int
    topic: str
    actor: int
    mid: int
    parent: int | None
    text: str
    # Unmentioned replies are bound to a prior mapping, never a new task.
    expected_task: str | None = None

    @property
    def scope(self):
        return (self.bot, self.chat, self.topic, self.actor)


def resolve(m, bot, username, thread, *, lookup=None, native_triggered=False):
    user = m.from_user
    if not user or user.is_bot or m.sender_chat or not (username or native_triggered):
        return None
    if m.text:
        text, entities, parse = m.text, m.entities, m.parse_entity
    elif getattr(m, "caption", None):
        text, entities, parse = m.caption, m.caption_entities, m.parse_caption_entity
    else:
        return None
    target = "@" + (username or "").lstrip("@").casefold()
    mentions = [
        e
        for e in entities or ()
        if e.type in ("mention", "text_mention", "bot_command")
    ]
    addressed = native_triggered or any(
        (e.type == "mention" and parse(e).casefold() == target)
        or (
            e.type == "text_mention"
            and getattr(getattr(e, "user", None), "id", None) == bot
        )
        for e in mentions
    )
    if not addressed and (mentions or lookup is None):
        return None
    p = m.reply_to_message
    local = (
        p
        and not m.external_reply
        and p.chat_id == m.chat_id
        and not p.forum_topic_created
    )
    q = Question(
        bot,
        m.chat_id,
        str(thread or ""),
        user.id,
        m.message_id,
        p.message_id if local else None,
        text,
    )
    if addressed:
        return q
    if q.parent is None:
        return None
    task = lookup(q)
    return replace(q, expected_task=task) if task else None
