from resume_tailor.profile import load_profile, validate_unique_ids, sanitize, EXAMPLE_PROFILE_PATH


def test_load_example_profile():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    assert profile.contact.name == "Alex Example"
    assert len(profile.experience) == 3
    assert len(profile.skills) >= 10


def test_unique_ids_pass():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    errors = validate_unique_ids(profile)
    assert errors == [], f"Unexpected errors: {errors}"


def test_sanitize_removes_all_contact_data():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    sanitized = sanitize(profile)
    assert "contact" not in sanitized
    flat = str(sanitized)
    assert profile.contact.name not in flat
    assert profile.contact.email not in flat
    assert profile.contact.phone not in flat
    assert profile.contact.website not in flat
    assert profile.contact.linkedin not in flat
    assert profile.contact.github not in flat


def test_sanitize_keeps_content():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    sanitized = sanitize(profile)
    assert "experience" in sanitized
    assert "skills" in sanitized
    assert len(sanitized["experience"]) == 3
