"""Cache the six newest posts using the Instagram API with Instagram Login.

Pillow optimizes cached images. Credentials are environment variables only.
"""
import json
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
API = 'https://graph.instagram.com/v25.0'
FIELDS = 'id,caption,media_type,media_url,thumbnail_url,permalink,timestamp'


def api_get(path, token, **params):
    request = Request(f'{API}/{path}?{urlencode(params)}',
                      headers={'Authorization': f'Bearer {token}'})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def download_image(url):
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.hostname or not any(
        parsed.hostname.endswith('.' + host) or parsed.hostname == host
        for host in ('cdninstagram.com', 'fbcdn.net')
    ):
        raise ValueError('Unexpected Instagram image host')
    with urlopen(Request(url, headers={'User-Agent': 'PennMEDIATED-feed/1.0'}), timeout=30) as response:
        content_type = response.headers.get_content_type()
        extension = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}.get(content_type)
        data = response.read(10 * 1024 * 1024 + 1)
    if not extension or not data or len(data) > 10 * 1024 * 1024:
        raise ValueError('Invalid or oversized Instagram image')
    return optimize_image(data)


def optimize_image(data):
    with Image.open(BytesIO(data)) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        image.thumbnail((960, 960), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format='WEBP', quality=88, method=6)
        return output.getvalue(), image.width, image.height


def sync(token, directory=ROOT / 'assets' / 'instagram', get=api_get, download=download_image):
    profile = get('me', token, fields='user_id,username')
    if profile.get('username', '').lower() != 'penn_mediated':
        raise ValueError('The token must belong to @penn_mediated')
    user_id = str(profile.get('user_id', ''))
    if not user_id.isdigit():
        raise ValueError('Instagram did not return a valid user ID')
    response = get(f'{user_id}/media', token, fields=FIELDS, limit=25)
    media = response.get('data')
    if not isinstance(media, list):
        raise ValueError('Instagram did not return a media list')
    # The media edge returns newest first. Sort its first page explicitly,
    # so pinned posts never dictate the homepage's order.
    media = sorted(media, key=lambda item: item.get('timestamp', ''), reverse=True)[:6]
    posts, images = [], {}
    for item in media:
        post_id = str(item.get('id', ''))
        link = urlparse(item.get('permalink', ''))
        if not post_id.isdigit() or link.scheme != 'https' or link.hostname != 'www.instagram.com' or not re.match(r'^/(p|reel|tv)/[^/]+/', link.path):
            raise ValueError('Invalid Instagram post')
        image_url = item.get('thumbnail_url') if item.get('media_type') == 'VIDEO' else item.get('media_url')
        if not image_url:
            raise ValueError('Instagram post has no image or video thumbnail')
        image, width, height = download(image_url)
        # Refresh signed CDN URLs each run, but serve persistent local images.
        filename = f'{post_id}.webp'
        images[filename] = image
        posts.append({'id': post_id, 'caption': item.get('caption', ''),
                      'permalink': item['permalink'], 'image': f'assets/instagram/{filename}',
                      'width': width, 'height': height,
                      'media_type': item.get('media_type', ''), 'timestamp': item.get('timestamp', '')})
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # Download and validate everything before replacing the previous good feed.
    # Atomic file replacements prevent interrupted writes from corrupting JSON.
    with tempfile.TemporaryDirectory(dir=directory.parent) as temporary:
        staging = Path(temporary)
        for filename, image in images.items():
            (staging / filename).write_bytes(image)
        (staging / 'feed.json').write_text(json.dumps({'posts': posts}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        for filename in [*images, 'feed.json']:
            (staging / filename).replace(directory / filename)
    for old in directory.iterdir():
        if re.fullmatch(r'\d+\.(jpg|png|webp)', old.name) and old.name not in images:
            old.unlink()
    return len(posts)


def refresh_token(token):
    """Refresh weekly and persist the returned token in the repository secret."""
    if not os.environ.get('GH_TOKEN'):
        raise ValueError('Secret writer token is required to save a refreshed token')
    query = urlencode({'grant_type': 'ig_refresh_token', 'access_token': token})
    with urlopen('https://graph.instagram.com/refresh_access_token?' + query, timeout=30) as response:
        refreshed = json.load(response).get('access_token')
    if not isinstance(refreshed, str) or not refreshed:
        raise ValueError('Instagram token refresh failed')
    # Mask before handing the token to any other process. Pass it via stdin.
    print('::add-mask::' + refreshed, flush=True)
    subprocess.run(['gh', 'secret', 'set', 'INSTAGRAM_ACCESS_TOKEN', '--repo', os.environ['GITHUB_REPOSITORY']],
                   input=refreshed, text=True, check=True, capture_output=True)


if __name__ == '__main__':
    token = os.environ.get('INSTAGRAM_ACCESS_TOKEN', '')
    if not token:
        sys.exit('Set the INSTAGRAM_ACCESS_TOKEN repository secret before syncing.')
    try:
        count = sync(token)
        print(f'Cached {count} Instagram posts.')
        if '--refresh-token' in sys.argv:
            refresh_token(token)
            print('Refreshed and securely saved the Instagram token.')
    except Exception as error:
        # HTTP exceptions can contain URLs with signed query strings. Never log them.
        sys.exit(f'Instagram sync failed ({type(error).__name__}). Check the account token and API permissions. The published feed has not been replaced.')
