#!/usr/bin/env python3
import argparse
import math
import os
import sys
from config import FOREGROUND_COLORS, GRADIENTS
from menu import InteractiveMenu
from effects import TextAnimator
from utils import show_cursor

def _color_arg(value: str) -> str:
    """Цвет независим от регистра: ``--color cyan`` работал раньше, пусть работает."""
    return value.strip().upper()

def _theme_arg(value: str) -> str:
    return value.strip().lower()

def _speed_arg(value: str) -> float:
    """Скорость проверяется при разборе аргументов, а не падает позже
    в time.sleep() посреди анимации (отрицательные и не-конечные значения
    давали ValueError/OverflowError с трейсбэком)."""
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid float value: {value!r}")
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError(
            "speed must be a finite non-negative number (seconds)")
    return number

def main():
    parser = argparse.ArgumentParser(description="Cyberpunk Word Waterfall Terminal Animator")
    parser.add_argument("word", nargs="?", help="Слово для анимации (если не указано, откроется меню)")
    parser.add_argument("--mode", choices=["waterfall", "decoder", "matrix", "slide"], default="waterfall", help="Режим анимации")
    parser.add_argument("--color", type=_color_arg, choices=FOREGROUND_COLORS, default="GREEN",
                        help="Базовый цвет (%s)" % ", ".join(FOREGROUND_COLORS))
    parser.add_argument("--theme", type=_theme_arg, choices=sorted(GRADIENTS), default=None, help="Градиентная тема")
    parser.add_argument("--speed", type=_speed_arg, default=0.04, help="Скорость анимации (задержка в секундах, >= 0)")

    args = parser.parse_args()

    if args.word is not None and args.word.strip() == "":
        # Пустое слово раньше падало в waterfall с UnboundLocalError,
        # а в остальных режимах молча ничего не показывало.
        parser.error("word must not be empty "
                     "(omit the word to open the interactive menu)")

    if args.word is None:
        menu = InteractiveMenu()
        word, mode, color, theme = menu.run()
        # --speed учитываем и в интерактивном режиме (раньше было захардкожено 0.05)
        speed = args.speed
    else:
        word = args.word
        mode = args.mode
        color = args.color
        theme = args.theme
        speed = args.speed

    animator = TextAnimator(text=word, speed=speed, color_name=color, theme=theme)

    if mode == "waterfall":
        animator.animate_waterfall()
    elif mode == "decoder":
        animator.animate_decoder()
    elif mode == "matrix":
        animator.animate_matrix()
    elif mode == "slide":
        animator.animate_slide()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        # Восстанавливаем курсор и терминал
        show_cursor()
        print("\n\n\033[38;5;196m[!] Прервано пользователем (Ctrl+C). До встречи! 👋\033[0m")
    except EOFError:
        # Ctrl+D в меню, закрытый/не-TTY stdin и т.п. — не авария, а отмена.
        show_cursor()
        print(
            "\n\n\033[38;5;196m[!] Ввод завершён (EOF). Интерактивному меню "
            "нужен терминал; либо передайте слово аргументом: "
            "python main.py HELLO\033[0m",
            file=sys.stderr,
        )
    except BrokenPipeError:
        # Вывод закрыли раньше времени (например, ``| head``): не падаем
        # с трейсбэком и не шумим при завершении интерпретатора.
        show_cursor()
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
