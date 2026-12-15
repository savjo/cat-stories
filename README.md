# The Cat Story Library

Picture books about Jack, Mocha and Loki. Open `index.html` (or the GitHub Pages site) to pick a book from the shelf.

## Books

| # | Book | Folder |
|---|------|--------|
| 1 | Whiskers & Witchcraft: Jack, Mocha, and Loki's Accidental Hogwarts Adventure | `stories/whiskers-and-witchcraft-1/` |
| 2 | Whiskers & Witchcraft II: The Secret Horcrux Hunters | `stories/whiskers-and-witchcraft-2/` |
| 3 | Whiskers of Lumière: Expedition 33 | `stories/whiskers-of-lumiere/` |

## Layout

```
index.html                 the library shelf (reads stories/stories.json)
stories/stories.json       list of books: title, series, book number, blurb, thumbnail
stories/<slug>/index.html  the book reader (text, layout, page-flip code)
stories/<slug>/images/     the illustrations, one file per painting (ch1.jpg, ch4_2.jpg...)
stories/<slug>/thumb.jpg   shelf thumbnail
incoming/                  drop new story HTML files here
tools/import_story.py      turns an exported story HTML into a library book
```

The exported books had every painting embedded as base64, which made each file 6–15 MB. The import moves the paintings into `images/`, so each book's HTML is about 150 KB and easy to edit.

## Add a new story

**On GitHub (no tools needed):** open the `incoming/` folder, choose **Add file > Upload files**, drop the `.html` export and commit. The *Import new stories* action cleans it, adds it to the shelf and commits the result about a minute later.

**On your computer:**

```bash
pip install pillow
python tools/import_story.py "Whiskers_Book_4.html" --book 4 --series "Whiskers & Witchcraft"
```

Options: `--slug` (folder name), `--book` (shelf order), `--series` (shelf group), `--blurb` (card text).
Re-importing the same slug replaces the book but keeps what you edited in `stories.json`.

**Just to read it:** on the library page, use **Open a story file** (or drag a file onto the page). It opens right away and stays in that browser only.

## Edit a story

- **Text:** in `stories/<slug>/index.html`, search for `SPREAD_STORIES` (books 1 and 3) or the chapter list (book 2). Each chapter has `title`, `caption` and `paragraphs`.
- **A painting:** replace the file in `stories/<slug>/images/` with the same name.
- **Shelf card** (title, blurb, series, order, hide a book with `"hidden": true`): edit `stories/stories.json`.

## Publish with GitHub Pages

Settings > Pages > Deploy from branch > `main` / root. The library is then at `https://<owner>.github.io/<repo>/`.

To preview locally: `python -m http.server` in the repo folder, then open http://localhost:8000. (Opening `index.html` straight from disk can't load the shelf list.)

## Roadmap

- **Print-ready PDF:** a print layout per book (trim size, bleed, page numbers, cover) with a *Download PDF* button on each shelf card. `stories.json` already has a `print` field per book for this.
- **Story editor:** edit chapter text and swap paintings in the browser instead of in the HTML.
