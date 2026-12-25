/* Select2-чипы тегов в админке BlogPost */
(function () {
	"use strict";

	function initTagChips(context) {
		var $ = django.jQuery;
		var root = context || document;
		$(root)
			.find("select.tag-chips-select")
			.not("[name*=__prefix__]")
			.each(function () {
				var $el = $(this);
				if ($el.data("select2")) {
					return;
				}
				var url = $el.attr("data-autocomplete-url");
				$el.select2({
					width: "100%",
					tags: true,
					tokenSeparators: [","],
					placeholder: $el.attr("data-placeholder") || "",
					allowClear: true,
					theme: "admin-autocomplete",
					ajax: url
						? {
								url: url,
								dataType: "json",
								delay: 200,
								data: function (params) {
									return {
										q: params.term || "",
										page: params.page || 1,
									};
								},
								processResults: function (data) {
									return {
										results: data.results || [],
										pagination: data.pagination || { more: false },
									};
								},
							}
						: undefined,
					createTag: function (params) {
						var term = (params.term || "").trim();
						if (!term) {
							return null;
						}
						return { id: term, text: term, newTag: true };
					},
				});
			});
	}

	django.jQuery(function () {
		initTagChips(document);
	});

	document.addEventListener("formset:added", function (event) {
		initTagChips(event.target);
	});
})();
