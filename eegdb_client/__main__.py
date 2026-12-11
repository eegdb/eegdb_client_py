"""Entry: GUI with no args, CLI with subcommands."""

from __future__ import annotations

import sys


def main() -> None:
    if len(sys.argv) > 1:
        from .cli import main as cli_main

        cli_main()
    else:
        gui_main()


def gui_main() -> None:
    try:
        from .ui.main_window import run_app
    except ModuleNotFoundError as exc:
        if exc.name not in {"PyQt6", "qfluentwidgets"}:
            raise
        raise SystemExit("Install the GUI dependencies with: python -m pip install 'eegdb-client[gui]'") from exc
    run_app()


if __name__ == "__main__":
    main()
