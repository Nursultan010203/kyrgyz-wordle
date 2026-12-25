"""Ограничение частоты: подбор пароля и рассылка писем.

Счётчики живут в памяти процесса: после перезапуска они обнуляются, а при
нескольких воркерах у каждого свои. За обратным прокси запускайте uvicorn с
--proxy-headers, иначе у всех игроков будет один адрес — адрес прокси.
"""
import math
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, status

WINDOW = 15 * 60  # секунд
PER_ACCOUNT_AND_IP = 5
# Много игроков могут сидеть за одним адресом (мобильный оператор, школа)
PER_IP = 30
# Подбор с разных адресов. Предел высокий, чтобы нельзя было легко
# запереть чужой аккаунт
PER_ACCOUNT = 50

MAILS_PER_ADDRESS = 3
MAILS_PER_IP = 10

_MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._attempts = {}
        self._lock = Lock()

    def _recent(self, key, now):
        times = self._attempts.get(key)
        while times and times[0] <= now - WINDOW:
            times.popleft()
        if not times:
            self._attempts.pop(key, None)
            return ()
        return times

    def take(self, limits: dict) -> int:
        """Занимает попытку по всем ключам {ключ: предел}.

        Возвращает 0 или сколько секунд ждать.
        """
        now = self._clock()
        with self._lock:
            if len(self._attempts) > _MAX_KEYS:
                for key in list(self._attempts):
                    self._recent(key, now)
            wait = 0
            for key, limit in limits.items():
                times = self._recent(key, now)
                if len(times) >= limit:
                    wait = max(wait, math.ceil(times[0] + WINDOW - now))
            if wait:
                return wait
            for key in limits:
                self._attempts.setdefault(key, deque()).append(now)
            return 0


class LoginLimiter(RateLimiter):
    def start(self, account, ip) -> int:
        """Попытка записывается до проверки пароля, чтобы параллельные запросы
        не проскочили предел; удачный вход снимает её через success()."""
        return self.take(
            {
                ("both", account, ip): PER_ACCOUNT_AND_IP,
                ("ip", ip): PER_IP,
                ("account", account): PER_ACCOUNT,
            }
        )

    def success(self, account, ip):
        with self._lock:
            self._attempts.pop(("both", account, ip), None)
            for key in (("ip", ip), ("account", account)):
                times = self._attempts.get(key)
                if times:
                    times.pop()


login_limiter = LoginLimiter()
mail_limiter = RateLimiter()


def client_ip(request) -> str:
    return request.client.host if request.client else ""


def reject_if(wait: int):
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Өтө көп аракет болду. "
                f"{-(-wait // 60)} мүнөттөн кийин кайра аракет кылыңыз."
            ),
            headers={"Retry-After": str(wait)},
        )


def limit_mail(request, address: str):
    reject_if(
        mail_limiter.take(
            {
                ("mail", address): MAILS_PER_ADDRESS,
                ("mail-ip", client_ip(request)): MAILS_PER_IP,
            }
        )
    )
