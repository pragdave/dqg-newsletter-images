from dqg_newsletter.bootstrap import ensure_external_dependencies, EXTERNAL_DEPENDENCIES


def test_ensure_external_dependencies_installs_missing_binaries():
    calls = []

    def fake_which(name):
        return None

    def fake_run(cmd, check):
        calls.append(cmd)

    installed = ensure_external_dependencies(which=fake_which, run=fake_run)

    assert installed == list(EXTERNAL_DEPENDENCIES.values())
    assert calls == [["brew", "install", formula] for formula in EXTERNAL_DEPENDENCIES.values()]


def test_ensure_external_dependencies_skips_already_installed_binaries():
    def fake_which(name):
        return f"/opt/homebrew/bin/{name}"

    def fake_run(cmd, check):
        raise AssertionError("brew install should not be called when binary is already present")

    installed = ensure_external_dependencies(which=fake_which, run=fake_run)

    assert installed == []
