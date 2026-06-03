"""用户会话管理：UserSession 和 SessionManager。

管理每个 QQ 用户的对话记忆、取消令牌、超时清理。
"""
import time
import asyncio
import logging

logger = logging.getLogger(__name__)


class UserSession:
    """单个用户的对话会话，管理记忆和取消令牌"""

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.memory = []
        self.cancel_token = {"cancel": False}
        self.last_active = time.time()

    def is_expired(self, ttl: int) -> bool:
        return time.time() - self.last_active > ttl

    def update_activity(self):
        self.last_active = time.time()

    def add_message(self, role: str, content: str):
        self.memory.append({"role": role, "content": content})

    def trim_history(self, max_length: int):
        if len(self.memory) > max_length:
            self.memory = self.memory[-max_length:]

    def clear_memory(self):
        self.memory = []


class SessionManager:
    """管理所有用户的会话，自动清理过期会话"""

    def __init__(self, admin_qq_id: str = "", ttl: int = 3600, max_history: int = 10):
        self._sessions: dict[str, UserSession] = {}
        self._lock = asyncio.Lock()
        self._bind_lock = asyncio.Lock()
        self.ttl = ttl
        self.max_history = max_history
        self.admin_qq_id = admin_qq_id

    def get_session(self, user_id: str) -> UserSession:
        if user_id not in self._sessions:
            self._sessions[user_id] = UserSession(user_id)
        session = self._sessions[user_id]
        session.update_activity()
        self._prune_expired()
        return session

    def _prune_expired(self):
        """惰性清理过期会话（每 10 次访问触发）"""
        if len(self._sessions) > 100 and hash(next(iter(self._sessions))) % 10 == 0:
            stale = [uid for uid, s in self._sessions.items() if s.is_expired(self.ttl)]
            for uid in stale:
                del self._sessions[uid]
            if stale:
                logger.info(f"🧹 已清理 {len(stale)} 个过期会话")
