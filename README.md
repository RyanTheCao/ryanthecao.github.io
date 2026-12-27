# ryanthecao.github.io

Systems-layout portfolio for Ryan Cao: one system card per project (diagram, photo viewer with numbered callouts, spec table, what I did). Plain HTML, CSS and one small script, built from one content file.

- `content.json` holds every word on the site, the photo list, the lead order for each link, the contact settings and the code files (`code`, empty until Ryan sends one; the Code section only appears when it is not).
- `python build.py` writes `index.html` (leads with robotics), `defense/index.html` and `space/index.html`.
- `python build.py --pdf` also prints `resume.pdf` (from `resume/resume.html`, no phone number) and `ryan_cao_portfolio.pdf` (landscape US Letter, one project per page, from `print.css`) using headless Chrome or Edge.
- `python build.py --thumbnail` also renders `thumbnail.png` with headless Chrome or Edge: the 1200 x 627 link preview picture that LinkedIn (including the Featured section), X and chat apps show for the site's link. Its words, photos and crops are under `thumbnail` in `content.json`; each tile's `focus` is a point in the photo in percent and `zoom` scales about it (the quadruped photo is zoomed so a person in the background stays out of frame), and `"fit": "contain"` shows a whole CAD picture. The pages name it in `og:image` and `twitter:image` once the file exists. LinkedIn caches a link's preview, so after changing the picture, run the link through LinkedIn's Post Inspector to fetch it again.
- `python -m unittest discover tests` checks the built pages and the photos.

## Rules the build keeps
- A fact Ryan has not supplied is absent from `content.json` and so from the HTML. Add it to publish it.
- A picture appears only when its file exists in `photos/` (WebP, JPEG or PNG). Other photos are 1600 px on the longest side; the campervan photos are kept at full size. File names are in `content.json`.
- No photo carries location data. Every `python build.py` run first removes it from the files in `photos/`: the EXIF GPS block (JPEG, PNG or WebP), XMP GPS and place fields, IPTC place names, and anything appended after the end of the image. Only that metadata goes; the picture data, colour profile, orientation and other EXIF tags keep their bytes, and a photo without location data is not touched. A photo whose metadata the build cannot read stops it. Run the build after adding a photo and before committing it.
- The resume link appears only when `resume.pdf` exists; the email and LinkedIn links only when set under `contact`.
- No Hason 1,000% figure, no "client sites", no GD&T, ANSYS or MATLAB claims, no Exodus Recovery.

## Campervan photos
The campervan photos are in `photos/` (`van-solar` is the solar wiring diagram, `van-1` to `van-3` the build in order, `van-4` the finished interior). They are listed under `photos`, `hero`/`media`/`view`, and the diagram's `img` and `at` (callout position in percent).
