#!/usr/bin/env python3
"""Проверка API и Keycloak на учебном стенде Cinema Booking."""

import argparse
import base64
import http.client
import json
import os
import sys
import time
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import UUID


class SmokeFailure(Exception):
    pass


def load_url(variable, default=""):
    value = os.environ.get(variable, default)
    if not value:
        return None
    try:
        url = urlsplit(value)
        if (url.scheme not in {"http", "https"} or not url.hostname or url.username is not None
                or url.query or url.fragment or url.port == 0):
            raise ValueError
    except ValueError:
        raise SmokeFailure(f"Некорректный адрес в переменной {variable}") from None
    return url


def request(base, method, path, *, headers=None, body=None, proxy=None):
    destination = proxy or base
    connection_type = (http.client.HTTPSConnection if destination.scheme == "https"
                       else http.client.HTTPConnection)
    connection = connection_type(destination.hostname, destination.port, timeout=5)
    target = base.path.rstrip("/") + path
    if proxy:
        target = f"{base.scheme}://{base.netloc}{target}"
    try:
        connection.request(method, target, body=body, headers={"Host": base.netloc, **(headers or {})})
        response = connection.getresponse()
        return response.status, response.read()
    except (OSError, http.client.HTTPException, UnicodeError) as error:
        raise SmokeFailure(f"{method}: ошибка HTTP-соединения ({type(error).__name__})") from None
    finally:
        connection.close()


def check_status(context, status, expected):
    if status != expected:
        raise SmokeFailure(f"{context}: ожидался HTTP {expected}, получен {status}")
    print(f"OK {context}: HTTP {status}")


def parse_json(data, context):
    try:
        return json.loads(data)
    except ValueError:
        raise SmokeFailure(f"{context}: некорректный JSON") from None


def get_token(keycloak, user, client="cinema-client"):
    context = f"Keycloak выдал токен для {user} / {client}"
    form = urlencode({"grant_type": "password", "client_id": client, "username": user, "password": user})
    status, data = request(keycloak, "POST", "/protocol/openid-connect/token",
                           headers={"Content-Type": "application/x-www-form-urlencoded"}, body=form)
    if status != 200:
        check_status(context, status, 200)
    response = parse_json(data, context)
    try:
        token = response["access_token"]
        _, payload, _ = token.split(".")
        claims = parse_json(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)), context)
        audience = claims.get("aud", [])
        audience = [audience] if isinstance(audience, str) else audience
        if (claims.get("azp") != client or not claims.get("sub") or
                ("cinema-api" in audience) != (client == "cinema-client")):
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SmokeFailure(f"{context}: отсутствует ожидаемый токен или не совпадает его получатель") from None
    check_status(context, status, 200)
    return token, claims["sub"]


def api_check(base, proxy, observations, method, route, expected, *, path=None, role="anonymous", token=None, body=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        body = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    status, data = request(base, method, path or route, headers=headers, body=body, proxy=proxy)
    if observations is not None:
        observations.write(json.dumps({"role": role, "method": method, "route": route, "status": status}) + "\n")
    check_status(f"{role} {method} {route}", status, expected)
    return data


def find_seat(api):
    sessions = parse_json(api("GET", "/sessions", 200), "Список сеансов")
    for session in sessions:
        if session["bookingOpen"]:
            session_id = int(session["id"])
            seats = parse_json(api("GET", "/sessions/{id}/seats", 200, path=f"/sessions/{session_id}/seats"),
                               "Список мест")
            for seat in seats:
                if seat["state"] == "free":
                    return session_id, int(seat["seatId"])
    raise SmokeFailure("Нет открытого сеанса со свободным местом. Проверьте данные учебного стенда.")


def wait_for_health(api):
    deadline = time.monotonic() + 30
    while True:
        try:
            api("GET", "/health", 200)
            return
        except SmokeFailure:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def check_booking(api, viewer1, viewer2, staff, other, session_id, seat_id):
    booking = {"sessionId": session_id, "seatIds": [seat_id]}
    data = api("POST", "/bookings", 201, role="viewer", token=viewer1, body=booking)
    booking_id = str(UUID(parse_json(data, "Новая бронь")["id"]))
    owner_path = f"/bookings/{booking_id}"
    try:
        api("GET", "/bookings/{id}", 200, path=owner_path, role="viewer", token=viewer1)
        own_list = parse_json(api("GET", "/bookings/my", 200, role="viewer", token=viewer1), "Брони владельца")
        if not any(item["id"] == booking_id for item in own_list):
            raise SmokeFailure("Созданной брони нет в списке владельца")
        api("GET", "/bookings/{id}", 404, path=owner_path, role="viewer", token=viewer2)
        api("POST", "/bookings", 409, role="viewer", token=viewer2, body=booking)
        api("GET", "/bookings/my", 401)
        api("GET", "/bookings/my", 401, role="invalid-audience", token=other)
        api("GET", "/staff/bookings", 401)
        api("GET", "/staff/bookings", 403, role="viewer", token=viewer2)
        api("GET", "/staff/bookings", 200, path=f"/staff/bookings?sessionId={session_id}", role="staff", token=staff)
        cancellation = api("DELETE", "/staff/bookings/{id}", 200, path=f"/staff/bookings/{booking_id}",
                           role="staff", token=staff, body={"reason": "smoke check"})
    except (SmokeFailure, KeyError, TypeError, ValueError):
        try:
            api("DELETE", "/bookings/{id}", 204, path=owner_path, role="viewer", token=viewer1)
        except SmokeFailure:
            print("ПРЕДУПРЕЖДЕНИЕ: не удалось подтвердить отмену тестовой брони", file=sys.stderr)
        raise
    result = parse_json(cancellation, "Отмена сотрудником")
    if result["cancelledByStaff"] is not True or result["cancelReason"] != "smoke check":
        raise SmokeFailure("При отмене не сохранены ожидаемые сведения о действии сотрудника")


def run(observations):
    base = load_url("API", "http://localhost:5080")
    keycloak = load_url("KC", "http://localhost:8080/realms/cinema")
    proxy = load_url("SMOKE_API_PROXY")
    if not base or not keycloak:
        raise SmokeFailure("API и KC должны указывать на учебный стенд")
    if proxy and (base.scheme != "http" or proxy.scheme != "http" or proxy.path not in {"", "/"}):
        raise SmokeFailure("SMOKE_API_PROXY поддерживает HTTP-прокси для HTTP-адреса API")

    api = partial(api_check, base, proxy, observations)
    wait_for_health(api)
    api("GET", "/movies", 200)
    session_id, seat_id = find_seat(api)
    viewer1, owner = get_token(keycloak, "viewer1")
    viewer2, non_owner = get_token(keycloak, "viewer2")
    staff, employee = get_token(keycloak, "staff1")
    other, _ = get_token(keycloak, "viewer1", "other-client")
    if len({owner, non_owner, employee}) != 3:
        raise SmokeFailure("Учебные токены должны принадлежать трём разным пользователям")
    check_booking(api, viewer1, viewer2, staff, other, session_id, seat_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, help="Записать роли, маршруты и HTTP-статусы в JSONL")
    args = parser.parse_args()
    try:
        output = args.observations.open("w", encoding="utf-8") if args.observations else nullcontext()
        with output as observations:
            run(observations)
    except SmokeFailure as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    except (KeyError, TypeError, ValueError, OSError):
        print("FAIL Некорректные данные стенда или ошибка записи наблюдений", file=sys.stderr)
        return 1
    print("Все проверки пройдены")
    return 0


if __name__ == "__main__":
    sys.exit(main())
