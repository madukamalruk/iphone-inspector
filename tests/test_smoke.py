from iphone_inspector import APP_NAME, READ_ONLY_MODE, __version__


def test_package_smoke() -> None:
    assert APP_NAME == "iPhone Inspector"
    assert __version__ == "0.1.0"
    assert READ_ONLY_MODE is True
