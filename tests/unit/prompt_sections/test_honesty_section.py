"""Image-delivery guidance lives canonically in ``knowledge_boundary``.

After I-37 Phase A, the duplicated ``honesty_discipline`` chat section was
retired so image-delivery and AIRP narration rules are stated once via
``shared/role_boundary.txt`` (matching proactive / feed / schedule).
"""

from __future__ import annotations

import pytest

from kokoro_link.infrastructure.prompt.sections.identity import SECTIONS
from kokoro_link.infrastructure.prompt.sections.order import SECTION_ORDER

HONESTY_MARK = "圖片交付界線只適用於透過產品傳給玩家的真實圖片附件"
NO_BROWSING_MARK = "這個環境沒有給你上網的能力"


def _knowledge_boundary_text() -> str:
    entry = next(s for s in SECTIONS if s.name == "knowledge_boundary")
    return "\n".join(entry.render(None))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "names", [None, (), ("web_search",), ("generate_image", "web_fetch")],
)
def test_the_baseline_discipline_renders_unconditionally_in_knowledge_boundary(
    names: tuple[str, ...] | None,
) -> None:
    del names  # knowledge_boundary is unconditional across all capability sets
    assert HONESTY_MARK in _knowledge_boundary_text()


def test_real_image_delivery_requires_a_usable_image_attachment() -> None:
    body = _knowledge_boundary_text()
    assert "這則訊息須有可交付的圖片附件" in body
    assert "工具成功但沒有圖片，或只有非圖片附件，都不算" in body
    assert "沒有圖片時可自然說稍後再傳" in body


def test_the_baseline_keeps_airp_device_actions_inside_the_shared_fiction() -> None:
    body = _knowledge_boundary_text()
    assert "登入虛構遊戲" in body
    assert "按答錄機" in body
    assert "虛構照片、遊戲內照片" in body
    assert "未來傳圖的承諾" in body
    assert "也可直接敘述" in body
    assert "看影片、聊新聞、瀏覽網頁不需要工具證據" in body


def test_the_section_has_no_browsing_disclaimer_or_broad_completion_rule() -> None:
    body = _knowledge_boundary_text()
    assert NO_BROWSING_MARK not in body
    assert "你打不開網頁" not in body
    assert "我沒辦法自己去查" not in body
    assert "我查到了" not in body
    assert "才算真的發生過" not in body


def test_honesty_discipline_is_retired_and_knowledge_boundary_is_in_prefix() -> None:
    order = list(SECTION_ORDER)
    assert "honesty_discipline" not in order
    assert order.index("knowledge_boundary") < order.index("presence_frame")
