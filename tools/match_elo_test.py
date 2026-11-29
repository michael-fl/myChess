#!/usr/bin/env python3
"""Tests for tools/match-elo.py: the gate rounding rule of 2026-10-06.

Run from the repository root:
    python3 tools/match_elo_test.py
"""

import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "match_elo", pathlib.Path(__file__).with_name("match-elo.py"))
match_elo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(match_elo)

# 862 - 841 - 740 over 2443 games: the interim standing of the 0.02 match that printed
# "elo +3.0" next to a FAIL, because the unrounded point estimate is +2.987.
BOUNDARY_SCORE = (862, 841, 740)
K2_AT_THREE = match_elo.parse_gate("K2:elo>=3")


def gate_lines(gates, elo, lower, upper):
    """Captures what print_gates writes, one string per gate."""
    out = io.StringIO()

    with contextlib.redirect_stdout(out):
        match_elo.print_gates(gates, elo, lower, upper)

    return [line for line in out.getvalue().splitlines() if line.strip().startswith("K")]


class GateRoundingTest(unittest.TestCase):

    def test_boundary_score_is_just_below_three(self):
        elo = match_elo.elo_and_interval(*BOUNDARY_SCORE)[0]

        self.assertAlmostEqual(elo, 2.987, places=3, msg="unrounded point estimate of 862-841-740")

    def test_rounded_gate_passes_what_prints_as_three(self):
        elo = match_elo.elo_and_interval(*BOUNDARY_SCORE)[0]
        lines = gate_lines([K2_AT_THREE], elo, -8.5, 14.5)

        self.assertIn("PASS", lines[0], "a printed +3.0 must pass >= +3.0")
        self.assertIn("(elo +3.0)", lines[0], "the gate line shows the value it was judged on")

    def test_rounding_follows_the_printed_digit(self):
        self.assertEqual(match_elo.judged_value(2.94), 2.9, "2.94 prints and judges as 2.9")
        self.assertEqual(match_elo.judged_value(2.96), 3.0, "2.96 prints and judges as 3.0")
        self.assertEqual(match_elo.judged_value(-10.04), -10.0, "a lower bound rounds the same way")

    def test_lower_bound_gate_uses_the_rounded_value(self):
        gate = match_elo.parse_gate("K1:lower>=-10")
        lines = gate_lines([gate], 0.0, -10.04, 10.0)

        self.assertIn("PASS", lines[0], "a lower bound printed as -10.0 passes >= -10")


class UnfinishedGameTest(unittest.TestCase):
    """A game abandoned by a stop has the result "*". It must not count as a win or a loss."""

    def tally_of(self, results):
        games = []

        for white, result in results:
            black = "base" if white == "cand" else "cand"
            games.append(f'[Event "m"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{result}"]\n\n1. e4 {result}\n')

        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "seg01.pgn"
            path.write_text("\n".join(games))

            return match_elo.tally([path], "cand")

    def test_unfinished_game_with_candidate_as_black_is_not_a_win(self):
        self.assertEqual(self.tally_of([("base", "*")]), (0, 0, 0, 1))

    def test_unfinished_game_with_candidate_as_white_is_not_a_loss(self):
        self.assertEqual(self.tally_of([("cand", "*")]), (0, 0, 0, 1))

    def test_finished_games_still_count(self):
        results = [("cand", "1-0"), ("base", "1-0"), ("cand", "1/2-1/2"), ("base", "*")]

        self.assertEqual(self.tally_of(results), (1, 1, 1, 1))


class OtherEnginesTest(unittest.TestCase):
    """A PGN with a third engine holds games the candidate did not play. They must not count."""

    def test_games_without_the_candidate_are_left_out(self):
        games = [("cand", "base", "1-0"), ("other", "base", "1/2-1/2"), ("base", "other", "1-0"),
                 ("other", "base", "*"), ("base", "cand", "1/2-1/2")]
        text = "\n".join(f'[Event "m"]\n[White "{w}"]\n[Black "{b}"]\n[Result "{r}"]\n\n1. e4 {r}\n'
                         for w, b, r in games)

        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "seg01.pgn"
            path.write_text(text)

            self.assertEqual(match_elo.tally([path], "cand"), (1, 0, 1, 0))


if __name__ == "__main__":
    unittest.main()
