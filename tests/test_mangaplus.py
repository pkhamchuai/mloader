import json
import zipfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory

from click.testing import CliRunner

from mloader.__main__ import main
from mloader.exporter import CBZExporter
from mloader.loader import MangaLoader
from mloader.response_pb2 import Response, Title, Chapter


def title_response():
    response = Response()
    details = response.success.title_detail_view
    details.title.title_id = 42
    details.title.name = "Example"
    details.title.language = 6
    group = details.chapter_list_group.add()
    first = group.first_chapter_list.add()
    first.title_id, first.chapter_id, first.name = 42, 100, "1"
    last = group.last_chapter_list.add()
    last.title_id, last.chapter_id, last.name = 42, 101, "Extra"
    return response.SerializeToString()


class FakeSession:
    headers = {}

    def get(self, url, params):
        response = Mock()
        response.content = title_response()
        return response


def loader(token_file):
    instance = MangaLoader(lambda **kwargs: None, token_file=str(token_file))
    instance.session = FakeSession()
    return instance


class MangaPlusTests(TestCase):
    def test_list_chapters_preserves_special_names_and_metadata(self):
        with TemporaryDirectory() as directory:
            token = Path(directory) / "token"
            token.write_text("secret")
            chapters = loader(token).list_chapters(42)

        self.assertEqual(chapters, [
        {
            "chapter_id": 100,
            "name": "1",
            "sub_title": "",
            "title_id": 42,
            "language": 6,
            "viewer_url": "https://mangaplus.shueisha.co.jp/viewer/100",
        },
        {
            "chapter_id": 101,
            "name": "Extra",
            "sub_title": "",
            "title_id": 42,
            "language": 6,
            "viewer_url": "https://mangaplus.shueisha.co.jp/viewer/101",
        },
        ])

    def test_cli_list_chapters_writes_only_json(self):
        with TemporaryDirectory() as directory:
            token = Path(directory) / "token"
            token.write_text("secret")

            class FakeLoader:
                def __init__(self, *args):
                    pass

                def list_chapters(self, title_id):
                    return [{"chapter_id": title_id, "name": "Extra"}]

            with patch("mloader.__main__.MangaLoader", FakeLoader):
                result = CliRunner().invoke(
                    main, ["--token-file", str(token), "--list-chapters", "--title", "42"]
                )

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(
            json.loads(result.output), [{"chapter_id": 42, "name": "Extra"}]
        )

    def test_cli_failed_download_exits_nonzero_without_success(self):
        with TemporaryDirectory() as directory:
            token = Path(directory) / "token"
            token.write_text("secret")

            class FakeLoader:
                def __init__(self, *args):
                    pass

                def download(self, **kwargs):
                    return [{"chapter_id": 42, "error": "boom"}]

            with patch("mloader.__main__.MangaLoader", FakeLoader):
                result = CliRunner().invoke(
                    main, ["--token-file", str(token), "--title", "42"]
                )

        self.assertNotEqual(result.exit_code, 0)
        self.assertNotIn("SUCCESS", result.output)

    def test_cbz_is_atomic_and_corrupt_existing_file_is_not_skipped(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "downloads"
            title = Title(name="Example", language=0)
            chapter = Chapter(name="1")
            exporter = CBZExporter(destination=str(destination), title=title, chapter=chapter)
            exporter.path.write_bytes(b"not a zip")
            exporter = CBZExporter(destination=str(destination), title=title, chapter=chapter)

            self.assertFalse(exporter.skip_all_images)
            self.assertTrue(exporter.temporary_path.name.endswith(".cbz.part"))
            self.assertTrue(exporter.temporary_path.exists())
            exporter.add_image(b"image", 0)
            self.assertFalse(exporter.path.is_file() and zipfile.is_zipfile(exporter.path))
            exporter.close()

            self.assertTrue(zipfile.is_zipfile(exporter.path))
            self.assertFalse(exporter.temporary_path.exists())

    def test_existing_cbz_with_missing_pages_is_redownloaded(self):
        with TemporaryDirectory() as directory:
            title = Title(name="Example", language=0)
            chapter = Chapter(name="1")
            destination = Path(directory) / "downloads"
            first = CBZExporter(destination=str(destination), title=title, chapter=chapter)
            first.add_image(b"one", 0)
            first.close()

            exporter = CBZExporter(destination=str(destination), title=title, chapter=chapter)
            self.assertTrue(exporter.skip_all_images)
            exporter.ensure_expected_images(2)
            self.assertFalse(exporter.skip_all_images)
            exporter.add_image(b"one", 0)
            exporter.add_image(b"two", 1)
            exporter.close()

            with zipfile.ZipFile(exporter.path) as archive:
                self.assertEqual(len(archive.infolist()), 2)

    def test_failed_chapter_returns_an_error_and_cleans_temporary_cbz(self):
        with TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            token = tmp_path / "token"
            token.write_text("secret")
            title = Title(title_id=42, name="Example", language=0)
            chapter = Chapter(title_id=42, chapter_id=100, name="1")
            response = Response()
            viewer = response.success.manga_viewer
            viewer.chapter_id = 100
            viewer.title_id = 42
            viewer.chapter_name = "1"
            page = viewer.pages.add()
            page.manga_page.image_url = "https://image.invalid/page"
            page.manga_page.encryption_key = "00"
            last = viewer.pages.add().last_page
            last.current_chapter.CopyFrom(chapter)

            instance = loader(token)
            instance._get_title_details = lambda title_id: Mock(title=title)
            instance._load_pages = lambda chapter_id: viewer
            instance._decrypt_image = lambda *args: (_ for _ in ()).throw(RuntimeError("boom"))
            instance.exporter = lambda **kwargs: CBZExporter(destination=str(tmp_path), **kwargs)

            results = instance._download({42: {100}})

            self.assertEqual(results[0]["error"], "boom")
            self.assertFalse(list(tmp_path.rglob("*.part")))
            self.assertFalse(list(tmp_path.rglob("*.cbz")))
