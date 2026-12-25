/* Smooth open and close for article questions. Native <details> otherwise jumps. */
(function () {
	var items = document.querySelectorAll(".blog-faq__item, .article-faq__item");
	if (!items.length) return;

	var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

	items.forEach(function (details) {
		var summary = details.querySelector(".blog-faq__question, .article-faq__question");
		var body = details.querySelector(".blog-faq__answer, .article-faq__answer");
		var inner = details.querySelector(".blog-faq__answer-inner");
		if (!summary || !body || !inner) return;

		var onTransitionEnd = null;

		function clearTransitionListener() {
			if (onTransitionEnd) {
				body.removeEventListener("transitionend", onTransitionEnd);
				onTransitionEnd = null;
			}
		}

		if (!details.open) {
			body.style.maxHeight = "0px";
		}

		summary.addEventListener("click", function (e) {
			e.preventDefault();
			if (body.dataset.faqAnimating === "1") return;

			if (reduceMotion) {
				details.open = !details.open;
				body.style.maxHeight = details.open ? "none" : "0px";
				return;
			}

			clearTransitionListener();
			body.dataset.faqAnimating = "1";

			if (details.open) {
				body.style.maxHeight = Math.ceil(body.scrollHeight) + "px";
				void body.offsetHeight;
				requestAnimationFrame(function () {
					body.style.maxHeight = "0px";
				});
				onTransitionEnd = function (ev) {
					if (ev.target !== body || ev.propertyName !== "max-height") return;
					clearTransitionListener();
					details.open = false;
					body.style.maxHeight = "0px";
					body.dataset.faqAnimating = "";
				};
				body.addEventListener("transitionend", onTransitionEnd);
			} else {
				details.open = true;
				body.style.maxHeight = "none";
				var target = Math.ceil(body.scrollHeight);
				body.style.maxHeight = "0px";
				void body.offsetHeight;
				requestAnimationFrame(function () {
					body.style.maxHeight = target + "px";
				});
				onTransitionEnd = function (ev) {
					if (ev.target !== body || ev.propertyName !== "max-height") return;
					clearTransitionListener();
					body.style.maxHeight = "none";
					body.dataset.faqAnimating = "";
				};
				body.addEventListener("transitionend", onTransitionEnd);
			}
		});
	});
})();
