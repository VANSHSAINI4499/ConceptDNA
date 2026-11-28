# Application captures

Section 3 shows the product in a browser window. Drop real captures here and
they replace the layout preview automatically.

| File | Screen | Shown as |
|------|--------|----------|
| `test-player.png` | `/student/tests/[id]` | Student panel |
| `admin-upload.png` | `/admin/question-papers` | Admin panel |
| `student-dashboard.png` | `/student` | spare, wired in content.ts |
| `admin-review.png` | `/admin/questions` | spare, wired in content.ts |

## Capturing them

Run the real app, then capture the viewport only, not the whole desktop:

    # terminal 1
    cd apps/api && uvicorn app.main:app --reload
    # terminal 2
    cd apps/web && npm run dev

Set the browser to 1440x900, hide bookmarks, and use a clean profile so no
extension icons appear. Chrome: DevTools, Ctrl+Shift+P, "Capture screenshot".

The frame crops to 16:10 from the top, so put the interesting part high in
the shot.

## Before you use a capture

Check what is actually in it. A screenshot taken from a live database can
carry a real student name, a real email address or a real score. Use seeded
or dummy data, or blur those regions, before it goes into a deck you present.

## Aspect ratio matters

The browser frame is set to **2.2 : 1** in `styles.css` and the two captures
are cropped to exactly that. Because the frame and the asset agree,
`object-fit: cover` has nothing left to crop: each image fills its frame edge
to edge at any size, with no letterbox bars and no distortion.

Drop in a capture at a different ratio and the bars come back. After
recapturing, re-crop to 2.2 : 1 rather than changing the CSS, so both panels
stay the same size as each other.

Untouched originals are kept in `presentation/shots-raw/`, which sits outside
`public/` so it is not published with the build.

### Getting a bigger-looking UI

The app centres its content, so a capture taken at a very wide viewport leaves
page background down both sides and the UI reads small inside the frame.
Capturing at around **1280px wide** fills the frame far better than 1900px.
