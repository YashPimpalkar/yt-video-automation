from ytgen.stages.upload import UploadPlan, plan_upload


def test_review_mode_uploads_private_to_youtube() -> None:
    assert plan_upload(youtube=True, drive=True, mode="review", drive_backup="fallback") == UploadPlan(
        youtube_privacy="private", drive_copy=False
    )


def test_auto_mode_public_and_always_backup() -> None:
    assert plan_upload(youtube=True, drive=True, mode="auto", drive_backup="always") == UploadPlan(
        youtube_privacy="public", drive_copy=True
    )


def test_no_youtube_goes_to_drive() -> None:
    assert plan_upload(youtube=False, drive=True, mode="auto", drive_backup="fallback") == UploadPlan(
        youtube_privacy=None, drive_copy=True
    )


def test_nothing_configured() -> None:
    assert plan_upload(youtube=False, drive=False, mode="review", drive_backup="fallback") == UploadPlan(
        youtube_privacy=None, drive_copy=False
    )
