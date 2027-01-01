import math
import random
import time
import sys
from config import ALPHABETS, COLORS, FOREGROUND_COLORS, GRADIENTS
from utils import (
    center_offset, char_width, clear_screen, move_cursor,
    get_terminal_size, generate_gradient, hide_cursor, show_cursor,
    text_width,
)

class TextAnimator:
    def __init__(self, text: str, speed: float = 0.05, color_name: str = "GREEN", theme: str = None):
        if not isinstance(text, str):
            raise TypeError(f"text must be a string, got {type(text).__name__}")
        # Управляющие символы переноса строки ломают позиционирование
        # курсора; слово по смыслу — однострочная подпись.
        text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")

        try:
            speed_value = float(speed)
        except (TypeError, ValueError) as exc:
            raise TypeError("speed must be a number") from exc
        if not math.isfinite(speed_value) or speed_value < 0:
            # Иначе time.sleep() падает с ValueError/OverflowError где-то
            # глубоко в анимации вместо понятной ошибки при создании.
            raise ValueError(
                f"speed must be a finite non-negative number, got {speed!r}")
        self.speed = speed_value

        if color_name is None:
            normalized_color = "GREEN"
        elif not isinstance(color_name, str):
            raise TypeError(
                f"color_name must be a string, got {type(color_name).__name__}")
        else:
            normalized_color = color_name.strip().upper()
        if normalized_color not in FOREGROUND_COLORS:
            raise ValueError(
                f"Unknown color {color_name!r}. "
                f"Choose from: {', '.join(FOREGROUND_COLORS)}")

        if theme is None or theme == "":
            normalized_theme = None
        elif not isinstance(theme, str):
            raise TypeError(
                f"theme must be a string or None, got {type(theme).__name__}")
        else:
            # Цвет нормализуется в .upper(), а тема раньше — нет: "RAINBOW"
            # молча превращался в отсутствие градиента.
            normalized_theme = theme.strip().lower() or None
        if normalized_theme is not None and normalized_theme not in GRADIENTS:
            raise ValueError(
                f"Unknown theme {theme!r}. "
                f"Choose from: {', '.join(sorted(GRADIENTS))}")

        self.text = text
        self.color_name = normalized_color
        self.color_code = COLORS[normalized_color]
        self.theme = normalized_theme
        self.theme_colors = GRADIENTS.get(normalized_theme) if normalized_theme else None
        self.alphabet = ALPHABETS["standard"]
        self._alphabet_set = frozenset(self.alphabet)
        self._text_width = text_width(text)

    def _colorize(self, text: str) -> str:
        """Вспомогательный метод окраски."""
        if self.theme_colors:
            return generate_gradient(text, self.theme_colors)
        return f"{self.color_code}{text}{COLORS['RESET']}"

    def animate_waterfall(self):
        """Оригинальный водопад (улучшенный)."""
        if not self.text:
            # Раньше для пустого текста padding так нигде не присваивался
            # и финальный цикл падал с UnboundLocalError.
            return
        hide_cursor()
        clear_screen()
        cols, rows = get_terminal_size()

        # Центрирование по вертикали и горизонтали (один раз, по ширине
        # в ячейках терминала, а не по len: эмодзи/CJK шире одного символа).
        start_y = max(1, rows // 2)
        padding = " " * center_offset(self._text_width, cols)
        result = ""

        for char in self.text:
            if char not in self._alphabet_set:
                # Символ не из алфавита (эмодзи, CJK, акценты...): раньше
                # анимация честно прокручивала все 161 символ на каждый
                # такой символ и только потом ставила правильный.
                result += char
                continue
            for alpha in self.alphabet:
                current_line = result + alpha

                move_cursor(1, start_y)
                # Очищаем строку и пишем
                sys.stdout.write("\033[K" + padding + self._colorize(current_line) + "\n")
                sys.stdout.flush()
                time.sleep(self.speed * 0.5)

                if alpha == char:
                    result += alpha
                    break

        # Финальное мигание готового текста
        for _ in range(3):
            move_cursor(1, start_y)
            sys.stdout.write("\033[K" + padding + self._colorize(result) + "\n")
            sys.stdout.flush()
            time.sleep(0.3)
            move_cursor(1, start_y)
            sys.stdout.write("\033[K" + padding + result + "\n")
            sys.stdout.flush()
            time.sleep(0.3)

        # Мигание заканчивалось бесцветным текстом — вернуть цветной финал.
        move_cursor(1, start_y)
        sys.stdout.write("\033[K" + padding + self._colorize(result) + "\n")
        sys.stdout.flush()

        show_cursor()

    def animate_decoder(self):
        """Эффект дешифратора (символы подбираются случайно и фиксируются)."""
        if not self.text:
            return
        hide_cursor()
        clear_screen()
        cols, rows = get_terminal_size()
        start_y = max(1, rows // 2)
        padding = " " * center_offset(self._text_width, cols)

        current = [" "] * len(self.text)
        locked = [False] * len(self.text)

        # Шаг анимации
        for cycle in range(len(self.text) * 4):  # Длина анимации зависит от длины слова
            for i in range(len(self.text)):
                if not locked[i]:
                    current[i] = random.choice(self.alphabet)

            # Рандомно фиксируем символы слева направо или случайно
            idx_to_lock = cycle // 4
            if idx_to_lock < len(self.text):
                current[idx_to_lock] = self.text[idx_to_lock]
                locked[idx_to_lock] = True

            output = "".join(current)
            move_cursor(1, start_y)
            sys.stdout.write("\033[K" + padding + self._colorize(output))
            sys.stdout.flush()
            time.sleep(self.speed)

            if all(locked):
                break

        # На всякий случай выводим оригинал
        move_cursor(1, start_y)
        sys.stdout.write("\033[K" + padding + self._colorize(self.text) + "\n")
        show_cursor()

    def animate_matrix(self):
        """Полноценный зеленый дождь Матрицы с проявлением слова."""
        if not self.text:
            return
        hide_cursor()
        clear_screen()
        cols, rows = get_terminal_size()

        # Текст по центру. При cols < ширины текста center_offset даёт 0
        # вместо прежнего отрицательного start_x, из которого получались
        # невалидные координаты вида ESC[3;-2H.
        start_x = center_offset(self._text_width, cols)
        start_y = max(1, rows // 2)

        # Массив «капель» дождя: [текущая_строка, скорость, длина_шлейфа]
        columns = [None] * cols
        matrix_alphabet = ALPHABETS["matrix"]

        # Карта маски для вывода нашего слова. Координата символа — его
        # левый край в ячейках: широкие символы сдвигают следующие вправо,
        # а символы нулевой ширины (combining) приклеиваются к предыдущему.
        word_mask = {}
        x = start_x
        prev_x = None
        for char in self.text:
            width = char_width(char)
            if width == 0 and prev_x is not None:
                word_mask[(prev_x, start_y)] += char
                continue
            word_mask[(x, start_y)] = char
            prev_x = x
            x += width

        frames = 80  # Сколько кадров крутить анимацию
        revealed = set()

        for frame in range(frames):
            # Рандомим появление капель
            for col in range(cols):
                if columns[col] is None:
                    if random.random() < 0.05:
                        columns[col] = {
                            "y": 0,
                            "speed": random.randint(1, 2),
                            "len": random.randint(5, 15)
                        }
                else:
                    # Двигаем каплю
                    columns[col]["y"] += columns[col]["speed"]
                    if columns[col]["y"] >= rows:
                        columns[col] = None  # Сброс капли

            # Рендерим кадр
            for col in range(cols):
                drop = columns[col]
                if drop:
                    y_pos = int(drop["y"])
                    for offset in range(drop["len"]):
                        curr_y = y_pos - offset
                        if 0 <= curr_y < rows:
                            # Проверяем, не наезжает ли капля на наше секретное слово
                            if (col, curr_y) in word_mask:
                                # С шансом открываем букву слова навсегда
                                if frame > frames // 3 and random.random() < 0.1:
                                    revealed.add((col, curr_y))

                            move_cursor(col + 1, curr_y + 1)
                            char = random.choice(matrix_alphabet)

                            # Первый символ капли белый и яркий
                            if offset == 0:
                                sys.stdout.write(f"{COLORS['WHITE']}{char}")
                            elif offset < drop["len"] // 2:
                                sys.stdout.write(f"{COLORS['GREEN']}{char}")
                            else:
                                # Тускло-зеленый хвост
                                sys.stdout.write(f"\033[38;5;22m{char}")

            # Отрисовываем проявленные буквы нашего слова
            for (wx, wy), char in word_mask.items():
                if not (0 <= wx < cols):
                    # Символ остался за пределами узкого терминала —
                    # рисовать его некуда, пропускаем вместо ухода за экран.
                    continue
                move_cursor(wx + 1, wy + 1)
                if (wx, wy) in revealed or frame > frames - 15:
                    sys.stdout.write(self._colorize(char))
                else:
                    # Если еще не открыли, пишем случайный тусклый символ
                    if random.random() < 0.3:
                        sys.stdout.write(f"\033[38;5;28m{random.choice(matrix_alphabet)}")

            sys.stdout.flush()
            # Скорость берём из настроек: раньше тут был захардкоженный
            # 0.04, и флаг --speed на этот режим не действовал вообще.
            time.sleep(self.speed)

            # Стираем старый кадр (быстро перерисовывая пустоту)
            if frame < frames - 1:
                clear_screen()

        # В конце очищаем экран и оставляем только финальное слово красивым
        clear_screen()
        move_cursor(start_x + 1, start_y + 1)
        sys.stdout.write(self._colorize(self.text) + "\n\n")
        show_cursor()

    def animate_slide(self):
        """Цветной слайд-эффект."""
        if not self.text:
            return
        hide_cursor()
        clear_screen()
        cols, rows = get_terminal_size()
        start_y = max(1, rows // 2)

        # Цель — центр экрана; на узком терминале это 0 (текст шире экрана
        # просто печатается с первой колонки). Раньше из отрицательного
        # target_padding получался пустой range() — слайд не было вообще.
        target_padding = center_offset(self._text_width, cols)

        for i in range(target_padding + 1):
            move_cursor(1, start_y)
            current_padding = " " * i
            sys.stdout.write("\033[K" + current_padding + self._colorize(self.text))
            sys.stdout.flush()
            time.sleep(self.speed * 0.3)

        move_cursor(1, start_y)
        sys.stdout.write("\033[K" + " " * target_padding + self._colorize(self.text) + "\n")
        show_cursor()
