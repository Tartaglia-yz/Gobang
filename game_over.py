import math

import pygame

DISPLAY_DURATION_MS = 5000
FADE_DURATION_MS = 800

OUTCOMES = {
    1: ("玩家胜利", "YOU WIN", (239, 191, 92)),
    2: ("电脑胜利", "AI WINS", (139, 179, 232)),
    0: ("平局", "DRAW", (196, 203, 213)),
}


def create_title(result: int) -> tuple[pygame.Surface, tuple[int, int, int]]:
    chinese, english, accent = OUTCOMES[result]
    font_path = pygame.font.match_font(
        ["pingfangsc", "heitisc", "songti", "microsoftyahei", "notosanscjk"]
    )
    font = pygame.font.Font(font_path, 48)
    title = font.render(chinese if font_path else english, True, (255, 255, 255))
    return title, accent


def draw_end_frame(
    screen: pygame.Surface,
    board_image: pygame.Surface,
    title: pygame.Surface,
    accent: tuple[int, int, int],
    elapsed_ms: int,
) -> None:
    width, height = screen.get_size()
    progress = min(max(elapsed_ms / FADE_DURATION_MS, 0), 1)
    eased = 1 - (1 - progress) ** 3
    screen.blit(board_image, (0, 0))

    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((12, 16, 25, round(165 * eased)))
    screen.blit(overlay, (0, 0))

    panel_width, panel_height = min(width - 40, 390), 190
    panel = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
    pygame.draw.rect(panel, (26, 32, 45, 245), panel.get_rect(), border_radius=18)
    pygame.draw.rect(panel, (*accent, 225), panel.get_rect(), width=2, border_radius=18)
    pygame.draw.line(panel, accent, (42, 59), (panel_width - 42, 59), 2)
    panel.blit(title, title.get_rect(center=(panel_width // 2, 99)))
    pulse = (math.sin(elapsed_ms / 350) + 1) / 2
    for offset in (-1, 0, 1):
        radius = round(3 + 2 * pulse) if offset == 0 else 3
        pygame.draw.circle(panel, accent, (panel_width // 2 + offset * 22, 151), radius)
    panel.set_alpha(round(255 * eased))
    panel_rect = panel.get_rect(center=(width // 2, height // 2 + round(18 * (1 - eased))))
    screen.blit(panel, panel_rect)


def show_game_over(screen: pygame.Surface, result: int) -> None:
    board_image = screen.copy()
    title, accent = create_title(result)
    clock = pygame.time.Clock()
    start = pygame.time.get_ticks()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return

        elapsed = pygame.time.get_ticks() - start
        if elapsed >= DISPLAY_DURATION_MS:
            return
        draw_end_frame(screen, board_image, title, accent, elapsed)
        pygame.display.flip()
        clock.tick(60)
