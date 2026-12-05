"""用視窗下終極井字棋。不需要鏡頭或手臂。"""

from __future__ import annotations

import random
import tkinter as tk
from tkinter import ttk

from ai.strategy import Level, choose_move
from domain.board import GameResult, LocalResult, Move, Player, UltimateBoard

CELL = 58
BOARD = CELL * 3
GAP = 16
PAD = 8
FIELD_NAMES = ("左上", "上", "右上", "左", "中", "右", "左下", "下", "右下")


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("終極井字棋")
        self.rng = random.Random()
        self.board = UltimateBoard()
        self.history: list[Move] = []
        self.human = Player.X
        self.busy = False
        self.after_id: str | None = None

        self.level = tk.StringVar(value=Level.HARD.value)
        self.side = tk.StringVar(value="human")
        self.status = tk.StringVar()

        self._build()
        self.new_game()

    def _build(self) -> None:
        bar = ttk.Frame(self.root, padding=8)
        bar.pack(fill="x")

        ttk.Label(bar, text="難度").pack(side="left")
        for text, value in (("簡單", Level.EASY.value), ("普通", Level.NORMAL.value), ("困難", Level.HARD.value)):
            ttk.Radiobutton(bar, text=text, value=value, variable=self.level).pack(side="left", padx=(4, 0))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Label(bar, text="先手").pack(side="left")
        ttk.Radiobutton(bar, text="我", value="human", variable=self.side).pack(side="left", padx=(4, 0))
        ttk.Radiobutton(bar, text="電腦", value="computer", variable=self.side).pack(side="left", padx=(4, 0))
        ttk.Button(bar, text="新局", command=self.new_game).pack(side="left", padx=(12, 0))

        size = PAD * 2 + 3 * BOARD + 2 * GAP
        hint = (
            "困難：電腦先手會在 43 步內必勝；你先手時，電腦用論文的拖延與反制。"
            "普通大約一半的步不照策略，簡單完全隨機。先後手要按「新局」才會生效。"
        )
        ttk.Label(self.root, text=hint, wraplength=size, justify="left", padding=(12, 0, 12, 0)).pack(fill="x")
        self.canvas = tk.Canvas(self.root, width=size, height=size, bg="#f7f5f2", highlightthickness=0)
        self.canvas.pack(padx=12, pady=(4, 0))
        self.canvas.bind("<Button-1>", self.on_click)

        ttk.Label(self.root, textvariable=self.status, wraplength=size, justify="left", padding=(12, 8, 12, 12)).pack(
            fill="x"
        )

    def new_game(self) -> None:
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.board = UltimateBoard()
        self.history = []
        self.human = Player.X if self.side.get() == "human" else Player.O
        self.busy = False
        self._redraw()
        if self.human is Player.O:
            self.status.set("電腦先手。困難難度會走論文的必勝開局。")
            self._schedule_computer()
        else:
            self.status.set(self._human_prompt())

    def on_click(self, event: tk.Event[tk.Canvas]) -> None:
        if self.busy or self.board.turn is not self.human or self.board.result is not GameResult.IN_PROGRESS:
            return
        field, spot = self._cell_at(event.x, event.y)
        if field is None or spot is None:
            return
        move = Move(field, spot)
        if not self.board.is_legal(move):
            self.status.set(self._reject_hint())
            return
        self._apply(move)
        self._redraw()
        if self.board.result is not GameResult.IN_PROGRESS:
            self.status.set(self._result_text())
            return
        self._schedule_computer()

    def _schedule_computer(self) -> None:
        self.busy = True
        self.status.set("電腦思考中…")
        self.after_id = self.root.after(180, self._computer_turn)

    def _computer_turn(self) -> None:
        self.after_id = None
        self.busy = False
        if self.board.result is not GameResult.IN_PROGRESS or self.board.turn is self.human:
            return
        level = Level(self.level.get())
        decision = choose_move(self.board, level, self.history, self.rng)
        self._apply(decision.move)
        self._redraw()
        if self.board.result is not GameResult.IN_PROGRESS:
            self.status.set(f"電腦下了小盤 {decision.move.field} 格 {decision.move.spot}。{decision.reason}。{self._result_text()}")
            return
        if self.board.active_field is None:
            where = "任意還沒滿的小盤"
        else:
            where = f"小盤 {self.board.active_field}（{FIELD_NAMES[self.board.active_field]}）"
        self.status.set(
            f"電腦下了小盤 {decision.move.field} 格 {decision.move.spot}。{decision.reason}。輪到你，請下在{where}。"
        )

    def _apply(self, move: Move) -> None:
        self.board.apply(move)
        self.history.append(move)

    def _cell_at(self, x: int, y: int) -> tuple[int | None, int | None]:
        for field in range(9):
            left, top = self._origin(field)
            if left <= x < left + BOARD and top <= y < top + BOARD:
                column = int((x - left) // CELL)
                row = int((y - top) // CELL)
                return field, row * 3 + column
        return None, None

    def _origin(self, field: int) -> tuple[int, int]:
        row, col = divmod(field, 3)
        return PAD + col * (BOARD + GAP), PAD + row * (BOARD + GAP)

    def _redraw(self) -> None:
        self.canvas.delete("all")
        for field in range(9):
            left, top = self._origin(field)
            self.canvas.create_rectangle(left, top, left + BOARD, top + BOARD, fill=self._field_color(field), outline="")
            if self._is_playable(field):
                self.canvas.create_rectangle(
                    left + 1, top + 1, left + BOARD - 1, top + BOARD - 1, outline="#e67e22", width=4
                )
            for line in range(1, 3):
                self.canvas.create_line(left + line * CELL, top + 8, left + line * CELL, top + BOARD - 8, fill="#c5c1b8")
                self.canvas.create_line(left + 8, top + line * CELL, left + BOARD - 8, top + line * CELL, fill="#c5c1b8")
            status = self.board.fields[field]
            if status in (LocalResult.X, LocalResult.O):
                color = "#c0392b" if status is LocalResult.X else "#1a5276"
                self.canvas.create_text(
                    left + BOARD / 2,
                    top + BOARD / 2,
                    text=status.value,
                    font=("Consolas", 72, "bold"),
                    fill=color,
                    stipple="gray50",
                )
            for spot in range(9):
                mark = self.board.cell(field, spot)
                if mark is None:
                    continue
                spot_row, spot_col = divmod(spot, 3)
                color = "#c0392b" if mark is Player.X else "#1a5276"
                self.canvas.create_text(
                    left + spot_col * CELL + CELL / 2,
                    top + spot_row * CELL + CELL / 2,
                    text=mark.value,
                    font=("Consolas", 22, "bold"),
                    fill=color,
                )
            self.canvas.create_text(left + 12, top + 12, text=str(field), fill="#9a958c", font=("Consolas", 11))

    def _field_color(self, field: int) -> str:
        status = self.board.fields[field]
        if status is LocalResult.X:
            return "#fdecea"
        if status is LocalResult.O:
            return "#eaf2f8"
        if status is LocalResult.DRAW:
            return "#eceff1"
        if self._is_playable(field):
            return "#fff6e4"
        return "#ffffff"

    def _is_playable(self, field: int) -> bool:
        if self.board.result is not GameResult.IN_PROGRESS or not self.board.empty_spots(field):
            return False
        return self.board.active_field is None or self.board.active_field == field

    def _human_prompt(self) -> str:
        if self.board.active_field is None:
            return "輪到你。黃框裡的小盤都可以下。你是 " + self.human.value + "。"
        field = self.board.active_field
        return f"輪到你。請下在黃框的小盤 {field}（{FIELD_NAMES[field]}）。你是 {self.human.value}。"

    def _reject_hint(self) -> str:
        if self.board.active_field is None:
            return "這一格已經有子，或這個小盤已經下滿。請改下黃框裡的空格。"
        field = self.board.active_field
        return f"現在只能下小盤 {field}（{FIELD_NAMES[field]}）裡的空格。"

    def _result_text(self) -> str:
        if self.board.result is GameResult.DRAW:
            return "這局和棋。"
        winner = Player.X if self.board.result is GameResult.X else Player.O
        who = "你" if winner is self.human else "電腦"
        return f"{who}贏了（{winner.value}）。共 {len(self.history)} 步。"


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()
