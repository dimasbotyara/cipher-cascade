import os
import sys
import atexit
import unicodedata
from typing import List, Tuple

# Включаем поддержку ANSI на Windows
if sys.platform == "win32":
    import ctypes
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass

# Флаг состояния курсора: нужен, чтобы atexit не писал escape-последовательности
# в stdout, когда курсор никто не прятал (например, при обычном ``import utils``
# в скрипте с перенаправленным выводом).
_cursor_hidden = False


def clear_screen():
    """Очистка экрана без мерцания."""
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def move_cursor(x: int, y: int):
    """Перемещение курсора в координаты X, Y (1-based)."""
    # Терминалы не понимают координаты <= 0; отрицательные значения могли
    # появиться при расчётах для узкого терминала. Зажимаем в допустимый диапазон.
    x = max(1, int(x))
    y = max(1, int(y))
    sys.stdout.write(f"\033[{y};{x}H")


def hide_cursor():
    """Скрыть курсор."""
    global _cursor_hidden
    _cursor_hidden = True
    try:
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def show_cursor():
    """Показать курсор и сбросить стили."""
    global _cursor_hidden
    _cursor_hidden = False
    try:
        sys.stdout.write("\033[?25h\033[0m")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def _restore_cursor_at_exit():
    # Показываем курсор на выходе только если он был спрятан нами.
    # Раньше atexit безусловно писал escape-коды в stdout при любом
    # импорте модуля, загрязняя вывод программ с пайпом/файлом.
    if _cursor_hidden:
        show_cursor()


# Гарантируем, что курсор вернется, даже если программа вылетит с ошибкой!
atexit.register(_restore_cursor_at_exit)


def get_terminal_size() -> Tuple[int, int]:
    """Возвращает (ширина, высота) терминала."""
    try:
        columns, rows = os.get_terminal_size()
    except OSError:
        # stdout может быть перенаправлен в пайп/файл, а настоящий терминал
        # при этом есть у stderr/stdin — пробуем и их, прежде чем сдаться.
        columns = rows = None
        for stream in (sys.stderr, sys.stdin):
            try:
                columns, rows = os.get_terminal_size(stream.fileno())
                break
            except (OSError, ValueError, AttributeError):
                continue
        if columns is None:
            columns, rows = 80, 24
    # Защищаемся от нулевых/отрицательных размеров из странного окружения.
    return (columns if columns and columns > 0 else 80,
            rows if rows and rows > 0 else 24)


def get_color_escape(r: int, g: int, b: int, background: bool = False) -> str:
    """Генерация ANSI-кода для RGB цвета."""
    mode = 48 if background else 38
    return f"\033[{mode};2;{r};{g};{b}m"


def interpolate_color(color1: Tuple[int, int, int], color2: Tuple[int, int, int], factor: float) -> Tuple[int, int, int]:
    """Интерполяция между двумя цветами."""
    # factor вне [0, 1] (например, из-за ошибок округления) не должен
    # порождать RGB-канал вне диапазона 0..255 — такие коды терминалы игнорируют.
    factor = max(0.0, min(1.0, factor))
    return (
        max(0, min(255, int(color1[0] + (color2[0] - color1[0]) * factor))),
        max(0, min(255, int(color1[1] + (color2[1] - color1[1]) * factor))),
        max(0, min(255, int(color1[2] + (color2[2] - color1[2]) * factor))),
    )


def char_width(char: str) -> int:
    """Ширина одного символа в ячейках терминала.

    ``len()`` не равен ширине: CJK и эмодзи занимают 2 ячейки,
    объединяющие символы (accents) — 0. Центрирование по ``len``
    уезжает на таких текстах.
    """
    if unicodedata.combining(char):
        return 0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    if ord(char) < 32 or ord(char) == 127:
        return 0
    return 1


def text_width(text: str) -> int:
    """Ширина текста в ячейках терминала (см. ``char_width``)."""
    return sum(char_width(char) for char in text)


def center_offset(width: int, cols: int) -> int:
    """Смещение для центрирования блока ``width`` ячеек в ``cols`` ячеек.

    Никогда не отрицательно: текст шире терминала просто начинается
    с первой колонки вместо невалидных отрицательных координат.
    """
    return max(0, (cols - width) // 2)


def generate_gradient(text: str, colors: List[Tuple[int, int, int]]) -> str:
    """Применяет многоцветный градиент к тексту."""
    if not colors or len(text) == 0:
        return text
    if len(colors) == 1:
        return get_color_escape(*colors[0]) + text + "\033[0m"

    result = []
    n = len(text)
    num_segments = len(colors) - 1
    segment_len = n / num_segments if num_segments > 0 else 1

    for i, char in enumerate(text):
        if char == " ":
            result.append(" ")
            continue
        segment = min(int(i / segment_len), num_segments - 1)
        factor = (i - (segment * segment_len)) / segment_len
        r, g, b = interpolate_color(colors[segment],
                                    colors[segment + 1], factor)
        result.append(f"{get_color_escape(r, g, b)}{char}")

    result.append("\033[0m")
    return "".join(result)


# Сканирующие коды клавиш-стрелок на Windows (вторая посылка msvcrt.getch).
_WINDOWS_SPECIAL_KEYS = {
    b"H": "arrow_up",
    b"P": "arrow_down",
    b"K": "arrow_left",
    b"M": "arrow_right",
}


def _windows_special_key(code: bytes) -> str:
    """Имя специальной клавиши Windows по её сканирующему коду.

    Раньше сюда попадал ``f"arrow_{code}"`` от bytes, что давало строку
    вида ``"arrow_b'H'"`` — она никогда не совпадала с проверками
    ``"arrow_up"`` в меню, и стрелки на Windows не работали вообще.
    """
    return _WINDOWS_SPECIAL_KEYS.get(
        code, "arrow_" + code.decode("ascii", errors="ignore"))


_UNIX_ESCAPE_SEQUENCES = {
    "[A": "arrow_up", "OA": "arrow_up",
    "[B": "arrow_down", "OB": "arrow_down",
    "[C": "arrow_right", "OC": "arrow_right",
    "[D": "arrow_left", "OD": "arrow_left",
}


def get_key() -> str:
    """Считывает одно нажатие клавиши с поддержкой Ctrl+C.

    Возвращает ``"arrow_up"``/``"arrow_down"``/``"arrow_left"``/
    ``"arrow_right"`` для стрелок, ``"escape"`` для Esc и одиночный
    символ иначе. Если stdin закрыт (EOF) или не является терминалом
    (пайп), бросает ``EOFError`` вместо ``termios.error``/бесконечного
    цикла — вызывающий код может завершиться корректно.
    """
    if sys.platform == "win32":
        import msvcrt
        ch = msvcrt.getch()
        # Если нажат Ctrl+C
        if ch == b'\x03':
            raise KeyboardInterrupt
        if ch == b'\x1b':
            return "escape"
        if ch in (b'\x00', b'\xe0'):  # Стрелочки на Windows
            return _windows_special_key(msvcrt.getch())
        return ch.decode('utf-8', errors='ignore')
    else:
        import select
        import tty
        import termios

        try:
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
        except (OSError, ValueError, AttributeError, termios.error) as exc:
            # stdin — пайп/файл/StringIO: сырого режима терминала нет.
            raise EOFError(
                "stdin не является терминалом (или закрыт); "
                "интерактивное меню требует TTY"
            ) from exc
        try:
            # cbreak режим оставляет сигналы прерывания рабочими
            tty.setcbreak(fd)
            # Читаем через os.read, а не sys.stdin.read(1): buffered-reader
            # может предзагружать лишние байты, из-за чего следующие
            # чтения (например, ввод слова через input()) теряют символы.
            first = os.read(fd, 1)
            if not first:
                raise EOFError("stdin закрыт (EOF)")
            # Если нажат Ctrl+C (байт \x03)
            if first == b'\x03':
                raise KeyboardInterrupt
            if first == b'\x1b':  # Escape или стрелочка на Unix/Linux
                # Раньше тут был блокирующий read(2): одиночный Esc
                # вешал программу до двух следующих нажатий клавиш.
                # Теперь ждём продолжение последовательности лишь
                # короткое время; не дождались — это просто Esc.
                ready, _, _ = select.select([fd], [], [], 0.05)
                if not ready:
                    return "escape"
                second = os.read(fd, 1)
                if not second or second == b'\x1b':
                    return "escape"
                if second not in (b'[', b'O'):
                    # Alt+<клавиша> — возвращаем саму клавишу.
                    return second.decode('utf-8', errors='ignore')
                ready, _, _ = select.select([fd], [], [], 0.05)
                if not ready:
                    return "escape"
                third = os.read(fd, 1).decode('ascii', errors='ignore')
                code = second.decode('ascii', errors='ignore') + third
                return _UNIX_ESCAPE_SEQUENCES.get(code, f"arrow_{code}")
            byte = first[0]
            if byte < 0x80:
                return chr(byte)
            # Много-байтовый UTF-8 символ (кириллица и т.п. в cbreak приходят
            # одним нажатием, но читаем по одному байту через os.read).
            if byte >= 0xF0:
                extra = 3
            elif byte >= 0xE0:
                extra = 2
            elif byte >= 0xC0:
                extra = 1
            else:  # stray continuation byte
                return ""
            data = first
            while len(data) < 1 + extra:
                chunk = os.read(fd, 1)
                if not chunk:
                    raise EOFError("stdin закрыт (EOF)")
                data += chunk
            return data.decode('utf-8', errors='ignore')
        finally:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
            except (OSError, ValueError, termios.error):
                pass
