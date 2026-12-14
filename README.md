# Spaced Repetition for Sublime Text

Review flashcards stored as plain markdown inside your project — no sidecar database, no app switching.

Decks are `*.flashcards.md` files. Active recall state is written back into the file as an HTML comment, so decks stay diff-friendly and remain interchangeable with the [Obsidian Spaced Repetition](https://github.com/st3v3nmw/obsidian-spaced-repetition) plugin.

## Install

```bash
git clone https://github.com/moisestohias/Sublime-Text-Spaced-Repetition \
  ~/.config/sublime-text/Packages/SpacedRepetition
```

Requires Sublime Text 3.8+ and the bundled `Markdown` package (provides the `markdown` module used to render popups).

## Usage

1. Open a folder (`File → Open Folder`) containing your decks.
2. `Ctrl+Shift+P` → **Spaced Repetition: List Decks**.
3. Pick a deck from the quick panel.
4. A popup shows the question. Click **Show Answer**, then rate the card **Easy / Good / Hard**.
5. The schedule is written to disk immediately and the next due card appears. When the deck is exhausted you are returned to the deck list.

`Spaced Repetition: Start Review` maps to the same flow when a deck path is already known.

Only **due** cards are served: those with no schedule, or with a due date on or before today. If nothing is due, you get `No cards due today.` instead of a pointless session.

No keybindings ship with the plugin. Command names for your own `.sublime-keymap`:

| Command | Palette caption |
|---|---|
| `sr_list_decks` | Spaced Repetition: List Decks |
| `sr_practice_deck` | Spaced Repetition: Start Review |

The review popup is anchored to the top of the visible region rather than the caret, so it stays put where the editor view starts instead of jumping to your cursor. It spans 94% of the editor width by default.

Note that Sublime Text popups are text-anchored by design: scrolling the buffer while a card is open scrolls the popup with the text. Close and reopen the card (or rate it) to re-anchor it to the top of the view.

## Settings

`SpacedRepetition.sublime-settings` (`Preferences → Package Settings → Spaced Repetition`):

| Key | Default | Meaning |
|---|---|---|
| `popup_width_percent` | `94` | Popup width as a percentage of the editor viewport |
| `popup_height_percent` | `88` | Popup height as a percentage of the editor viewport |

The popup scales with the window. Values are clamped to 25–100, so neither can collapse the card. Long cards scroll inside the popup; long lines and fenced code blocks wrap instead of forcing horizontal scrolling. Set `popup_width_percent` to `100` for a full-bleed card if the 6% gap on the right bothers you — Sublime controls popup x-position, the plugin only controls width.

## Deck format

Deck filename must end with `flashcards.md`. Cards are separated by **blank lines**. A line containing only `?` separates the question from the answer. The optional schedule comment goes last.

```markdown
What command lists all tracked files in Git?
?
`git ls-files`
<!--SR:!2025-12-15,2.8,16-->

How do you list all branches, including remote ones?
?
`git branch -a`
```

- Question and answer may span multiple lines and are rendered as markdown.
- The `<!--SR:...-->` line is optional. It is created on the first rating of a card.
- Any text before a `?`-only line is required for a block to count as a card; malformed blocks are ignored.

### Schedule comment

```
<!--SR:!2025-12-15,2.8,16-->
        │ └────────┘ │  └── interval in days
        │            └───── ease factor
        └────────────────── next review date (ISO 8601)
```

The `!` prefix marks the card as scheduled. Without it, the card is treated as new/reset. Dates are evaluated against the local system date.

## Scheduling

SM-2 variant. Ratings map to SM-2 quality as `easy → 5`, `good → 4`, `hard → 2`.

On a passing rating (`q >= 3`):

- first review → 1 day
- second review → 6 days
- afterwards → `round(previous_interval × ease)`
- ease becomes `ease + 0.1 − (5 − q) × (0.08 + (5 − q) × 0.02)`

`good` leaves ease unchanged at 2.5, `easy` raises it, `hard` is a lapse. A lapse (`q < 3`) resets the interval to 1 day and lowers ease by 0.2.

Ease is floored at 1.3. Steady `good` reviews produce:

```
1 → 6 → 15 → 38 → 95 → 238 days
```

## Notes

- Ratings are written per-card. A failed write reports an error rather than silently advancing.
- Schedule positions are resolved by card ordinal on every write, so inserting a schedule comment into one card does not corrupt the next card's comment.
- Deck discovery walks every folder open in the sidebar, which is cheap for normal projects but grows with folder size.

## License

MIT
