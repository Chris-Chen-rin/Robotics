"""困難難度必須沿論文策略取勝；簡單與普通只保證下在合法格。"""

import random
import unittest

from ai.strategy import Level, choose_move
from domain.board import GameResult, Move, Player, UltimateBoard


def play_out(x_level: Level, o_level: Level, seed: int, x_first_override: Move | None = None) -> tuple[UltimateBoard, list[Move]]:
    rng = random.Random(seed)
    board = UltimateBoard()
    history: list[Move] = []
    while board.result is GameResult.IN_PROGRESS:
        if board.turn is Player.X and x_first_override is not None and not history:
            move = x_first_override
        else:
            level = x_level if board.turn is Player.X else o_level
            move = choose_move(board, level, history, rng).move
        if not board.is_legal(move):
            raise AssertionError(f"非法步 {move}，歷史 {history}")
        board.apply(move)
        history.append(move)
    return board, history


class StrategyTest(unittest.TestCase):
    def test_hard_opening_follows_the_paper(self) -> None:
        rng = random.Random(0)
        board = UltimateBoard()
        history: list[Move] = []
        first = choose_move(board, Level.HARD, history, rng)
        self.assertEqual(first.move, Move(4, 4))
        board.apply(first.move)
        history.append(first.move)
        board.apply(Move(4, 2))
        history.append(Move(4, 2))
        second = choose_move(board, Level.HARD, history, rng)
        self.assertEqual(second.move, Move(2, 4))

    def test_hard_x_wins_whichever_field_is_left_last(self) -> None:
        for last in (0, 1, 2, 3, 5, 6, 7, 8):
            with self.subTest(last=last):
                board, history = self._win_after_leaving(last, seed=last)
                self.assertEqual(board.result, GameResult.X)
                self.assertLessEqual(len(history), 43)

    def test_hard_x_beats_random_and_hard_defense(self) -> None:
        for seed in range(12):
            board, history = play_out(Level.HARD, Level.EASY, seed)
            self.assertEqual(board.result, GameResult.X, history)
            self.assertLessEqual(len(history), 43)
        for seed in range(6):
            board, history = play_out(Level.HARD, Level.HARD, seed + 100)
            self.assertEqual(board.result, GameResult.X, history)
            self.assertLessEqual(len(history), 43)

    def test_bad_first_move_is_not_punished_before_move_46(self) -> None:
        # 論文 Lemma 6：第一步不是雙格時，後手的反制讓先手至少拖到第 46 步才可能贏。
        for seed in range(8):
            board, history = play_out(Level.EASY, Level.HARD, seed, x_first_override=Move(0, 8))
            if board.result is GameResult.X:
                self.assertGreaterEqual(len(history), 46, history)

    def test_easy_and_normal_stay_legal(self) -> None:
        for level in (Level.EASY, Level.NORMAL):
            board, history = play_out(level, level, seed=3)
            self.assertIn(board.result, (GameResult.X, GameResult.O, GameResult.DRAW))
            self.assertGreaterEqual(len(history), 17)

    def test_normal_can_leave_the_strategy(self) -> None:
        rng = random.Random(1)
        board = UltimateBoard()
        seen = set()
        for _ in range(30):
            seen.add(choose_move(board, Level.NORMAL, [], rng).move)
        self.assertGreater(len(seen), 1)
        self.assertIn(Move(4, 4), seen)

    def _win_after_leaving(self, last: int, seed: int) -> tuple[UltimateBoard, list[Move]]:
        rng = random.Random(seed)
        order = [spot for spot in range(9) if spot not in (4, last)] + [last]
        cursor = 0
        board = UltimateBoard()
        history: list[Move] = []
        while board.result is GameResult.IN_PROGRESS:
            if board.turn is Player.X:
                move = choose_move(board, Level.HARD, history, rng).move
            elif board.active_field == 4 and cursor < len(order):
                move = Move(4, order[cursor])
                cursor += 1
            else:
                move = rng.choice(board.legal_moves())
            board.apply(move)
            history.append(move)
        return board, history


if __name__ == "__main__":
    unittest.main()
