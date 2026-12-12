"""Unit tests cho Bonus B1 (StickyRouter trong src/lab/canary.py)."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, low: int, high: int, start: int = 0) -> str:
    """Tìm session_id có bucket nằm trong [low, high)."""
    i = start
    while True:
        sid = f"ticket-{i}"
        if low <= router.bucket(sid) < high:
            return sid
        i += 1


def test_sticky_session_does_not_flip_when_canary_percent_increases():
    """Ticket mở ở mức 5% (stable) không bị nhảy sang canary khi nâng tỉ lệ lên 25% hoặc 50%.

    Test này sẽ FAIL nếu assign() đánh giá lại bucket(session_id) < canary_percent ở mỗi lượt.
    """
    router = StickyRouter(salt="logix")
    sid = _find_session_in_range(router, 5, 25)

    router.set_percent(5)
    assert router.assign(sid) == "stable"

    # Tăng tỉ lệ canary vượt qua bucket của sid
    router.set_percent(25)
    assert router.assign(sid) == "stable"

    router.set_percent(50)
    assert router.assign(sid) == "stable"


def test_sticky_canary_session_stays_canary_when_percent_drops():
    """Ticket đang ở cohort canary không bị đá sang stable khi hạ tỉ lệ canary."""
    router = StickyRouter(salt="logix")
    sid = _find_session_in_range(router, 0, 5)

    router.set_percent(5)
    assert router.assign(sid) == "canary"

    router.set_percent(0)
    assert router.assign(sid) == "canary"


def test_abort_blocks_new_canary_and_returns_sorted_drain_list():
    """Khi abort(): dừng nhận canary mới, trả danh sách session canary tăng dần, giữ nguyên session đang mở."""
    router = StickyRouter(salt="logix")
    router.set_percent(50)

    canary_sids = []
    stable_sids = []
    for i in range(40):
        sid = f"sess-{i:02d}"
        cohort = router.assign(sid)
        if cohort == "canary":
            canary_sids.append(sid)
        else:
            stable_sids.append(sid)

    assert canary_sids and stable_sids
    to_drain = router.abort()

    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted(canary_sids)

    # Session đang mở ở canary vẫn giữ cohort cũ cho tới khi đóng
    for sid in canary_sids:
        assert router.assign(sid) == "canary"

    # Session mới (kể cả có bucket nhỏ nhất và sau khi set_percent lại) đều phải vào stable
    new_low_bucket = _find_session_in_range(router, 0, 5, start=1000)
    router.set_percent(100)
    assert router.assign(new_low_bucket) == "stable"


def test_end_session_releases_sticky_assignment():
    """Sau khi end_session(), mở lại cùng session_id sẽ được phân cohort theo tỉ lệ mới."""
    router = StickyRouter(salt="logix")
    sid = _find_session_in_range(router, 5, 25)

    router.set_percent(5)
    assert router.assign(sid) == "stable"

    router.end_session(sid)
    router.set_percent(25)
    assert router.assign(sid) == "canary"
