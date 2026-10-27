import coach


def test_draft_never_touches_readme(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                      # work in a throwaway folder
    (tmp_path / "README.md").write_text("ORIGINAL")

    result = coach.write_readme_draft("# A new draft")

    assert (tmp_path / "README.md").read_text() == "ORIGINAL", "README.md was changed!"
    assert (tmp_path / "README_draft.md").read_text() == "# A new draft"
    assert "NOT changed" in result


def test_empty_draft_is_rejected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = coach.write_readme_draft("   ")
    assert "rejected" in result
    assert not (tmp_path / "README_draft.md").exists()


def test_draft_tool_cannot_choose_a_filename():
    tool = next(t for t in coach.tools if t["name"] == "write_readme_draft")
    assert list(tool["input_schema"]["properties"]) == ["content"], \
        "The draft tool must only accept content, never a filename"


def test_read_readme_handles_missing_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert coach.read_readme() == "README.md not found."


def test_read_git_log_returns_commits():
    log = coach.read_git_log()
    assert "Could not read" not in log
    assert len(log.splitlines()) >= 1