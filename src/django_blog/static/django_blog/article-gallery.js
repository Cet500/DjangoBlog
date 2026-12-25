(function () {
	function initArticleGalleries() {
		if (typeof Swiper === 'undefined') {
			return;
		}
		document.querySelectorAll('.js-article-gallery').forEach(function (root) {
			if (root.swiper) {
				return;
			}
			var gallery = root.closest('.blog-inline-gallery, .article-inline-gallery') || root;
			var pagination = gallery.querySelector('.blog-inline-gallery__pagination, .article-inline-gallery__pagination');
			var nextEl = gallery.querySelector('.swiper-button-next');
			var prevEl = gallery.querySelector('.swiper-button-prev');
			var slideCount = root.querySelectorAll('.swiper-slide').length;
			if (slideCount < 2) {
				return;
			}
			var ru = (root.closest("[lang]")?.lang || "").toLowerCase().startsWith("ru");
			new Swiper(root, {
				loop: true,
				grabCursor: true,
				slidesPerView: 1,
				spaceBetween: 0,
				autoHeight: true,
				speed: 420,
				watchOverflow: true,
				a11y: {
					prevSlideMessage: ru ? 'Предыдущий слайд' : 'Previous slide',
					nextSlideMessage: ru ? 'Следующий слайд' : 'Next slide',
					paginationBulletMessage: ru ? 'Слайд {{index}}' : 'Slide {{index}}',
				},
				pagination: pagination
					? {
							el: pagination,
							clickable: true,
						}
					: undefined,
				navigation: {
					nextEl: nextEl,
					prevEl: prevEl,
				},
			});
		});
	}

	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', initArticleGalleries);
	} else {
		initArticleGalleries();
	}
})();
