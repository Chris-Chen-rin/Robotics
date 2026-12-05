"""以論文必勝策略為底的三個難度。

困難、電腦先手：Bertholon 等人 arXiv:2006.02353 的先手必勝。
開局只走各小盤中心，把後手困在中央；中央下滿後，記最後那塊空小盤為 u、
對面（與中心成一線）為 v，之後每步優先走會把對手送進 u 的格子，否則送進 v。

困難、電腦後手：同一篇的拖延（LBS）。若先手第一步不是「同一格的雙格」，
或第二步沒走回對稱格，改用文中的困局反制。
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from domain.board import GameResult, Move, Player, UltimateBoard


class Level(Enum):
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


@dataclass(frozen=True)
class Decision:
    move: Move
    reason: str


def opposite(index: int) -> int:
    """與 index 隔著中心對望的格子。0↔8、1↔7、2↔6、3↔5。"""
    row, col = divmod(index, 3)
    return (2 - row) * 3 + (2 - col)


def choose_move(
    board: UltimateBoard,
    level: Level,
    history: list[Move],
    rng: random.Random,
) -> Decision:
    legal = board.legal_moves()
    if not legal:
        raise ValueError("沒有合法步")

    if level is Level.EASY:
        return Decision(rng.choice(legal), "簡單：從合法格子裡隨機選")

    wins = [move for move in legal if _is_immediate_win(board, move)]
    strategy = _strategy_move(board, history, rng)

    if level is Level.HARD:
        if strategy.move in wins or not wins:
            return strategy
        return Decision(wins[0], "這步直接贏下大盤")

    if wins:
        if strategy.move in wins:
            return strategy
        return Decision(wins[0], "這步直接贏下大盤")

    follow_strategy = rng.random() < 0.5
    picked = strategy if follow_strategy else Decision(rng.choice(legal), "普通：這步故意不照策略")
    if _opponent_wins_next(board, picked.move):
        blocks = [move for move in legal if not _opponent_wins_next(board, move)]
        if blocks:
            return Decision(rng.choice(blocks), "普通：先擋住對手下一手贏大盤")
    return picked


def _strategy_move(board: UltimateBoard, history: list[Move], rng: random.Random) -> Decision:
    if board.turn is Player.X:
        return _xavier(board)
    return _olivia(board, history, rng)


def _xavier(board: UltimateBoard) -> Decision:
    if board.last_move is None:
        return Decision(Move(4, 4), "必勝開局：先佔中央小盤的中心")

    # 中央還沒下滿就繼續把對手送回去。小盤被贏但沒滿時也一樣。
    if board.empty_spots(4):
        field = board.active_field
        if field is not None and board.is_legal(Move(field, 4)):
            return Decision(Move(field, 4), "必勝開局：佔住這個小盤的中心，把對手送回中央")

    missing = [index for index in range(9) if board.cell(index, 4) is not Player.X]
    if len(missing) != 1:
        fallback = board.legal_moves()[0]
        return Decision(fallback, "這盤已偏離開局，改走尚存的合法步")

    home = missing[0]
    away = opposite(home)
    move = _home_then_away(board, home, away)
    if move.spot == home:
        reason = f"必勝：把對手送進小盤 {home}"
    else:
        reason = f"必勝：改把對手送進對面的小盤 {away}"
    if board.active_field is None and move.field == away:
        reason = f"必勝：中央已滿，改到對面小盤 {away}"
    return Decision(move, reason)


def _home_then_away(board: UltimateBoard, home: int, away: int) -> Move:
    fields: list[int]
    if board.active_field is None:
        fields = [away, home] + [index for index in range(9) if index not in (home, away)]
    else:
        fields = [board.active_field]
    for field in fields:
        for spot in (home, away):
            move = Move(field, spot)
            if board.is_legal(move):
                return move
    return board.legal_moves()[0]


def _olivia(board: UltimateBoard, history: list[Move], rng: random.Random) -> Decision:
    punishment = _punishment(board, history)
    if punishment is not None:
        return punishment
    move = _lbs(board, rng)
    return Decision(move, "拖延：盡量把對手送進還沒有 X 的小盤")


def _punishment(board: UltimateBoard, history: list[Move]) -> Decision | None:
    if not history:
        return None
    first = history[0]
    if first.field != first.spot:
        if board.empty_spots(first.field) or board.empty_spots(first.spot):
            move = _trap(board, primary=first.spot, secondary=first.field)
            if move is not None:
                return Decision(move, "反制：第一步不是雙格，把對手困在這兩個小盤")
        return None
    if len(history) < 3:
        return None
    second = history[2]
    sent_field = history[1].spot
    if second.spot == first.field:
        return None
    if board.empty_spots(first.field) or board.empty_spots(sent_field):
        move = _trap(board, primary=second.spot, secondary=first.field)
        if move is not None:
            return Decision(move, "反制：第二步沒有走回對稱格")
    return None


def _trap(board: UltimateBoard, primary: int, secondary: int) -> Move | None:
    fields = range(9) if board.active_field is None else (board.active_field,)
    for spot in (primary, secondary):
        for field in fields:
            move = Move(field, spot)
            if board.is_legal(move):
                return move
    return None


def _lbs(board: UltimateBoard, rng: random.Random) -> Move:
    if board.active_field is None:
        fields = [index for index in range(9) if board.empty_spots(index)]
        field = rng.choice(fields)
    else:
        field = board.active_field
    spots = board.empty_spots(field)
    if all(board.cell(field, spot) is None for spot in range(9)) and field in spots:
        return Move(field, field)
    quiet = [
        spot
        for spot in spots
        if not any(board.cell(spot, other) is Player.X for other in range(9))
    ]
    return Move(field, rng.choice(quiet or spots))


def _is_immediate_win(board: UltimateBoard, move: Move) -> bool:
    trial = board.clone()
    trial.apply(move)
    return trial.result.name == board.turn.name


def _opponent_wins_next(board: UltimateBoard, move: Move) -> bool:
    trial = board.clone()
    trial.apply(move)
    if trial.result is not GameResult.IN_PROGRESS:
        return False
    return any(_is_immediate_win(trial, reply) for reply in trial.legal_moves())
