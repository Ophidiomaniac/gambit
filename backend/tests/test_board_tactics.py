import chess
import pytest

from ml.coaching import board_tactics, coach_chain


@pytest.mark.parametrize(("fen", "san", "kind"), [
    ("3q3k/8/8/4N3/8/8/8/4K3 w - - 0 1", "Nf7+", "fork_candidate"),
    ("4k3/8/2n5/8/B7/8/8/4K3 w - - 0 1", "Bb5", "absolute_pin"),
    ("4q3/4k3/8/8/8/8/8/R5K1 w - - 0 1", "Re1+", "skewer_candidate"),
])
def test_move_delta_finds_geometric_motifs(fen, san, kind):
    board = chess.Board(fen)
    move = board.parse_san(san)
    delta = board_tactics.move_delta(board, move)
    assert kind in [item["kind"] for item in delta["mover_motif_candidates"]]
    after = board.copy()
    after.push(move)
    assert set(delta["legal_opponent_moves"]) == {after.san(m) for m in after.legal_moves}
    assert set(delta["lost_control"]).isdisjoint(delta["gained_control"])
    assert board.fen() == fen


def test_lost_control_and_passed_pawn_are_explicit():
    board = chess.Board("7k/8/8/3P4/4K3/8/8/8 w - - 0 1")
    delta = board_tactics.move_delta(board, board.parse_san("d6"))
    assert delta["passed_pawns_after"]["white"]["passed_pawns"] == ["d6"]
    assert set(delta["lost_control"]) == {"c6", "e6"}
    assert set(delta["gained_control"]) == {"c7", "e7"}


def test_line_events_stop_at_illegal_moves_and_group_sources():
    events = board_tactics.line_events(chess.STARTING_FEN, ["e2e4", "e7e5", "e1e8"])
    assert [e["san"] for e in events] == ["e4", "e5"]
    assert coach_chain.sources_for({"events": events})["events.0"]["colour"] == "white"
