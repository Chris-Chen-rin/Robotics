"""不開著視窗給人看，但會真的建立視窗並模擬點棋。"""

import time
import unittest

from domain.board import Move, Player
from ui.play import App


class Click:
    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y


class WindowTest(unittest.TestCase):
    def test_human_move_then_computer_replies(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        try:
            app = App(root)
            self.assertEqual(app.human, Player.X)
            left, top = app._origin(4)
            app.on_click(Click(left + 1.5 * 58, top + 1.5 * 58))
            self.assertEqual(app.history[0], Move(4, 4))
            root.update()
            time.sleep(0.25)
            root.update()
            self.assertEqual(len(app.history), 2)
            self.assertEqual(app.history[1].field, 4)
            self.assertEqual(app.board.turn, Player.X)
            self.assertFalse(app.busy)
        finally:
            root.destroy()

    def test_computer_opens_on_center(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        try:
            app = App(root)
            app.side.set("computer")
            app.level.set("hard")
            app.new_game()
            root.update()
            time.sleep(0.25)
            root.update()
            self.assertEqual(app.history, [Move(4, 4)])
            self.assertIn("必勝開局", app.status.get())
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
