document.querySelectorAll(".sketchbook").forEach(book => {
    const strip = book.querySelector(".filmstrip");
    const controls = book.querySelector(".gallery-label span");
    const [prev, next] = controls.querySelectorAll("button");
    const update = () => {
        prev.disabled = strip.scrollLeft < 1;
        next.disabled = strip.scrollLeft + strip.clientWidth >= strip.scrollWidth - 1;
    };
    if (strip.children.length < 2) return;
    const stride = () => strip.children[1].offsetLeft - strip.children[0].offsetLeft;
    const index = () => Math.round(strip.scrollLeft / stride());
    let frame;
    const stop = () => {
        cancelAnimationFrame(frame);
        strip.classList.remove("settling");
    };
    const show = slide => {
        cancelAnimationFrame(frame);
        const from = strip.scrollLeft;
        const to = Math.max(0, Math.min(slide, strip.children.length - 1)) * stride();
        const duration = matchMedia("(prefers-reduced-motion: reduce)").matches
            ? 0 : Math.min(420, 160 + Math.abs(to - from) * 0.4);
        const start = performance.now();
        // Keep native snapping off until the last frame, including on pointer release.
        strip.classList.add("settling");
        const tick = now => {
            const t = duration ? Math.min(1, Math.max(0, now - start) / duration) : 1;
            strip.scrollLeft = from + (to - from) * (1 - (1 - t) ** 3);
            if (t < 1) frame = requestAnimationFrame(tick);
            else stop();
        };
        tick(start);
    };
    const step = direction => show(index() + direction);

    // Let the browser handle touch, trackpad and scrollbar scrolling.
    let drag;
    strip.addEventListener("dragstart", event => event.preventDefault());
    strip.addEventListener("pointerdown", event => {
        if (event.pointerType !== "mouse" || event.button !== 0 || !event.target.closest("img")) {
            stop();
            return;
        }
        strip.classList.add("dragging");
        stop();
        drag = {id: event.pointerId, x: event.clientX, left: strip.scrollLeft, slide: index()};
        strip.setPointerCapture(event.pointerId);
    });
    strip.addEventListener("pointermove", event => {
        if (drag?.id !== event.pointerId) return;
        strip.scrollLeft = drag.left + drag.x - event.clientX;
    });
    const finish = event => {
        if (drag?.id !== event.pointerId) return;
        const distance = event.type === "pointerup" ? drag.x - event.clientX : 0;
        const threshold = Math.min(60, strip.clientWidth * 0.15);
        const target = drag.slide + (Math.abs(distance) >= threshold ? Math.sign(distance) : 0);
        drag = null;
        show(target);
        strip.classList.remove("dragging");
    };
    strip.addEventListener("pointerup", finish);
    strip.addEventListener("pointercancel", finish);
    strip.addEventListener("lostpointercapture", finish);
    strip.addEventListener("wheel", stop, {passive: true});
    strip.addEventListener("keydown", stop);
    controls.hidden = false;
    prev.addEventListener("click", () => step(-1));
    next.addEventListener("click", () => step(1));
    strip.addEventListener("scroll", update, {passive: true});
    new ResizeObserver(update).observe(strip);
    update();
});
