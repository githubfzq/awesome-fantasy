---
name: bilibili-sheet-music-extraction
category: web-scraping
description: Extract Bilibili sheet‑music images and build a PDF.
---

# Bilibili Sheet Music Extraction

## Overview
This skill describes a reliable workflow for gathering all sheet‑music images from a Bilibili Opus page and assembling them into a PDF file. The resulting PDF is saved to the user's Nutstore sync folder `~/Nutstore Files/曲谱同步/` and named after the piece title.

## Prerequisites
- Access to the target Opus URL (public page).
- Network proxy if required (e.g., `HTTPS_PROXY=http://127.0.0.1:7899`).
- `img2pdf` installed (`brew install img2pdf`).
- Hermes Agent with browser tools (`browser_navigate`, `browser_scroll`, `browser_get_images`, `browser_snapshot`).

## Procedure
1. **Navigate** to the Opus URL using `browser_navigate`.
2. **Scroll** to the bottom of the page repeatedly with `browser_scroll direction=down` until all images are loaded. Verify progress with `browser_snapshot(full=true)` if needed.
3. **Collect image URLs** via `browser_get_images`. If the list is empty, repeat the scroll step or refresh the page.
4. **Download** each image. Use `web_extract` with the list of URLs (it respects the proxy) or a `curl` loop in a terminal command.
5. **Combine** the downloaded images into a PDF:
   ```bash
   img2pdf *.jpg *.png -o "${TITLE}.pdf"
   ```
   where `${TITLE}` is derived from the page title (`document.title`) or a user‑provided name.
6. **Move** the PDF to the target directory:
   ```bash
   mv "${TITLE}.pdf" "~/Nutstore Files/曲谱同步/"
   ```
7. **Naming convention**: Use the exact title shown on the Bilibili page. Replace any filesystem‑illegal characters with underscores.

## Pitfalls & Work‑arounds
- **Lazy‑loaded images**: Ensure you scroll far enough; some images only load when they enter the viewport.
- **CAPTCHA / verification**: If a CAPTCHA appears, stop the automation and ask the user to resolve it manually. Do not attempt to bypass it.
- **Proxy requirements**: Set `HTTPS_PROXY` before any network request if your environment routes external traffic through a proxy.
- **Partial page load**: After scrolling, call `browser_snapshot(full=true)` to confirm the DOM contains the expected `<img>` elements before downloading.

## References
- `references/extraction_notes.md` – session‑specific details, example commands, and troubleshooting tips.
