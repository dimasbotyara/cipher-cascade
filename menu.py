import sys
from utils import (
    center_offset, clear_screen, get_key, hide_cursor, show_cursor,
    get_terminal_size, text_width,
)
from config import COLORS

class InteractiveMenu:
    def __init__(self):
        self.options = [
            {"name": "Waterfall (Водопад)", "type": "mode", "value": "waterfall"},
            {"name": "Decoder (Дешифратор)", "type": "mode", "value": "decoder"},
            {"name": "Matrix Rain (Матрица)", "type": "mode", "value": "matrix"},
            {"name": "Slide (Слайдер)", "type": "mode", "value": "slide"},
        ]
        self.colors = [
            {"name": "Зеленый Неон", "value": "GREEN"},
            {"name": "Кибер-Голубой", "value": "CYAN"},
            {"name": "Кислотно-Красный", "value": "RED"},
            {"name": "Желтый Электрик", "value": "YELLOW"},
            {"name": "Фиолетовый", "value": "MAGENTA"},
            {"name": "Оранжевый", "value": "ORANGE"},
            {"name": "Радужный Градиент", "theme": "rainbow"},
            {"name": "Огненный Градиент", "theme": "fire"},
            {"name": "Ледяной Градиент", "theme": "ice"},
            {"name": "Неоновый Градиент", "theme": "neon"}
        ]
        self.selected_mode_idx = 0
        self.selected_color_idx = 0
        self.step = 0 # 0: выбор режима, 1: выбор цвета, 2: ввод слова

    def draw_banner(self):
        cols, _ = get_terminal_size()
        banner = [
            r"  ___ _       _               ___                     _ ",
            r" / __(_)_ __ | |_  ___ _ _   / __|__ _ ___ __ __ _ __| |___ ",
            r"| (__| | '_ \| ' \/ -_) '_| | (__/ _` (_-</ _/ _` / _` / -_)",
            r" \___|_| .__/|_||_\___|_|    \___\__,_/__/\__\__,_\__,_\___|",
            r"       |_|                                                  ",
            r"============================================================"
        ]
        for line in banner:
            padding = " " * center_offset(text_width(line), cols)
            print(f"{COLORS['CYAN']}{padding}{line}{COLORS['RESET']}")
        print("\n")

    def run(self):
        hide_cursor()
        word = ""
        try:
            while True:
                clear_screen()
                self.draw_banner()
                cols, _ = get_terminal_size()

                if self.step == 0:
                    title = "=== ВЫБЕРИ РЕЖИМ АНИМАЦИИ ==="
                    print(" " * center_offset(text_width(title), cols) + f"{COLORS['BOLD']}{title}{COLORS['RESET']}\n")
                    for i, opt in enumerate(self.options):
                        pointer = "➔ " if i == self.selected_mode_idx else "  "
                        color_pre = COLORS["CYAN"] if i == self.selected_mode_idx else COLORS["WHITE"]
                        line = f"{pointer} {opt['name']}"
                        print(" " * center_offset(text_width(line), cols) + f"{color_pre}{line}{COLORS['RESET']}")

                    hint = "[Вверх/Вниз] - Выбор, [Enter] - Далее, [Esc] - Выход"
                    print("\n" + " " * center_offset(text_width(hint), cols) + f"{COLORS['RESET']}{hint}")

                elif self.step == 1:
                    title = "=== ВЫБЕРИ СТИЛЬ ЦВЕТА ==="
                    print(" " * center_offset(text_width(title), cols) + f"{COLORS['BOLD']}{title}{COLORS['RESET']}\n")
                    for i, col_opt in enumerate(self.colors):
                        pointer = "➔ " if i == self.selected_color_idx else "  "
                        color_pre = COLORS["YELLOW"] if i == self.selected_color_idx else COLORS["WHITE"]
                        line = f"{pointer} {col_opt['name']}"
                        print(" " * center_offset(text_width(line), cols) + f"{color_pre}{line}{COLORS['RESET']}")

                    hint = "[Вверх/Вниз] - Выбор, [Enter] - Далее, [Esc] - Выход"
                    print("\n" + " " * center_offset(text_width(hint), cols) + f"{COLORS['RESET']}{hint}")

                elif self.step == 2:
                    show_cursor()
                    title = "=== ВВЕДИ СВОЁ СЛОВО ==="
                    print(" " * center_offset(text_width(title), cols) + f"{COLORS['BOLD']}{title}{COLORS['RESET']}\n")
                    prompt = "Слово: "
                    sys.stdout.write(" " * center_offset(20, cols) + prompt)
                    sys.stdout.flush()
                    # Ctrl+D здесь раньше давал необработанный EOFError
                    # с трейсбэком; теперь он долетает до main(), который
                    # завершается корректно (finally вернёт курсор).
                    word = input()
                    if word.strip() == "":
                        word = "ХАКЕР_ПИТОН"
                    break

                # Обработка нажатия клавиш
                key = get_key()
                if key in ("escape", "q", "Q"):
                    raise KeyboardInterrupt
                elif key in ("arrow_up", "arrow_[A", "arrow_OA"):  # Вверх
                    if self.step == 0:
                        self.selected_mode_idx = (self.selected_mode_idx - 1) % len(self.options)
                    elif self.step == 1:
                        self.selected_color_idx = (self.selected_color_idx - 1) % len(self.colors)
                elif key in ("arrow_down", "arrow_[B", "arrow_OB"):  # Вниз
                    if self.step == 0:
                        self.selected_mode_idx = (self.selected_mode_idx + 1) % len(self.options)
                    elif self.step == 1:
                        self.selected_color_idx = (self.selected_color_idx + 1) % len(self.colors)
                elif key in ("\r", "\n"):  # Enter
                    self.step += 1
        finally:
            # Возвращаем курсор при любом выходе (Enter, Ctrl+C, Esc, EOF),
            # а не только при успешном завершении.
            show_cursor()

        # Получаем итоговые настройки
        mode = self.options[self.selected_mode_idx]["value"]
        color_data = self.colors[self.selected_color_idx]
        color = color_data.get("value", "GREEN")
        theme = color_data.get("theme", None)

        return word, mode, color, theme
