import json
from io import BytesIO
from PIL import Image
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.sync_instagram import sync, refresh_token, optimize_image


def post(number, kind='IMAGE'):
    return {'id': str(number), 'caption': f'Caption {number}', 'media_type': kind,
            'media_url': 'https://test.cdninstagram.com/photo.jpg',
            'thumbnail_url': 'https://test.cdninstagram.com/video.jpg',
            'permalink': f'https://www.instagram.com/p/post{number}/',
            'timestamp': f'2026-12-{number:02d}T12:00:00+0000'}


class InstagramSyncTests(unittest.TestCase):
    def run_sync(self, directory, media, **kwargs):
        def get(path, token, **params):
            return {'user_id': '123', 'username': 'penn_mediated'} if path == 'me' else {'data': media}
        return sync('test-private-token', directory, get=get, **kwargs)

    def test_six_newest_posts_and_video_thumbnail(self):
        with tempfile.TemporaryDirectory() as directory:
            downloaded = []
            def download(url):
                downloaded.append(url)
                return b'image', 640, 480
            self.run_sync(directory, [post(i, 'VIDEO' if i == 8 else 'IMAGE') for i in range(1, 9)], download=download)
            feed = json.loads((Path(directory) / 'feed.json').read_text())
            self.assertEqual([p['id'] for p in feed['posts']], ['8', '7', '6', '5', '4', '3'])
            self.assertTrue(downloaded[0].endswith('/video.jpg'))
            self.assertNotIn('test-private-token', json.dumps(feed))
            self.assertEqual(len(list(Path(directory).glob('*.webp'))), 6)

    def test_failed_download_preserves_previous_feed(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_sync(directory, [post(1)], download=lambda _: (b'original', 640, 480))
            before = {p.name: p.read_bytes() for p in Path(directory).iterdir()}
            def fail(_):
                raise OSError('network failed')
            with self.assertRaises(OSError):
                self.run_sync(directory, [post(2)], download=fail)
            self.assertEqual(before, {p.name: p.read_bytes() for p in Path(directory).iterdir()})

    def test_deleted_posts_are_removed_and_empty_account_is_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_sync(directory, [post(1)], download=lambda _: (b'image', 640, 480))
            self.run_sync(directory, [], download=lambda _: (b'image', 640, 480))
            self.assertEqual(json.loads((Path(directory) / 'feed.json').read_text()), {'posts': []})
            self.assertFalse((Path(directory) / '1.webp').exists())

    def test_wrong_account_does_not_overwrite_feed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                sync('test', directory, get=lambda *a, **kw: {'username': 'other_account'})
            self.assertFalse((Path(directory) / 'feed.json').exists())

    def test_invalid_link_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            item = post(1)
            item['permalink'] = 'javascript:alert(1)'
            with self.assertRaises(ValueError):
                self.run_sync(directory, [item], download=lambda _: (b'image', 640, 480))

    def test_images_are_resized_and_dimensions_match_the_actual_webp(self):
        source = BytesIO()
        Image.new('RGB', (1600, 1200), 'orange').save(source, format='JPEG')
        data, width, height = optimize_image(source.getvalue())
        self.assertEqual((width, height), (960, 720))
        with Image.open(BytesIO(data)) as image:
            self.assertEqual(image.format, 'WEBP')
            self.assertEqual(image.size, (width, height))

    def test_token_refresh_requires_secure_storage(self):
        with patch.dict('os.environ', {}, clear=True):
            with self.assertRaises(ValueError):
                refresh_token('test')


if __name__ == '__main__':
    unittest.main()
