import asyncio
import json
import logging
import time
from contextvars import ContextVar

import httpx
from anyio.from_thread import run_sync
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic_core import from_json
from starlette.concurrency import run_in_threadpool


MIME = 'application/x-ndjson'
preview_sink = ContextVar('chat_preview_sink', default=None)
_generations = set()


def sse_events(response):
    data = []
    for line in response.iter_lines():
        if line.startswith('data:'):
            data.append(line[5:].removeprefix(' '))
        elif not line and data:
            payload = '\n'.join(data)
            data.clear()
            if payload == '[DONE]':
                return
            yield json.loads(payload)


def provider_response(response, preview):
    """Show only the decoded answer text. The final object still goes through ai.py."""
    active_id = None
    raw = shown = ''
    next_preview = 0
    for event in sse_events(response):
        kind = event['type']
        if kind == 'response.output_item.added':
            item = event['item']
            if item['type'] == 'message' and item.get('phase') != 'commentary':
                active_id = item.get('id')
                raw = shown = ''
                next_preview = 0
                preview('')
        elif kind == 'response.output_text.delta' and active_id and event.get('item_id') == active_id and event.get('content_index') == 0:
            if len(raw) >= 100_000:
                continue
            raw += event['delta']
            now = time.monotonic()
            if now < next_preview:
                continue
            try:
                partial = from_json(raw, allow_partial='trailing-strings')
            except ValueError:
                continue
            content = partial.get('content') if isinstance(partial, dict) else None
            if isinstance(content, str) and content != shown:
                shown = content
                next_preview = now + .08
                preview(content[:20_000])
        elif kind in ('response.completed', 'response.incomplete', 'response.failed'):
            return event['response']
        elif kind == 'error':
            # An authenticated SSE response can still reject a generation.
            # Do not retry a billing failure as a broken connection.
            return {'status': 'failed', 'error': event.get('error') or event}
    raise httpx.ReadError('Provider stream ended before completion')


def response(generate, state):
    # The FastAPI route runs in AnyIO's thread pool. Start generation before
    # returning the response so an early disconnect cannot cancel the write.
    return run_sync(_start_response, generate, state)


def _start_response(generate, state):
    loop = asyncio.get_running_loop()
    outgoing = asyncio.Queue(maxsize=1)
    listening = True

    def publish(event):
        if listening:
            if outgoing.full():
                outgoing.get_nowait()
            outgoing.put_nowait(event)

    def work():
        def preview(text):
            loop.call_soon_threadsafe(publish, {'type': 'preview', 'text': text})

        token = preview_sink.set(preview)
        try:
            return generate()
        finally:
            preview_sink.reset(token)

    async def complete():
        try:
            data = await run_in_threadpool(work)
            publish({'type': 'result', 'data': jsonable_encoder(data)})
        except HTTPException as exc:
            publish({'type': 'error', 'message': str(exc.detail)})
        except Exception as exc:
            logging.getLogger(__name__).error('Chat stream failed: %s', type(exc).__name__)
            publish({'type': 'error', 'message': '回答读取失败，请在历史会话中刷新。'})

    task = asyncio.create_task(complete())
    state.chat_generation = task
    _generations.add(task)
    task.add_done_callback(_generations.discard)

    async def events():
        nonlocal listening
        try:
            yield b'{"type":"ready"}\n'
            while True:
                try:
                    event = await asyncio.wait_for(outgoing.get(), timeout=12)
                except asyncio.TimeoutError:
                    yield b'\n'
                    continue
                yield (json.dumps(event, separators=(',', ':')) + '\n').encode()
                if event['type'] in ('result', 'error'):
                    return
        finally:
            listening = False

    return StreamingResponse(events(), media_type=MIME, headers={
        'Cache-Control': 'no-store',
        'X-Accel-Buffering': 'no',
    })
