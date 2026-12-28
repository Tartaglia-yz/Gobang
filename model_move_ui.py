import logging
import time
from concurrent.futures import Future
from threading import Thread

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
        future: Future[tuple[tuple[int, int] | ModelMoveError, float]] = Future()
        board_snapshot = [row.copy() for row in board]

        def request() -> None:
            start = time.perf_counter()
            try:
                result: tuple[int, int] | ModelMoveError
                try:
                    result = get_best_move_from_model(board_snapshot)
                except ModelMoveError as exc:
                    result = exc
                future.set_result((result, time.perf_counter() - start))
            except BaseException as exc:
                future.set_exception(exc)

        Thread(target=request, daemon=True).start()
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
            if future.done():
                break
            pygame.display.flip()
            clock.tick(60)

        result, duration = future.result()
        elapsed += duration
        if isinstance(result, ModelMoveError):
            logger.error("模型落子失败：%s", result)
            if not ask_retry(screen):
                return None
        else:
            x, y = result
            print(f"电脑下棋位置: [{x}, {y}]，耗时: {elapsed:.2f} 秒")
            return x, y
