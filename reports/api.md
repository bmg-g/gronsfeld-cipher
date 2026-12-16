# Проверка REST API

В таблице сопоставлены коды ответов из исходного протокола Postman и контрольного запуска через FastAPI TestClient. Запросы выполнялись по порядку в пустом хранилище. Знак «+» означает, что оба кода совпали с ожидаемым.

| № | Сценарий | Запрос | Ожидалось | Postman | TestClient | Итог |
|---:|---:|---|---:|---:|---:|:---:|
| 1 | 01 | `POST /api/auth/register` | 201 | 201 | 201 | + |
| 2 | 01 | `POST /api/auth/login` | 200 | 200 | 200 | + |
| 3 | 02 | `POST /api/auth/register` | 409 | 409 | 409 | + |
| 4 | 02 | `POST /api/auth/register` | 400 | 400 | 400 | + |
| 5 | 02 | `POST /api/auth/register` | 422 | 422 | 422 | + |
| 6 | 03 | `POST /api/auth/login` | 200 | 200 | 200 | + |
| 7 | 03 | `GET /api/texts` | 401 | 401 | 401 | + |
| 8 | 03 | `GET /api/texts` | 200 | 200 | 200 | + |
| 9 | 03 | `POST /api/auth/login` | 401 | 401 | 401 | + |
| 10 | 04 | `POST /api/texts` | 201 | 201 | 201 | + |
| 11 | 05 | `GET /api/texts/1` | 200 | 200 | 200 | + |
| 12 | 06 | `POST /api/texts/encrypt` | 201 | 201 | 201 | + |
| 13 | 07 | `POST /api/texts/decrypt` | 201 | 201 | 201 | + |
| 14 | 08 | `GET /api/texts?type=encrypted_text` | 200 | 200 | 200 | + |
| 15 | 09 | `PATCH /api/texts/1` | 200 | 200 | 200 | + |
| 16 | 10 | `PATCH /api/texts/2` | 400 | 400 | 400 | + |
| 17 | 10 | `PATCH /api/texts/1` | 400 | 400 | 400 | + |
| 18 | 10 | `GET /api/texts/99` | 404 | 404 | 404 | + |
| 19 | 11 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 20 | 11 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 21 | 11 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 22 | 11 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 23 | 12 | `POST /api/texts/encrypt` | 201 | 201 | 201 | + |
| 24 | 13 | `POST /api/texts/decrypt` | 201 | 201 | 201 | + |
| 25 | 14 | `POST /api/auth/register` | 201 | 201 | 201 | + |
| 26 | 14 | `POST /api/auth/login` | 200 | 200 | 200 | + |
| 27 | 14 | `POST /api/texts/encrypt` | 201 | 201 | 201 | + |
| 28 | 14 | `POST /api/texts/encrypt` | 201 | 201 | 201 | + |
| 29 | 14 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 30 | 14 | `POST /api/texts/encrypt` | 422 | 422 | 422 | + |
| 31 | 14 | `POST /api/auth/logout` | 204 | 204 | 204 | + |
| 32 | 15 | `POST /api/auth/register` | 201 | 201 | 201 | + |
| 33 | 15 | `POST /api/auth/login` | 200 | 200 | 200 | + |
| 34 | 15 | `GET /api/texts/1` | 404 | 404 | 404 | + |
| 35 | 15 | `PATCH /api/texts/1` | 404 | 404 | 404 | + |
| 36 | 15 | `DELETE /api/texts/1` | 404 | 404 | 404 | + |
| 37 | 15 | `POST /api/texts/encrypt` | 404 | 404 | 404 | + |
| 38 | 16 | `DELETE /api/texts/1` | 204 | 204 | 204 | + |
| 39 | 16 | `GET /api/texts/1` | 404 | 404 | 404 | + |
| 40 | 16 | `GET /api/texts/2` | 200 | 200 | 200 | + |
| 41 | 17 | `GET /api/texts` | 401 | 401 | 401 | + |
| 42 | 17 | `POST /api/texts` | 401 | 401 | 401 | + |
| 43 | 17 | `GET /api/texts` | 200 | 200 | 200 | + |
| 44 | 18 | `GET /api/history` | 401 | 401 | 401 | + |
| 45 | 18 | `GET /api/history` | 401 | 401 | 401 | + |
| 46 | 18 | `GET /api/history` | 200 | 200 | 200 | + |
| 47 | 19 | `POST /api/texts` | 201 | 201 | 201 | + |
| 48 | 19 | `POST /api/texts` | 401 | 401 | 401 | + |
| 49 | 19 | `GET /api/texts` | 200 | 200 | 200 | + |
| 50 | 20 | `GET /api/history` | 200 | 200 | 200 | + |
| 51 | 20 | `DELETE /api/history` | 204 | 204 | 204 | + |
| 52 | 20 | `GET /api/history` | 200 | 200 | 200 | + |
| 53 | 20 | `GET /api/texts/2` | 200 | 200 | 200 | + |
| 54 | 21 | `PATCH /api/auth/password` | 400 | 400 | 400 | + |
| 55 | 21 | `PATCH /api/auth/password` | 400 | 400 | 400 | + |
| 56 | 22 | `PATCH /api/auth/password` | 200 | 200 | 200 | + |
| 57 | 22 | `GET /api/texts` | 401 | 401 | 401 | + |
| 58 | 22 | `POST /api/auth/login` | 401 | 401 | 401 | + |
| 59 | 22 | `POST /api/auth/login` | 200 | 200 | 200 | + |
| 60 | 23 | `POST /api/auth/logout` | 204 | 204 | 204 | + |
| 61 | 23 | `GET /api/texts` | 401 | 401 | 401 | + |
| 62 | 23 | `POST /api/auth/logout` | 204 | 204 | 204 | + |
