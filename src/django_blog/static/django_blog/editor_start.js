document.addEventListener("DOMContentLoaded", function () {
    var field = document.querySelector("textarea[name='rich_content']");
    if (!field) return;
    initArticleEditors({
        selector: "textarea[name='rich_content']",
        preview: function () { return field.dataset.previewStyle; },
        productStyles: field.dataset.productStyle,
        editor: {
            locale: field.dataset.editorLanguage || "en",
            headings: "h2,h3,h4,h5",
            width: "100%",
            height: "440px",
            emoticonsEnabled: false
        }
    });
});
