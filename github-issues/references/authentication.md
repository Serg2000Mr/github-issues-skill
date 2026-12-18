# Как дать агенту доступ к GitHub

Если агент предлагает подключить GitHub, войдите в свой аккаунт GitHub и разрешите агенту работать с задачами нужного репозитория. Если доступ уже настроен, этот шаг можно пропустить.

При работе через GitHub CLI (`gh`) можно использовать уже настроенный вход. Если для подключения нужен персональный токен (PAT), это ключ доступа, который вы создаёте в настройках GitHub. Ниже описано, как выбрать минимальные права и передать ключ без раскрытия в переписке.

## Выбрать права

| Куда вы хотите писать | Какой доступ выбрать |
| --- | --- |
| В свой репозиторий или репозиторий организации, которая его разрешила | Fine-grained PAT только для выбранного репозитория: **Issues: Read and write**, автоматически добавляемое **Metadata: Read-only**. |
| В чужой публичный проект, где вы не участник | Fine-grained PAT не поддерживает такой сценарий. Если правила проекта допускают обращения, один из вариантов для CLI — classic PAT со scope **`public_repo`**. Он шире, чем право только на Issues. |

Организация может требовать одобрения fine-grained токена, запретить classic PAT или требовать SSO. Не обходите её правила.

## Создать PAT

1. Откройте GitHub → **Settings → Developer settings → Personal access tokens**.
2. Для **Fine-grained tokens → Generate new token** задайте назначение и срок, выберите **Resource owner → Only select repositories** и нужный репозиторий. В **Repository permissions** задайте **Issues: Read and write**. Если организация требует одобрения, дождитесь его.
3. Если вам нужен **classic PAT**, вместо предыдущего шага откройте **Tokens (classic) → Generate new token (classic)**. Задайте срок и выберите только нужные scopes.

## Передать токен без раскрытия

Храните токен в защищённом хранилище клиента. Если используете `gh` с отдельным PAT, передайте его из менеджера секретов через `GH_TOKEN` только процессу агента или CLI. Не вставляйте значение в чат, команду, Markdown или репозиторий и не включайте отладочный HTTP-вывод. Проверьте аккаунт без показа токена:

```sh
gh api --hostname github.com user --jq .login
```

Если токен утёк, сразу отзовите его в настройках GitHub: редактирования issue или лога недостаточно.

## Права исходного подключения для совместимости

У исходного подключения были подтверждены четыре classic/OAuth scopes: **`repo`, `read:org`, `gist`, `delete_repo`**. Это список для **Tokens (classic)**, не настройка fine-grained и не рекомендация для работы с issues. `repo` даёт широкий доступ к репозиториям, включая приватные; `read:org` разрешает чтение данных организации; `gist` даёт доступ к работе с gist; `delete_repo` позволяет удалять репозитории при наличии этого права у аккаунта. Не выдавайте расширенный профиль только ради issue или комментария.

Справка GitHub: [токены и их ограничения](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens), [classic scopes](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps), [создание issue](https://docs.github.com/en/rest/issues/issues#create-an-issue), [добавление комментария](https://docs.github.com/en/rest/issues/comments#create-an-issue-comment), [переменные CLI](https://cli.github.com/manual/gh_help_environment).
