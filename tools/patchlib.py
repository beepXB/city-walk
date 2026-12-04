"""Хелперы для патчей из patches/.

Зачем: правка 7-МБ файла поиском и заменой молча промахивается, если якорная
строка изменилась. Здесь промах — исключение, а не «сделано».

Использование в патче:

    from patchlib import sub_once, sub_all

    def apply(html):
        html = sub_once(html, "const GRID = 5;", "const GRID = 10;", "шаг сетки")
        return html
"""


class PatchError(Exception):
    """Патч не смог примениться. Сборка останавливается."""


def _check_anchor(html, old, label):
    n = html.count(old)
    if n == 0:
        raise PatchError(
            f"якорь не найден: {label or old[:70]!r}\n"
            f"  — строка изменилась в базе или в предыдущем патче"
        )
    return n


def sub_once(html, old, new, label=""):
    """Заменить ровно одно вхождение. Ноль или больше одного — ошибка."""
    n = _check_anchor(html, old, label)
    if n > 1:
        raise PatchError(
            f"якорь встречается {n} раз, нужен unique-контекст: {label or old[:70]!r}"
        )
    return html.replace(old, new, 1)


def sub_all(html, old, new, label="", expect=None):
    """Заменить все вхождения. expect — сколько их ожидается (страховка от 0)."""
    n = _check_anchor(html, old, label)
    if expect is not None and n != expect:
        raise PatchError(
            f"ожидалось {expect} вхождений, найдено {n}: {label or old[:70]!r}"
        )
    return html.replace(old, new)


def count(html, needle):
    """Сколько раз строка встречается в файле."""
    return html.count(needle)
