from ytgen.core.config import ProviderRef, Settings, parse_provider_list


def test_parse_provider_list_with_model_and_voice() -> None:
    refs = parse_provider_list("gemini:gemini-3.8-flash-tts:Kore, groq:openai/gpt-oss-120b ,piper")
    assert refs == [
        ProviderRef(provider="gemini", model="gemini-3.8-flash-tts", voice="Kore"),
        ProviderRef(provider="groq", model="openai/gpt-oss-120b", voice=None),
        ProviderRef(provider="piper", model="", voice=None),
    ]


def test_parse_provider_list_empty() -> None:
    assert parse_provider_list("") == []


def test_settings_defaults_are_free_providers() -> None:
    s = Settings(database_url="sqlite://")
    assert [r.provider for r in s.llm_refs] == ["gemini", "groq", "nvidia", "nvidia"]
    assert [r.model for r in s.llm_refs][2:] == [
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
    ]
    assert s.tts_refs[0].provider == "gemini"
    # Groq Orpheus (Canopy Labs) terms are personal/non-commercial use: never a default channel voice.
    assert [r.provider for r in s.tts_refs] == ["gemini"] * 4 + ["kokoro", "piper"]
    # Each Gemini TTS model has its own free daily quota: when one runs out, new videos use the next.
    assert [r.model for r in s.tts_refs][:4] == [
        "gemini-3.8-flash-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
    ]
    assert s.captions_refs[0].model == "whisper-large-v3-turbo"
    assert s.publish_mode == "review"
    assert s.drive_backup == "always"  # every video is copied to Drive, before YouTube
    assert s.format_list == ["short", "long"]


def test_settings_reads_comma_lists() -> None:
    s = Settings(database_url="sqlite://", formats="short", upload_targets="drive")
    assert s.format_list == ["short"]
    assert s.upload_target_list == ["drive"]
