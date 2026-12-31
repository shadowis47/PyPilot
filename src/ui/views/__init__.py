"""Экраны (представления) приложения PyPilot."""

from .packages import PackagesView
from .search import SearchView
from .updates import UpdatesView
from .sets import SetsView
from .python_ver import PythonView
from .settings import SettingsView, fix_dependencies
from .logs import LogsView

__all__ = [
    "PackagesView",
    "SearchView",
    "UpdatesView",
    "SetsView",
    "PythonView",
    "SettingsView",
    "LogsView",
    "fix_dependencies",
]
