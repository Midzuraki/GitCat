"""Главное окно: вкладки «Ошибки», «Команды», «FAQ». Плоский чёрно-белый стиль в духе GitHub."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from gitcat import __version__, about
from gitcat.content.commands import COMMANDS
from gitcat.content.faq import FAQ
from gitcat.content.problems import explanation_blocks
from gitcat.core.explain import explain
from gitcat.core.monitor import Status
from gitcat.ui import prefs
from gitcat.ui.assets import load_pet_pixmaps
from gitcat.ui.theme import LIGHT, THEMES, build_qss
from gitcat.ui.viewmodel import ErrorsView, build_errors_view
from gitcat.ui.widgets import (MasterDetail, add_blocks, clear_layout, label, mono_font, scroll_area)

_BADGES = {"error": ("badgeError", "ОШИБКА"), "warning": ("badgeWarn", "ВНИМАНИЕ"), "info": ("badgeInfo", "ИНФО")}
_TABS = ("Ошибки", "Команды", "FAQ")


class MainWindow(QWidget):
    def __init__(self, controller, icon, theme_name: str = "light"):
        super().__init__()
        self._controller = controller
        self._status = Status()
        self._theme = THEMES.get(theme_name, LIGHT)
        self._pixmaps = load_pet_pixmaps()
        self.view = ErrorsView()
        self.counter_values = [0, len(COMMANDS), len(FAQ)]
        self.current_tab = 0

        self.setObjectName("root")
        self.setWindowTitle("GitCat")
        self.setWindowIcon(icon)
        self.resize(1000, 720)
        self.setMinimumSize(780, 520)

        self.commands = MasterDetail(COMMANDS)
        self.faq = MasterDetail(FAQ)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_errors_page())
        self.stack.addWidget(self.commands)
        self.stack.addWidget(self.faq)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(self._build_tabs())
        root.addWidget(self.stack, 1)
        root.addWidget(self._build_footer())

        self.setStyleSheet(build_qss(self._theme))
        self._render()

        # «проверено N мин назад» должно обновляться и без новых статусов
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_banner)
        self._timer.start(30_000)

    # ----- вызывается контроллером -----

    def show_status(self, status: Status) -> None:
        self._status = status
        self._render()

    def closeEvent(self, event) -> None:  # noqa: N802 - имя задано Qt
        """Крестик прячет окно в трей, а не завершает программу."""
        event.ignore()
        self.hide()

    # ----- сборка окна -----

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(18, 10, 18, 10)
        row.setSpacing(12)

        logo = QLabel()
        pm = self._pixmaps["sleep"]
        logo.setPixmap(pm.scaledToHeight(22, Qt.TransformationMode.SmoothTransformation))
        brand = QLabel(about.APP_NAME)
        brand.setObjectName("brand")
        self.chip = QLabel("")
        self.chip.setObjectName("chip")

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по командам и вопросам")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self._on_search)

        fetch_btn = QPushButton("Проверить GitHub")
        fetch_btn.clicked.connect(self._controller.fetch_now)
        repo_btn = QPushButton("Репозиторий")
        menu = QMenu(repo_btn)
        menu.aboutToShow.connect(lambda: self._controller.fill_repo_menu(menu))
        repo_btn.setMenu(menu)
        theme_btn = QPushButton("Тема")
        theme_btn.clicked.connect(self._toggle_theme)

        row.addWidget(logo)
        row.addWidget(brand)
        row.addWidget(self.chip, 1)
        row.addWidget(self.search)
        row.addWidget(fetch_btn)
        row.addWidget(repo_btn)
        row.addWidget(theme_btn)
        return header

    def _build_tabs(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("tabs")
        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 0, 18, 0)
        row.setSpacing(18)

        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons, self._counters = [], []
        for i, title in enumerate(_TABS):
            button = QPushButton(title)
            button.setObjectName("tab")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tab_group.addButton(button, i)
            counter = QLabel("0")
            counter.setObjectName("counter")
            holder = QWidget()
            h = QHBoxLayout(holder)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            h.addWidget(button)
            h.addWidget(counter, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(holder)
            self.tab_buttons.append(button)
            self._counters.append(counter)
        row.addStretch(1)
        self.tab_buttons[0].setChecked(True)
        self.tab_group.idClicked.connect(self._select_tab)
        return bar

    def _build_footer(self) -> QWidget:
        footer = QFrame()
        footer.setObjectName("footer")
        row = QHBoxLayout(footer)
        row.setContentsMargins(18, 8, 18, 8)
        row.addWidget(QLabel(about.FOOTER))
        row.addStretch(1)
        link = QPushButton("О программе")
        link.setObjectName("link")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.clicked.connect(self._show_about)
        row.addWidget(link)
        return footer

    def _build_errors_page(self) -> QWidget:
        area, _body, layout = scroll_area()
        self.banner_box = QVBoxLayout()
        self.problems_box = QVBoxLayout()
        self.problems_box.setSpacing(16)
        layout.addLayout(self.banner_box)
        layout.addLayout(self.problems_box)
        layout.addWidget(self._build_paste_card())
        layout.addStretch(1)
        return area

    def _build_paste_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 16)
        v.setSpacing(8)
        v.addWidget(label("Разобрать текст ошибки git", "h2"))
        v.addWidget(label("Скопируйте сообщение из терминала (например, после упавшего git push), "
                          "вставьте сюда и нажмите «Разобрать».", "muted"))
        self.paste = QPlainTextEdit()
        self.paste.setFont(mono_font())
        self.paste.setPlaceholderText("fatal: The current branch feature has no upstream branch.")
        self.paste.setFixedHeight(92)
        row = QHBoxLayout()
        analyze = QPushButton("Разобрать")
        analyze.setObjectName("primary")
        analyze.clicked.connect(self._render)
        clear = QPushButton("Очистить")
        clear.clicked.connect(self._clear_text)
        row.addWidget(analyze)
        row.addWidget(clear)
        row.addStretch(1)
        v.addWidget(self.paste)
        v.addLayout(row)
        return card

    # ----- отрисовка вкладки «Ошибки» -----

    def _compute_view(self) -> None:
        self.view = build_errors_view(
            self._status, manual=self._controller.is_manual(),
            fetch_enabled=self._controller.fetch_enabled, pasted_text=self.paste.toPlainText())

    def _render(self) -> None:
        self._compute_view()
        self._draw_banner()
        self._draw_problems()
        self._update_chip()
        self._update_counters()

    def _refresh_banner(self) -> None:
        self._compute_view()
        self._draw_banner()

    def _draw_banner(self) -> None:
        clear_layout(self.banner_box)
        v = self.view
        card = QFrame()
        card.setObjectName("banner")
        row = QHBoxLayout(card)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(18)

        pet = QLabel()
        pet.setPixmap(self._pixmaps[v.pose].scaledToHeight(54, Qt.TransformationMode.SmoothTransformation))
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(label(v.headline, "h1"))
        for line in (*v.lines, v.repo_line, v.branch_line, v.github_line):
            if line:
                col.addWidget(label(line, "muted"))
        row.addWidget(pet, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(col, 1)
        self.banner_box.addWidget(card)

    def _draw_problems(self) -> None:
        clear_layout(self.problems_box)
        if self.view.note:
            self.problems_box.addWidget(label(self.view.note, "muted"))
        for problem in self.view.problems:
            self.problems_box.addWidget(self._problem_card(problem))

    def _problem_card(self, problem) -> QWidget:
        exp = explain(problem)
        card = QFrame()
        card.setObjectName("card")
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QFrame()
        head.setObjectName("cardHead")
        hr = QHBoxLayout(head)
        hr.setContentsMargins(16, 12, 16, 12)
        hr.setSpacing(10)
        badge_name, badge_text = _BADGES[problem.severity]
        badge = QLabel(badge_text)
        badge.setObjectName(badge_name)
        hr.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        hr.addWidget(label(exp.title, "h2"), 1)

        body = QFrame()
        body.setObjectName("cardBody")
        br = QVBoxLayout(body)
        br.setContentsMargins(16, 14, 16, 16)
        br.setSpacing(10)
        add_blocks(br, explanation_blocks(exp))

        outer.addWidget(head)
        outer.addWidget(body)
        return card

    def _update_chip(self) -> None:
        st = self._status
        if st.repo is None:
            self.chip.setText("репозиторий не выбран")
        else:
            branch = (st.state.branch or "detached HEAD") if st.state else "?"
            self.chip.setText(f"{st.repo.name}  ·  ветка {branch}")

    def _update_counters(self) -> None:
        self.counter_values[0] = self.view.count
        for counter, value in zip(self._counters, self.counter_values):
            counter.setText(str(value))

    # ----- действия -----

    def _select_tab(self, index: int) -> None:
        self.current_tab = index
        self.stack.setCurrentIndex(index)
        self.tab_buttons[index].setChecked(True)

    def _clear_text(self) -> None:
        self.paste.clear()
        self._render()

    def _on_search(self, text: str) -> None:
        self.counter_values[1] = self.commands.filter(text)
        self.counter_values[2] = self.faq.filter(text)
        self._update_counters()
        if text.strip() and self.current_tab == 0:                # с вкладки «Ошибки» переходим к результатам
            target = 1 if self.counter_values[1] else 2 if self.counter_values[2] else None
            if target is not None:
                self._select_tab(target)

    def _toggle_theme(self) -> None:
        self._theme = THEMES["dark" if self._theme.name == "light" else "light"]
        prefs.set_value("ui/theme", self._theme.name)
        self.setStyleSheet(build_qss(self._theme))

    def _show_about(self) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("root")
        dialog.setWindowTitle(f"О программе {about.APP_NAME}")
        dialog.setStyleSheet(build_qss(self._theme))
        dialog.resize(560, 520)
        v = QVBoxLayout(dialog)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(8)
        v.addWidget(label(f"{about.APP_NAME} {__version__}", "h1"))
        v.addWidget(label(about.DESCRIPTION, "body"))
        v.addWidget(label(f"Разработчик: {about.DEVELOPER}", "body"))
        v.addWidget(label(f"Лицензия: {about.LICENSE_NAME} ({about.LICENSE_NOTE})", "body"))
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setFont(mono_font())
        text.setPlainText(about.LICENSE_TEXT)
        v.addWidget(text, 1)
        close = QPushButton("Закрыть")
        close.setObjectName("primary")
        close.clicked.connect(dialog.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        v.addLayout(row)
        dialog.exec()
