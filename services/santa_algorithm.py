"""
Secret Santa algoritmi — Derangement (to'liq tartibsiz almashtiruv)

Shartlar:
  1. Hech kim o'ziga o'zi sovg'a bermasin  (i != sigma[i])
  2. Hech qanday juftlik bo'lmasin          (A->B bo'lsa B->A bo'lmasin)
  3. Natija bitta uzluksiz zanjir bo'lsin   (A->B->C->...->A)

Yondashuv: Fisher-Yates shuffle + to'liq siklni tekshirish.
Agar shartlar bajarilmasa, qayta urinish (max_attempts marta).
"""

import random
from typing import TypeVar

T = TypeVar("T")


def _is_single_cycle(perm: list[int]) -> bool:
    """Permutatsiya bitta to'liq sikl ekanligini tekshiradi."""
    n = len(perm)
    visited = [False] * n
    current = 0
    count = 0

    while not visited[current]:
        visited[current] = True
        current = perm[current]
        count += 1

    return count == n


def _has_two_cycles(perm: list[int]) -> bool:
    """A->B va B->A juftliklarini tekshiradi."""
    for i, j in enumerate(perm):
        if perm[j] == i:
            return True
    return False


def generate_derangement(participants: list[T], max_attempts: int = 10_000) -> list[tuple[T, T]]:
    """
    Ishtirokchilar ro'yxatidan derangement hosil qiladi.

    Args:
        participants: Istalgan tipda elementlar ro'yxati (n >= 3 bo'lishi shart)
        max_attempts: Muvaffaqiyatli natija topishgacha maksimal urinishlar soni

    Returns:
        [(sovg'a beruvchi, sovg'a oluvchi), ...] ko'rinishida juftliklar ro'yxati

    Raises:
        ValueError: n < 3 bo'lganda yoki max_attempts dan oshganda
    """
    n = len(participants)
    if n < 3:
        raise ValueError(
            "Secret Santa uchun kamida 3 ta ishtirokchi kerak! "
            f"Hozir {n} ta ishtirokchi bor."
        )

    indices = list(range(n))

    for attempt in range(1, max_attempts + 1):
        shuffled = indices[:]
        random.shuffle(shuffled)

        # Shart 1: hech kim o'ziga o'zi sovg'a bermaydi
        has_fixed_point = any(shuffled[i] == i for i in indices)
        if has_fixed_point:
            continue

        # Shart 2: juftlik yo'q
        if _has_two_cycles(shuffled):
            continue

        # Shart 3: bitta to'liq zanjir
        if not _is_single_cycle(shuffled):
            continue

        # Barcha shartlar bajarildi
        return [(participants[i], participants[shuffled[i]]) for i in indices]

    raise ValueError(
        f"{max_attempts} ta urinishdan keyin ham mos derangement topilmadi. "
        "Ishtirokchilar ro'yxatini tekshiring."
    )
