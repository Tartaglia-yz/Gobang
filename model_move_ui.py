import logging
import time

import pygame

from ai_move import ModelMoveError, get_best_move_from_model

logger = logging.getLogger(__name__)


def ask_retry(screen: pygame.Surface) -> bool:
    board_image = screen.copy()
    width, height = screen.get_size()
    font_path = pygame.font.match_font(
        ["pingfangsc", "heitisc", "songti", "microsoftyahei", "notosanscjk"]
    )
    title_text, hint_text, retry_text, quit_text = (
        ("模型落子失败", "详情请查看终端", "重试 (R)", "退出 (Esc)")
        if font_path
        else ("Model move failed", "See terminal for details", "Retry (R)", "Quit (Esc)")
    )
    title_font = pygame.font.Font(font_path, 32)
    text_font = pygame.font.Font(font_path, 22)
    panel = pygame.Rect(0, 0, min(width - 40, 460), 190)
    panel.center = (width // 2, height // 2)
    retry_button = pygame.Rect(0, 0, 165, 42)
    quit_button = pygame.Rect(0, 0, 165, 42)
    retry_button.center = (width // 2 - 95, height // 2 + 55)
    quit_button.center = (width // 2 + 95, height // 2 + 55)

    screen.blit(board_image, (0, 0))
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((12, 16, 25, 165))
    screen.blit(overlay, (0, 0))
    pygame.draw.rect(screen, (26, 32, 45), panel, border_radius=18)
    for text, font, y in (
        (title_text, title_font, panel.top + 38),
        (hint_text, text_font, panel.top + 82),
    ):
        rendered = font.render(text, True, (255, 255, 255))
        screen.blit(rendered, rendered.get_rect(center=(panel.centerx, y)))
    for button, text in ((retry_button, retry_text), (quit_button, quit_text)):
        pygame.draw.rect(screen, (70, 90, 120), button, border_radius=8)
        rendered = text_font.render(text, True, (255, 255, 255))
        screen.blit(rendered, rendered.get_rect(center=button.center))
    pygame.display.flip()

    clock = pygame.time.Clock()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_KP_ENTER):
                    return True
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    return False
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if retry_button.collidepoint(event.pos):
                    return True
                if quit_button.collidepoint(event.pos):
                    return False
        clock.tick(60)


def request_move_with_retry(
    screen: pygame.Surface, board: list[list[int]]
) -> tuple[int, int] | None:
    elapsed = 0.0
    while True:
        start = time.perf_counter()
        try:
            x, y = get_best_move_from_model(board)
        except ModelMoveError as exc:
            elapsed += time.perf_counter() - start
            logger.error("模型落子失败：%s", exc)
            if not ask_retry(screen):
                return None
        else:
            elapsed += time.perf_counter() - start
            print(f"电脑下棋位置: [{x}, {y}]，耗时: {elapsed:.2f} 秒")
            return x, y
