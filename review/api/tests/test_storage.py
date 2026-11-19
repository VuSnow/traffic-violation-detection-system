import io

import pytest

from tvd_review.storage import EmptyUpload, Storage, TooLarge, safe_name


def test_save_copies_the_upload_and_returns_its_size(tmp_path):
    storage = Storage(tmp_path)
    assert storage.save(io.BytesIO(b"x" * 3000), "segments/1/a.mp4", max_bytes=4000) == 3000
    assert (tmp_path / "segments/1/a.mp4").read_bytes() == b"x" * 3000


def test_an_upload_over_the_limit_leaves_nothing(tmp_path):
    with pytest.raises(TooLarge):
        Storage(tmp_path).save(io.BytesIO(b"x" * 5000), "segments/1/a.mp4", max_bytes=4000)
    assert not (tmp_path / "segments/1/a.mp4").exists()


def test_an_empty_upload_is_refused(tmp_path):
    with pytest.raises(EmptyUpload):
        Storage(tmp_path).save(io.BytesIO(b""), "segments/1/a.mp4", max_bytes=4000)
    assert not (tmp_path / "segments/1/a.mp4").exists()


@pytest.mark.parametrize(
    "given, kept",
    [("../../etc/passwd", "passwd"), ("C:\\videos\\cam 1.mp4", "cam_1.mp4"), ("Đường 1.mp4", "___ng_1.mp4"), ("..", "video.mp4")],
)
def test_a_file_name_stays_in_its_folder(given, kept):
    assert safe_name(given) == kept


def test_a_segment_video_is_kept_in_its_segment_folder():
    assert Storage.segment_video(7, "../x.mp4") == "segments/7/x.mp4"
    assert Storage.case_file(3, "clip.mp4") == "cases/3/clip.mp4"
