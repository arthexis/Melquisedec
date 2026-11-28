"""Psalm reference metadata, not scripture text.

Adapted from Copenhagen Alliance Versification Working Group, eng.json,
519af776ab65d89a51e37f750779250f940459ef, CC BY-SA 4.0.
This data module is distributed under CC BY-SA 4.0.
https://creativecommons.org/licenses/by-sa/4.0/
See docs/dhh-versification.md.
"""

# Complete English-scheme chapter lengths (1-indexed chapters, tuple index 0).
PSALM_LAST = (
    6, 12, 8, 8, 12, 10, 17, 9, 20, 18, 7, 8, 6, 7, 5, 11, 15, 50, 14, 9,
    13, 31, 6, 10, 22, 12, 14, 9, 11, 12, 24, 11, 22, 22, 28, 12, 40, 22, 13, 17,
    13, 11, 5, 26, 17, 11, 9, 14, 20, 23, 19, 9, 6, 7, 23, 13, 11, 11, 17, 12,
    8, 12, 11, 10, 13, 20, 7, 35, 36, 5, 24, 20, 28, 23, 10, 12, 20, 72, 13, 19,
    16, 8, 18, 12, 13, 17, 7, 18, 52, 17, 16, 15, 5, 23, 11, 13, 12, 9, 9, 5,
    8, 28, 22, 35, 45, 48, 43, 13, 31, 7, 10, 10, 9, 8, 18, 19, 2, 29, 176, 7,
    8, 9, 4, 8, 5, 6, 5, 6, 8, 8, 3, 18, 3, 3, 21, 26, 9, 8, 24, 13,
    10, 7, 12, 15, 21, 10, 20, 14, 9, 6,
)
# Explicit nonzero superscription mappings from the complete standard table.
_ONE = frozenset((
    3, 4, 5, 6, 7, 8, 9, 12, 13, 18, 19, 20, 21, 22, 30, 31, 34, 36,
    38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 53, 55, 56, 57, 58, 59,
    61, 62, 63, 64, 65, 67, 68, 69, 70, 75, 76, 77, 80, 81, 83, 84, 85,
    88, 89, 92, 102, 108, 140, 142,
))
_TWO = frozenset((51, 52, 54, 60))
PSALM_OFFSETS = {
    chapter: -2 if chapter in _TWO else -1 if chapter in _ONE else 0
    for chapter in range(1, len(PSALM_LAST) + 1)
}
