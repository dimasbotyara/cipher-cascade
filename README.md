# 🌊 Cipher Cascade

Cyberpunk word waterfall — a terminal text animator in pure Python. Turn any word into a glowing waterfall, a decoding cipher stream, matrix rain or a sliding banner. No dependencies — just the standard library and ANSI.

## Modes

| Mode | What it does |
| --- | --- |
| `waterfall` | Letters rain down the terminal |
| `decoder` | Cipher-style decode animation |
| `matrix` | Matrix rain over your word |
| `slide` | Sliding banner |

## Colors & themes

Base colors: `GREEN`, `CYAN`, `RED`, `YELLOW`, `MAGENTA`, `BLUE`, `WHITE`, `ORANGE` (case-insensitive).
Gradient themes: `rainbow`, `fire`, `ice`, `matrix`, `neon`.

## Usage

```bash
python main.py HELLO --mode waterfall --color CYAN --theme rainbow --speed 0.04
```

Run without arguments for the interactive menu: pick a mode → pick a color → type a word.

## License

MIT
