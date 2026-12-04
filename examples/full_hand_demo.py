"""Play a scripted four-street hand through the real CLI with temporary history."""
import argparse
from contextlib import closing
from pathlib import Path
import random
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main as calculator
import src.session as session


# Expected prompt fragments keep the demonstration aligned with the real CLI.
# Both players start with $500, with $1/$2 blinds and no antes.
SETUP = [
    ("Select mode", "2"),
    ("How many players", "2"),
    ("Card 1:", "K Spades"),
    ("Card 2:", "K Hearts"),
    ("Big blind size", "2"),
    ("Your position", "1"),
    ("Antes/dead money", "0"),
]
PREFLOP = [
    ("Current pot size", "3"),
    ("Bet to call", "1"),
    ("Your remaining stack size", "499"),
    ("Your chips already committed", "1"),
    ("Your contributions before", "0"),
    ("Chips committed this street", "2"),
    ("Contributions before this street", "0"),
    ("Remaining stack", "498"),
    ("What did you do", "call"),
    ("Did anyone fold this round", "n"),
    ("Chips committed this street now", "2"),
]
FLOP = [
    ("Press Enter for the Flop", ""),
    ("Flop card 1", "K Diamonds"),
    ("Flop card 2", "7 Clubs"),
    ("Flop card 3", "2 Hearts"),
    ("Did anyone fold before your turn", "n"),
    ("Current pot size", "10"),
    ("Bet to call", "6"),
    ("Chips committed this street now", "6"),
    ("Last full bet/raise increment", "6"),
    ("What did you do", "call"),
    ("Did anyone fold this round", "n"),
    ("Chips committed this street now", "6"),
]
TURN = [
    ("Press Enter for the Turn", ""),
    ("Turn card", "7 Diamonds"),
    ("Did anyone fold before your turn", "n"),
    ("Current pot size", "28"),
    ("Bet to call", "12"),
    ("Chips committed this street now", "12"),
    ("Last full bet/raise increment", "12"),
    ("What did you do", "raise"),
    ("Your bet/raise to", "36"),
    ("Did anyone fold this round", "n"),
    ("Chips committed this street now", "36"),
]
RIVER = [
    ("Press Enter for the River", ""),
    ("River card", "K Clubs"),
    ("Did anyone fold before your turn", "n"),
    ("Current pot size", "88"),
    ("Bet to call", "0"),
    ("Chips committed this street now", "0"),
    ("What did you do", "raise"),
    ("Your bet/raise to", "50"),
    ("Did anyone fold this round", "n"),
    ("Chips committed this street now", "50"),
    ("Hand result", "win"),
    ("Your payout from pot 1", "188"),
    ("Play another hand", "n"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", action="store_true", help="Pause before dealing each new street.")
    args = parser.parse_args()
    replies = iter(SETUP + PREFLOP + FLOP + TURN + RIVER)
    original_input = input

    def demo_input(prompt):
        try:
            expected, reply = next(replies)
        except StopIteration:
            raise RuntimeError(f"The demo ran out of replies at: {prompt}") from None
        if expected not in prompt:
            raise RuntimeError(f"Demo expected '{expected}', but the CLI asked: {prompt}")
        if args.step and prompt.startswith("Press Enter for"):
            original_input("\nDemo paused. Press Enter to deal the next street...")
        print(prompt + (reply if reply else "[Enter]"))
        return reply

    print("Scripted heads-up hand: pocket kings, $500 stacks, $1/$2 blinds.")
    print("The demo enters and echoes every answer; equity calculations run normally.")
    print("Its session history is temporary and will not touch your saved hands.\n")
    random_state = random.getstate()
    try:
        random.seed(20261203)
        with tempfile.TemporaryDirectory(prefix="poker-demo-") as temp:
            with patch.object(session, "DB_FILE", str(Path(temp) / "session.db")), \
                 patch("builtins.input", side_effect=demo_input):
                calculator.main()
                if next(replies, None) is not None:
                    raise RuntimeError("The CLI ended before consuming the full demo hand.")
                with closing(session.get_connection()) as conn:
                    hand = conn.execute("SELECT contribution, payout, net_profit, final_equity FROM hands").fetchone()
                    actions = conn.execute("SELECT street, player_action FROM decisions ORDER BY sequence").fetchall()
                if hand != (94, 188, 94, 100) or actions != [
                    ("Pre-Flop", "call"), ("Flop", "call"), ("Turn", "raise"), ("River", "raise")
                ]:
                    raise RuntimeError(f"Unexpected demo result: {hand}, {actions}")
    finally:
        random.setstate(random_state)
    print("\nDemo complete: four kings, $188 pot, $94 net profit, $594 final stack.")


if __name__ == "__main__":
    main()
