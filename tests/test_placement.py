import unittest

from gitcat.ui.placement import Rect, offset_from_x, pet_position


class PlacementTests(unittest.TestCase):
    screen = Rect(0, 0, 1920, 1080)

    def test_pet_sits_on_top_edge_of_bottom_taskbar(self):
        work = Rect(0, 0, 1920, 1040)                   # панель задач высотой 40 px внизу
        x, y = pet_position(self.screen, work, (150, 50), 240)
        self.assertEqual(y + 50, 1040)                  # низ котика = верхняя кромка панели
        self.assertEqual(x, 1920 - 240 - 75)            # центр в 240 px от правого края

    def test_top_taskbar_or_autohide_puts_pet_at_screen_bottom(self):
        for work in (Rect(0, 40, 1920, 1040), Rect(0, 0, 1920, 1080), Rect(60, 0, 1860, 1080)):
            with self.subTest(work=work):
                self.assertEqual(pet_position(self.screen, work, (150, 50), 240)[1], 1030)

    def test_pet_never_leaves_the_screen(self):
        work = Rect(0, 0, 1920, 1040)
        self.assertEqual(pet_position(self.screen, work, (300, 50), 10)[0], 1920 - 300)    # у правого края
        self.assertEqual(pet_position(self.screen, work, (300, 50), 99999)[0], 0)          # у левого края
        self.assertEqual(pet_position(self.screen, Rect(0, 0, 1920, 1080), (300, 2000), 240)[1], 0)

    def test_second_monitor_with_offset_origin(self):
        screen = Rect(1920, 0, 1280, 1024)
        x, y = pet_position(screen, Rect(1920, 0, 1280, 984), (150, 50), 240)
        self.assertEqual((x, y), (3200 - 240 - 75, 934))

    def test_offset_roundtrip(self):
        work = Rect(0, 0, 1920, 1040)
        for width in (120, 205, 306):
            with self.subTest(width=width):
                x, _ = pet_position(self.screen, work, (width, 50), 333)
                self.assertEqual(offset_from_x(self.screen, x, width), 333)
