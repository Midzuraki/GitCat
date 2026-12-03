"""Окно с разбором: что не так в репозитории и как это починить."""

from __future__ import annotations

import html
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTextBrowser,
                               QVBoxLayout, QWidget)

from gitcat.core.detector import detect
from gitcat.core.explain import explain, format_html
from gitcat.core.monitor import Status

_HINT_IDLE = (
    "<h3>Пока не вижу репозитория</h3>"
    "<p>Откройте терминал и зайдите в папку проекта (хук терминала должен быть подключён: "
    "<code>gitcat hooks install</code>) или выберите репозиторий вручную кнопкой ниже.</p>")


def _ago(ts: float) -> str:
    seconds = max(0, int(time.time() - ts))
    if seconds < 10:
        return "только что"
    if seconds < 60:
        return f"{seconds} с назад"
    if seconds < 3600:
        return f"{seconds // 60} мин назад"
    return f"{seconds // 3600} ч назад"


class MainWindow(QWidget):
    def __init__(self, controller, icon):
        super().__init__()
        self._controller = controller
        self._status = Status()
        self.setWindowTitle("GitCat")
        self.setWindowIcon(icon)
        self.resize(580, 680)

        self.header = QLabel()
        self.header.setWordWrap(True)

        self.browser = QTextBrowser()

        self.paste = QPlainTextEdit()
        self.paste.setPlaceholderText(
            "Вставьте сюда текст ошибки git (например, из упавшего git push) и нажмите «Разобрать»")
        self.paste.setFixedHeight(90)
        explain_btn = QPushButton("Разобрать")
        explain_btn.clicked.connect(self._render)
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self._clear_text)

        pick_btn = QPushButton("Выбрать репозиторий…")
        pick_btn.clicked.connect(self._controller.choose_repo)
        auto_btn = QPushButton("Авто (по терминалу)")
        auto_btn.clicked.connect(self._controller.set_auto)
        fetch_btn = QPushButton("Проверить GitHub сейчас")
        fetch_btn.clicked.connect(self._controller.fetch_now)

        text_buttons = QHBoxLayout()
        text_buttons.addWidget(explain_btn)
        text_buttons.addWidget(clear_btn)
        text_buttons.addStretch(1)
        repo_buttons = QHBoxLayout()
        repo_buttons.addWidget(pick_btn)
        repo_buttons.addWidget(auto_btn)
        repo_buttons.addWidget(fetch_btn)
        repo_buttons.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(self.header)
        layout.addWidget(self.browser, 1)
        layout.addWidget(self.paste)
        layout.addLayout(text_buttons)
        layout.addLayout(repo_buttons)

        self._render()

        # «проверено N мин назад» должно «стареть» и без новых статусов
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_header)
        self._timer.start(30_000)

    # ----- вызывается контроллером -----

    def show_status(self, status: Status) -> None:
        self._status = status
        self._render()

    def closeEvent(self, event) -> None:  # noqa: N802 - имя задано Qt
        """Крестик прячет окно в трей, а не завершает программу."""
        event.ignore()
        self.hide()

    # ----- внутреннее -----

    def _clear_text(self) -> None:
        self.paste.clear()
        self._render()

    def _header_text(self) -> str:
        st = self._status
        if st.repo is None:
            return "Слежу за: ничего не выбрано"
        branch = (st.state.branch or "detached HEAD") if st.state else "?"
        mode = "ручной выбор" if self._controller.is_manual() else "авто, по терминалу"
        return f"Слежу за: {st.repo}\nВетка: {branch} · режим: {mode}\n{self._remote_line()}"

    def _remote_line(self) -> str:
        st = self._status
        if st.state is None or not st.state.remotes:
            return "GitHub: адрес не настроен"
        if st.fetched_at is None:
            return ("GitHub: ещё не проверялся" if self._controller.fetch_enabled
                    else "GitHub: автопроверка выключена")
        if st.fetch_error:
            return f"GitHub: не удалось проверить ({st.fetch_error})"
        return f"GitHub: проверен {_ago(st.fetched_at)}"

    def _update_header(self) -> None:
        self.header.setText(self._header_text())

    def _render(self) -> None:
        st = self._status
        self.header.setText(self._header_text())

        if st.repo is None:
            self.browser.setHtml(_HINT_IDLE)
            return
        if st.error or st.state is None:
            self.browser.setHtml(f"<h3>Не получилось проверить репозиторий</h3><p>{html.escape(str(st.error))}</p>")
            return

        text = self.paste.toPlainText().strip()
        problems = detect(st.state, text) if text else list(st.problems)
        parts = []
        if text and {p.id for p in problems} == {p.id for p in st.problems}:
            parts.append("<p><i>В этом тексте я не нашёл знакомых ошибок git. "
                         "Показываю то, что вижу в самом репозитории.</i></p>")
        if not problems:
            parts.append("<h3>Всё в порядке</h3><p>Проблем не найдено.</p>")
        for problem in problems:
            parts.append(format_html(problem, explain(problem)))
            parts.append("<hr>")
        self.browser.setHtml("".join(parts))
