import pytest
from room_spec import RoomSpec


# ── 正常系 ────────────────────────────────────────────────────────────────────

class TestDefaults:
    def test_required_fields(self):
        spec = RoomSpec(name='ldk', floors=1, min_w_m=3.0, min_h_m=3.0)
        assert spec.name == 'ldk'
        assert spec.floors == 1
        assert spec.min_w_m == 3.0
        assert spec.min_h_m == 3.0

    def test_defaults(self):
        spec = RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0)
        assert spec.min_area_m2 == 0.0
        assert spec.max_area_m2 is None
        assert spec.max_w_m is None
        assert spec.max_h_m is None
        assert spec.max_aspect == 2.0
        assert spec.count == 1
        assert spec.count_min == 1
        assert spec.count_max == 1

    def test_count_int(self):
        spec = RoomSpec(name='toilet', floors=[1, 2], min_w_m=0.8, min_h_m=1.0, count=2)
        assert spec.count == 2
        assert spec.count_min == 2
        assert spec.count_max == 2

    def test_count_tuple(self):
        spec = RoomSpec(name='bedroom', floors=2, min_w_m=2.7, min_h_m=2.7, count=(1, 3))
        assert spec.count == (1, 3)
        assert spec.count_min == 1
        assert spec.count_max == 3

    def test_count_tuple_zero_min(self):
        spec = RoomSpec(name='toilet', floors=1, min_w_m=0.8, min_h_m=1.0, count=(0, 1))
        assert spec.count_min == 0
        assert spec.count_max == 1


class TestFloorList:
    def test_int_floors_returns_single_element_list(self):
        spec = RoomSpec(name='ldk', floors=1, min_w_m=3.0, min_h_m=3.0)
        assert spec.floor_list == [1]

    def test_list_floors_returns_same_list(self):
        spec = RoomSpec(name='toilet', floors=[1, 2], min_w_m=0.8, min_h_m=1.0)
        assert spec.floor_list == [1, 2]

    def test_floor_list_does_not_mutate_original(self):
        original = [1, 2]
        spec = RoomSpec(name='toilet', floors=original, min_w_m=0.8, min_h_m=1.0)
        spec.floor_list.append(3)
        assert spec.floor_list == [1, 2]


class TestIsOptional:
    def test_fixed_int_count_is_not_optional(self):
        spec = RoomSpec(name='ldk', floors=1, min_w_m=3.0, min_h_m=3.0, count=1)
        assert spec.is_optional is False

    def test_fixed_tuple_count_is_not_optional(self):
        spec = RoomSpec(name='ldk', floors=1, min_w_m=3.0, min_h_m=3.0, count=(2, 2))
        assert spec.is_optional is False

    def test_variable_count_tuple_is_optional(self):
        spec = RoomSpec(name='bedroom', floors=2, min_w_m=2.7, min_h_m=2.7, count=(1, 3))
        assert spec.is_optional is True

    def test_count_min_zero_is_optional(self):
        spec = RoomSpec(name='toilet', floors=1, min_w_m=0.8, min_h_m=1.0, count=(0, 1))
        assert spec.is_optional is True


# ── バリデーション ─────────────────────────────────────────────────────────────

class TestValidation:
    def test_count_int_zero_raises(self):
        with pytest.raises(ValueError, match="count"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0, count=0)

    def test_count_tuple_min_negative_raises(self):
        with pytest.raises(ValueError, match="count min"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0, count=(-1, 2))

    def test_count_tuple_max_zero_raises(self):
        with pytest.raises(ValueError, match="count max"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0, count=(0, 0))

    def test_count_tuple_min_exceeds_max_raises(self):
        with pytest.raises(ValueError, match="count min"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0, count=(3, 2))

    def test_min_w_m_zero_raises(self):
        with pytest.raises(ValueError, match="min_w_m"):
            RoomSpec(name='x', floors=1, min_w_m=0.0, min_h_m=1.0)

    def test_min_h_m_negative_raises(self):
        with pytest.raises(ValueError, match="min_h_m"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=-0.5)

    def test_max_aspect_zero_raises(self):
        with pytest.raises(ValueError, match="max_aspect"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0, max_aspect=0.0)

    def test_max_w_m_less_than_min_raises(self):
        with pytest.raises(ValueError, match="max_w_m"):
            RoomSpec(name='x', floors=1, min_w_m=2.0, min_h_m=1.0, max_w_m=1.0)

    def test_max_h_m_less_than_min_raises(self):
        with pytest.raises(ValueError, match="max_h_m"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=2.0, max_h_m=1.0)

    def test_max_area_less_than_min_raises(self):
        with pytest.raises(ValueError, match="max_area_m2"):
            RoomSpec(name='x', floors=1, min_w_m=1.0, min_h_m=1.0,
                     min_area_m2=10.0, max_area_m2=5.0)

    def test_max_equals_min_is_valid(self):
        # 上限 == 下限は valid（固定寸法を表す）
        spec = RoomSpec(name='bath', floors=1, min_w_m=1.6, min_h_m=1.6,
                        max_w_m=1.6, max_h_m=1.6)
        assert spec.max_w_m == 1.6
