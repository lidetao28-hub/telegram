"""Observe the receipts of one native delivery. Never patch the shared adapter."""


class Receipts:
    def __init__(self, adapter, store, q, task, allowed):
        self.adapter, self.store, self.q, self.task, self.allowed = (
            adapter,
            store,
            q,
            task,
            allowed,
        )
        self.seen = set()

    def __getattr__(self, name):
        return getattr(self.adapter, name)

    def record(self, callback):
        def observed(result):
            callback(result)
            raw = getattr(result, "raw_response", None)
            raw = raw if isinstance(raw, dict) else {}
            ids = [getattr(result, "message_id", None)]
            ids.extend(getattr(result, "continuation_message_ids", ()) or ())
            for key in (
                "message_ids",
                "continuation_message_ids",
                "delivered_message_ids",
            ):
                ids.extend(raw.get(key) or ())
            for value in ids:
                if value and str(value).isdigit() and int(value) not in self.seen:
                    self.store.sent(self.q, self.task, int(value))
                    self.seen.add(int(value))

        return observed

    async def _send_final_text(
        self, event, key, text, metadata, ephemeral, ttl, callback
    ):
        if not self.allowed():
            raise PermissionError("delivery denied")
        await self.adapter._send_final_text(
            event, key, text, metadata, ephemeral, ttl, self.record(callback)
        )

    async def _deliver_attachments(
        self, event, extracted, metadata, *, anything_sent, record_delivery
    ):
        if not self.allowed():
            raise PermissionError("delivery denied")
        await self.adapter._deliver_attachments(
            event,
            extracted,
            metadata,
            anything_sent=anything_sent,
            record_delivery=self.record(record_delivery),
        )
