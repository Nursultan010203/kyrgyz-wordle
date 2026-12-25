"""Google, Apple, почта и восстановление пароля. Сеть не нужна."""
import os
import re
import unittest
from http.cookies import SimpleCookie
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import jwt
from fastapi import BackgroundTasks, HTTPException, Response
from pydantic import ValidationError

from tests import test_rating as _database  # noqa: F401  тестовая SQLite
from backend import account, auth, login_limit, mailer, oauth
from backend.database import Base, SessionLocal, engine
from backend.models import EmailToken, OAuthIdentity, User, UserEmail
from backend.schemas import UserCreate
from backend.security import hash_password

ENV = {
    "GOOGLE_CLIENT_ID": "google-id",
    "GOOGLE_CLIENT_SECRET": "google-secret",
    "SMTP_HOST": "mail.test",
    "MAIL_FROM": "game@mail.test",
    "PUBLIC_URL": "https://game.test",
    "SMTP_USER": "",
}
REQUEST = SimpleNamespace(client=SimpleNamespace(host="test"))


def cookies(response):
    jar = SimpleCookie()
    for name, value in response.raw_headers:
        if name == b"set-cookie":
            jar.load(value.decode())
    return {k: v.value for k, v in jar.items()}


class Accounts(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        self.mails = []
        for item in (
            patch.dict(os.environ, ENV),
            patch.object(mailer, "send_mail", lambda *a: self.mails.append(a)),
            patch.object(login_limit.mail_limiter, "_attempts", {}),
            patch.object(login_limit.login_limiter, "_attempts", {}),
        ):
            item.start()
            self.addCleanup(item.stop)
        self.db = SessionLocal()
        self.addCleanup(self.db.close)

    def fails(self, code, call, *args, **kwargs):
        with self.assertRaises(HTTPException) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.status_code, code)

    def user(self, name="player", password="old-password", email=None):
        user = User(username=name, password_hash=hash_password(password))
        self.db.add(user)
        self.db.commit()
        if email:
            self.db.add(
                UserEmail(
                    user_id=user.id, email=email, verified_at=account.utc_now()
                )
            )
            self.db.commit()
        return user

    def google(self, sub="g-1", link=None, claims=None, state=None):
        """Весь путь туда и обратно; возвращает (исход, cookie результата)."""
        response = Response()
        url = oauth.start("google", response, link)["url"]
        query = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        token = {
            "iss": "https://accounts.google.com",
            "aud": "google-id",
            "sub": sub,
            "nonce": query["nonce"],
            "exp": 4102444800,
            **(claims or {}),
        }
        answer = {"id_token": jwt.encode(token, "x" * 32, algorithm="HS256")}
        with patch.object(oauth, "_post_form", return_value=answer), self.quiet():
            back = oauth.callback(
                "google",
                code="code",
                state=state or query["state"],
                error=None,
                saved_state=cookies(response)[oauth.STATE_COOKIE],
                db=self.db,
            )
        self.db.expire_all()
        outcome = back.headers["location"].split("#auth=")[1]
        return outcome, cookies(back).get(oauth.RESULT_COOKIE)

    def quiet(self):
        return patch.object(oauth.logger, "warning")

    def me(self, token):
        with SessionLocal() as db:
            return auth.get_current_user(token["access_token"], db).username

    def link_from_mail(self, kind):
        return re.search(rf"/#{kind}=(\S+)", self.mails[-1][2])[1]

    # ---------- Google ----------
    def test_new_google_player_picks_a_name_then_signs_in(self):
        claims = {"email": "New@gmail.com", "email_verified": True}
        outcome, result = self.google(claims=claims)
        self.assertEqual(outcome, "done")
        self.assertEqual(
            oauth.finish(Response(), result, self.db), {"needs_username": True}
        )
        self.user("taken")
        self.fails(400, oauth.register, oauth.NewPlayer(username="taken"),
                   Response(), result, self.db)
        token = oauth.register(
            oauth.NewPlayer(username="fresh"), Response(), result, self.db
        )
        self.assertEqual(self.me(token), "fresh")
        self.assertEqual(self.db.query(UserEmail).one().email, "new@gmail.com")
        # Второй раз — сразу вход; тем же результатом второй аккаунт не создать
        self.fails(400, oauth.register, oauth.NewPlayer(username="again"),
                   Response(), result, self.db)
        _, result = self.google()
        self.assertEqual(self.me(oauth.finish(Response(), result, self.db)), "fresh")

    def test_google_account_has_no_password_login(self):
        _, result = self.google()
        oauth.register(oauth.NewPlayer(username="social"), Response(), result, self.db)
        form = SimpleNamespace(username="social", password="!")
        self.fails(401, auth.login_user, REQUEST, form, self.db)

    def test_forged_answers_are_refused(self):
        for claims in (
            {"aud": "someone-else"},
            {"iss": "https://evil.test"},
            {"nonce": "other"},
            {"exp": 1},
            {"sub": ""},
        ):
            self.assertEqual(self.google(claims=claims), ("error", None))
        self.assertEqual(self.google(state="other"), ("error", None))

    def test_linking_keeps_the_account(self):
        user, other = self.user(), self.user("other")
        self.assertEqual(self.google(link=user)[0], "linked")
        self.assertEqual(self.google(link=user)[0], "linked")
        self.assertEqual(self.google(link=other)[0], "taken")
        self.assertEqual(self.google(sub="g-2", link=user)[0], "taken")
        self.assertEqual(self.db.query(OAuthIdentity).one().user_id, user.id)
        info = account.read_account(user, self.db)
        self.assertEqual(info["providers"], ["google"])

    def test_auto_link_only_when_google_owns_the_address(self):
        self.user("gmail", email="me@gmail.com")
        self.user("work", email="me@work.test")
        claims = {"email": "me@gmail.com", "email_verified": True}
        _, result = self.google("g-1", claims=claims)
        self.assertEqual(self.me(oauth.finish(Response(), result, self.db)), "gmail")
        for claims in (
            {"email": "me@work.test", "email_verified": True},
            {"email": "me@gmail.com", "email_verified": False},
        ):
            _, result = self.google("g-9", claims=claims)
            self.assertTrue(
                oauth.finish(Response(), result, self.db)["needs_username"]
            )

    def test_cookies_and_tokens_are_not_interchangeable(self):
        user = self.user()
        access = auth.issue_access_token(user)["access_token"]
        self.fails(400, oauth.finish, Response(), access, self.db)
        _, result = self.google(link=user)
        _, result = self.google()
        self.fails(401, auth.get_current_user, result, self.db)

    def test_apple_needs_https_and_all_settings(self):
        self.assertFalse(oauth.is_configured("apple"))
        self.fails(503, oauth.start, "apple", Response(), None)

    # ---------- Почта ----------
    def forgot(self, email):
        tasks = BackgroundTasks()
        answer = account.forgot_password(
            account.EmailRequest(email=email), REQUEST, tasks
        )
        for task in tasks.tasks:
            task.func(*task.args)
        self.db.expire_all()
        return answer

    def set_email(self, user, email, password="old-password"):
        tasks = BackgroundTasks()
        account.set_email(
            account.SetEmailRequest(email=email, password=password),
            REQUEST, tasks, user,
        )
        for task in tasks.tasks:
            task.func(*task.args)
        self.db.expire_all()

    def test_reset_password_from_the_letter(self):
        user = self.user(email="me@mail.test")
        old = auth.issue_access_token(user)
        self.assertEqual(self.forgot(" ME@mail.test "), self.forgot("no@mail.test"))
        self.assertEqual([m[0] for m in self.mails], ["me@mail.test"])

        link = self.link_from_mail("reset")
        self.assertNotIn(link, [t.token_hash for t in self.db.query(EmailToken)])
        data = account.ResetRequest(token=link, password="new-password")
        self.assertEqual(self.me(account.reset_password(data, self.db)), "player")
        self.fails(401, self.me, old)
        self.fails(400, account.reset_password, data, self.db)
        form = SimpleNamespace(username="player", password="new-password")
        self.assertTrue(auth.login_user(REQUEST, form, self.db))

    def test_expired_and_replaced_links_do_not_work(self):
        self.user(email="me@mail.test")
        self.forgot("me@mail.test")
        first = self.link_from_mail("reset")
        self.forgot("me@mail.test")
        second = self.link_from_mail("reset")
        self.fails(400, account.reset_password,
                   account.ResetRequest(token=first, password="new-password"), self.db)
        self.fails(400, account.confirm_email,
                   account.TokenRequest(token=second), self.db)
        self.db.query(EmailToken).update({"expires_at": account.utc_now().replace(year=2020)})
        self.db.commit()
        self.fails(400, account.reset_password,
                   account.ResetRequest(token=second, password="new-password"), self.db)

    def test_email_is_saved_only_after_confirmation(self):
        user = self.user()
        self.fails(403, self.set_email, user, "me@mail.test", "wrong")
        self.set_email(user, "me@mail.test")
        self.assertIsNone(self.db.get(UserEmail, user.id))
        data = account.TokenRequest(token=self.link_from_mail("verify"))
        account.confirm_email(data, self.db)
        self.assertEqual(self.db.get(UserEmail, user.id).email, "me@mail.test")

        self.set_email(self.user("second"), "me@mail.test")
        self.assertNotIn("#verify", self.mails[-1][2])

    def test_letters_are_limited(self):
        for _ in range(login_limit.MAILS_PER_ADDRESS):
            self.forgot("me@mail.test")
        self.fails(429, self.forgot, "me@mail.test")

    def test_registration_with_email(self):
        tasks = BackgroundTasks()
        data = UserCreate(username="fresh", password="password1", email="a@b.test")
        auth.register_user(data, REQUEST, tasks, self.db)
        self.assertEqual(len(tasks.tasks), 1)
        for bad in ("a@b", "é@b.test", "a@b.test\nBcc: x@y.test", "a b@c.test"):
            with self.assertRaises(ValidationError):
                UserCreate(username="fresh", password="password1", email=bad)

    def test_nothing_is_offered_without_settings(self):
        with patch.dict(os.environ, {k: "" for k in ENV}):
            self.assertEqual(
                account.auth_options(),
                {"google": False, "apple": False, "email": False},
            )
            self.fails(503, self.forgot, "me@mail.test")
        with patch.dict(os.environ, {"SMTP_USER": "me", "SMTP_PASSWORD": ""}):
            self.assertFalse(account.auth_options()["email"])


if __name__ == "__main__":
    unittest.main()
