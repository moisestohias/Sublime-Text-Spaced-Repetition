import sublime, sublime_plugin, os, re
from datetime import date, timedelta
import markdown

def settings():
    return sublime.load_settings('SpacedRepetition.sublime-settings')

def popup_limits(view):
    w, h = view.viewport_extent()
    s = settings()
    pw = min(max(float(s.get('popup_width_percent', 94)), 25.0), 100.0)
    ph = min(max(float(s.get('popup_height_percent', 88)), 25.0), 100.0)
    return max(int(w * pw / 100.0), 400), max(int(h * ph / 100.0), 200)

def popup_location(view, mw, mh):
    vx, vy = view.viewport_position()
    vw, vh = view.viewport_extent()
    lh = view.line_height() or 16.0
    target_x = vx + max(0.0, (vw - mw) / 2.0)
    target_y = vy + max(0.0, (vh - mh) / 2.0 - lh)

    best_pt = view.layout_to_text((target_x, target_y))
    best_dx = abs(view.text_to_layout(best_pt)[0] - target_x)
    if best_dx <= lh:
        return best_pt

    # If the target line is blank or short, check nearby lines for one that reaches target_x
    max_y = vy + max(vh * 0.4, lh * 4)
    for step in (1, -1, 2, -2, 3, -3, 4, 5, 6, 7, 8):
        y = target_y + step * lh
        if y < vy or y > min(max_y, vy + vh - lh):
            continue
        pt = view.layout_to_text((target_x, y))
        dx = abs(view.text_to_layout(pt)[0] - target_x)
        if dx < best_dx:
            best_pt, best_dx = pt, dx
            if best_dx <= lh:
                break
    return best_pt

def find_decks(window):
    roots = window.folders()
    decks = []
    for root in roots:
        for dirpath, _, files in os.walk(root):
            for fn in files:
                if fn.endswith('flashcards.md'):
                    decks.append(os.path.join(dirpath, fn))
    return decks

_meta_re = re.compile(r'<!--\s*SR:(!?)([^,>]+),([^,>]+),([^,>]+)\s*-->')

def _read_lines(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read().splitlines(True)
    except:
        return []

def parse_deck(path):
    return _parse_lines(_read_lines(path), path)

def _parse_lines(lines, path):
    n = len(lines)
    i = 0
    cards = []
    while i < n:
        if lines[i].strip() == '':
            i += 1
            continue
        start = i
        j = i
        while j < n and lines[j].strip() != '':
            j += 1
        block = lines[start:j]
        sep = None
        for k, ln in enumerate(block):
            if ln.strip() == '?':
                sep = k
                break
        if sep is not None:
            meta_idx = None
            meta = None
            for kk in range(len(block) - 1, sep, -1):
                m = _meta_re.search(block[kk])
                if m:
                    meta_idx = kk
                    meta = {'flag': m.group(1), 'date': m.group(2).strip(), 'ease': m.group(3).strip(), 'interval': m.group(4).strip()}
                    break
            if meta_idx is not None:
                q = ''.join(block[:sep]).rstrip('\n')
                a = ''.join(block[sep + 1:meta_idx]).rstrip('\n')
                meta_line = start + meta_idx
                insert_line = None
            else:
                q = ''.join(block[:sep]).rstrip('\n')
                a = ''.join(block[sep + 1:]).rstrip('\n')
                meta_line = None
                insert_line = j
            cards.append({'ord': len(cards), 'question': q, 'answer': a, 'file': path, 'meta': meta, 'meta_line': meta_line, 'insert_line': insert_line})
        i = j + 1
    return cards

def _fmt_ease(x):
    try:
        v = float(x)
    except:
        v = 2.5
    if int(v) == v:
        return str(int(v))
    s = ('%.2f' % v).rstrip('0').rstrip('.')
    return s

def calculate_next_meta(prev_meta, rating):
    mapping = {'easy': 5, 'good': 4, 'hard': 2}
    q = mapping.get(rating, 4)
    prev_ease = 2.5
    prev_interval = 0
    if prev_meta:
        try:
            prev_ease = float(prev_meta.get('ease', prev_ease))
        except:
            prev_ease = prev_ease
        try:
            prev_interval = int(float(prev_meta.get('interval', 0)))
        except:
            prev_interval = 0
    if q < 3:
        new_interval = 1
        new_ease = max(1.3, prev_ease - 0.2)
    else:
        if prev_interval <= 0:
            new_interval = 1
        elif prev_interval == 1:
            new_interval = 6
        else:
            new_interval = int(round(prev_interval * prev_ease))
        new_ease = prev_ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)
        if new_ease < 1.3:
            new_ease = 1.3
    nd = date.today() + timedelta(days=new_interval)
    return {'flag': '!', 'date': nd.isoformat(), 'ease': new_ease, 'interval': new_interval}

def write_meta(path, card, new_meta):
    lines = _read_lines(path)
    if not lines:
        return False
    target = None
    for c in _parse_lines(lines, path):
        if c['ord'] == card['ord']:
            target = c
            break
    if target is None:
        return False
    line = '<!--SR:' + new_meta.get('flag','!') + new_meta.get('date','') + ',' + _fmt_ease(new_meta.get('ease','')) + ',' + str(new_meta.get('interval','')) + '-->\n'
    if target['meta_line'] is not None:
        lines[target['meta_line']] = line
    else:
        ins = target['insert_line']
        if ins is None or ins > len(lines):
            ins = len(lines)
            if lines and not lines[-1].endswith('\n'):
                lines[-1] = lines[-1] + '\n'
        lines.insert(ins, line)
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
    except:
        return False
    return True

def is_due(card):
    m = card.get('meta')
    if not m:
        return True
    try:
        return date.fromisoformat(m.get('date', '')) <= date.today()
    except:
        return True

def _md_to_html(s):
    try:
        md = markdown.Markdown(extensions=['fenced_code'], output_format='html')
    except Exception:
        md = markdown.Markdown(output_format='html')
    return md.convert(s)

_SPACER_PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR4nGNgAAIAAAUAAXpeqz8AAAAASUVORK5CYII='

_POPUP_CSS = """
html, body {
    margin: 0;
    padding: 0;
    font-family: system;
}
.card {
    padding: 20px 24px;
    border: 1px solid color(var(--foreground) alpha(0.2));
    border-radius: 6px;
}
.spacer {
    line-height: 1px;
    font-size: 1px;
    margin: 0;
    padding: 0;
}
.question {
    margin-bottom: 16px;
}
.answer {
    margin-top: 16px;
    padding-top: 16px;
    border-top: 1px solid color(var(--foreground) alpha(0.15));
    margin-bottom: 16px;
}
p {
    margin: 0 0 8px 0;
}
pre {
    display: block;
    white-space: pre-wrap;
    padding: 8px 10px;
    margin: 8px 0;
    border-radius: 4px;
    background-color: color(var(--foreground) alpha(0.07));
}
code {
    font-family: monospace;
}
.actions {
    margin-top: 16px;
    padding: 10px 0;
    text-align: center;
}
a.btn {
    padding: 7px 16px;
    border-radius: 4px;
    text-decoration: none;
    font-weight: bold;
    color: #ffffff;
}
a.btn-show { background-color: #4CAF50; }
a.btn-easy { background-color: #4CAF50; }
a.btn-good { background-color: #2196F3; }
a.btn-hard { background-color: #f44336; }
"""

def _render_popup(mw, question_html, answer_html=None):
    spacer_w = max(mw - 56, 300)
    spacer = '<div class="spacer"><img src="%s" width="%d" height="1"></div>' % (_SPACER_PNG, spacer_w)
    if answer_html is None:
        body = (
            spacer
            + '<div class="question">' + question_html + '</div>'
            + '<div class="actions">'
            + '<a class="btn btn-show" href="show">Show Answer</a>'
            + '</div>'
        )
    else:
        body = (
            spacer
            + '<div class="question">' + question_html + '</div>'
            + '<div class="answer">' + answer_html + '</div>'
            + '<div class="actions">'
            + '<a class="btn btn-easy" href="rate:easy">Easy</a>'
            + '&nbsp;&nbsp;'
            + '<a class="btn btn-good" href="rate:good">Good</a>'
            + '&nbsp;&nbsp;'
            + '<a class="btn btn-hard" href="rate:hard">Hard</a>'
            + '</div>'
        )
    return (
        '<body id="spaced-repetition">'
        '<style>' + _POPUP_CSS + '</style>'
        '<div class="card">' + body + '</div>'
        '</body>'
    )

class SrListDecksCommand(sublime_plugin.WindowCommand):
    def run(self):
        decks = find_decks(self.window)
        if not decks:
            sublime.message_dialog('No flashcards.md decks found in project folders.')
            return
        self.decks = decks
        display = []
        for p in decks:
            p = p.split("/")[-1] # display File-name only
            display.append(p)
        self.window.show_quick_panel(display, self.on_done)

    def on_done(self, idx):
        if idx == -1:
            return
        path = self.decks[idx]
        self.window.run_command('sr_practice_deck', {'path': path})

class SrPracticeDeckCommand(sublime_plugin.WindowCommand):
    def run(self, path=None):
        if not path:
            self.window.run_command('sr_list_decks')
            return
        self.path = path
        all_cards = parse_deck(path)
        if not all_cards:
            self.window.run_command('sr_list_decks')
            return
        self.cards = [c for c in all_cards if is_due(c)]
        if not self.cards:
            sublime.message_dialog('No cards due today.')
            self.window.run_command('sr_list_decks')
            return
        self.index = 0
        self.view = self.window.active_view() or self.window.open_file(path)
        sublime.set_timeout(lambda: self.show_card(), 10)

    def show_card(self):
        if self.index >= len(self.cards):
            sublime.message_dialog('Deck finished.')
            self.window.run_command('sr_list_decks')
            return
        card = self.cards[self.index]
        q_html = _md_to_html(card['question'])
        self._show(q_html)

    def _show(self, q_html, a_html=None):
        mw, mh = popup_limits(self.view)
        html_content = _render_popup(mw, q_html, a_html)
        self.view.show_popup(
            html_content,
            location=popup_location(self.view, mw, mh),
            on_navigate=self.on_nav,
            max_width=mw,
            max_height=mh
        )

    def on_nav(self, href):
        if href == 'show':
            self.show_answer()
        elif href.startswith('rate:'):
            rating = href.split(':', 1)[1]
            self.rate_and_continue(rating)

    def show_answer(self):
        card = self.cards[self.index]
        q_html = _md_to_html(card['question'])
        a_html = _md_to_html(card['answer'])
        self._show(q_html, a_html)

    def rate_and_continue(self, rating):
        card = self.cards[self.index]
        new_meta = calculate_next_meta(card.get('meta'), rating)
        if not write_meta(self.path, card, new_meta):
            sublime.error_message('Failed to save rating for card %d.' % (self.index + 1))
        self.index += 1
        sublime.set_timeout(lambda: self.show_card(), 10)