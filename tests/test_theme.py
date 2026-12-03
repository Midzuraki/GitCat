import re
import unittest
from pathlib import Path

from gitcat.ui.theme import DARK, LIGHT, build_qss

UI_DIR = Path(__file__).resolve().parent.parent / "src" / "gitcat" / "ui"
COLOR_FIELDS = ("bg", "subtle", "border", "text", "muted", "strong", "on_strong",
                "header_bg", "header_text", "header_muted", "header_border")


def luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def declarations(qss: str):
    """(селектор, [объявления]) для каждого блока; ловит то, из-за чего Qt выбросит всю таблицу стилей."""
    assert qss.count("{") == qss.count("}"), "скобки не сбалансированы"
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", qss):
        yield selector.strip(), [d.strip() for d in body.split(";") if d.strip()]


class ThemeTests(unittest.TestCase):
    themes = (LIGHT, DARK)

    def test_strictly_black_and_white(self):
        for theme in self.themes:
            for name in COLOR_FIELDS:
                color = getattr(theme, name)
                with self.subTest(theme=theme.name, color=name):
                    self.assertRegex(color, r"^#[0-9a-f]{6}$")
                    self.assertEqual(color[1:3], color[3:5], "серый: R=G=B")
                    self.assertEqual(color[3:5], color[5:7], "серый: R=G=B")

    def test_flat_style_without_glass_effects(self):
        for theme in self.themes:
            qss = build_qss(theme)
            self.assertNotIn("$", qss, "остались неподставленные переменные")
            for forbidden in ("rgba(", "hsla(", "gradient", "opacity", "shadow", "blur"):
                with self.subTest(theme=theme.name, word=forbidden):
                    self.assertNotIn(forbidden, qss.lower())

    def test_text_is_readable(self):
        for theme in self.themes:
            with self.subTest(theme=theme.name):
                self.assertGreaterEqual(contrast(theme.text, theme.bg), 7)
                self.assertGreaterEqual(contrast(theme.muted, theme.bg), 4.5)
                self.assertGreaterEqual(contrast(theme.muted, theme.subtle), 4.5)
                self.assertGreaterEqual(contrast(theme.on_strong, theme.strong), 7)
                self.assertGreaterEqual(contrast(theme.header_text, theme.header_bg), 7)
                self.assertGreaterEqual(contrast(theme.header_muted, theme.header_bg), 4.5)

    def test_every_object_name_used_in_code_is_styled(self):
        qss = build_qss(LIGHT)
        used = set()
        for path in UI_DIR.glob("*.py"):
            used |= set(re.findall(r'setObjectName\("(\w+)"\)', path.read_text(encoding="utf-8")))
        used |= {"h1", "h2", "body", "muted", "codeText", "tab", "counter"}   # имена, которые задаёт label()
        self.assertTrue(used)
        for name in sorted(used):
            with self.subTest(name=name):
                self.assertRegex(qss, rf"#{name}\b")

    def test_stylesheet_is_well_formed(self):
        for theme in self.themes:
            blocks = list(declarations(build_qss(theme)))
            self.assertGreater(len(blocks), 40)
            for selector, decls in blocks:
                self.assertTrue(selector, "пустой селектор")
                self.assertTrue(decls, f"пустой блок: {selector}")
                for d in decls:
                    with self.subTest(selector=selector, declaration=d):
                        self.assertRegex(d, r"^[a-z-]+:\s*\S")

    def test_header_labels_keep_their_own_colors(self):
        # #header QLabel (id + тип) сильнее одиночного #chip, поэтому подпись должна быть привязана к шапке
        qss = build_qss(LIGHT)
        self.assertIn("#header #chip", qss)
        self.assertIn("#header #brand", qss)
