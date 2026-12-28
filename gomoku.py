import pygame
import sys

from tkinter import messagebox, Tk
from ai_move import BOARD_SIZE, ModelMoveError, get_best_move_from_model

# 初始化Pygame
pygame.init()

# 常量定义
CELL_SIZE = 40
MARGIN = 20
WINDOW_SIZE = (BOARD_SIZE-1) * CELL_SIZE + MARGIN * 2
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (200, 200, 200)
RED = (255, 0, 0)

# 初始化窗口
screen = pygame.display.set_mode((WINDOW_SIZE, WINDOW_SIZE))
pygame.display.set_caption('五子棋')

# 棋盘数据
board = [[0 for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
player_turn = True  # True表示玩家回合，False表示电脑回合
selected_x, selected_y = BOARD_SIZE // 2, BOARD_SIZE // 2

def draw_board():
    screen.fill(WHITE)
    for i in range(BOARD_SIZE):
        pygame.draw.line(screen, BLACK, (MARGIN, MARGIN + i * CELL_SIZE), (WINDOW_SIZE - MARGIN, MARGIN + i * CELL_SIZE))
        pygame.draw.line(screen, BLACK, (MARGIN + i * CELL_SIZE, MARGIN), (MARGIN + i * CELL_SIZE, WINDOW_SIZE - MARGIN))
    for y in range(BOARD_SIZE):
        for x in range(BOARD_SIZE):
            if board[y][x] == 1:
                pygame.draw.circle(screen, BLACK, (MARGIN + x * CELL_SIZE, MARGIN + y * CELL_SIZE), CELL_SIZE // 2 - 2)
            elif board[y][x] == 2:
                pygame.draw.circle(screen, GRAY, (MARGIN + x * CELL_SIZE, MARGIN + y * CELL_SIZE), CELL_SIZE // 2 - 2)
    pygame.draw.rect(screen, GRAY, (MARGIN + selected_x * CELL_SIZE - CELL_SIZE // 2, MARGIN + selected_y * CELL_SIZE - CELL_SIZE // 2, CELL_SIZE, CELL_SIZE), 2)

# def show_message(message):
#     pygame.quit()  # 先退出 Pygame
#     root = Tk()
#     root.withdraw()  # 隐藏主窗口
#     messagebox.showinfo("游戏结束", message)
#     root.destroy()  # 销毁主窗口
#     sys.exit()

def show_message(message):
    font = pygame.font.Font(None, 36)
    text = font.render(message, True, (255, 0, 0))
    text_rect = text.get_rect(center=(WINDOW_SIZE // 2, WINDOW_SIZE // 2))
    screen.fill(WHITE)
    screen.blit(text, text_rect)
    pygame.display.flip()
    pygame.time.wait(5000)  # 显示 3 秒后退出
    pygame.quit()
    sys.exit()

def check_win(board):
    # 计算当前棋盘上的棋子数量
    move_count = sum(sum(1 for cell in row if cell != 0) for row in board)
    print(f"move_count: {move_count}")  # 添加调试信息
    
    # 如果棋子数量少于9，不检查胜利条件
    if move_count < 9:
        return -1

    for y in range(BOARD_SIZE):
        for x in range(BOARD_SIZE):
            if x + 4 < BOARD_SIZE and all(board[y][x + i] == 1 for i in range(5)):
                print(f"Player 1 wins horizontally at ({x}, {y})")
                return 1
            if y + 4 < BOARD_SIZE and all(board[y + i][x] == 1 for i in range(5)):
                print(f"Player 1 wins vertically at ({x}, {y})")
                return 1
            if x + 4 < BOARD_SIZE and y + 4 < BOARD_SIZE and all(board[y + i][x + i] == 1 for i in range(5)):
                print(f"Player 1 wins diagonally (\\) at ({x}, {y})")
                return 1
            if x - 4 >= 0 and y + 4 < BOARD_SIZE and all(board[y + i][x - i] == 1 for i in range(5)):
                print(f"Player 1 wins diagonally (/) at ({x}, {y})")
                return 1
            if x + 4 < BOARD_SIZE and all(board[y][x + i] == 2 for i in range(5)):
                print(f"Player 2 wins horizontally at ({x}, {y})")
                return 2
            if y + 4 < BOARD_SIZE and all(board[y + i][x] == 2 for i in range(5)):
                print(f"Player 2 wins vertically at ({x}, {y})")
                return 2
            if x + 4 < BOARD_SIZE and y + 4 < BOARD_SIZE and all(board[y + i][x + i] == 2 for i in range(5)):
                print(f"Player 2 wins diagonally (\\) at ({x}, {y})")
                return 2
            if x - 4 >= 0 and y + 4 < BOARD_SIZE and all(board[y + i][x - i] == 2 for i in range(5)):
                print(f"Player 2 wins diagonally (/) at ({x}, {y})")
                return 2

    if all(board[y][x] != 0 for y in range(BOARD_SIZE) for x in range(BOARD_SIZE)):
        return 0

    return -1

def computer_move():
    while True:
        try:
            x, y = get_best_move_from_model(board)
            break
        except ModelMoveError as e:
            root = Tk()
            root.withdraw()
            try:
                retry = messagebox.askretrycancel("模型落子失败", str(e), parent=root)
            finally:
                root.destroy()
            if not retry:
                pygame.quit()
                sys.exit()

    print(f"电脑下棋位置: [{x}, {y}]")
    board[y][x] = 2
    draw_board()
    pygame.display.flip()
    result = check_win(board)
    if result == 2:
        show_message("电脑胜利!")
    elif result == 0:
        show_message("平局!")

# 游戏主循环
while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT and selected_x > 0:
                selected_x -= 1
            elif event.key == pygame.K_RIGHT and selected_x < BOARD_SIZE - 1:
                selected_x += 1
            elif event.key == pygame.K_UP and selected_y > 0:
                selected_y -= 1
            elif event.key == pygame.K_DOWN and selected_y < BOARD_SIZE - 1:
                selected_y += 1
            elif event.key == pygame.K_RETURN:
                if board[selected_y][selected_x] == 0 and player_turn:
                    print(f"玩家下棋位置: [{selected_x}, {selected_y}]")  # 打印玩家下棋位置
                    board[selected_y][selected_x] = 1  # 玩家下棋，设置为1
                    draw_board()
                    pygame.display.flip()
                    result = check_win(board)
                    if result == 1:
                        show_message("玩家胜利!")
                    elif result == 0:
                        show_message("平局!")
                    player_turn = False  # 切换到电脑回合

    if not player_turn:
        computer_move()
        player_turn = True  # 切换到玩家回合

    draw_board()
    pygame.display.flip()
