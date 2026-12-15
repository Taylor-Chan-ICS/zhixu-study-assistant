"""Bound concurrent API work before sync dependencies can exhaust the thread pool."""
import asyncio
import hashlib
from collections import Counter
import re

from starlette.responses import JSONResponse

from .ai_queue import chat_ticket, generations

CHAT_POST = re.compile(r'/api/v1/(?:conversations/[^/]+/messages|messages/[^/]+/retry)/?')


class Lane:
    def __init__(self, slots, max_waiters, timeout):
        self.slots = asyncio.BoundedSemaphore(slots)
        self.max_waiters = max_waiters
        self.timeout = timeout
        self.waiting = 0

    async def enter(self):
        if self.slots.locked() and self.waiting >= self.max_waiters:
            return False
        self.waiting += 1
        try:
            async with asyncio.timeout(self.timeout):
                await self.slots.acquire()
            return True
        except TimeoutError:
            return False
        finally:
            self.waiting -= 1


class ApiAdmission:
    """Each server process has its own DB pool (15) and thread pool (40)."""
    def __init__(self, app, regular=12, chat=25, max_waiters=128, timeout=20, chat_timeout=120):
        self.app = app
        self.regular = Lane(regular, max_waiters, timeout)
        self.chat = Lane(chat, max_waiters, chat_timeout)
        self.login = Lane(2, max_waiters, 45)
        self.queued = Counter()

    @staticmethod
    def queue_key(scope):
        headers = dict(scope['headers'])
        token = headers.get(b'x-chat-ticket', b'')
        cookie = headers.get(b'cookie', b'')
        if cookie and re.fullmatch(rb'[a-zA-Z0-9-]{16,64}', token):
            return hashlib.sha256(cookie).digest(), token
        return None

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope['path'].startswith('/api/v1/'):
            return await self.app(scope, receive, send)
        is_chat = scope['method'] == 'POST' and CHAT_POST.fullmatch(scope['path'])
        lane = self.chat if is_chat else self.regular
        if scope['method'] == 'POST' and scope['path'].rstrip('/') == '/api/v1/auth/login':
            lane = self.login
        # Status checks require the same cookie and ticket, and no DB connection.
        if scope['method'] == 'GET' and scope['path'] == '/api/v1/chat-queue':
            ticket = self.queue_key(scope)
            response = JSONResponse({'queued': ticket in self.queued or generations.queued(ticket)},
                                    headers={'Cache-Control': 'no-store'})
            return await response(scope, receive, send)

        key = self.queue_key(scope) if is_chat else None
        if key:
            self.queued[key] += 1
        try:
            admitted = await lane.enter()
        finally:
            if key:
                self.queued[key] -= 1
                if not self.queued[key]:
                    del self.queued[key]
        if not admitted:
            response = JSONResponse(
                {'error': {'code': 'busy', 'message': '服务器繁忙，本次请求尚未处理，请稍后重试。'}},
                status_code=503, headers={'Retry-After': '3', 'Cache-Control': 'no-store'})
            return await response(scope, receive, send)

        held = True

        def release():
            nonlocal held
            if not held:
                return
            held = False
            task = scope.get('state', {}).get('chat_generation') if is_chat else None
            if task is not None and not task.done():
                # A disconnected client must not free a still-running generation's slot.
                task.add_done_callback(lambda _: lane.slots.release())
            else:
                lane.slots.release()

        async def send_response(message):
            if message['type'] == 'http.response.start':
                # On the pinned FastAPI version, DB dependencies have already exited.
                # Slow file transfers must not occupy ordinary request slots.
                release()
            await send(message)

        token = chat_ticket.set(key)
        try:
            await self.app(scope, receive, send_response)
        finally:
            chat_ticket.reset(token)
            release()
