import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from game_over import DISPLAY_DURATION_MS, create_title, draw_end_frame, show_game_over


class GameOverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((600, 600))

    @classmethod
    def tearDownClass(cls):
        pygame.display.quit()
        pygame.font.quit()

    def test_outcomes_draw_over_existing_board(self):
        board_image = pygame.Surface((600, 600))
        board_image.fill((240, 230, 200))
        for result in (0, 1, 2):
            with self.subTest(result=result):
                title, accent = create_title(result)
                self.assertGreater(title.get_width(), 0)
                draw_end_frame(self.screen, board_image, title, accent, 0)
                self.assertEqual(self.screen.get_at((10, 10)), board_image.get_at((10, 10)))
                draw_end_frame(self.screen, board_image, title, accent, 800)
                self.assertNotEqual(self.screen.get_at((10, 10)), board_image.get_at((10, 10)))
                self.assertEqual(self.screen.get_at((300, 264))[:3], accent)
                self.assertEqual(board_image.get_at((10, 10))[:3], (240, 230, 200))

    def test_english_fallback_without_cjk_font(self):
        with patch("game_over.pygame.font.match_font", return_value=None):
            title, _ = create_title(1)
        expected = pygame.font.Font(None, 48).render("YOU WIN", True, (255, 255, 255))
        self.assertEqual(title.get_size(), expected.get_size())

    def test_close_event_exits_without_waiting(self):
        with patch("game_over.pygame.event.get", return_value=[pygame.event.Event(pygame.QUIT)]):
            with patch("game_over.draw_end_frame") as draw:
                show_game_over(self.screen, 1)
        draw.assert_not_called()

    def test_animation_ends_after_five_seconds(self):
        with patch("game_over.pygame.event.get", return_value=[]):
            with patch("game_over.pygame.time.get_ticks", side_effect=[100, 100, 100 + DISPLAY_DURATION_MS]):
                with patch("game_over.draw_end_frame") as draw:
                    show_game_over(self.screen, 0)
        draw.assert_called_once()


if __name__ == "__main__":
    unittest.main()
