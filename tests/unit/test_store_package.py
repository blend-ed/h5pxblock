"""
Tests for H5PPlayerXBlock.store_package and its storage path: a rerun's package never replaces the original run's.
"""
import io
import os
import types
import zipfile

import pytest
from django.test import override_settings

from h5pxblock import h5pxblock as module
from h5pxblock.utils import H5PPackageError

Block = module.H5PPlayerXBlock


def _fake(tmp_path, run="2026", block_id="abc123", storage=None):
    fake = types.SimpleNamespace(
        runtime=types.SimpleNamespace(),
        location=types.SimpleNamespace(org="BlendEd", course="CS101", run=run, block_id=block_id),
        h5p_content_meta={},
        h5p_content_json_path="",
    )
    fake.get_block_path_prefix = Block.get_block_path_prefix.fget(fake)
    fake.store_content_on_local_fs = storage is None
    fake.local_storage_path = os.path.join(str(tmp_path), "h5pxblockmedia", fake.get_block_path_prefix)
    fake.h5p_content_url = "/media/h5pxblockmedia/" + fake.get_block_path_prefix
    fake.cloud_storage_path = os.path.join("h5pxblockmedia", fake.get_block_path_prefix)
    return fake


def _package(name="quiz.h5p", entries=("h5p.json", "content/content.json")):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for entry in entries:
            archive.writestr(entry, '{"title": "%s"}' % name)
    data.seek(0)
    data.name = name
    data.size = len(data.getvalue())
    return data


def test_path_names_the_run():
    assert _fake("/x").get_block_path_prefix == os.path.join("BlendEd", "CS101", "2026", "abc123")


def test_a_rerun_writes_beside_the_original(tmp_path):
    original, rerun = _fake(tmp_path, run="2026"), _fake(tmp_path, run="2027")
    Block.store_package(original, _package("first.h5p"))
    Block.store_package(rerun, _package("second.h5p"))
    first = os.path.join(original.local_storage_path, "h5p.json")
    assert open(first).read() == '{"title": "first.h5p"}'
    assert original.h5p_content_json_path != rerun.h5p_content_json_path
    assert rerun.h5p_content_meta["name"] == "second.h5p"


def test_a_refused_file_changes_nothing(tmp_path):
    block = _fake(tmp_path)
    Block.store_package(block, _package("good.h5p"))
    before = (dict(block.h5p_content_meta), block.h5p_content_json_path)
    with pytest.raises(H5PPackageError):
        Block.store_package(block, _package("bad.zip", entries=("content/content.json",)))
    assert (block.h5p_content_meta, block.h5p_content_json_path) == before
    assert os.path.exists(os.path.join(block.local_storage_path, "h5p.json"))


def test_keeps_the_original_file_when_asked(tmp_path, monkeypatch):
    from django.core.files.storage import FileSystemStorage

    storage = FileSystemStorage(location=str(tmp_path / "store"))
    monkeypatch.setattr(module, "H5P_STORAGE", storage)
    block = _fake(tmp_path)
    with override_settings(SAVE_H5P_ORIGINAL_FILE=True):
        Block.store_package(block, _package("keep.h5p"))
    assert block.h5p_content_meta["original"].endswith("keep.h5p")
    assert storage.exists(block.h5p_content_meta["original"])
