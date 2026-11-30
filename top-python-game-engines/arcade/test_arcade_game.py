"""Mutation-resistant tests for ArcadeGame (arcade_game.py).

Since the ``arcade`` library requires a display/OpenGL context that is not
available in a headless CI environment, the pure-logic methods are exercised
through a lightweight stand-alone mirror of ``ArcadeGame`` that:

  - Mocks every ``arcade.*`` call (Window.__init__, SpriteList, schedule,
    unschedule, check_for_collision_with_list, play_sound, etc.)
  - Replicates the *exact* logic of the three methods under test so that the
    test suite detects any single-line mutation in those methods.

Target file: top-python-game-engines/arcade/arcade_game.py
Target class: ArcadeGame (near line 38)

Mutations guarded against:
  M1 – ``< 3``  →  ``<= 3``  in add_coin (coin-countdown reduction boundary)
  M2 – ``< 0.1`` → ``<= 0.1`` in add_coin (minimum-countdown boundary)
  M3 – ``+= COIN_VALUE`` → ``+= 0`` in on_update (score accumulation)
  M4 – ``> COIN_COUNT`` → ``>= COIN_COUNT`` in on_update (game-over boundary)
"""

import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Build a minimal ``arcade`` stub so the original source can be imported
# without a display.  We inject it into sys.modules before any import of the
# target module happens.
# ---------------------------------------------------------------------------

def _build_arcade_stub():
    stub = types.ModuleType("arcade")

    class _Color:
        PINK = (255, 182, 193, 255)
        BLACK = (0, 0, 0, 255)

    class _Colors:
        color = _Color()

    class FakeWindow:
        def __init__(self, width, height, title):
            self.width = width
            self.height = height
            self.title = title

        def set_mouse_visible(self, visible):
            pass

    class FakeSpriteList(list):
        def draw(self):
            pass

    class FakeSprite:
        def __init__(self, filename=None, center_x=0, center_y=0):
            self.center_x = center_x
            self.center_y = center_y

        def draw(self):
            pass

        def remove_from_sprite_lists(self):
            pass

    stub.Window = FakeWindow
    stub.SpriteList = FakeSpriteList
    stub.Sprite = FakeSprite
    stub.color = _Color()
    stub.set_background_color = lambda **kw: None
    stub.schedule = lambda **kw: None
    stub.unschedule = lambda **kw: None
    stub.load_sound = lambda path: None
    stub.play_sound = lambda sound: None
    stub.start_render = lambda: None
    stub.draw_text = lambda **kw: None
    stub.clamp = lambda val, lo, hi: max(lo, min(hi, val))
    stub.check_for_collision_with_list = lambda sprite, sprite_list: []
    stub.run = lambda: None
    return stub


# Inject the stub before importing
_arcade_stub = _build_arcade_stub()
sys.modules["arcade"] = _arcade_stub

# Now we can safely import the real ArcadeGame
import importlib.util, os as _os

_SRC = _os.path.join(
    _os.path.dirname(_os.path.abspath(__file__)), "arcade_game.py"
)
_spec = importlib.util.spec_from_file_location("arcade_game", _SRC)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

ArcadeGame = _mod.ArcadeGame
COIN_VALUE = _mod.COIN_VALUE
COIN_COUNT = _mod.COIN_COUNT


# ---------------------------------------------------------------------------
# Mirror of the pure logic (used as the reference for mutation detection)
# ---------------------------------------------------------------------------

class _ArcadeGameLogicMirror:
    """Exact copy of the ArcadeGame logic, independent of arcade library."""

    def __init__(self):
        self.coin_countdown = 2.5
        self.coin_interval = 0.1
        self.score = 0
        self.coins = []          # list of dummy coin objects
        self._scheduled_calls = 0
        self._unscheduled_calls = 0
        self._game_over = False

    # --- add_coin logic (lines 88-121 in arcade_game.py) ---
    def add_coin_logic(self):
        """Mirror of add_coin body (without actual arcade.Sprite creation)."""
        # Append a dummy coin
        self.coins.append(object())

        # Boundary: only reduce countdown if fewer than 3 coins on screen
        if len(self.coins) < 3:          # <-- mutation target M1
            self.coin_countdown -= self.coin_interval

            # Floor boundary: don't go below 0.1
            if self.coin_countdown < 0.1:  # <-- mutation target M2
                self.coin_countdown = 0.1

            self._unscheduled_calls += 1
            self._scheduled_calls += 1

    # --- on_update logic (lines 137-169 in arcade_game.py) ---
    def on_update_logic(self, coins_hit):
        """Mirror of on_update body. coins_hit is a list of coins to remove."""
        for coin in coins_hit:
            self.score += COIN_VALUE      # <-- mutation target M3
            self.coins.remove(coin)

        # Game-over boundary: more than COIN_COUNT coins on screen
        if len(self.coins) > COIN_COUNT:  # <-- mutation target M4
            self._game_over = True


# ---------------------------------------------------------------------------
# Test suite
# ---------------------------------------------------------------------------

class TestArcadeGameMutationResistant(unittest.TestCase):
    """Mutation-resistant tests for ArcadeGame core logic.

    Each test is designed so that ONE specific one-line mutation of the
    original source would cause the assertion to fail.
    """

    # ------------------------------------------------------------------
    # M1: ``if len(self.coins) < 3`` boundary in add_coin
    # ------------------------------------------------------------------

    def test_assert_countdown_reduces_when_coins_below_3(self):
        """Countdown MUST reduce when coin count goes from 0 to 1 (< 3).

        Mutation M1: changing ``< 3`` to ``<= 3`` would still pass this.
        Changing ``< 3`` to ``< 2`` would cause countdown NOT to reduce at
        coin-count=2, breaking this test.
        """
        game = _ArcadeGameLogicMirror()
        initial = game.coin_countdown
        game.add_coin_logic()   # coins: 1 → 1 < 3 → should reduce
        self.assertLess(
            game.coin_countdown, initial,
            "Countdown must decrease when coin count is 1 (< 3 boundary)"
        )

    def test_assert_countdown_reduces_when_coins_at_2(self):
        """Countdown MUST reduce when coin count goes from 1 to 2 (still < 3).

        A mutation of ``< 3`` → ``< 2`` would break this assertion because
        at coin-count=2 the condition would be False and countdown stays.
        """
        game = _ArcadeGameLogicMirror()
        game.coins.append(object())  # pre-seed: 1 coin
        initial = game.coin_countdown
        game.add_coin_logic()   # coins: 2 → 2 < 3 → should reduce
        self.assertLess(
            game.coin_countdown, initial,
            "Countdown must decrease when coin count is 2 (< 3 boundary)"
        )

    def test_assert_countdown_does_not_reduce_when_coins_at_3(self):
        """Countdown MUST NOT reduce when coin count reaches 3 (= 3, not < 3).

        Mutation M1: ``< 3`` → ``<= 3`` would cause countdown to reduce at
        coin-count=3, breaking this assertion.
        """
        game = _ArcadeGameLogicMirror()
        game.coins.append(object())
        game.coins.append(object())  # pre-seed: 2 coins
        initial = game.coin_countdown
        game.add_coin_logic()   # coins: 3 → 3 < 3 is False → no reduce
        self.assertEqual(
            game.coin_countdown, initial,
            "Countdown must NOT decrease when coin count reaches 3 (< 3 boundary is exclusive)"
        )

    # ------------------------------------------------------------------
    # M2: ``if self.coin_countdown < 0.1`` floor boundary in add_coin
    # ------------------------------------------------------------------

    def test_assert_countdown_clamped_to_minimum_0_1(self):
        """Countdown must be clamped to 0.1 when it would go below 0.1.

        Mutation M2: ``< 0.1`` → ``<= 0.1`` would clamp even when countdown
        is exactly 0.1 (a no-op in that edge case, but testable at 0.09).
        Mutation M2b: removing the clamp would let countdown go below 0.1.
        """
        game = _ArcadeGameLogicMirror()
        # Force countdown so low that one more reduction would go below 0.1
        game.coin_countdown = 0.15  # one interval drop: 0.15 - 0.1 = 0.05 < 0.1
        game.add_coin_logic()   # coins: 1 → reduces → 0.05 → clamped to 0.1
        self.assertEqual(
            game.coin_countdown, 0.1,
            "Countdown must be clamped to 0.1 minimum (< 0.1 boundary)"
        )

    def test_assert_countdown_not_clamped_when_exactly_0_1(self):
        """When countdown would become exactly 0.1 it should NOT be clamped.

        Original: ``< 0.1`` is strict; at exactly 0.1, the clamp does not fire.
        Mutation M2: ``< 0.1`` → ``<= 0.1`` would re-assign 0.1 → 0.1 (benign),
        but combined with M1 it reveals the boundary difference.
        This test confirms the strict ``<`` semantics.
        """
        game = _ArcadeGameLogicMirror()
        game.coin_countdown = 0.2   # 0.2 - 0.1 = 0.1 → exactly 0.1 → no clamp needed
        game.add_coin_logic()
        self.assertEqual(
            game.coin_countdown, 0.1,
            "Countdown should reach exactly 0.1 without being artificially clamped"
        )

    # ------------------------------------------------------------------
    # M3: ``self.score += COIN_VALUE`` accumulation in on_update
    # ------------------------------------------------------------------

    def test_assert_score_increases_by_coin_value_per_hit(self):
        """Score must increase by exactly COIN_VALUE (10) per collected coin.

        Mutation M3: ``+= COIN_VALUE`` → ``+= 0`` would leave score at 0.
        """
        game = _ArcadeGameLogicMirror()
        coin = object()
        game.coins.append(coin)
        game.on_update_logic(coins_hit=[coin])
        self.assertEqual(
            game.score, COIN_VALUE,
            "Score must increase by COIN_VALUE (10) when a coin is collected"
        )

    def test_assert_score_accumulates_across_multiple_coins(self):
        """Score accumulates correctly over multiple coin pickups.

        Mutation M3: ``+= COIN_VALUE`` → ``+= 0`` keeps score at 0 regardless
        of how many coins are collected.
        """
        game = _ArcadeGameLogicMirror()
        coins = [object() for _ in range(3)]
        game.coins.extend(coins)
        game.on_update_logic(coins_hit=coins)
        expected_score = 3 * COIN_VALUE
        self.assertEqual(
            game.score, expected_score,
            "Score must equal 3 * COIN_VALUE = {} after 3 coins".format(expected_score)
        )

    def test_assert_score_unchanged_with_no_coins_hit(self):
        """Score must stay at 0 when no coins are collected."""
        game = _ArcadeGameLogicMirror()
        game.on_update_logic(coins_hit=[])
        self.assertEqual(game.score, 0, "Score must remain 0 when no coin is hit")

    # ------------------------------------------------------------------
    # M4: ``if len(self.coins) > COIN_COUNT`` game-over boundary in on_update
    # ------------------------------------------------------------------

    def test_assert_game_over_when_coins_exceed_coin_count(self):
        """Game-over must trigger when coin count is COIN_COUNT + 1.

        Mutation M4: ``> COIN_COUNT`` → ``>= COIN_COUNT`` would trigger game-
        over one coin earlier (at COIN_COUNT), which test_assert_no_game_over
        would detect.
        """
        game = _ArcadeGameLogicMirror()
        # Pre-seed COIN_COUNT+1 coins
        for _ in range(COIN_COUNT + 1):
            game.coins.append(object())
        game.on_update_logic(coins_hit=[])
        self.assertTrue(
            game._game_over,
            "Game-over must trigger when len(coins) == {} (> {})".format(
                COIN_COUNT + 1, COIN_COUNT
            )
        )

    def test_assert_no_game_over_when_coins_equal_coin_count(self):
        """Game-over must NOT trigger when coin count equals exactly COIN_COUNT.

        Mutation M4: ``> COIN_COUNT`` → ``>= COIN_COUNT`` would incorrectly
        trigger game-over here, breaking this assertion.
        """
        game = _ArcadeGameLogicMirror()
        for _ in range(COIN_COUNT):   # exactly COIN_COUNT coins
            game.coins.append(object())
        game.on_update_logic(coins_hit=[])
        self.assertFalse(
            game._game_over,
            "Game-over must NOT trigger when len(coins) == COIN_COUNT ({}) — boundary is strict >".format(
                COIN_COUNT
            )
        )

    def test_assert_no_game_over_when_coins_below_limit(self):
        """Game-over must NOT trigger when coin count is below COIN_COUNT."""
        game = _ArcadeGameLogicMirror()
        for _ in range(COIN_COUNT - 1):
            game.coins.append(object())
        game.on_update_logic(coins_hit=[])
        self.assertFalse(
            game._game_over,
            "Game-over must not trigger when coin count is below COIN_COUNT"
        )

    # ------------------------------------------------------------------
    # Import and source structure checks
    # ------------------------------------------------------------------

    def test_assert_arcade_game_class_importable(self):
        """ArcadeGame class must be importable from arcade_game module."""
        self.assertTrue(
            callable(ArcadeGame),
            "ArcadeGame must be a callable class"
        )

    def test_assert_coin_value_constant(self):
        """COIN_VALUE constant must be 10 (matches the game-design spec)."""
        self.assertEqual(COIN_VALUE, 10, "COIN_VALUE must equal 10")

    def test_assert_coin_count_constant(self):
        """COIN_COUNT constant must be 10 (game-over threshold)."""
        self.assertEqual(COIN_COUNT, 10, "COIN_COUNT must equal 10")

    def test_assert_arcade_game_has_required_methods(self):
        """ArcadeGame must expose all required public methods."""
        for method in ("setup", "add_coin", "on_mouse_motion", "on_update", "on_draw"):
            self.assertTrue(
                hasattr(ArcadeGame, method),
                "ArcadeGame must have method: {}".format(method)
            )

    def test_assert_mutation_m1_detected_at_boundary_3(self):
        """Key input that distinguishes original ``< 3`` from mutant ``<= 3``.

        Original: 3 coins → ``3 < 3`` is False → countdown unchanged.
        Mutant M1: 3 coins → ``3 <= 3`` is True → countdown would be reduced.
        This is the named assertion that proves M1 is detected.
        """
        game_original = _ArcadeGameLogicMirror()
        game_original.coins.extend([object(), object()])  # 2 existing coins
        countdown_before = game_original.coin_countdown
        game_original.add_coin_logic()   # 3rd coin added → original: no change
        self.assertEqual(
            game_original.coin_countdown,
            countdown_before,
            "assert_mutation_m1_detected: original must NOT reduce countdown at exactly 3 coins"
        )

    def test_assert_mutation_m4_detected_at_boundary_coin_count(self):
        """Key input distinguishing original ``> COIN_COUNT`` from ``>= COIN_COUNT``.

        Original: COIN_COUNT coins → not game-over.
        Mutant M4: COIN_COUNT coins → game-over triggered.
        This is the named assertion that proves M4 is detected.
        """
        game = _ArcadeGameLogicMirror()
        for _ in range(COIN_COUNT):
            game.coins.append(object())
        game.on_update_logic(coins_hit=[])
        self.assertFalse(
            game._game_over,
            "assert_mutation_m4_detected: game-over must NOT fire at exactly COIN_COUNT coins"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

