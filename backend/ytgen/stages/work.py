"""Stage implementations. Each takes the job and returns None (advance) or a final status; `Halt` stops the
pipeline without advancing. Every per-scene result is stored and committed as soon as it exists."""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ytgen.core.config import BACKEND_DIR, Settings
from ytgen.core.errors import ContentFlagged, ProviderError, QuotaExhausted, UploadFailed
from ytgen.core.models import FORMAT_SPECS, MAX_CAST, JobStatus, Pin, Script, Word
from ytgen.db.repositories import quota as quota_repo
from ytgen.db.tables import Job
from ytgen.media.ass import build_ass
from ytgen.media.ffmpeg import SceneInput
from ytgen.media.runner import SCENE_PAD
from ytgen.prompts import script_prompt
from ytgen.services.context import Context
from ytgen.services.pinning import choose, first_success
from ytgen.services.quota import next_reset
from ytgen.stages.upload import plan_upload

# Story pictures: one art style for the reference pictures and every scene, so they look like one film.
STORY_STYLE = "3D animated movie style, soft warm cinematic lighting, rich colours, expressive characters"
REF_SIZE = 512  # klein reference images must be under 512x512
SCENE_SIZE = (1024, 512)  # 2 output tiles (~half the neurons of 1024x576); cropped to 16:9 in the clip


class Halt(Exception):
    """Control flow: stop the pipeline with a status, without advancing the stage."""

    def __init__(self, status: JobStatus, error: str | None = None) -> None:
        super().__init__(status)
        self.status = status
        self.error = error


@dataclass
class Run:
    """One stage invocation."""

    job: Job
    ctx: Context
    settings: Settings
    session: Session
    workdir: Path

    def key(self, name: str) -> str:
        return f"jobs/{self.job.id}/{name}"

    def local(self, name: str) -> Path:
        """Path of a stored work file, downloaded from storage when this machine doesn't have it."""
        path = self.workdir / name
        if not path.exists() and not self.ctx.storage.get(self.key(name), path):
            raise FileNotFoundError(f"missing work file {name}")
        return path

    def save(self, name: str, path: Path) -> str:
        self.ctx.storage.put(self.key(name), path)
        return self.key(name)

    def pin(self, role: str, refs: list[Any]) -> Pin:
        pinned = dict(self.job.pinned or {})
        blocked = quota_repo.blocked_keys(self.session, self.ctx.clock())
        pin = choose(role, refs, pinned, blocked, lambda name: self.ctx.providers.configured(role, name))
        if pinned != self.job.pinned:
            self.job.pinned = pinned
            self.session.commit()
        return pin

    def artifacts(self, section: str) -> dict[str, Any]:
        return dict((self.job.artifacts or {}).get(section, {}))

    def record(self, section: str, key: str, value: Any) -> None:
        arts = dict(self.job.artifacts or {})
        arts[section] = dict(arts.get(section, {})) | {key: value}
        self.job.artifacts = arts
        self.session.commit()

    @property
    def script(self) -> Script:
        return Script.model_validate(self.job.script)


def stage_script(r: Run) -> None:
    if r.job.script:
        return
    prompt = script_prompt(r.job.topic, r.job.format, r.settings.language)
    pinned = dict(r.job.pinned or {})
    blocked = quota_repo.blocked_keys(r.session, r.ctx.clock())
    try:
        script, hits = first_success(
            "llm",
            r.settings.llm_refs,
            pinned,
            blocked,
            lambda n: r.ctx.providers.configured("llm", n),
            lambda pin: r.ctx.providers.get("llm", pin).generate_json(prompt, Script),
        )
    finally:
        r.job.pinned = pinned
    for key, err in hits:
        quota_repo.block(r.session, key, next_reset(err.api, r.ctx.clock(), err.retry_after))
    r.job.script = script.model_dump()
    r.session.commit()


def stage_voice(r: Run) -> None:
    pin = r.pin("tts", r.settings.tts_refs)
    tts = r.ctx.providers.get("tts", pin)
    done, script = r.artifacts("voice"), r.script
    texts = {str(i): scene.narration for i, scene in enumerate(script.scenes)}
    if _has_trailer(r):  # the hook is spoken over the trailer, before the first scene
        texts = {"hook": script.hook} | texts
    # Sequential on purpose: free TTS tiers allow few requests per minute, and a quota stop must not leave
    # scenes half-finished in parallel.
    for name, text in texts.items():
        if name in done:
            continue
        path = r.workdir / f"voice_{name}.wav"
        duration = tts.synthesize(text, path)
        r.record("voice", name, {"key": r.save(f"voice_{name}.wav", path), "duration": duration})
    parts = [r.local(f"voice_{name}.wav") for name in texts]
    narration = r.workdir / "narration.wav"
    r.ctx.media.concat_audio(parts, narration)
    r.record("files", "narration", r.save("narration.wav", narration))


def _has_trailer(r: Run) -> bool:
    script = r.script
    return r.job.format == "story" and bool(script.trailer and script.hook.strip())


def stage_footage(r: Run) -> None:
    spec = FORMAT_SPECS[r.job.format]
    voice, done = r.artifacts("voice"), r.artifacts("footage")
    used = {str(v["id"]) for v in done.values()}
    story = r.job.format == "story" and (r.ctx.providers.image or r.ctx.providers.ref_image) is not None
    refs = _story_refs(r) if story else {}
    todo: list[tuple[int, Any, float]] = []  # (scene, clip choice or None = AI image, seconds needed)
    for i, scene in enumerate(r.script.scenes):  # pick sequentially so clips stay unique
        if str(i) in done:
            continue
        need = float(voice[str(i)]["duration"]) + SCENE_PAD
        if story:  # every story scene is drawn, so the same characters appear throughout
            todo.append((i, None, need))
            continue
        choice = _stock_clip(r, scene.search_query, spec.orientation, need, used)
        if choice is not None:
            used.add(choice.id)
        todo.append((i, choice, need))

    def fetch(item: tuple[int, Any, float]) -> tuple[int, str, Path]:
        return _scene_clip(r, item, frozenset(used), refs)

    with ThreadPoolExecutor(max_workers=r.settings.download_concurrency) as pool:
        for i, clip_id, path in pool.map(fetch, todo):
            r.record("footage", str(i), {"id": clip_id, "key": r.save(f"clip_{i}.mp4", path)})


def _story_refs(r: Run) -> dict[str, Path]:
    """Reference pictures of the setting and each cast member, drawn once per video and stored, so retries and
    later runs reuse them. One that can't be drawn is left out (its scenes still get the others)."""
    service, script, done = r.ctx.providers.ref_image, r.script, r.artifacts("refs")
    if service is None:
        return {}
    pose = "Standing, front view, plain light grey background."
    wanted = [(c.name, f"Full-body character reference of {c.name}: {c.look}. {pose}") for c in script.cast]
    if script.setting:
        wanted.insert(0, ("setting", f"{script.setting} Wide view of the place, no people."))
    refs: dict[str, Path] = {}
    for name, prompt in wanted:
        file = "ref_" + "".join(ch if ch.isalnum() else "_" for ch in name) + ".png"
        if name not in done:
            path = r.workdir / file
            try:
                service.generate(f"{prompt} {STORY_STYLE}", [], path, width=REF_SIZE, height=REF_SIZE)
            except (ProviderError, QuotaExhausted):
                continue
            r.record("refs", name, r.save(file, path))
        refs[name] = r.local(file)
    return refs


def _ref_scene(r: Run, i: int, refs: dict[str, Path], out: Path) -> None:
    """Scene i drawn from the setting and the cast members in it; a flagged picture is tried once more with
    another seed (klein's safety filter is hit-and-miss), then ContentFlagged is raised."""
    scene = r.script.scenes[i]
    names = [n for n in ["setting", *scene.cast[:MAX_CAST]] if n in refs]
    images = " ".join(f"image {k} is {'the place' if n == 'setting' else n}." for k, n in enumerate(names))
    prompt = (
        f"{images} Story scene: {scene.search_query}. {scene.narration[:300]} Keep every face, hair, "
        f"clothes and the place exactly as in the reference images. Cinematic widescreen frame. {STORY_STYLE}"
    )
    paths = [refs[n] for n in names]
    width, height = SCENE_SIZE
    try:
        r.ctx.providers.ref_image.generate(prompt, paths, out, width=width, height=height)
    except ContentFlagged:
        r.ctx.providers.ref_image.generate(prompt, paths, out, width=width, height=height, seed=i + 1)


def _ai_image(r: Run, i: int, refs: dict[str, Path], out: Path) -> bool:
    """Draw scene i: from the reference pictures when there are any, else (or when flagged twice / klein is
    down) from text alone. True when drawn from references (2:1, so the clip crops instead of blurring)."""
    if refs:
        try:
            _ref_scene(r, i, refs, out)
            return True
        except (ProviderError, QuotaExhausted):
            pass
    if r.ctx.providers.image is None:
        raise ProviderError("image", "no text-to-image service")
    r.ctx.providers.image.generate(_image_prompt(r, i), FORMAT_SPECS[r.job.format].orientation, out)
    return False


def _scene_clip(
    r: Run, item: tuple[int, Any, float], used: frozenset[str], refs: dict[str, Path]
) -> tuple[int, str, Path]:
    """One scene's clip: the stock clip chosen, or an AI image as a slow-zoom clip (story: klein from the
    reference pictures, then Cloudflare/NVIDIA from text); when every image service fails, a stock clip is the
    last resort."""
    i, choice, need = item
    spec = FORMAT_SPECS[r.job.format]
    path = r.workdir / f"clip_{i}.mp4"
    if choice is None:
        image = r.workdir / f"image_{i}.jpg"
        try:
            crop = _ai_image(r, i, refs, image)
        except (ProviderError, QuotaExhausted):
            query = r.script.scenes[i].search_query
            choice = r.ctx.providers.footage.find_clip(
                query, spec.orientation, need, set(used), topic=r.job.topic
            )
            if choice is None:
                raise
        else:
            r.ctx.media.image_clip(image, path, need, spec.width, spec.height, crop=crop)
            return i, f"ai-{i}", path
    r.ctx.providers.footage.download(choice, path)
    return i, choice.id, path


def _image_prompt(r: Run, i: int) -> str:
    """A detailed prompt in the context of the video title, so AI images match the whole video, not just the
    scene's few search words."""
    scene = r.script.scenes[i]
    if r.job.format == "story":
        # Character sheet first, so a long narration can't push it out of the 900-character limit.
        return (
            f"{r.script.characters} Story scene: {scene.search_query}. {scene.narration} "
            "Keep exactly the same characters, faces, clothes and art style as every other scene. "
            f"{STORY_STYLE}, detailed, 16:9 frame."
        ).strip()[:900]
    return (
        f'A single still frame from a YouTube video titled "{r.script.title}" about {r.job.topic}. '
        f'This scene shows {scene.search_query}. The narrator says: "{scene.narration}" '
        "Show exactly that subject clearly in the centre of the frame, realistic and accurate to the facts, "
        "documentary photography style, natural colours, rich detail, shallow depth of field."
    )[:900]


def _stock_clip(r: Run, query: str, orientation: str, need: float, used: set[str]) -> Any:
    """The stock clip for a scene, or None when an AI image should be used instead (no clip, or only the
    generic "abstract background" one) and an image provider is configured."""
    has_image = r.ctx.providers.image is not None
    try:
        choice = r.ctx.providers.footage.find_clip(query, orientation, need, used, topic=r.job.topic)
    except ProviderError:
        if has_image:
            return None
        raise
    return None if has_image and choice.generic else choice


def stage_captions(r: Run) -> None:
    pin = r.pin("captions", r.settings.captions_refs)
    words: list[Word] = r.ctx.providers.get("captions", pin).transcribe(r.local("narration.wav"))
    spec = FORMAT_SPECS[r.job.format]
    subs = r.workdir / "subs.ass"
    subs.write_text(build_ass(words, spec.width, spec.height, spec.caption_words), encoding="utf-8")
    r.record("files", "subs", r.save("subs.ass", subs))


def _music(job_id: str) -> Path | None:
    tracks = sorted(
        p for p in (BACKEND_DIR / "assets/music").glob("*") if p.suffix in {".mp3", ".m4a", ".wav"}
    )
    if not tracks:
        return None
    return tracks[int(hashlib.sha1(job_id.encode(), usedforsecurity=False).hexdigest(), 16) % len(tracks)]


def _trailer_cuts(r: Run, voice: dict[str, Any]) -> list[SceneInput]:
    """Story trailer: the chosen scenes as quick cuts for exactly as long as the voiced hook (+ its pause), so
    the narration and captions stay in sync with the story that follows."""
    hook, trailer = voice.get("hook"), r.script.trailer
    if not hook or not trailer:
        return []
    each = (float(hook["duration"]) + SCENE_PAD) / len(trailer)
    return [SceneInput(r.local(f"clip_{i}.mp4"), each) for i in trailer]


def stage_render(r: Run) -> None:
    spec, voice = FORMAT_SPECS[r.job.format], r.artifacts("voice")
    scenes = _trailer_cuts(r, voice) + [
        SceneInput(r.local(f"clip_{i}.mp4"), float(voice[str(i)]["duration"]) + SCENE_PAD)
        for i in range(len(r.script.scenes))
    ]
    subs = r.local("subs.ass") if "subs" in r.artifacts("files") else None
    out, part = r.workdir / "final.mp4", r.workdir / "final.part.mp4"
    out.unlink(missing_ok=True)
    try:
        r.ctx.media.render(
            scenes=scenes,
            narration=r.local("narration.wav"),
            subtitles=subs,
            music=_music(r.job.id),
            out=part,
            width=spec.width,
            height=spec.height,
            music_volume=r.settings.music_volume,
        )
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    part.replace(out)  # only a finished render is ever named final.mp4 (later stages reuse it)
    r.record("files", "video", r.save("final.mp4", out))


def stage_thumbnail(r: Run) -> None:
    out = r.workdir / "thumb.jpg"
    r.ctx.media.thumbnail(r.local("final.mp4"), r.script.title, out)
    r.record("files", "thumbnail", r.save("thumb.jpg", out))


def _uploaders(r: Run) -> dict[str, Any]:
    """Configured uploaders limited to the job's effective UPLOAD_TARGETS (dashboard settings, overrides)."""
    wanted = set(r.settings.upload_target_list)
    return {t: u for t, u in r.ctx.providers.uploaders.items() if t in wanted}


def _drive_copy(r: Run, video: Path, thumb: Path | None) -> bool:
    uploader = _uploaders(r).get("drive")
    if uploader is None or r.job.drive_url:
        return bool(r.job.drive_url)
    try:
        r.job.drive_url = uploader.upload(video, thumb, r.script, "private", None).url
    except (UploadFailed, QuotaExhausted) as e:
        r.job.error = f"{r.job.error or ''} {e}".strip()
        return False
    r.session.commit()
    return True


def stage_upload(r: Run) -> JobStatus:
    if r.settings.require_upload_request and not r.artifacts("flags").get("upload_requested"):
        raise Halt(JobStatus.RENDERED)
    ups = _uploaders(r)
    plan = plan_upload("youtube" in ups, "drive" in ups, r.settings.publish_mode, r.settings.drive_backup)
    if plan.youtube_privacy and r.artifacts("flags").get("privacy") == "unlisted":
        plan = replace(plan, youtube_privacy="unlisted")  # "Upload unlisted" on the dashboard
    video = r.local("final.mp4")
    thumb = r.local("thumb.jpg") if "thumbnail" in r.artifacts("files") else None
    if plan.youtube_privacy is None:
        if plan.drive_copy and _drive_copy(r, video, thumb):
            return JobStatus.IN_DRIVE
        raise Halt(
            JobStatus.UPLOAD_FAILED if plan.drive_copy else JobStatus.RENDERED,
            None if plan.drive_copy else "no upload target configured",
        )
    if plan.drive_copy:
        _drive_copy(r, video, thumb)  # Drive first: a safe copy exists before YouTube is tried
    try:
        result = ups["youtube"].upload(video, thumb, r.script, plan.youtube_privacy, None)
    except QuotaExhausted:
        _drive_copy(r, video, thumb)  # keep a safe copy while waiting for the quota reset
        raise
    except UploadFailed as e:
        r.job.error = str(e)
        _drive_copy(r, video, thumb)
        raise Halt(JobStatus.UPLOAD_FAILED, str(e)) from e
    r.job.youtube_id = result.ref
    return JobStatus.PUBLISHED if plan.youtube_privacy == "public" else JobStatus.AWAITING_APPROVAL
