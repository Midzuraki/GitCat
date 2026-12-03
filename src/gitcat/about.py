"""Сведения о программе (показываются в окне «О программе» и в подвале)."""

from gitcat import __version__

APP_NAME = "GitCat"
DEVELOPER = "Midzuraki"
LICENSE_NAME = "MIT"
LICENSE_NOTE = "бесплатная: программу можно свободно использовать, копировать и изменять"
DESCRIPTION = (
    "Котик-помощник по git для студентов. Следит за репозиторием, находит типовые ошибки "
    "и объясняет простым языком, что случилось, почему и как это починить."
)
FOOTER = f"{APP_NAME} {__version__}  ·  Бесплатная лицензия {LICENSE_NAME}  ·  Разработчик: {DEVELOPER}"

LICENSE_TEXT = """MIT License

Copyright (c) 2026 Midzuraki

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
