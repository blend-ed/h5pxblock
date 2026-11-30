"""
Tests for the uploaded-package checks (check_h5p_package) that run before anything is stored.
"""
import io
import zipfile

import pytest

from h5pxblock.utils import H5PPackageError, check_h5p_package


def _zip(names):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name in names:
            archive.writestr(name, "{}")
    data.seek(0)
    data.name = "content.h5p"
    return data


def test_accepts_h5p_json_at_root():
    package = _zip(["h5p.json", "content/content.json", "H5P.MultiChoice-1.16/library.json"])
    assert "h5p.json" in check_h5p_package(package)
    assert package.tell() == 0


@pytest.mark.parametrize("names, reason", [
    (["content/content.json"], "no_h5p_json"),
    (["inner/h5p.json"], "no_h5p_json"),
    (["h5p.json", "../escape.js"], "unsafe_path"),
    (["h5p.json", "content/../../escape.js"], "unsafe_path"),
    (["h5p.json", "/etc/passwd"], "unsafe_path"),
    (["h5p.json", "C:/windows.js"], "unsafe_path"),
])
def test_refuses(names, reason):
    with pytest.raises(H5PPackageError) as refused:
        check_h5p_package(_zip(names))
    assert refused.value.reason == reason


def test_refuses_a_file_that_is_not_a_zip():
    package = io.BytesIO(b"not a zip at all")
    package.name = "content.h5p"
    with pytest.raises(H5PPackageError) as refused:
        check_h5p_package(package)
    assert refused.value.reason == "not_zip"


def test_refuses_an_empty_zip():
    with pytest.raises(H5PPackageError) as refused:
        check_h5p_package(_zip([]))
    assert refused.value.reason == "empty"
