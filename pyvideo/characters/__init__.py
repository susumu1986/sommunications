"""登録済みキャラクター。新しいキャラはここに追加する。"""
from .renren import Renren
from .aiai import Aiai
from .lala import Lala
from .kokoron import Kokoron
from .shumu import Shumu

REGISTRY = {
    "renren": Renren,   # 柴犬れんれんくん（characters/RENREN.md）
    "aiai": Aiai,       # 白うさぎ あいあいちゃん（characters/AIAI.md）
    "lala": Lala,       # 小悪魔うさぎ ララちゃん（characters/LALA.md）
    "kokoron": Kokoron,  # 癒しペンギン こころんくん（characters/KOKORON.md）
    "shumu": Shumu,      # 人間の男の子 しゅむくん（characters/SHUMU.md）
}


def make_character(ch, ground_height):
    if ch.kind not in REGISTRY:
        raise KeyError(f"未登録のキャラ: {ch.kind}（登録済み: mochi, {', '.join(REGISTRY)}）")
    return REGISTRY[ch.kind](ch, ground_height)
