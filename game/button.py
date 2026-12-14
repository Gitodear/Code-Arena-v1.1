import pygame


class Button:
    """Clean studio button with hover highlight, subtle border, and optional disabled state."""

    def __init__(self, x, y, w, h, text, color, text_color=(245, 248, 252), border_color=None):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.color = color
        self.text_color = text_color
        self.border_color = border_color
        self.enabled = True

    def is_clicked(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def draw(self, screen, font, mouse_pos=None):
        hovered = self.enabled and mouse_pos is not None and self.rect.collidepoint(mouse_pos)
        if not self.enabled:
            bg = (46, 50, 58)
            fg = (115, 122, 134)
        elif hovered:
            bg = tuple(min(255, c + 18) for c in self.color)
            fg = self.text_color
        else:
            bg = self.color
            fg = self.text_color

        pygame.draw.rect(screen, bg, self.rect, border_radius=7)
        bcol = self.border_color if self.border_color else tuple(min(255, c + 24) for c in bg)
        pygame.draw.rect(screen, bcol, self.rect, 1, border_radius=7)

        text_surf = font.render(self.text, True, fg)
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
