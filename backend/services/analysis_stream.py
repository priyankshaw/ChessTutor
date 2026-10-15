"""Deliver analysis progress and the completed review over one HTTP response."""
import asyncio
import json


async def stream_analysis(analyzer, **options):
    # Bound the queue so a slow phone never accumulates pending progress packets.
    events = asyncio.Queue(maxsize=1)

    async def progress(value):
        await events.put({"type": "progress", **value})

    async def run():
        try:
            result = await analyzer.analyze_game(**options, on_progress=progress)
            await events.put({"type": "complete", "data": result})
        except Exception as exc:
            await events.put({"type": "error", "detail": str(exc) or "Analysis failed. Please try again."})

    task = asyncio.create_task(run())
    try:
        while True:
            try:
                event = await asyncio.wait_for(events.get(), timeout=15)
            except asyncio.TimeoutError:
                event = {"type": "heartbeat"}
            yield json.dumps(event, ensure_ascii=False) + "\n"
            if event["type"] in ("complete", "error"):
                break
    finally:
        # Disconnect/cancel stops the rest of the game. A running native search
        # may finish its current time-limited call, but no further moves start.
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
