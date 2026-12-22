"""Save and load checks for the terminal version. Run: python3 -m unittest discover tests"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import world_conqueror as wc  # noqa: E402


class ResumeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def new_game(self):
        game = wc.Game()
        with mock.patch("builtins.input", side_effect=["", "n", "40", "India"]):
            game.setup()
        game.maybe_trigger_decision_event = lambda *args, **kwargs: None
        return game

    def test_loading_a_turn_does_not_repeat_its_income(self):
        game = self.new_game()
        game.begin_turn()
        saved = game.save_data()

        loaded = wc.Game()
        self.assertTrue(loaded.load_game())
        loaded.begin_turn()
        self.assertEqual(loaded.save_data(), saved)

    def test_the_turn_after_a_load_pays_income(self):
        self.new_game().begin_turn()
        loaded = wc.Game()
        loaded.load_game()
        loaded.maybe_trigger_decision_event = lambda *args, **kwargs: None
        loaded.begin_turn()
        with mock.patch.object(loaded.player, "collect_income", return_value=(0, 0, 0)) as income:
            loaded.begin_turn()
        income.assert_called_once()


if __name__ == "__main__":
    unittest.main()
