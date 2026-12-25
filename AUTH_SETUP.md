# Google, Apple и почта

Кнопки «Google менен кирүү», «Apple менен кирүү» и «Сырсөздү унуттуңузбу?»
появляются на сайте сами, когда соответствующие строки есть в `.env`.
После правки `.env` перезапустите бэкенд.

`.env` и ключ Apple (`.p8`) — секреты: не публикуйте их и не добавляйте в git.

## Новая установка

    pip install -r requirements.txt
    python -m backend.init_db

## Адрес сайта

    PUBLIC_URL=http://localhost:5173

На своём компьютере эту строку можно не писать. После публикации укажите
настоящий адрес, например `https://example.kg`, без `/` в конце.

## Google (бесплатно, работает и на localhost)

1. Откройте <https://console.cloud.google.com/> и создайте проект.
2. В разделе Google Auth Platform заполните название приложения и почту.
   Аудитория — External.
3. Clients → Create client → Web application.
4. В Authorized redirect URIs добавьте точно такой адрес:
   `http://localhost:5173/api/auth/oauth/google/callback`
   После публикации добавьте такой же с адресом сайта.
5. Скопируйте Client ID и Client secret в `.env`:

       GOOGLE_CLIENT_ID=...
       GOOGLE_CLIENT_SECRET=...

Пока приложение в режиме Testing, входить могут только адреса из списка
Test users. Для всех нажмите Publish app.

## Почта для восстановления пароля

Подойдёт любой SMTP. Для Gmail включите двухэтапную проверку и создайте пароль
приложения: <https://myaccount.google.com/apppasswords>. Обычный пароль не подойдёт.

    SMTP_HOST=smtp.gmail.com
    SMTP_PORT=587
    SMTP_USER=адрес@gmail.com
    SMTP_PASSWORD=пароль приложения
    MAIL_FROM=Кыргыз Wordle <адрес@gmail.com>

Без двухэтапной проверки подойдёт <https://www.brevo.com/> (бесплатно до 300 писем
в день). Логин и SMTP key — в разделе SMTP & API, это не API key:

    SMTP_HOST=smtp-relay.brevo.com
    SMTP_PORT=587
    SMTP_USER=логин со страницы SMTP & API
    SMTP_PASSWORD=SMTP key
    MAIL_FROM=Кыргыз Wordle <подтверждённый отправитель>

Пока отправитель на gmail.com, Brevo подставляет вместо него свой адрес. После
публикации подключите в Brevo домен сайта, тогда письма реже попадут в спам.

Восстановить пароль может только игрок, который подтвердил почту.

## Apple (платно, только после публикации)

Нужны участие в Apple Developer Program (около 99 $ в год) и сайт с HTTPS:
localhost Apple не принимает.

1. <https://developer.apple.com/account/resources/identifiers> → App ID
   с включённым Sign in with Apple.
2. Там же Services ID. Это и есть `APPLE_CLIENT_ID`. В его настройках укажите
   домен и Return URL: `https://ваш-сайт/api/auth/oauth/apple/callback`
3. Keys → новый ключ с Sign in with Apple. Файл `.p8` скачивается один раз.

       PUBLIC_URL=https://ваш-сайт
       APPLE_CLIENT_ID=...
       APPLE_TEAM_ID=...
       APPLE_KEY_ID=...
       APPLE_PRIVATE_KEY_FILE=C:/secrets/AuthKey_XXXXXXXXXX.p8

## Если не получается

- `redirect_uri_mismatch` у Google: адрес в консоли отличается от
  `PUBLIC_URL/api/auth/oauth/google/callback`.
- Причина неудачного входа и ошибки почты пишутся в терминал бэкенда.
