function initArticleEditors(options) {
	// SCEditor anchors menus at the toolbar button, even when it is on the
	// right edge of a wrapped toolbar. Keep the menu inside the form field.
	function fitMenus(editor) {
		if (!editor || !editor.getContentAreaContainer) return;
		const container = editor.getContentAreaContainer().closest('.sceditor-container');
		if (!container || !container.closest('.change-form')) return;
		let current, resize;
		new MutationObserver(function() {
			const menu = container.querySelector(':scope > .sceditor-dropdown');
			if (current === menu) return;
			if (resize) resize.disconnect();
			current = menu;
			if (!menu) return;
			const left = menu.style.left || '0px';
			function position() {
				menu.style.left = 'clamp(0px, ' + left + ', 100% - ' + menu.offsetWidth + 'px)';
			}
			position();
			// A BB-code picker can change size when it switches to an input form.
			resize = new ResizeObserver(position);
			resize.observe(menu);
		}).observe(container, {childList: true});
	}

	if (typeof sceditor === "undefined") return;
	var editorScript = document.querySelector('script[src*="assets/sceditor/sceditor.min.js"]');
	var assetBase = editorScript
		? editorScript.src.replace(/sceditor\.min\.js(?:\?.*)?$/, '')
		: '/static/assets/sceditor/';
	const textareas = document.querySelectorAll(options.selector);
	textareas.forEach(function(textarea) {
		const isBlog = textarea.name === (options.bodyField || 'rich_content') &&
			(!options.model || document.body.classList.contains(options.model));
		const products = isBlog && textarea.dataset.productUrl;
		const preview = options.preview ? options.preview(textarea) : assetBase + 'preview.css';
		sceditor.create(textarea, {
			...options.editor,
			format: 'xhtml',
			style: textarea.dataset.editorContent || assetBase + 'themes/content/default.min.css',
			previewStyle: products && options.productStyles !== preview ? [preview, options.productStyles || assetBase + '../../css/article-products.css'] : preview,
			productUrl: products || '',
			productTypes: products ? JSON.parse(textarea.dataset.productTypes) : null,
			plugins: 'undo',
			icons: 'monocons',
			charset: 'utf-8',
			spellcheck: true,
			markers: isBlog ? 'image,gallery,fa,blog,faq,stats' + (products ? ',product' : '') : 'image,gallery,fa,blog',
			toolbar: 'bold,italic,underline,strike|heading|left,center,right,justify|' +
				(options.compact ? 'font,color|' : 'font,size,color|') +
				'removeformat|bulletlist,orderedlist|' +
				(options.compact ? 'table|' : 'table,horizontalrule|') +
				'code|' + (isBlog ? 'bbcode|' : '') + 'maximize|preview,view,source',
			colors: '#000000,#44B8FF,#1E92F7,#0074D9,#005DC2,#00369B,#b3d5f4|' +
				'#444444,#C3FFFF,#9DF9FF,#7FDBFF,#68C4E8,#419DC1,#d9f4ff|' +
				'#666666,#72FF84,#4CEA5E,#2ECC40,#17B529,#008E02,#c0f0c6|' +
				'#888888,#FFFF44,#FFFA1E,#FFDC00,#E8C500,#C19E00,#fff5b3|' +
				'#aaaaaa,#FFC95F,#FFA339,#FF851B,#E86E04,#C14700,#ffdbbb|' +
				'#cccccc,#FF857A,#FF5F54,#FF4136,#E82A1F,#C10300,#ffc6c3|' +
				'#eeeeee,#FF56FF,#FF30DC,#F012BE,#D900A7,#B20080,#fbb8ec|' +
				'#ffffff,#F551FF,#CF2BE7,#B10DC9,#9A00B2,#9A00B2,#e8b6ef',
		});
		fitMenus(sceditor.instance(textarea));
	});

	var forms = document.querySelectorAll('form');
	forms.forEach(function(form) {
		form.addEventListener('submit', function() {
			textareas.forEach(function(textarea) {
				var instance = sceditor.instance(textarea);
				if (instance) {
					textarea.value = instance.val();
				}
			});
		});
	});
}
