"""領域層規則測試。不碰鏡頭、手臂或視窗。"""

import unittest

from domain.board import (
    GameResult,
    IllegalMove,
    LocalResult,
    Move,
    Player,
    UltimateBoard,
)


def play(moves: list[tuple[int, int]]) -> UltimateBoard:
    board = UltimateBoard()
    for field, spot in moves:
        board.apply(Move(field, spot))
    return board


class BoardRulesTest(unittest.TestCase):
    def test_opening_is_free_choice_for_x(self) -> None:
        board = UltimateBoard()
        self.assertEqual(board.turn, Player.X)
        self.assertIsNone(board.active_field)
        self.assertEqual(len(board.legal_moves()), 81)
        self.assertEqual(board.result, GameResult.IN_PROGRESS)

    def test_move_sends_opponent_to_that_spot(self) -> None:
        board = play([(4, 4)])
        self.assertEqual(board.turn, Player.O)
        self.assertEqual(board.active_field, 4)
        self.assertEqual(board.cell(4, 4), Player.X)
        self.assertEqual({move.field for move in board.legal_moves()}, {4})
        self.assertEqual(len(board.legal_moves()), 8)

    def test_illegal_move_does_not_change_board(self) -> None:
        board = play([(4, 4)])
        snapshot = board.clone()
        with self.assertRaises(IllegalMove):
            board.apply(Move(0, 0))
        self.assertEqual(board, snapshot)
        with self.assertRaises(IllegalMove):
            board.apply(Move(4, 4))
        self.assertEqual(board, snapshot)

    def test_move_index_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            Move(9, 0)
        with self.assertRaises(ValueError):
            Move(0, -1)

    def test_won_field_still_forces_play_until_full(self) -> None:
        # O 在中央小盤連成 0-1-2，小盤定案，但還沒下滿。
        # X 再把 O 送回去時，O 仍只能下在這個已贏的小盤，而且搶不走。
        board = play(
            [
                (4, 4),
                (4, 0),
                (0, 4),
                (4, 1),
                (1, 4),
                (4, 2),
            ]
        )
        self.assertEqual(board.fields[4], LocalResult.O)
        self.assertEqual(board.turn, Player.X)
        self.assertEqual(board.active_field, 2)

        board.apply(Move(2, 4))
        self.assertEqual(board.active_field, 4)
        self.assertTrue(all(move.field == 4 for move in board.legal_moves()))

        board.apply(Move(4, 3))
        board.apply(Move(3, 4))
        board.apply(Move(4, 6))
        self.assertEqual(board.fields[4], LocalResult.O)
        self.assertEqual(board.cell(4, 3), Player.O)
        self.assertEqual(board.cell(4, 6), Player.O)

    def test_full_field_lets_the_next_player_choose(self) -> None:
        # 論文開局：X 先佔中央小盤的正中心，之後每手都把 O 送回中央，直到下滿。
        olivia = [0, 1, 2, 3, 5, 6, 7, 8]
        moves = [(4, 4)]
        for index, spot in enumerate(olivia):
            moves.append((4, spot))
            if index < len(olivia) - 1:
                moves.append((spot, 4))
        board = play(moves)
        self.assertEqual(board.fields[4], LocalResult.O)
        self.assertEqual(board.empty_spots(4), [])
        # O 的最後一格是 spot 8，所以 X 被送進還沒下過的小盤 8，而不是自由選盤。
        self.assertEqual(board.active_field, 8)
        self.assertEqual(board.turn, Player.X)
        self.assertIn(Move(8, 0), board.legal_moves())
        self.assertNotIn(Move(0, 0), board.legal_moves())
        # 走到 spot 4 會把對手送回已滿的中央小盤，這時才能自由選盤。
        board.apply(Move(8, 4))
        self.assertIsNone(board.active_field)
        self.assertEqual(board.turn, Player.O)

    def test_x_wins_meta_top_row(self) -> None:
        # X 在小盤 0、1、2 各以底列 6-7-8 取勝。O 配合把 X 送回去，自己的子不構成大盤三連線。
        moves = [
            (0, 6),
            (6, 0),
            (0, 7),
            (7, 0),
            (0, 8),
            (8, 1),
            (1, 6),
            (6, 1),
            (1, 7),
            (7, 1),
            (1, 8),
            (8, 2),
            (2, 6),
            (6, 3),
            (3, 0),
            (0, 2),
            (2, 7),
            (7, 3),
            (3, 1),
            (1, 2),
            (2, 8),
        ]
        board = play(moves)
        self.assertEqual(board.fields[0], LocalResult.X)
        self.assertEqual(board.fields[1], LocalResult.X)
        self.assertEqual(board.fields[2], LocalResult.X)
        self.assertEqual(board.result, GameResult.X)
        self.assertEqual(board.legal_moves(), [])
        snapshot = board.clone()
        with self.assertRaises(IllegalMove):
            board.apply(Move(3, 8))
        self.assertEqual(board, snapshot)

    def test_clone_is_independent(self) -> None:
        board = play([(4, 4)])
        cloned = board.clone()
        cloned.apply(Move(4, 0))
        self.assertIsNone(board.cell(4, 0))
        self.assertEqual(board.turn, Player.O)
        self.assertEqual(cloned.cell(4, 0), Player.O)
        self.assertEqual(cloned.turn, Player.X)

    def test_drawn_field_when_full_without_three(self) -> None:
        # 小盤 0 填成沒有三連線的和局。雙方輪流被送進去，再從外面用 spot 0 拉回來。
        # 圖案（列優先）:
        # X O X
        # X O X
        # O X O
        board = play(
            [
                (0, 2),
                (2, 1),
                (1, 0),
                (0, 1),
                (1, 3),
                (3, 0),
                (0, 3),
                (3, 4),
                (4, 0),
                (0, 4),
                (4, 5),
                (5, 0),
                (0, 5),
                (5, 6),
                (6, 0),
                (0, 6),
                (6, 7),
                (7, 0),
                (0, 7),
                (7, 8),
                (8, 0),
                (0, 8),
                (8, 2),
                (2, 0),
                (0, 0),
            ]
        )
        self.assertEqual(
            [board.cell(0, spot) for spot in range(9)],
            [
                Player.X,
                Player.O,
                Player.X,
                Player.X,
                Player.O,
                Player.X,
                Player.O,
                Player.X,
                Player.O,
            ],
        )
        self.assertEqual(board.fields[0], LocalResult.DRAW)
        self.assertEqual(board.result, GameResult.IN_PROGRESS)
        self.assertIsNone(board.active_field)


if __name__ == "__main__":
    unittest.main()
