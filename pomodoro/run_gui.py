#!/usr/bin/env python3
"""Pintu masuk tampilan Pomodoro. Bisa dijalankan dari folder mana pun."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tgpomodoro.gui import main  # noqa: E402

sys.exit(main())
