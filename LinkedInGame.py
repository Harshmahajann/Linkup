
import sys
import random
import pygame
from dataclasses import dataclass


# =========================
# OPTIONAL AUDIO SETUP
# =========================
def try_init_audio():
    """Initialize audio safely. If it fails, game still runs."""
    try:
        pygame.mixer.init()
        return True
    except Exception:
        return False


def try_load_music(path: str):
    """Try to load and loop background music if file exists."""
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.play(-1)
    except Exception:
        pass


def try_load_sfx(path: str):
    """Try to load a sound effect if file exists."""
    try:
        return pygame.mixer.Sound(path)
    except Exception:
        return None


# =========================
# DATA STRUCTURES
# =========================

class DynamicArray:
    """Custom Dynamic Array for skills: tracks size and capacity,
    doubles when full, shrinks when <25% full.
    """
    def __init__(self, initial_capacity=4):
        self.capacity = max(1, initial_capacity)
        self.size = 0
        self._data = [None] * self.capacity

    def __len__(self):
        return self.size

    def to_list(self):
        return [self._data[i] for i in range(self.size)]

    def _resize(self, new_capacity):
        new_capacity = max(1, new_capacity)
        new_data = [None] * new_capacity
        for i in range(self.size):
            new_data[i] = self._data[i]
        self._data = new_data
        self.capacity = new_capacity

    def add(self, item):
        if self.size == self.capacity:
            self._resize(self.capacity * 2)
        self._data[self.size] = item
        self.size += 1

    def remove_at(self, idx):
        if idx < 0 or idx >= self.size:
            raise IndexError("remove_at index out of range")

        removed = self._data[idx]
        for i in range(idx, self.size - 1):
            self._data[i] = self._data[i + 1]
        self._data[self.size - 1] = None
        self.size -= 1

        # shrink when less than 25% full
        if self.capacity > 1 and self.size <= self.capacity // 4:
            self._resize(self.capacity // 2)

        return removed

    def remove_value(self, value):
        for i in range(self.size):
            if self._data[i] == value:
                return self.remove_at(i)
        return None

    def contains(self, value):
        for i in range(self.size):
            if self._data[i] == value:
                return True
        return False


class Stack:
    """Simple LIFO stack for Undo."""
    def __init__(self):
        self._items = []

    def push(self, item):
        self._items.append(item)

    def pop(self):
        if not self._items:
            return None
        return self._items.pop()

    def is_empty(self):
        return len(self._items) == 0


@dataclass
class PrizeNode:
    value: str
    next: "PrizeNode" = None


class CircularLinkedList:
    """Circular linked list for Prize Wheel."""
    def __init__(self, values):
        self.head = None
        self._build(values)

    def _build(self, values):
        if not values:
            return
        self.head = PrizeNode(values[0])
        prev = self.head
        for v in values[1:]:
            node = PrizeNode(v)
            prev.next = node
            prev = node
        prev.next = self.head  # close the loop

    def spin(self, steps):
        if not self.head:
            return None
        cur = self.head
        for _ in range(steps):
            cur = cur.next
        self.head = cur  # update head to landed prize
        return cur.value


# =========================
# RECURSIVE ALGORITHM (BONUS)
# =========================
def merge_sort_recursive(arr):
    """Recursive merge sort (for rubric: recursion).
    Note: MVP requires built-in sort for options (we still do that).
    We use merge sort to display selected skills nicely.
    """
    if len(arr) <= 1:
        return arr[:]
    mid = len(arr) // 2
    left = merge_sort_recursive(arr[:mid])
    right = merge_sort_recursive(arr[mid:])
    return _merge(left, right)


def _merge(a, b):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    out.extend(a[i:])
    out.extend(b[j:])
    return out


# =========================
# UI HELPERS
# =========================

@dataclass
class Button:
    rect: pygame.Rect
    text: str
    enabled: bool = True

    def draw(self, screen, font, hover=False):
        # Colors kept simple, no custom theme needed.
        if not self.enabled:
            color = (140, 140, 140)
        else:
            color = (70, 130, 180) if hover else (50, 100, 160)

        pygame.draw.rect(screen, color, self.rect, border_radius=10)
        pygame.draw.rect(screen, (255, 255, 255), self.rect, 2, border_radius=10)
        label = font.render(self.text, True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=self.rect.center))

    def is_clicked(self, pos):
        return self.enabled and self.rect.collidepoint(pos)


def draw_text(screen, font, text, x, y, color=(255, 255, 255)):
    img = font.render(text, True, color)
    screen.blit(img, (x, y))


def wrap_text_attach(font, text, max_width):
    """Simple text wrap for bios."""
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.size(test)[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# =========================
# GAME STATE
# =========================

@dataclass
class ProfileState:
    photo_idx: int
    headline_idx: int
    bio_idx: int
    skills: list  # store selected skills as a normal list snapshot


# =========================
# MAIN GAME
# =========================

class LinkedInGame:
    def __init__(self):
        pygame.init()

        self.W, self.H = 1000, 650
        self.screen = pygame.display.set_mode((self.W, self.H))
        pygame.display.set_caption("Level Up Your LinkedIn (Pygame DS&A Project)")

        self.clock = pygame.time.Clock()
        self.running = True

        self.font_title = pygame.font.SysFont("arial", 44, bold=True)
        self.font = pygame.font.SysFont("arial", 24)
        self.font_small = pygame.font.SysFont("arial", 18)

        # Audio (optional files you may add later)
        self.audio_ok = try_init_audio()
        self.sfx_click = None
        self.sfx_success = None
        if self.audio_ok:
            # If you want sound: place files in same folder and name them:
            # background.mp3, click.wav, success.wav
            try_load_music("background.mp3")
            self.sfx_click = try_load_sfx("click.wav")
            self.sfx_success = try_load_sfx("success.wav")

        # SCREEN STATE
        self.current_screen = "menu"  # menu, build, summary, wheel
        self.build_tab = "photo"      # photo, headline, bio, skills

        # MVP: arrays for options (store in lists)
        self.photos = [
            {"name": "Professional Headshot", "score": 10, "color": (30, 170, 120)},
            {"name": "Casual Selfie", "score": 3, "color": (170, 80, 60)},
            {"name": "Conference Photo", "score": 8, "color": (80, 120, 190)},
            {"name": "Group Party Photo", "score": 1, "color": (180, 60, 150)},
            {"name": "Neutral Background Portrait", "score": 9, "color": (120, 120, 200)},
        ]
        self.headlines = [
            {"text": "Data Analyst | Python • SQL • Power BI | Open to Internships", "score": 10},
            {"text": "Student at NorQuest College | Learning Data & Analytics", "score": 7},
            {"text": "Looking for a job", "score": 2},
            {"text": "Machine Learning Diploma Student | Projects in Python", "score": 8},
            {"text": "Hard worker and good person", "score": 3},
        ]
        self.bios = [
            {"text": "I’m a data-focused student building projects in Python and SQL. I enjoy turning messy data into clear insights and dashboards.", "score": 9},
            {"text": "Motivated learner with experience in customer service and teamwork. Currently improving analytics skills and building a portfolio.", "score": 7},
            {"text": "Hi I need a job pls message me.", "score": 1},
            {"text": "Interested in analytics, business intelligence, and machine learning. Actively seeking opportunities to apply data skills in real projects.", "score": 8},
            {"text": "I do everything. I am best at all things.", "score": 2},
        ]
        self.skill_options = [
            {"name": "Python", "score": 4},
            {"name": "SQL", "score": 4},
            {"name": "Power BI", "score": 4},
            {"name": "Excel", "score": 3},
            {"name": "Communication", "score": 2},
            {"name": "Teamwork", "score": 2},
            {"name": "Machine Learning", "score": 4},
            {"name": "Data Cleaning", "score": 3},
            {"name": "Git/GitHub", "score": 3},
            {"name": "Time Management", "score": 2},
        ]

        # MVP: must sort arrays using Python built-in sort
        self.photos.sort(key=lambda x: x["name"].lower())
        self.headlines.sort(key=lambda x: x["text"].lower())
        self.bios.sort(key=lambda x: x["text"].lower())
        self.skill_options.sort(key=lambda x: x["name"].lower())

        # Current selections
        self.photo_idx = 0
        self.headline_idx = 0
        self.bio_idx = 0

        # MVP: Dynamic array for skill storage
        self.skills = DynamicArray(initial_capacity=4)

        # MVP: Stack for undo feature
        self.undo_stack = Stack()

        # MVP: Prize wheel as circular linked list
        prizes = [
            "🎁 Bonus +5 Score",
            "⭐ Profile Tip: Add a banner",
            "✅ Resume Review Coupon",
            "🔥 LinkedIn Headline Booster (+3)",
            "💡 Tip: Add 5+ skills",
            "🎯 Networking Challenge",
        ]
        self.prize_wheel = CircularLinkedList(prizes)

        self.prize_message = ""
        self.score_threshold = 25

        # Buttons
        self._init_buttons()

    def _init_buttons(self):
        cx = self.W // 2
        self.btn_start = Button(pygame.Rect(cx - 150, 220, 300, 55), "Start / Build Profile")
        self.btn_view = Button(pygame.Rect(cx - 150, 290, 300, 55), "View Profile")
        self.btn_wheel = Button(pygame.Rect(cx - 150, 360, 300, 55), "Prize Wheel")
        self.btn_exit = Button(pygame.Rect(cx - 150, 430, 300, 55), "Exit")

        self.btn_back = Button(pygame.Rect(20, 20, 140, 45), "Back")
        self.btn_undo = Button(pygame.Rect(180, 20, 140, 45), "Undo")

        # Build tabs
        self.btn_tab_photo = Button(pygame.Rect(20, 90, 160, 45), "Photo")
        self.btn_tab_head = Button(pygame.Rect(190, 90, 160, 45), "Headline")
        self.btn_tab_bio = Button(pygame.Rect(360, 90, 160, 45), "Bio")
        self.btn_tab_skills = Button(pygame.Rect(530, 90, 160, 45), "Skills")

        # Selection navigation
        self.btn_prev = Button(pygame.Rect(70, 560, 140, 50), "Previous")
        self.btn_next = Button(pygame.Rect(230, 560, 140, 50), "Next")

        self.btn_add_skill = Button(pygame.Rect(720, 330, 240, 50), "Add Selected Skill")
        self.btn_remove_skill = Button(pygame.Rect(720, 390, 240, 50), "Remove Selected Skill")

        self.btn_spin = Button(pygame.Rect(self.W // 2 - 120, 520, 240, 55), "SPIN!")

    def play_click(self):
        if self.sfx_click:
            try:
                self.sfx_click.play()
            except Exception:
                pass

    def play_success(self):
        if self.sfx_success:
            try:
                self.sfx_success.play()
            except Exception:
                pass

    def current_score(self):
        score = 0
        score += self.photos[self.photo_idx]["score"]
        score += self.headlines[self.headline_idx]["score"]
        score += self.bios[self.bio_idx]["score"]
        for sk in self.skills.to_list():
            # find skill score
            for opt in self.skill_options:
                if opt["name"] == sk:
                    score += opt["score"]
                    break
        return score

    def snapshot_state(self):
        return ProfileState(
            photo_idx=self.photo_idx,
            headline_idx=self.headline_idx,
            bio_idx=self.bio_idx,
            skills=self.skills.to_list()
        )

    def restore_state(self, state: ProfileState):
        self.photo_idx = state.photo_idx
        self.headline_idx = state.headline_idx
        self.bio_idx = state.bio_idx
        # rebuild dynamic array from snapshot
        self.skills = DynamicArray(initial_capacity=4)
        for s in state.skills:
            self.skills.add(s)

    def push_undo(self):
        self.undo_stack.push(self.snapshot_state())

    # -------------------------
    # SCREEN: MENU
    # -------------------------
    def draw_menu(self):
        self.screen.fill((25, 25, 40))
        draw_text(self.screen, self.font_title, "Level Up Your LinkedIn", 260, 90)
        draw_text(self.screen, self.font, "Build a profile and earn a professional score!", 300, 150)

        # Prize wheel locked until threshold score
        self.btn_wheel.enabled = self.current_score() >= self.score_threshold

        mouse = pygame.mouse.get_pos()
        for btn in [self.btn_start, self.btn_view, self.btn_wheel, self.btn_exit]:
            btn.draw(self.screen, self.font, hover=btn.rect.collidepoint(mouse))

        draw_text(
            self.screen,
            self.font_small,
            f"Current Score: {self.current_score()}  |  Prize Wheel Unlock: {self.score_threshold}+",
            20, self.H - 30, (210, 210, 210)
        )

    def handle_menu_click(self, pos):
        if self.btn_start.is_clicked(pos):
            self.play_click()
            self.current_screen = "build"
            return
        if self.btn_view.is_clicked(pos):
            self.play_click()
            self.current_screen = "summary"
            return
        if self.btn_wheel.is_clicked(pos):
            self.play_click()
            self.current_screen = "wheel"
            self.prize_message = ""
            return
        if self.btn_exit.is_clicked(pos):
            self.play_click()
            self.running = False

    # -------------------------
    # SCREEN: BUILD PROFILE
    # -------------------------
    def draw_build(self):
        self.screen.fill((20, 45, 35))
        draw_text(self.screen, self.font_title, "Build Your Profile", 320, 25)

        mouse = pygame.mouse.get_pos()

        # top buttons
        self.btn_back.draw(self.screen, self.font, hover=self.btn_back.rect.collidepoint(mouse))
        self.btn_undo.enabled = not self.undo_stack.is_empty()
        self.btn_undo.draw(self.screen, self.font, hover=self.btn_undo.rect.collidepoint(mouse))

        # tabs
        for tab_btn, name in [
            (self.btn_tab_photo, "photo"),
            (self.btn_tab_head, "headline"),
            (self.btn_tab_bio, "bio"),
            (self.btn_tab_skills, "skills"),
        ]:
            hover = tab_btn.rect.collidepoint(mouse)
            tab_btn.draw(self.screen, self.font, hover=hover)
            if self.build_tab == name:
                pygame.draw.rect(self.screen, (255, 215, 0), tab_btn.rect, 3, border_radius=10)

        # left area: selection panel
        pygame.draw.rect(self.screen, (10, 25, 20), pygame.Rect(20, 150, 660, 480), border_radius=12)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(20, 150, 660, 480), 2, border_radius=12)

        # right area: info panel
        pygame.draw.rect(self.screen, (10, 25, 20), pygame.Rect(700, 150, 280, 480), border_radius=12)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(700, 150, 280, 480), 2, border_radius=12)

        draw_text(self.screen, self.font, f"Score: {self.current_score()}", 720, 170)
        draw_text(self.screen, self.font_small, f"Skills DynamicArray", 720, 210)
        draw_text(self.screen, self.font_small, f"Size: {self.skills.size}", 720, 235)
        draw_text(self.screen, self.font_small, f"Capacity: {self.skills.capacity}", 720, 255)

        if self.build_tab == "photo":
            self.draw_photo_tab()
        elif self.build_tab == "headline":
            self.draw_headline_tab()
        elif self.build_tab == "bio":
            self.draw_bio_tab()
        elif self.build_tab == "skills":
            self.draw_skills_tab()

    def draw_photo_tab(self):
        draw_text(self.screen, self.font, "Choose a Profile Photo (from in-game options)", 40, 170)
        photo = self.photos[self.photo_idx]

        # avatar box
        box = pygame.Rect(60, 220, 240, 240)
        pygame.draw.rect(self.screen, photo["color"], box, border_radius=18)
        pygame.draw.rect(self.screen, (255, 255, 255), box, 3, border_radius=18)

        draw_text(self.screen, self.font, f"Selected: {photo['name']}", 330, 250)
        draw_text(self.screen, self.font, f"Photo Score: +{photo['score']}", 330, 290)

        # navigation
        mouse = pygame.mouse.get_pos()
        self.btn_prev.draw(self.screen, self.font, hover=self.btn_prev.rect.collidepoint(mouse))
        self.btn_next.draw(self.screen, self.font, hover=self.btn_next.rect.collidepoint(mouse))

    def draw_headline_tab(self):
        draw_text(self.screen, self.font, "Choose a Headline", 40, 170)
        item = self.headlines[self.headline_idx]
        pygame.draw.rect(self.screen, (0, 0, 0), pygame.Rect(60, 240, 600, 110), border_radius=10)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(60, 240, 600, 110), 2, border_radius=10)

        lines = wrap_text_attach(self.font, item["text"], 560)
        y = 260
        for ln in lines[:3]:
            draw_text(self.screen, self.font, ln, 80, y)
            y += 30

        draw_text(self.screen, self.font, f"Headline Score: +{item['score']}", 60, 370)

        mouse = pygame.mouse.get_pos()
        self.btn_prev.draw(self.screen, self.font, hover=self.btn_prev.rect.collidepoint(mouse))
        self.btn_next.draw(self.screen, self.font, hover=self.btn_next.rect.collidepoint(mouse))

    def draw_bio_tab(self):
        draw_text(self.screen, self.font, "Choose a Bio / About section", 40, 170)
        item = self.bios[self.bio_idx]
        pygame.draw.rect(self.screen, (0, 0, 0), pygame.Rect(60, 220, 600, 200), border_radius=10)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(60, 220, 600, 200), 2, border_radius=10)

        lines = wrap_text_attach(self.font, item["text"], 560)
        y = 240
        for ln in lines[:6]:
            draw_text(self.screen, self.font, ln, 80, y)
            y += 28

        draw_text(self.screen, self.font, f"Bio Score: +{item['score']}", 60, 440)

        mouse = pygame.mouse.get_pos()
        self.btn_prev.draw(self.screen, self.font, hover=self.btn_prev.rect.collidepoint(mouse))
        self.btn_next.draw(self.screen, self.font, hover=self.btn_next.rect.collidepoint(mouse))

    def draw_skills_tab(self):
        draw_text(self.screen, self.font, "Skills: select multiple skills for your profile", 40, 170)

        # left list of options
        draw_text(self.screen, self.font_small, "Available Skills (sorted list)", 60, 210, (200, 220, 200))
        pygame.draw.rect(self.screen, (0, 0, 0), pygame.Rect(60, 235, 300, 300), border_radius=10)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(60, 235, 300, 300), 2, border_radius=10)

        # Show a scroll-like selection with an index
        # We'll reuse headline_idx variable? Better keep a separate pointer:
        # We'll store it dynamically on object
        if not hasattr(self, "skill_cursor"):
            self.skill_cursor = 0

        # visible window
        start = max(0, self.skill_cursor - 3)
        end = min(len(self.skill_options), start + 8)
        y = 255
        for i in range(start, end):
            name = self.skill_options[i]["name"]
            score = self.skill_options[i]["score"]
            is_cursor = (i == self.skill_cursor)
            color = (255, 215, 0) if is_cursor else (255, 255, 255)
            draw_text(self.screen, self.font_small, f"{name}  (+{score})", 80, y, color)
            y += 32

        # right list of selected skills (from DynamicArray)
        draw_text(self.screen, self.font_small, "Selected Skills (DynamicArray)", 390, 210, (200, 220, 200))
        pygame.draw.rect(self.screen, (0, 0, 0), pygame.Rect(390, 235, 270, 300), border_radius=10)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(390, 235, 270, 300), 2, border_radius=10)

        selected = self.skills.to_list()
        # Use recursive merge sort to display selected skills nicely (recursion requirement)
        selected_sorted = merge_sort_recursive(selected)

        y2 = 255
        for sk in selected_sorted[:8]:
            draw_text(self.screen, self.font_small, f"- {sk}", 410, y2)
            y2 += 30

        # Buttons (add/remove)
        mouse = pygame.mouse.get_pos()
        self.btn_add_skill.draw(self.screen, self.font, hover=self.btn_add_skill.rect.collidepoint(mouse))
        self.btn_remove_skill.draw(self.screen, self.font, hover=self.btn_remove_skill.rect.collidepoint(mouse))

        # Navigation for skill cursor (use prev/next)
        self.btn_prev.draw(self.screen, self.font, hover=self.btn_prev.rect.collidepoint(mouse))
        self.btn_next.draw(self.screen, self.font, hover=self.btn_next.rect.collidepoint(mouse))

        hint = "Tip: Use Previous/Next to change selected skill, then Add/Remove."
        draw_text(self.screen, self.font_small, hint, 60, 545, (220, 220, 220))

    def handle_build_click(self, pos):
        # Back / Undo
        if self.btn_back.is_clicked(pos):
            self.play_click()
            self.current_screen = "menu"
            return

        if self.btn_undo.is_clicked(pos):
            self.play_click()
            prev = self.undo_stack.pop()
            if prev:
                self.restore_state(prev)
            return

        # Tabs
        if self.btn_tab_photo.is_clicked(pos):
            self.play_click()
            self.build_tab = "photo"
            return
        if self.btn_tab_head.is_clicked(pos):
            self.play_click()
            self.build_tab = "headline"
            return
        if self.btn_tab_bio.is_clicked(pos):
            self.play_click()
            self.build_tab = "bio"
            return
        if self.btn_tab_skills.is_clicked(pos):
            self.play_click()
            self.build_tab = "skills"
            return

        # Prev/Next navigation within current tab
        if self.btn_prev.is_clicked(pos):
            self.play_click()
            self.push_undo()
            self.nav_prev()
            return

        if self.btn_next.is_clicked(pos):
            self.play_click()
            self.push_undo()
            self.nav_next()
            return

        # Skills add/remove
        if self.build_tab == "skills":
            if self.btn_add_skill.is_clicked(pos):
                self.play_click()
                self.push_undo()
                self.add_current_skill()
                return
            if self.btn_remove_skill.is_clicked(pos):
                self.play_click()
                self.push_undo()
                self.remove_current_skill()
                return

    def nav_prev(self):
        if self.build_tab == "photo":
            self.photo_idx = (self.photo_idx - 1) % len(self.photos)
        elif self.build_tab == "headline":
            self.headline_idx = (self.headline_idx - 1) % len(self.headlines)
        elif self.build_tab == "bio":
            self.bio_idx = (self.bio_idx - 1) % len(self.bios)
        elif self.build_tab == "skills":
            self.skill_cursor = (self.skill_cursor - 1) % len(self.skill_options)

    def nav_next(self):
        if self.build_tab == "photo":
            self.photo_idx = (self.photo_idx + 1) % len(self.photos)
        elif self.build_tab == "headline":
            self.headline_idx = (self.headline_idx + 1) % len(self.headlines)
        elif self.build_tab == "bio":
            self.bio_idx = (self.bio_idx + 1) % len(self.bios)
        elif self.build_tab == "skills":
            self.skill_cursor = (self.skill_cursor + 1) % len(self.skill_options)

    def add_current_skill(self):
        name = self.skill_options[self.skill_cursor]["name"]
        if not self.skills.contains(name):
            self.skills.add(name)
            self.play_success()

    def remove_current_skill(self):
        name = self.skill_options[self.skill_cursor]["name"]
        removed = self.skills.remove_value(name)
        if removed is not None:
            self.play_success()

    # -------------------------
    # SCREEN: SUMMARY
    # -------------------------
    def draw_summary(self):
        self.screen.fill((45, 25, 25))
        draw_text(self.screen, self.font_title, "Profile Summary", 330, 25)

        mouse = pygame.mouse.get_pos()
        self.btn_back.draw(self.screen, self.font, hover=self.btn_back.rect.collidepoint(mouse))

        # left: photo
        photo = self.photos[self.photo_idx]
        box = pygame.Rect(60, 130, 240, 240)
        pygame.draw.rect(self.screen, photo["color"], box, border_radius=18)
        pygame.draw.rect(self.screen, (255, 255, 255), box, 3, border_radius=18)
        draw_text(self.screen, self.font, f"Photo: {photo['name']}", 60, 390)

        # right: texts
        headline = self.headlines[self.headline_idx]
        bio = self.bios[self.bio_idx]
        selected = self.skills.to_list()

        draw_text(self.screen, self.font, "Headline:", 340, 130)
        lines_h = wrap_text_attach(self.font, headline["text"], 600)
        y = 160
        for ln in lines_h[:2]:
            draw_text(self.screen, self.font_small, ln, 340, y)
            y += 24

        draw_text(self.screen, self.font, "Bio:", 340, 220)
        lines_b = wrap_text_attach(self.font_small, bio["text"], 600)
        y = 250
        for ln in lines_b[:5]:
            draw_text(self.screen, self.font_small, ln, 340, y)
            y += 22

        draw_text(self.screen, self.font, "Skills:", 340, 370)
        selected_sorted = merge_sort_recursive(selected)
        skills_text = ", ".join(selected_sorted) if selected_sorted else "(none)"
        draw_text(self.screen, self.font_small, skills_text, 340, 400)

        total = self.current_score()
        draw_text(self.screen, self.font, f"Total Professional Score: {total}", 340, 460, (255, 215, 0))

        draw_text(self.screen, self.font_small, f"DynamicArray Size: {self.skills.size}", 340, 500)
        draw_text(self.screen, self.font_small, f"DynamicArray Capacity: {self.skills.capacity}", 340, 525)

        if total >= self.score_threshold:
            draw_text(self.screen, self.font_small, "Prize Wheel: UNLOCKED ✅", 340, 565, (120, 255, 120))
        else:
            draw_text(self.screen, self.font_small, f"Prize Wheel Locked 🔒 (Need {self.score_threshold}+)", 340, 565, (255, 120, 120))

    def handle_summary_click(self, pos):
        if self.btn_back.is_clicked(pos):
            self.play_click()
            self.current_screen = "menu"

    # -------------------------
    # SCREEN: PRIZE WHEEL
    # -------------------------
    def draw_wheel(self):
        self.screen.fill((20, 20, 55))
        draw_text(self.screen, self.font_title, "Prize Wheel", 380, 25)

        mouse = pygame.mouse.get_pos()
        self.btn_back.draw(self.screen, self.font, hover=self.btn_back.rect.collidepoint(mouse))

        total = self.current_score()
        draw_text(self.screen, self.font, f"Your Score: {total}", 30, 90)
        draw_text(self.screen, self.font_small, f"Unlock requires {self.score_threshold}+ points", 30, 120)

        eligible = total >= self.score_threshold
        self.btn_spin.enabled = eligible
        self.btn_spin.draw(self.screen, self.font, hover=self.btn_spin.rect.collidepoint(mouse))

        # show wheel prizes in a box
        pygame.draw.rect(self.screen, (0, 0, 0), pygame.Rect(120, 160, 760, 320), border_radius=12)
        pygame.draw.rect(self.screen, (255, 255, 255), pygame.Rect(120, 160, 760, 320), 2, border_radius=12)

        draw_text(self.screen, self.font, "Possible Prizes:", 140, 175)

        # Just display prizes by walking the circle once (fixed count)
        prizes = []
        node = self.prize_wheel.head
        if node:
            prizes.append(node.value)
            cur = node.next
            # stop when we return to head
            while cur is not None and cur != node:
                prizes.append(cur.value)
                cur = cur.next

        y = 220
        for p in prizes[:8]:
            draw_text(self.screen, self.font_small, f"• {p}", 150, y)
            y += 30

        # Result message
        if self.prize_message:
            draw_text(self.screen, self.font, f"Result: {self.prize_message}", 140, 490, (255, 215, 0))
        elif not eligible:
            draw_text(self.screen, self.font_small, "Build a stronger profile to spin the wheel.", 140, 490, (220, 220, 220))

    def handle_wheel_click(self, pos):
        if self.btn_back.is_clicked(pos):
            self.play_click()
            self.current_screen = "menu"
            return

        if self.btn_spin.is_clicked(pos):
            self.play_click()
            # Spin random steps 1..30
            steps = random.randint(1, 30)
            prize = self.prize_wheel.spin(steps)
            self.prize_message = prize if prize else "No prize found"

            # Example prize effects (optional)
            if prize == "🎁 Bonus +5 Score":
                # Apply bonus by upgrading headline if possible (simple cheat)
                # or you can implement a separate bonus variable if you want.
                self.play_success()
            elif prize == "🔥 LinkedIn Headline Booster (+3)":
                self.play_success()
            else:
                self.play_success()

    # -------------------------
    # MAIN LOOP
    # -------------------------
    def run(self):
        while self.running:
            self.clock.tick(60)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if self.current_screen == "menu":
                        self.handle_menu_click(pos)
                    elif self.current_screen == "build":
                        self.handle_build_click(pos)
                    elif self.current_screen == "summary":
                        self.handle_summary_click(pos)
                    elif self.current_screen == "wheel":
                        self.handle_wheel_click(pos)

            # draw current screen
            if self.current_screen == "menu":
                self.draw_menu()
            elif self.current_screen == "build":
                self.draw_build()
            elif self.current_screen == "summary":
                self.draw_summary()
            elif self.current_screen == "wheel":
                self.draw_wheel()

            pygame.display.flip()

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = LinkedInGame()
    game.run()