"""Работа с pip и PyPI: установленные пакеты, сравнение версий, запросы к PyPI."""

import concurrent.futures
import json
import re
import shutil
import subprocess
import sys
import threading

import requests
from packaging.version import Version, InvalidVersion

from ..config import APP_VERSION, PIP_ENV

PYPI_JSON_URL = "https://pypi.org/pypi/{name}/json"
PYPI_SEARCH_URL = "https://pypi.org/search/?q={query}"


def get_pip_command():
    """Базовая команда запуска pip.

    В обычном запуске используется текущий интерпретатор. В сборке PyInstaller
    (sys.frozen) sys.executable указывает на сам PyPilot.exe, поэтому берём
    системный Python через py launcher или python из PATH.
    """
    if getattr(sys, "frozen", False):
        py_launcher = shutil.which("py")
        if py_launcher:
            return [py_launcher, "-m", "pip"]
        python = shutil.which("python")
        if python:
            return [python, "-m", "pip"]
        raise RuntimeError("Python не найден в системе (нужен py launcher или python в PATH)")
    return [sys.executable, "-m", "pip"]


def get_installed_packages():
    try:
        output = subprocess.check_output(
            get_pip_command() + ["list", "--format=json", "--disable-pip-version-check"],
            stderr=subprocess.DEVNULL, env=PIP_ENV, encoding="utf-8", errors="replace"
        )
        return json.loads(output)
    except Exception:
        return []


def is_newer_version(current, latest):
    if not latest or not current:
        return False
    try:
        return Version(latest) > Version(current)
    except InvalidVersion:
        return latest != current


def fetch_latest_version(name, session=None, timeout=3):
    """Возвращает последнюю версию пакета с PyPI или None при неудаче."""
    getter = session.get if session is not None else requests.get
    try:
        with getter(PYPI_JSON_URL.format(name=name), timeout=timeout) as r:
            if r.status_code == 200:
                return r.json()['info']['version']
    except Exception:
        pass
    return None


def find_updates(packages, on_result=None, progress_callback=None, is_cancelled=None,
                 max_workers=15, timeout=3):
    """Проверяет наличие обновлений для установленных пакетов через PyPI API.

    on_result(name, current, latest) — вызывается из рабочего потока при нахождении обновления.
    progress_callback(done, total) — вызывается из рабочего потока после проверки каждого пакета.
    is_cancelled() — необязательная функция-флаг отмены.
    Возвращает список кортежей (name, current, latest).
    """
    updates = []
    total = len(packages)
    if total == 0:
        return updates

    completed = 0
    lock = threading.Lock()
    session = requests.Session()

    def check_pkg(pkg):
        nonlocal completed
        if is_cancelled is not None and is_cancelled():
            return None
        try:
            name = pkg['name']
            curr_ver = pkg['version']
            latest = fetch_latest_version(name, session=session, timeout=timeout)
            if latest and is_newer_version(curr_ver, latest):
                res = (name, curr_ver, latest)
                if on_result is not None:
                    on_result(*res)
                return res
        except Exception:
            pass
        finally:
            with lock:
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)
        return None

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(check_pkg, pkg): pkg for pkg in packages}
            for future in concurrent.futures.as_completed(futures):
                if is_cancelled is not None and is_cancelled():
                    break
                res = future.result()
                if res:
                    updates.append(res)
    finally:
        session.close()

    return updates


def fetch_package_info(query, timeout=5):
    """Точный поиск пакета на PyPI. Возвращает dict(name, version, summary) или None."""
    try:
        with requests.get(PYPI_JSON_URL.format(name=query), timeout=timeout) as r:
            if r.status_code == 200:
                info = r.json()['info']
                return {
                    "name": info['name'],
                    "version": info['version'],
                    "summary": info['summary'] or "Нет описания",
                }
    except Exception:
        pass
    return None


def search_pypi_fallback(query, timeout=8, limit=5):
    """Поиск по каталогу PyPI. Возвращает список имён пакетов (до limit) или []."""
    try:
        headers = {'User-Agent': f'PyPilot/{APP_VERSION}'}
        with requests.get(PYPI_SEARCH_URL.format(query=query), headers=headers, timeout=timeout) as r:
            if r.status_code == 200:
                matches = re.findall(r'<a class="package-snippet" href="/project/([^/]+)/"', r.text)
                matches = list(dict.fromkeys(matches))[:limit]
                if matches:
                    return matches
    except Exception:
        pass
    return []
