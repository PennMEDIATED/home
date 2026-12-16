(function () {
  'use strict';
  var grid = document.getElementById('instagram-grid');
  var status = document.getElementById('instagram-status');
  if (!grid || !status) return;

  function render(feed) {
    if (!feed || !Array.isArray(feed.posts)) return;
    var posts = feed.posts.filter(function (post) {
      try {
        var link = new URL(post.permalink);
        return link.protocol === 'https:' && link.hostname === 'www.instagram.com' &&
          /^\/(p|reel|tv)\/[^/]+\//.test(link.pathname) &&
          /^assets\/instagram\/\d+\.webp$/.test(post.image) &&
          Number.isInteger(post.width) && post.width > 0 &&
          Number.isInteger(post.height) && post.height > 0;
      } catch (_) { return false; }
    }).slice(0, 6);
    if (!posts.length) return;
    posts.forEach(function (post, index) {
      var link = grid.children[index].firstElementChild;
      var caption = typeof post.caption === 'string' ? post.caption.slice(0, 300) : '';
      var label = caption || 'Post ' + (index + 1) + ' from @penn_mediated';
      var image = document.createElement('img');
      image.src = post.image;
      image.alt = ''; // The link's accessible name includes the caption.
      image.loading = 'lazy';
      image.decoding = 'async';
      image.width = post.width;
      image.height = post.height;
      image.addEventListener('error', function () {
        image.remove();
        link.classList.add('instagram__tile--empty');
      });
      link.href = post.permalink;
      link.setAttribute('aria-label', label + ' (opens on Instagram)');
      link.classList.remove('instagram__tile--empty');
      link.prepend(image);
    });
    status.textContent = 'The latest from @penn_mediated. Select a post to view it on Instagram.';
  }

  fetch('assets/instagram/feed.json', { cache: 'no-cache' })
    .then(function (response) {
      if (!response.ok) throw new Error('Feed unavailable');
      return response.json();
    }).then(render).catch(function () {
      // Keep all six profile links usable if the feed cannot be loaded.
    });
})();
