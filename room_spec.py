from dataclasses import dataclass
from typing import Optional, Union


@dataclass(kw_only=True)
class RoomSpec:
    """部屋条件の統一データクラス。

    Attributes:
        name:        部屋の識別名（例: 'ldk', 'bedroom'）
        floors:      配置する階。int なら単一階、list なら全列挙階に配置
        min_w_m:     幅の最小値 (m)
        min_h_m:     奥行きの最小値 (m)
        min_area_m2: 面積の最小値 (m²)。0.0 = 制約なし
        max_area_m2: 面積の最大値 (m²)。None = 無制限
        max_w_m:     幅の最大値 (m)。None = 無制限
        max_h_m:     奥行きの最大値 (m)。None = 無制限
        max_aspect:  長辺 / 短辺の最大比（例: 2.0 で 2:1 まで許容）
        count:       配置個数。int なら固定個数、(min, max) タプルなら範囲指定
    """
    name:        str
    floors:      Union[int, list[int]]
    min_w_m:     float
    min_h_m:     float
    min_area_m2: float = 0.0
    max_area_m2: Optional[float] = None
    max_w_m:     Optional[float] = None
    max_h_m:     Optional[float] = None
    max_aspect:  float = 2.0
    count:       Union[int, tuple[int, int]] = 1

    def __post_init__(self):
        if isinstance(self.count, int):
            if self.count < 1:
                raise ValueError(f"count must be >= 1, got {self.count}")
        else:
            lo, hi = self.count
            if lo < 0:
                raise ValueError(f"count min must be >= 0, got {lo}")
            if hi < 1:
                raise ValueError(f"count max must be >= 1, got {hi}")
            if lo > hi:
                raise ValueError(f"count min ({lo}) must be <= count max ({hi})")
        if self.min_w_m <= 0:
            raise ValueError(f"min_w_m must be > 0, got {self.min_w_m}")
        if self.min_h_m <= 0:
            raise ValueError(f"min_h_m must be > 0, got {self.min_h_m}")
        if self.max_aspect <= 0:
            raise ValueError(f"max_aspect must be > 0, got {self.max_aspect}")
        if self.max_w_m is not None and self.max_w_m < self.min_w_m:
            raise ValueError(
                f"max_w_m ({self.max_w_m}) must be >= min_w_m ({self.min_w_m})"
            )
        if self.max_h_m is not None and self.max_h_m < self.min_h_m:
            raise ValueError(
                f"max_h_m ({self.max_h_m}) must be >= min_h_m ({self.min_h_m})"
            )
        if self.max_area_m2 is not None and self.max_area_m2 < self.min_area_m2:
            raise ValueError(
                f"max_area_m2 ({self.max_area_m2}) must be >= min_area_m2 ({self.min_area_m2})"
            )

    @property
    def count_min(self) -> int:
        return self.count if isinstance(self.count, int) else self.count[0]

    @property
    def count_max(self) -> int:
        return self.count if isinstance(self.count, int) else self.count[1]

    @property
    def floor_list(self) -> list[int]:
        """floors を常にリストとして返す。"""
        return [self.floors] if isinstance(self.floors, int) else list(self.floors)

    @property
    def is_optional(self) -> bool:
        """配置個数が変動する（オプション扱い）かどうか。"""
        return self.count_min < self.count_max or self.count_min == 0
