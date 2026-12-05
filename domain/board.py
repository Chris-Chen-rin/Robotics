"""終極井字棋盤面。

規則對齊 Bertholon 等人，arXiv:2006.02353：
小盤一旦有人三連線就定案，之後不能被搶走；
只要該小盤還有空格，下一手仍必須下在那裡。
只有目標小盤已經沒有空格時，才可以改下任一還有空格的小盤。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# 小盤與大盤共用的三連線。索引 0..8 為列優先：
# 0 1 2
# 3 4 5
# 6 7 8
LINES: tuple[tuple[int, int, int], ...] = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


class Player(Enum):
    X = "X"  # 先手
    O = "O"  # 後手

    @property
    def opponent(self) -> Player:
        return Player.O if self is Player.X else Player.X


class LocalResult(Enum):
    IN_PROGRESS = "in_progress"
    X = "X"
    O = "O"
    DRAW = "draw"


class GameResult(Enum):
    IN_PROGRESS = "in_progress"
    X = "X"
    O = "O"
    DRAW = "draw"


class IllegalMove(Exception):
    """這一手違反目前規則，盤面不會被改動。"""


@dataclass(frozen=True)
class Move:
    """一手棋。field 是小盤 0..8，spot 是該小盤裡的格子 0..8。"""

    field: int
    spot: int

    def __post_init__(self) -> None:
        if not 0 <= self.field <= 8 or not 0 <= self.spot <= 8:
            raise ValueError(f"格子超出範圍: field={self.field}, spot={self.spot}")

    def __str__(self) -> str:
        return f"({self.field}, {self.spot})"


def line_winner(marks: list[Player | None]) -> Player | None:
    for a, b, c in LINES:
        mark = marks[a]
        if mark is not None and mark is marks[b] is marks[c]:
            return mark
    return None


class UltimateBoard:
    def __init__(self) -> None:
        self.cells: list[list[Player | None]] = [[None] * 9 for _ in range(9)]
        self.fields: list[LocalResult] = [LocalResult.IN_PROGRESS] * 9
        self.turn: Player = Player.X
        self.active_field: int | None = None
        self.result: GameResult = GameResult.IN_PROGRESS
        self.last_move: Move | None = None

    def clone(self) -> UltimateBoard:
        other = UltimateBoard()
        other.cells = [row[:] for row in self.cells]
        other.fields = self.fields[:]
        other.turn = self.turn
        other.active_field = self.active_field
        other.result = self.result
        other.last_move = self.last_move
        return other

    def cell(self, field: int, spot: int) -> Player | None:
        return self.cells[field][spot]

    def empty_spots(self, field: int) -> list[int]:
        return [spot for spot in range(9) if self.cells[field][spot] is None]

    def legal_moves(self) -> list[Move]:
        if self.result is not GameResult.IN_PROGRESS:
            return []
        fields = range(9) if self.active_field is None else (self.active_field,)
        return [Move(field, spot) for field in fields for spot in self.empty_spots(field)]

    def is_legal(self, move: Move) -> bool:
        if self.result is not GameResult.IN_PROGRESS:
            return False
        if self.cells[move.field][move.spot] is not None:
            return False
        if self.active_field is not None and move.field != self.active_field:
            return False
        return True

    def apply(self, move: Move) -> None:
        if not self.is_legal(move):
            raise IllegalMove(self._reject_reason(move))
        self.cells[move.field][move.spot] = self.turn
        self._update_field(move.field)
        self._update_global()
        self.last_move = move
        self.active_field = move.spot if self.empty_spots(move.spot) else None
        if self.result is GameResult.IN_PROGRESS:
            self.turn = self.turn.opponent

    def _reject_reason(self, move: Move) -> str:
        if self.result is not GameResult.IN_PROGRESS:
            return f"對局已結束（{self.result.value}），不能再下 {move}"
        if self.cells[move.field][move.spot] is not None:
            return f"{move} 已經有子"
        if self.active_field is not None and move.field != self.active_field:
            return f"現在必須下在小盤 {self.active_field}，不能下 {move}"
        return f"非法步 {move}"

    def _update_field(self, field: int) -> None:
        # 已定案的小盤（有人贏或和局）不再改寫。和局的小盤一定是滿的。
        if self.fields[field] is not LocalResult.IN_PROGRESS:
            return
        winner = line_winner(self.cells[field])
        if winner is Player.X:
            self.fields[field] = LocalResult.X
        elif winner is Player.O:
            self.fields[field] = LocalResult.O
        elif not self.empty_spots(field):
            self.fields[field] = LocalResult.DRAW

    def _update_global(self) -> None:
        owners: list[Player | None] = []
        for field in self.fields:
            if field is LocalResult.X:
                owners.append(Player.X)
            elif field is LocalResult.O:
                owners.append(Player.O)
            else:
                owners.append(None)
        winner = line_winner(owners)
        if winner is Player.X:
            self.result = GameResult.X
        elif winner is Player.O:
            self.result = GameResult.O
        elif all(field is not LocalResult.IN_PROGRESS for field in self.fields):
            # 九個小盤都定案且沒有大盤三連線，剩下的空格也不會再改變勝負。
            self.result = GameResult.DRAW

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UltimateBoard):
            return NotImplemented
        return (
            self.cells == other.cells
            and self.fields == other.fields
            and self.turn == other.turn
            and self.active_field == other.active_field
            and self.result == other.result
            and self.last_move == other.last_move
        )

    def __str__(self) -> str:
        def glyph(field: int, spot: int) -> str:
            mark = self.cells[field][spot]
            return "." if mark is None else mark.value

        rows: list[str] = []
        for block in range(3):
            for row in range(3):
                parts = []
                for col in range(3):
                    field = block * 3 + col
                    spot = row * 3
                    parts.append("".join(glyph(field, spot + offset) for offset in range(3)))
                rows.append(" | ".join(parts))
            if block < 2:
                rows.append("------+-------+------")
        active = "任意" if self.active_field is None else str(self.active_field)
        footer = f"下一手: {self.turn.value}  必須下在小盤: {active}  結果: {self.result.value}"
        return "\n".join(rows + [footer])
