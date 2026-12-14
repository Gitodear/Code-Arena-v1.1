import re
import pygame

KEYWORDS = {
    "def", "if", "elif", "else", "while", "for", "return", "True", "False", "None",
    "and", "or", "not", "in", "import", "from", "break", "continue", "pass", "class",
    "try", "except", "finally", "lambda", "is", "yield", "with", "as", "raise",
}

BUILTINS = {
    "range", "len", "int", "float", "str", "bool", "abs", "min", "max", "sum",
    "sorted", "enumerate", "list", "dict", "tuple", "set", "zip", "reversed",
    "round", "any", "all", "isinstance", "print", "api",
}

TOKEN_RE = re.compile(
    r"(?P<comment>#.*)"
    r"|(?P<string>'[^']*'|\"[^\"]*\")"
    r"|(?P<number>\b\d+\.?\d*\b)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op>[^\sA-Za-z0-9_]+)"
    r"|(?P<space>\s+)"
)

COLOR_DEFAULT = (224, 228, 236)
COLOR_KEYWORD = (198, 136, 226)
COLOR_BUILTIN = (114, 196, 245)
COLOR_STRING = (224, 168, 120)
COLOR_NUMBER = (168, 214, 152)
COLOR_COMMENT = (108, 132, 114)

AUTO_PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}


def tokenize(line):
    tokens = []
    for m in TOKEN_RE.finditer(line):
        kind = m.lastgroup
        text = m.group()
        if kind == "comment":
            tokens.append((text, COLOR_COMMENT))
        elif kind == "string":
            tokens.append((text, COLOR_STRING))
        elif kind == "number":
            tokens.append((text, COLOR_NUMBER))
        elif kind == "name":
            if text in KEYWORDS:
                color = COLOR_KEYWORD
            elif text in BUILTINS:
                color = COLOR_BUILTIN
            else:
                color = COLOR_DEFAULT
            tokens.append((text, color))
        else:
            tokens.append((text, COLOR_DEFAULT))
    return tokens


class CodeEditor:
    """IDE-grade Python editor: key-repeat, drag/Shift selection, Ctrl+A/C/X/V/Z/Y/D/Slash, word jump/delete, auto-indent."""

    def __init__(self, x, y, width, height, font, initial_code=""):
        self.rect = pygame.Rect(x, y, width, height)
        self.font = font
        self.lines = initial_code.split("\n") if initial_code else [""]
        self.active_line = 0
        self.col = 0
        self.sel_anchor = None  # (line, col) or None
        self.dragging = False
        self.line_height = 20
        self.gutter_width = 42
        self.scroll = 0
        self.cursor_blink = 0.0
        self.flash = 0.0
        self.focused = True
        self._undo_stack = []
        self._redo_stack = []
        self._last_click_time = 0
        self._click_count = 0

    def get_code(self):
        return "\n".join(self.lines)

    def set_code(self, code_str):
        self._push_undo()
        self.lines = code_str.split("\n") if code_str else [""]
        self.active_line = 0
        self.col = 0
        self.sel_anchor = None
        self.scroll = 0
        self._touch()

    def _push_undo(self):
        snapshot = (list(self.lines), self.active_line, self.col)
        if not self._undo_stack or self._undo_stack[-1][0] != snapshot[0]:
            self._undo_stack.append(snapshot)
            if len(self._undo_stack) > 100:
                self._undo_stack.pop(0)
            self._redo_stack.clear()

    def _undo(self):
        if not self._undo_stack:
            return
        self._redo_stack.append((list(self.lines), self.active_line, self.col))
        self.lines, self.active_line, self.col = self._undo_stack.pop()
        self.sel_anchor = None
        self._ensure_visible()

    def _redo(self):
        if not self._redo_stack:
            return
        self._undo_stack.append((list(self.lines), self.active_line, self.col))
        self.lines, self.active_line, self.col = self._redo_stack.pop()
        self.sel_anchor = None
        self._ensure_visible()

    def _has_selection(self):
        return self.sel_anchor is not None and self.sel_anchor != (self.active_line, self.col)

    def _sel_bounds(self):
        if not self._has_selection():
            return None
        p1 = self.sel_anchor
        p2 = (self.active_line, self.col)
        return (p1, p2) if p1 <= p2 else (p2, p1)

    def _get_selected_text(self):
        bounds = self._sel_bounds()
        if not bounds:
            return ""
        (l1, c1), (l2, c2) = bounds
        if l1 == l2:
            return self.lines[l1][c1:c2]
        parts = [self.lines[l1][c1:]]
        parts.extend(self.lines[l1 + 1:l2])
        parts.append(self.lines[l2][:c2])
        return "\n".join(parts)

    def _delete_selection(self):
        bounds = self._sel_bounds()
        if not bounds:
            return False
        (l1, c1), (l2, c2) = bounds
        self.lines[l1] = self.lines[l1][:c1] + self.lines[l2][c2:]
        del self.lines[l1 + 1:l2 + 1]
        self.active_line = l1
        self.col = c1
        self.sel_anchor = None
        return True

    def _visible_lines(self):
        return max(1, (self.rect.height - 12) // self.line_height)

    def _ensure_visible(self):
        visible = self._visible_lines()
        if self.active_line < self.scroll:
            self.scroll = self.active_line
        elif self.active_line >= self.scroll + visible:
            self.scroll = self.active_line - visible + 1

    def _touch(self):
        self.flash = 1.0
        self.cursor_blink = 0.0

    def _clamp_col(self):
        self.col = max(0, min(self.col, len(self.lines[self.active_line])))

    def _word_left(self, line, col):
        i = col
        while i > 0 and line[i - 1].isspace():
            i -= 1
        while i > 0 and (line[i - 1].isalnum() or line[i - 1] == "_"):
            i -= 1
        if i == col and i > 0:
            i -= 1
        return i

    def _word_right(self, line, col):
        n = len(line)
        i = col
        while i < n and (line[i].isalnum() or line[i] == "_"):
            i += 1
        while i < n and line[i].isspace():
            i += 1
        if i == col and i < n:
            i += 1
        return i

    def _insert(self, text):
        self._push_undo()
        self._delete_selection()
        line = self.lines[self.active_line]
        before, after = line[:self.col], line[self.col:]
        parts = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").split("\n")
        if len(parts) == 1:
            self.lines[self.active_line] = before + parts[0] + after
            self.col += len(parts[0])
        else:
            self.lines[self.active_line] = before + parts[0]
            new = parts[1:-1] + [parts[-1] + after]
            self.lines[self.active_line + 1:self.active_line + 1] = new
            self.active_line += len(parts) - 1
            self.col = len(parts[-1])
        self._touch()

    def _put_clipboard(self, text):
        try:
            if hasattr(pygame.scrap, "put_text"):
                pygame.scrap.put_text(text)
            else:
                if not pygame.scrap.get_init():
                    pygame.scrap.init()
                pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
        except Exception:
            pass

    def _paste(self):
        try:
            if hasattr(pygame.scrap, "get_text"):
                text = pygame.scrap.get_text()
            else:
                if not pygame.scrap.get_init():
                    pygame.scrap.init()
                raw = pygame.scrap.get(pygame.SCRAP_TEXT)
                text = raw.decode("utf-8", "ignore").rstrip("\x00") if raw else ""
        except Exception:
            text = ""
        if text:
            self._insert(text)

    def _pos_from_mouse(self, pos):
        row = (pos[1] - self.rect.y - 6) // self.line_height
        line_idx = max(0, min(len(self.lines) - 1, self.scroll + row))
        px = max(0, pos[0] - (self.rect.x + self.gutter_width + 8))
        line = self.lines[line_idx]
        col = len(line)
        for i in range(len(line) + 1):
            if self.font.size(line[:i])[0] >= px:
                if i > 0 and px < (self.font.size(line[:i - 1])[0] + self.font.size(line[:i])[0]) / 2:
                    col = i - 1
                else:
                    col = i
                break
        return line_idx, col

    def handle_event(self, event):
        if event.type == pygame.MOUSEWHEEL:
            if self.rect.collidepoint(pygame.mouse.get_pos()):
                max_scroll = max(0, len(self.lines) - self._visible_lines())
                self.scroll = max(0, min(max_scroll, self.scroll - event.y * 3))
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.focused = True
                now = pygame.time.get_ticks()
                if now - self._last_click_time < 340:
                    self._click_count = (self._click_count % 3) + 1
                else:
                    self._click_count = 1
                self._last_click_time = now

                line_idx, col = self._pos_from_mouse(event.pos)
                self.active_line = line_idx
                self.col = col
                line = self.lines[line_idx]
                if self._click_count == 2:
                    # Double-click selects word
                    s = self._word_left(line, col)
                    e = col
                    while e < len(line) and (line[e].isalnum() or line[e] == "_"):
                        e += 1
                    self.sel_anchor = (line_idx, s)
                    self.col = e
                elif self._click_count == 3:
                    # Triple-click selects whole line
                    self.sel_anchor = (line_idx, 0)
                    self.col = len(line)
                else:
                    if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                        if self.sel_anchor is None:
                            self.sel_anchor = (line_idx, col)
                    else:
                        self.sel_anchor = (line_idx, col)
                    self.dragging = True
                self.cursor_blink = 0.0
            else:
                self.focused = False
                self.dragging = False
            return

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
            if self.sel_anchor == (self.active_line, self.col):
                self.sel_anchor = None
            return

        if event.type == pygame.MOUSEMOTION and self.dragging and self.focused:
            line_idx, col = self._pos_from_mouse(event.pos)
            self.active_line = line_idx
            self.col = col
            self.cursor_blink = 0.0
            self._ensure_visible()
            return

        if not self.focused:
            return

        if event.type == pygame.TEXTINPUT:
            ch = event.text
            # Auto-close matching brackets/quotes when typing single char at end or before space
            line = self.lines[self.active_line]
            if len(ch) == 1 and ch in AUTO_PAIRS and not self._has_selection():
                after = line[self.col:]
                if after == "" or after[0] in " \t)]}:,":
                    self._insert(ch + AUTO_PAIRS[ch])
                    self.col -= 1
                    self._ensure_visible()
                    return
            self._insert(ch)
            self._ensure_visible()
            return

        if event.type != pygame.KEYDOWN:
            return

        ctrl = bool(event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META))
        shift = bool(event.mod & pygame.KMOD_SHIFT)
        line = self.lines[self.active_line]

        if ctrl and event.key == pygame.K_a:
            self.sel_anchor = (0, 0)
            self.active_line = len(self.lines) - 1
            self.col = len(self.lines[self.active_line])
        elif ctrl and event.key == pygame.K_v:
            self._paste()
        elif ctrl and event.key == pygame.K_c:
            txt = self._get_selected_text() if self._has_selection() else self.lines[self.active_line]
            self._put_clipboard(txt)
        elif ctrl and event.key == pygame.K_x:
            self._push_undo()
            if self._has_selection():
                self._put_clipboard(self._get_selected_text())
                self._delete_selection()
            else:
                self._put_clipboard(self.lines[self.active_line] + "\n")
                if len(self.lines) > 1:
                    self.lines.pop(self.active_line)
                    self.active_line = min(self.active_line, len(self.lines) - 1)
                else:
                    self.lines[0] = ""
                self._clamp_col()
            self._touch()
        elif ctrl and event.key == pygame.K_z:
            self._undo()
        elif ctrl and event.key == pygame.K_y:
            self._redo()
        elif ctrl and event.key == pygame.K_d:
            # Duplicate current line
            self._push_undo()
            self.lines.insert(self.active_line + 1, line)
            self.active_line += 1
            self.sel_anchor = None
            self._touch()
        elif ctrl and event.key == pygame.K_SLASH:
            # Toggle # comment on current line
            self._push_undo()
            stripped = line.lstrip(" ")
            indent = len(line) - len(stripped)
            if stripped.startswith("# "):
                self.lines[self.active_line] = " " * indent + stripped[2:]
            elif stripped.startswith("#"):
                self.lines[self.active_line] = " " * indent + stripped[1:]
            else:
                self.lines[self.active_line] = " " * indent + "# " + stripped
            self._clamp_col()
            self._touch()
        elif ctrl and shift and event.key == pygame.K_k:
            # Delete entire line
            self._push_undo()
            if len(self.lines) > 1:
                self.lines.pop(self.active_line)
                self.active_line = min(self.active_line, len(self.lines) - 1)
            else:
                self.lines[0] = ""
            self.sel_anchor = None
            self._clamp_col()
            self._touch()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            before = line[:self.col]
            indent = len(before) - len(before.lstrip(" "))
            if before.rstrip().endswith(":"):
                indent += 4
            self._insert("\n" + " " * indent)
        elif event.key == pygame.K_BACKSPACE:
            self._push_undo()
            if self._delete_selection():
                pass
            elif ctrl and self.col > 0:
                target = self._word_left(line, self.col)
                self.lines[self.active_line] = line[:target] + line[self.col:]
                self.col = target
            elif self.col > 0:
                n = 4 if line[:self.col].strip() == "" and self.col % 4 == 0 else 1
                self.lines[self.active_line] = line[:self.col - n] + line[self.col:]
                self.col -= n
            elif self.active_line > 0:
                prev = self.lines[self.active_line - 1]
                self.lines[self.active_line - 1] = prev + line
                self.lines.pop(self.active_line)
                self.active_line -= 1
                self.col = len(prev)
            self._touch()
        elif event.key == pygame.K_DELETE:
            self._push_undo()
            if self._delete_selection():
                pass
            elif ctrl and self.col < len(line):
                target = self._word_right(line, self.col)
                self.lines[self.active_line] = line[:self.col] + line[target:]
            elif self.col < len(line):
                self.lines[self.active_line] = line[:self.col] + line[self.col + 1:]
            elif self.active_line < len(self.lines) - 1:
                self.lines[self.active_line] = line + self.lines.pop(self.active_line + 1)
            self._touch()
        elif event.key == pygame.K_TAB:
            if shift and line.startswith("    "):
                self._push_undo()
                self.lines[self.active_line] = line[4:]
                self.col = max(0, self.col - 4)
                self._touch()
            else:
                self._insert("    ")
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_HOME, pygame.K_END):
            if shift:
                if self.sel_anchor is None:
                    self.sel_anchor = (self.active_line, self.col)
            else:
                self.sel_anchor = None

            if event.key == pygame.K_LEFT:
                if ctrl and self.col > 0:
                    self.col = self._word_left(line, self.col)
                elif self.col > 0:
                    self.col -= 1
                elif self.active_line > 0:
                    self.active_line -= 1
                    self.col = len(self.lines[self.active_line])
            elif event.key == pygame.K_RIGHT:
                if ctrl and self.col < len(line):
                    self.col = self._word_right(line, self.col)
                elif self.col < len(line):
                    self.col += 1
                elif self.active_line < len(self.lines) - 1:
                    self.active_line += 1
                    self.col = 0
            elif event.key == pygame.K_UP and self.active_line > 0:
                self.active_line -= 1
                self._clamp_col()
            elif event.key == pygame.K_DOWN and self.active_line < len(self.lines) - 1:
                self.active_line += 1
                self._clamp_col()
            elif event.key == pygame.K_HOME:
                stripped = len(line) - len(line.lstrip(" "))
                self.col = stripped if self.col != stripped else 0
            elif event.key == pygame.K_END:
                self.col = len(line)

        self.cursor_blink = 0.0
        self._ensure_visible()

    def update(self, dt):
        self.cursor_blink += dt
        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt * 4)

    def draw(self, screen, executing_line=None):
        pygame.draw.rect(screen, (22, 25, 31), self.rect, border_radius=8)
        border_col = (82, 128, 178) if self.focused else (50, 56, 68)
        pygame.draw.rect(screen, border_col, self.rect, 1, border_radius=8)

        clip = screen.get_clip()
        screen.set_clip(self.rect.inflate(-2, -2))

        gutter_rect = pygame.Rect(self.rect.x, self.rect.y, self.gutter_width, self.rect.height)
        pygame.draw.rect(screen, (18, 21, 26), gutter_rect)
        pygame.draw.line(
            screen, (40, 46, 56),
            (self.rect.x + self.gutter_width, self.rect.y),
            (self.rect.x + self.gutter_width, self.rect.bottom), 1
        )

        visible = self._visible_lines()
        sel_bounds = self._sel_bounds()

        if executing_line is not None:
            exec_row = (executing_line - 1) - self.scroll
            if 0 <= exec_row < visible:
                ey = self.rect.y + 6 + exec_row * self.line_height
                ehl = pygame.Surface((self.rect.width - self.gutter_width - 4, self.line_height), pygame.SRCALPHA)
                ehl.fill((66, 200, 122, 34))
                screen.blit(ehl, (self.rect.x + self.gutter_width + 2, ey))

        active_row = self.active_line - self.scroll
        if self.focused and 0 <= active_row < visible and not sel_bounds:
            hy = self.rect.y + 6 + active_row * self.line_height
            hl = pygame.Surface((self.rect.width - self.gutter_width - 4, self.line_height), pygame.SRCALPHA)
            alpha = 20 + int(self.flash * 40)
            hl.fill((110, 178, 255, alpha))
            screen.blit(hl, (self.rect.x + self.gutter_width + 2, hy))

        text_x = self.rect.x + self.gutter_width + 8
        for row in range(visible):
            i = self.scroll + row
            if i >= len(self.lines):
                break
            y = self.rect.y + 6 + row * self.line_height
            is_exec = (executing_line is not None and i == executing_line - 1)
            if is_exec:
                num_color = (110, 232, 152)
            elif i == self.active_line:
                num_color = (160, 205, 250)
            else:
                num_color = (78, 86, 100)
            num_surf = self.font.render(str(i + 1).rjust(3), True, num_color)
            screen.blit(num_surf, (self.rect.x + 5, y))

            # Draw selection background if this line is selected
            if sel_bounds:
                (l1, c1), (l2, c2) = sel_bounds
                if l1 <= i <= l2:
                    sc1 = c1 if i == l1 else 0
                    sc2 = c2 if i == l2 else len(self.lines[i])
                    sx1 = text_x + self.font.size(self.lines[i][:sc1])[0]
                    sx2 = text_x + self.font.size(self.lines[i][:sc2])[0]
                    if i < l2:
                        sx2 += 8
                    if sx2 > sx1:
                        pygame.draw.rect(screen, (52, 92, 148), (sx1, y, sx2 - sx1, self.line_height - 1), border_radius=2)

            x = text_x
            for text, color in tokenize(self.lines[i]):
                seg = self.font.render(text, True, color)
                screen.blit(seg, (x, y))
                x += seg.get_width()

            if self.focused and i == self.active_line and (self.cursor_blink % 1.0) < 0.55:
                cx = text_x + self.font.size(self.lines[i][:self.col])[0]
                pygame.draw.line(screen, (236, 240, 248), (cx + 1, y + 1), (cx + 1, y + 17), 2)

        if len(self.lines) > visible:
            bar_h = max(24, int(self.rect.height * visible / len(self.lines)))
            max_scroll = max(1, len(self.lines) - visible)
            bar_y = self.rect.y + 4 + int((self.rect.height - 8 - bar_h) * (self.scroll / max_scroll))
            pygame.draw.rect(
                screen, (72, 80, 96),
                (self.rect.right - 7, bar_y, 4, bar_h), border_radius=2
            )

        screen.set_clip(clip)
