"""Blossom's resizable, zoomable classic desktop interface."""

from pathlib import Path
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import TclError, filedialog, messagebox, simpledialog, ttk
from typing import Optional

from blossom_crypto import (
    InvalidToken,
    VAULT_PATH,
    create_vault_entry,
    empty_vault,
    load_vault,
    migrate_legacy_vault,
    normalize_vault,
    save_vault,
    secure_user_data_directory,
    secure_vault_file,
    vault_exists,
)
from blossom_generator import MIN_PASSWORD_LENGTH, generate_password
from blossom_password_checker import assess_password

BG_PINK = "#FFF0F5"
CARD_WHITE = "#FFFFFF"
ACCENT_PINK = "#FF85A2"
BABY_BLUE = "#BCE7FD"
TEXT_BERRY = "#5C374C"
BORDER_PINK = "#F2C2D0"
CLIPBOARD_CLEAR_SECONDS = 30
STRENGTH_COLORS = (
    "#EAF8FF",
    "#E3F5FE",
    "#DCF2FD",
    "#D5EFFC",
    "#CEECFB",
    "#C7E8FA",
    "#C0E5F9",
    "#B9E2F8",
    "#ABDCF6",
    "#A5D9F5",
    "#B8D4EA",
    "#D4CDE5",
    "#FFB3C6",
    "#FF85A2",
    "#FF4D88",
)


def _resource_path(relative_path: str) -> Path:
    """Find an asset beside the code or inside a bundled desktop app."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return bundle_dir / relative_path


def _enable_windows_dpi_awareness():
    """Keep Tk controls sharp instead of letting Windows bitmap-scale the window."""
    if sys.platform != "win32":
        return

    import ctypes

    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        set_awareness = shcore.SetProcessDpiAwareness
    except (AttributeError, OSError):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_awareness = user32.SetProcessDPIAware
        set_awareness.restype = ctypes.c_bool
        if not set_awareness():
            error = ctypes.get_last_error()
            if error != 5:
                raise ctypes.WinError(error)
        return

    set_awareness.argtypes = [ctypes.c_int]
    set_awareness.restype = ctypes.c_long
    result = set_awareness(2)
    hresult = result & 0xFFFFFFFF
    if hresult not in (0, 0x80070005):
        raise OSError(
            f"Could not enable Windows DPI awareness "
            f"(HRESULT 0x{hresult:08X})."
        )


def _format_duration(seconds: float) -> str:
    """Turn a number of seconds into a time that is easier to read."""
    if seconds < 60:
        return f"{seconds:.1f} seconds"
    if seconds < 60 * 60:
        return f"{seconds / 60:.1f} minutes"
    if seconds < 24 * 60 * 60:
        return f"{seconds / (60 * 60):.1f} hours"
    if seconds < 365.25 * 24 * 60 * 60:
        return f"{seconds / (24 * 60 * 60):.1f} days"

    years = seconds / (365.25 * 24 * 60 * 60)
    if years >= 13_800_000_000:
        return "longer than the age of the universe"
    return f"{years:,.1f} years"


def _strength_progress(entropy: float, length: int) -> float:
    """Map the minimum password length to zero and full strength to 100."""
    if length <= MIN_PASSWORD_LENGTH:
        return 0.0

    minimum_entropy = MIN_PASSWORD_LENGTH * entropy / length
    progress = (entropy - minimum_entropy) / (100 - minimum_entropy) * 100
    return max(0.0, min(progress, 100.0))


def _strength_color(progress: float) -> str:
    """Choose one of 15 blue-to-pink shades based on meter progress."""
    index = int(max(0.0, min(progress, 100.0)) / 100 * len(STRENGTH_COLORS))
    return STRENGTH_COLORS[min(index, len(STRENGTH_COLORS) - 1)]


def _vault_entry_row_values(entry: dict) -> tuple[str, ...]:
    """Return safe-to-display values for one vault table row."""
    return (
        entry["title"] or "Untitled Entry",
        entry["username"],
        "••••••••" if entry["password"] else "",
        entry["website"],
        entry["notes"].replace("\n", " "),
    )


def _vault_folder_choices(groups, current_group: str) -> tuple[str, ...]:
    """Return unique saved folders plus the entry's current folder."""
    choices = {}
    for group in groups:
        name = group.strip()
        if name:
            choices.setdefault(name.casefold(), name)

    current = current_group.strip() or "General"
    choices.setdefault("general", "General")
    choices.setdefault(current.casefold(), current)
    return tuple(sorted(choices.values(), key=str.casefold))


class ScrollableFrame(ttk.Frame):
    """A traditional canvas frame with a vertical scrollbar."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(
            self,
            background=BG_PINK,
            borderwidth=0,
            highlightthickness=0,
        )
        self.scrollbar = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
        )
        self.content = ttk.Frame(self.canvas)
        self._content_window = self.canvas.create_window(
            (0, 0), window=self.content, anchor="nw"
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.content.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._resize_content)
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _update_scroll_region(self, event):
        if event.widget is self.content:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_content(self, event):
        self.canvas.itemconfigure(self._content_window, width=event.width)

    def _bind_mousewheel(self, event):
        if event.widget is self.canvas:
            self.canvas.bind_all("<MouseWheel>", self._scroll_mousewheel)

    def _unbind_mousewheel(self, event):
        if event.widget is self.canvas:
            self.canvas.unbind_all("<MouseWheel>")

    def _scroll_mousewheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")


class BlossomApp(tk.Tk):
    """Build the app window and connect its buttons to the other modules."""

    def __init__(self):
        super().__init__()
        self.title("Blossom")
        self.geometry("760x600")
        self.minsize(620, 480)
        self.resizable(True, True)
        self.configure(bg=BG_PINK)
        self._zoom_factor = 1.0
        self.style = ttk.Style(self)
        self._zoom_fonts = []
        self._configure_classic_theme()
        if sys.platform == "win32":
            self.iconbitmap(default=str(_resource_path("assets/blossom.ico")))

        self._clipboard_clear_id = None
        self._copied_password = None
        self._clipboard_seconds_left = 0
        self._prepare_vault_storage()
        self.password_var = tk.StringVar()
        self.length_var = tk.IntVar(value=20)
        self.length_slider_var = tk.DoubleVar(value=20)
        self.use_upper = tk.BooleanVar(value=True)
        self.use_lower = tk.BooleanVar(value=True)
        self.use_digits = tk.BooleanVar(value=True)
        self.use_symbols = tk.BooleanVar(value=True)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self.generate_password()

    def _configure_classic_theme(self):
        """Set up classic raised controls with Blossom's pastel highlights."""
        self.style.theme_use("classic")
        self.default_font = tkfont.nametofont("TkDefaultFont", root=self)
        self._zoom_fonts.append(
            (self.default_font, int(self.default_font.cget("size")))
        )
        self.title_font = tkfont.Font(
            root=self, family="Segoe UI", size=14, weight="bold"
        )
        self.section_font = tkfont.Font(
            root=self, family="Segoe UI", size=10, weight="bold"
        )
        self.password_font = tkfont.Font(
            root=self, family="Consolas", size=14, weight="bold"
        )
        self._zoom_fonts.extend(
            (
                (self.title_font, 14),
                (self.section_font, 10),
                (self.password_font, 14),
            )
        )

        self.style.configure(
            ".",
            background=BG_PINK,
            foreground=TEXT_BERRY,
            font=self.default_font,
        )
        self.style.configure("TFrame", background=BG_PINK)
        self.style.configure("TLabel", background=BG_PINK, foreground=TEXT_BERRY)
        self.style.configure("Toolbar.TFrame", background=BABY_BLUE)
        self.style.configure(
            "Toolbar.TLabel", background=BABY_BLUE, foreground=TEXT_BERRY
        )
        self.style.configure(
            "TLabelFrame",
            background=BG_PINK,
            bordercolor=BORDER_PINK,
            relief="groove",
        )
        self.style.configure(
            "TLabelFrame.Label",
            background=BG_PINK,
            foreground=TEXT_BERRY,
            font=self.section_font,
        )
        self.style.configure("TButton", padding=(6, 3))
        self.style.configure(
            "Password.TEntry",
            fieldbackground="#FFF8FA",
            foreground=TEXT_BERRY,
            padding=4,
        )
        self.style.configure(
            "Pink.TButton",
            background=ACCENT_PINK,
            foreground=TEXT_BERRY,
            padding=(8, 4),
        )
        self.style.map(
            "Pink.TButton",
            background=[("pressed", "#E96F91"), ("active", "#F77998")],
        )
        self.style.configure(
            "Blue.TButton",
            background=BABY_BLUE,
            foreground=TEXT_BERRY,
            padding=(8, 4),
        )
        self.style.map(
            "Blue.TButton",
            background=[("pressed", "#91CDEB"), ("active", "#A9DCF4")],
        )
        self.style.configure("TCheckbutton", background=BG_PINK)
        self.style.configure("TRadiobutton", background=BG_PINK)
        self.style.configure("TNotebook", background=BG_PINK, borderwidth=1)
        self.style.configure(
            "TNotebook.Tab",
            padding=(9, 4),
            background=BABY_BLUE,
            foreground=TEXT_BERRY,
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", ACCENT_PINK), ("active", "#FAD1DD")],
        )
        self.style.configure(
            "Treeview",
            background=CARD_WHITE,
            fieldbackground=CARD_WHITE,
            foreground=TEXT_BERRY,
            rowheight=22,
            borderwidth=1,
        )
        self.style.map(
            "Treeview",
            background=[("selected", BABY_BLUE)],
            foreground=[("selected", TEXT_BERRY)],
        )
        self.style.configure(
            "Treeview.Heading",
            background=BABY_BLUE,
            foreground=TEXT_BERRY,
            relief="raised",
        )
        self.style.configure(
            "Blossom.Horizontal.TProgressbar",
            thickness=12,
            troughcolor=CARD_WHITE,
            background=ACCENT_PINK,
            bordercolor=BORDER_PINK,
            lightcolor=ACCENT_PINK,
            darkcolor=ACCENT_PINK,
        )
    def _make_menu(self):
        menu_bar = tk.Menu(self)
        file_menu = tk.Menu(menu_bar, tearoff=False)
        file_menu.add_command(label="New Vault...", command=self.create_new_vault)
        file_menu.add_command(label="Open Vault...", command=self.view_vault)
        file_menu.add_command(
            label="Save Current Password...", command=self.save_to_vault
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menu_bar.add_cascade(label="File", menu=file_menu)

        tools_menu = tk.Menu(menu_bar, tearoff=False)
        tools_menu.add_command(label="Generate Password", command=self.generate_password)
        tools_menu.add_command(
            label="Check a Password",
            command=lambda: self.tabs.select(self.strength_tab),
        )
        menu_bar.add_cascade(label="Tools", menu=tools_menu)

        view_menu = tk.Menu(menu_bar, tearoff=False)
        view_menu.add_command(label="Zoom In", command=lambda: self._adjust_zoom(0.1))
        view_menu.add_command(label="Zoom Out", command=lambda: self._adjust_zoom(-0.1))
        view_menu.add_command(label="Reset Zoom", command=self._reset_zoom)
        menu_bar.add_cascade(label="View", menu=view_menu)
        self.configure(menu=menu_bar)

    def _prepare_vault_storage(self):
        """Create Blossom's data folder and migrate the old default vault."""
        try:
            moved_legacy_vault = migrate_legacy_vault()
            secure_user_data_directory()
            secure_vault_file(VAULT_PATH)
        except OSError as err:
            messagebox.showerror(
                "Vault Storage",
                f"Could not prepare Blossom's local vault folder:\n{err}",
                parent=self,
            )
            return

        if moved_legacy_vault:
            messagebox.showinfo(
                "Vault Moved",
                f"Your default vault was moved from the Desktop to:\n{VAULT_PATH}",
                parent=self,
            )

    def _build_ui(self):
        """Create the generator and password-checker tabs."""
        toolbar = ttk.Frame(
            self,
            style="Toolbar.TFrame",
            relief=tk.RAISED,
            borderwidth=1,
            padding=3,
        )
        toolbar.pack(fill="x", padx=4, pady=4)
        for label, command, style in (
            ("New Vault", self.create_new_vault, "Blue.TButton"),
            ("Open Vault", self.view_vault, "Blue.TButton"),
            ("Save Password", self.save_to_vault, "Pink.TButton"),
        ):
            ttk.Button(toolbar, text=label, command=command, style=style).pack(
                side="left", padx=2
            )
        ttk.Label(
            toolbar, text="Zoom", style="Toolbar.TLabel"
        ).pack(side="right", padx=(6, 2))
        ttk.Button(
            toolbar,
            text="+",
            width=3,
            command=lambda: self._adjust_zoom(0.1),
            style="Blue.TButton",
        ).pack(side="right", padx=2)
        self.zoom_reset_button = ttk.Button(
            toolbar,
            text="100%",
            width=6,
            command=self._reset_zoom,
            style="Blue.TButton",
        )
        self.zoom_reset_button.pack(side="right", padx=2)
        ttk.Button(
            toolbar,
            text="−",
            width=3,
            command=lambda: self._adjust_zoom(-0.1),
            style="Blue.TButton",
        ).pack(side="right", padx=2)

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        self.generator_tab = ttk.Frame(self.tabs, padding=8)
        self.strength_tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(self.generator_tab, text="Generator")
        self.tabs.add(self.strength_tab, text="Bits & Strength")
        generator_scroll = ScrollableFrame(self.generator_tab)
        generator_scroll.pack(fill="both", expand=True)
        self._build_generator_tab(generator_scroll.content)
        self._build_strength_tab(self.strength_tab)

        self.status_bar_label = ttk.Label(
            self,
            text="Ready",
            relief=tk.SUNKEN,
            anchor="w",
            padding=(4, 2),
        )
        self.status_bar_label.pack(fill="x", side="bottom", padx=4, pady=(0, 4))
        self._make_menu()

    def _build_generator_tab(self, parent):
        """Create the classic generator workspace."""
        banner = tk.Frame(
            parent,
            background=BABY_BLUE,
            relief=tk.RAISED,
            borderwidth=1,
            padx=8,
            pady=6,
        )
        banner.pack(fill="x", pady=(0, 8))
        tk.Label(
            banner,
            text="🌸 Blossom Password Generator",
            background=BABY_BLUE,
            foreground=TEXT_BERRY,
            font=self.title_font,
        ).pack(anchor="w")
        tk.Label(
            banner,
            text="Grow a strong password and keep it safe in your local vault.",
            background=BABY_BLUE,
            foreground=TEXT_BERRY,
        ).pack(anchor="w", pady=(2, 0))

        password_frame = ttk.LabelFrame(
            parent, text="Generated password", padding=8
        )
        password_frame.pack(fill="x", pady=4)
        self.pw_entry = ttk.Entry(
            password_frame,
            textvariable=self.password_var,
            font=self.password_font,
            justify="center",
            state="readonly",
            style="Password.TEntry",
        )
        self.pw_entry.pack(fill="x", pady=(0, 5))
        self.strength_label = ttk.Label(
            password_frame, text="", font=self.section_font
        )
        self.strength_label.pack(anchor="w")
        self.crack_estimate_label = ttk.Label(
            password_frame,
            text="",
            justify="left",
            anchor="w",
            wraplength=760,
        )
        self.crack_estimate_label.pack(fill="x", pady=(4, 5))
        self.generator_tab.bind("<Configure>", self._on_generator_tab_resize)
        self.strength_bar = ttk.Progressbar(
            password_frame,
            maximum=100,
            style="Blossom.Horizontal.TProgressbar",
        )
        self.strength_bar.pack(fill="x", pady=(0, 6))
        buttons = ttk.Frame(password_frame)
        buttons.pack(fill="x")
        ttk.Button(
            buttons,
            text="🌸 Generate",
            command=self.generate_password,
            style="Pink.TButton",
        ).pack(side="left", padx=(0, 4))
        ttk.Button(
            buttons,
            text="Copy",
            command=self.copy_password,
            style="Blue.TButton",
        ).pack(side="left")
        self.clipboard_status_label = ttk.Label(password_frame, text="")
        self.clipboard_status_label.pack(fill="x", pady=(4, 0))

        options_frame = ttk.LabelFrame(parent, text="Password options", padding=8)
        options_frame.pack(fill="x", pady=4)
        self.len_label = ttk.Label(
            options_frame, text="Password Length: 20", font=self.section_font
        )
        self.len_label.pack(anchor="w")
        self.length_slider = ttk.Scale(
            options_frame,
            from_=MIN_PASSWORD_LENGTH,
            to=64,
            variable=self.length_slider_var,
            command=self._on_length_change,
        )
        self.length_slider.bind(
            "<ButtonRelease-1>", self._on_length_slider_release
        )
        self.length_slider.bind("<KeyRelease>", self._on_length_slider_release)
        self.length_slider.pack(fill="x", pady=(4, 8))
        self.minimum_length_note = ttk.Label(
            options_frame,
            text=(
                "8-character passwords are allowed for educational use only; "
                "they are not recommended for real accounts."
            ),
        )
        self.minimum_length_note.pack(anchor="w", fill="x", pady=(0, 6))
        self.checks_frame = ttk.Frame(options_frame)
        self.checks_frame.pack(anchor="w")
        options = (
            ("Uppercase (A-Z)", self.use_upper),
            ("Lowercase (a-z)", self.use_lower),
            ("Numbers (0-9)", self.use_digits),
            ("Symbols (!@#$)", self.use_symbols),
        )
        for index, (label, variable) in enumerate(options):
            ttk.Checkbutton(
                self.checks_frame,
                text=label,
                variable=variable,
                command=self.generate_password,
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 18), pady=2)

        vault_frame = ttk.LabelFrame(parent, text="Encrypted local vault", padding=8)
        vault_frame.pack(fill="x", pady=4)
        ttk.Button(
            vault_frame,
            text="Create New Vault",
            command=self.create_new_vault,
            style="Blue.TButton",
        ).pack(side="left", padx=(0, 4))
        ttk.Button(
            vault_frame,
            text="Save Current Password",
            command=self.save_to_vault,
            style="Pink.TButton",
        ).pack(side="left", padx=4)
        ttk.Button(
            vault_frame,
            text="Open Vault",
            command=self.view_vault,
            style="Blue.TButton",
        ).pack(side="left", padx=4)

    def _build_strength_tab(self, parent):
        """Show a local password check and a scrollable strength guide."""
        heading = ttk.Label(
            parent,
            text="Password strength, in bits",
            font=self.title_font,
        )
        heading.pack(anchor="w", pady=(0, 8))

        checker = ttk.LabelFrame(
            parent, text="Check a password offline", padding=8
        )
        checker.pack(fill="x", pady=(0, 8))
        self.password_check_var = tk.StringVar(master=self)
        self.password_check_entry = ttk.Entry(
            checker,
            textvariable=self.password_check_var,
            show="*",
        )
        self.password_check_entry.pack(fill="x", pady=(0, 5))
        controls = ttk.Frame(checker)
        controls.pack(fill="x")
        self.password_check_show_var = tk.BooleanVar(master=self, value=False)
        ttk.Checkbutton(
            controls,
            text="Show password",
            variable=self.password_check_show_var,
            command=lambda: self.password_check_entry.configure(
                show="" if self.password_check_show_var.get() else "*"
            ),
        ).pack(side="left")
        ttk.Button(
            controls, text="Check", command=self.check_entered_password
        ).pack(side="right", padx=(4, 0))
        ttk.Button(
            controls, text="Clear", command=self.clear_password_check
        ).pack(side="right")
        self.password_assessment_label = ttk.Label(
            checker,
            text="Checked only on this device; not saved or sent. Clear it when finished.",
            justify="left",
            anchor="w",
            wraplength=760,
        )
        self.password_assessment_label.pack(fill="x", pady=(6, 0))

        explanation = (
            "A bit is one binary choice: 0 or 1. Each additional bit doubles "
            "the number of possible passwords an attacker may need to try.\n\n"
            "How Blossom estimates strength\n"
            "The generator counts the characters available in your selected "
            "groups. If that pool has N characters and the password has L "
            "characters, the estimated search space is N^L, or "
            "L * log2(N) bits. This assumes uniformly random choices. Blossom "
            "also guarantees at least one character from each selected group, "
            "so the exact output distribution differs slightly.\n\n"
            "How to read the time estimate\n"
            "The Generator tab gives examples at 10 guesses per second and "
            "one trillion guesses per second. These are rough examples only. "
            "Websites limit login attempts, while offline guessing speed "
            "depends on the system protecting the password.\n\n"
            "Blossom's guide\n"
            "• Under 60 bits: Bud\n"
            "• 60 to under 80 bits: Floret\n"
            "• 80 to under 100 bits: Fluffy Blossom\n"
            "• 100 bits or more: Full Bloom!\n\n"
            "Important limits\n"
            "This estimate is not a promise of crack time. Attackers may use "
            "common-password lists, leaked passwords, or personal information. "
            "Long, randomly generated, unique passwords help most against "
            "guessing. Entropy cannot protect a password stolen by phishing, "
            "malware, or someone looking over your shoulder."
        )
        guide_frame = ttk.LabelFrame(
            parent, text="How the estimate works", padding=5
        )
        guide_frame.pack(fill="both", expand=True)
        self.strength_explanation_text = tk.Text(
            guide_frame,
            height=14,
            wrap="word",
            background=CARD_WHITE,
            foreground=TEXT_BERRY,
            font=self.default_font,
            relief=tk.SUNKEN,
            borderwidth=1,
            padx=6,
            pady=5,
        )
        scrollbar = ttk.Scrollbar(
            guide_frame,
            orient="vertical",
            command=self.strength_explanation_text.yview,
        )
        self.strength_explanation_text.configure(yscrollcommand=scrollbar.set)
        self.strength_explanation_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.strength_explanation_text.insert("1.0", explanation)
        self.strength_explanation_text.configure(state="disabled")
        parent.bind("<Configure>", self._on_strength_tab_resize)

    def _adjust_zoom(self, step: float):
        """Adjust text and row sizing between 75% and 150%."""
        self._zoom_factor = min(1.5, max(0.75, round(self._zoom_factor + step, 2)))
        self._apply_zoom()

    def _reset_zoom(self):
        """Restore the default text and row sizing."""
        self._zoom_factor = 1.0
        self._apply_zoom()

    def _apply_zoom(self):
        for font, base_size in self._zoom_fonts:
            sign = -1 if base_size < 0 else 1
            size = max(6, round(abs(base_size) * self._zoom_factor)) * sign
            font.configure(size=size)
        self.style.configure(
            "Treeview", rowheight=max(16, round(22 * self._zoom_factor))
        )
        self.zoom_reset_button.configure(
            text=f"{round(self._zoom_factor * 100)}%"
        )

    def _on_strength_tab_resize(self, event):
        """Keep checker feedback wrapped to the available tab width."""
        self.password_assessment_label.configure(
            wraplength=max(220, event.width - 40)
        )

    def _on_generator_tab_resize(self, event):
        """Wrap generator guidance to the current tab width."""
        wraplength = max(200, event.width - 40)
        self.crack_estimate_label.configure(wraplength=wraplength)
        self.minimum_length_note.configure(wraplength=wraplength)

    def check_entered_password(self):
        """Assess the text in the local password checker without saving it."""
        level, estimated_bits, guidance = assess_password(self.password_check_var.get())
        if level in ("Very unsafe", "Weak pattern", "Weak"):
            color = "#B42318"
        elif level == "Needs improvement":
            color = "#9A6700"
        else:
            color = TEXT_BERRY
        if estimated_bits is None:
            result = guidance
        else:
            result = (
                f"{level} — character-pool estimate: {estimated_bits:.1f} bits.\n"
                f"{guidance}\n"
                "The estimate assumes uniformly random choices; list and pattern warnings take priority."
            )
        self.password_assessment_label.configure(
            text=result,
            foreground=color,
        )

    def clear_password_check(self):
        """Clear the locally entered password and reset the checker."""
        self.password_check_var.set("")
        self.password_check_show_var.set(False)
        self.password_check_entry.configure(show="*")
        self.password_assessment_label.configure(
            text="Password cleared. Checks run locally and are not saved or sent.",
            foreground=TEXT_BERRY,
        )

    def _on_length_change(self, val):
        """Update the selected password length while the slider moves."""
        length = max(MIN_PASSWORD_LENGTH, min(64, round(float(val))))
        self.length_var.set(length)
        self.len_label.configure(text=f"Password Length: {length}")

    def _on_length_slider_release(self, event):
        """Generate once after the slider interaction has finished."""
        event.widget.after_idle(self.generate_password)

    def generate_password(self):
        """Make a password and refresh the strength and guessing-time display."""
        password, entropy, tier = generate_password(
            length=self.length_var.get(),
            use_upper=self.use_upper.get(),
            use_lower=self.use_lower.get(),
            use_digits=self.use_digits.get(),
            use_symbols=self.use_symbols.get(),
        )
        self.password_var.set(password)

        progress = _strength_progress(entropy, self.length_var.get())
        color = _strength_color(progress)

        self.strength_label.configure(text=f"Strength: {tier} ({entropy:.0f} bits)")
        # About half of all possible guesses would be tried on average.
        expected_guesses = 2 ** (entropy - 1)
        # Show rough examples for a slower online rate and a very fast offline rate.
        online_time = _format_duration(expected_guesses / 10)
        fast_offline_time = _format_duration(expected_guesses / 1_000_000_000_000)
        self.crack_estimate_label.configure(
            text=(
                "Estimated average time for someone to guess it:\n"
                f"• At 10 tries/second: {online_time}\n"
                f"• At 1 trillion tries/second (very fast): {fast_offline_time}\n"
                "Rough examples only. AI may help guess common passwords, but "
                "randomly generated passwords are much harder to predict."
            )
        )
        self.strength_bar.configure(value=progress)
        self.style.configure(
            "Blossom.Horizontal.TProgressbar",
            background=color,
            lightcolor=color,
            darkcolor=color,
        )

    def copy_password(self):
        """Copy the current password to the system clipboard."""
        pw = self.password_var.get()
        if not pw:
            return

        if self._clipboard_clear_id is not None:
            self.after_cancel(self._clipboard_clear_id)

        self.clipboard_clear()
        self.clipboard_append(pw)
        self._copied_password = pw
        self._clipboard_seconds_left = CLIPBOARD_CLEAR_SECONDS
        self._update_clipboard_countdown()

    def _update_clipboard_countdown(self):
        """Show the remaining time and schedule the next one-second update."""
        self.clipboard_status_label.configure(
            text=f"Copied! Clipboard clears in {self._clipboard_seconds_left} seconds."
        )
        self._clipboard_clear_id = self.after(1000, self._tick_clipboard_countdown)

    def _tick_clipboard_countdown(self):
        """Count down, then clear the clipboard if Blossom's password is still there."""
        self._clipboard_seconds_left -= 1
        if self._clipboard_seconds_left <= 0:
            self._clear_copied_clipboard()
            return

        self._update_clipboard_countdown()

    def _clear_copied_clipboard(self):
        """Clear only the password Blossom copied, not newer clipboard content."""
        if self._copied_password is None:
            return

        self._clipboard_clear_id = None
        try:
            clipboard_text = self.clipboard_get()
        except TclError:
            clipboard_text = None

        if clipboard_text == self._copied_password:
            self.clipboard_clear()
            status = "Clipboard cleared."
        else:
            status = "Clipboard changed; left untouched."

        self._copied_password = None
        self._clipboard_seconds_left = 0
        self.clipboard_status_label.configure(text=status)

    def _on_close(self):
        """Cancel the timer and clear Blossom's password before closing."""
        if self._clipboard_clear_id is not None:
            self.after_cancel(self._clipboard_clear_id)
        self._clear_copied_clipboard()
        self.destroy()

    def create_new_vault(self):
        """Create a separate encrypted vault file and open its manager."""
        vault_file = filedialog.asksaveasfilename(
            title="Create New Vault Database",
            initialdir=str(VAULT_PATH.parent),
            initialfile=VAULT_PATH.name,
            defaultextension=".enc",
            filetypes=[("Blossom encrypted vault", "*.enc"), ("All files", "*.*")],
            confirmoverwrite=False,
        )
        if not vault_file:
            return

        vault_path = Path(vault_file)
        if vault_exists(vault_path):
            messagebox.showwarning(
                "Vault Already Exists",
                "Choose a new file name, or use Open & Manage Vault to access this database.",
                parent=self,
            )
            return

        unlocked = self._unlock_vault(vault_path)
        if unlocked is None:
            return
        master, vault = unlocked
        try:
            save_vault(master, vault, vault_path)
        except OSError as err:
            messagebox.showerror("Blossom", f"Could not create the vault:\n{err}", parent=self)
            return
        self._show_vault_manager(vault_path, master, vault)

    def save_to_vault(self):
        """Create or open a vault, then add the current password as an entry."""
        password = self.password_var.get()
        if not password:
            return

        vault_file = filedialog.asksaveasfilename(
            title="Select or Create Blossom Vault",
            initialdir=str(VAULT_PATH.parent),
            initialfile=VAULT_PATH.name,
            defaultextension=".enc",
            filetypes=[("Blossom encrypted vault", "*.enc"), ("All files", "*.*")],
            confirmoverwrite=False,
        )
        if not vault_file:
            return
        vault_path = Path(vault_file)
        unlocked = self._unlock_vault(vault_path)
        if unlocked is None:
            return
        master, vault = unlocked
        self._show_vault_manager(vault_path, master, vault, initial_password=password)

    def view_vault(self):
        """Unlock a selected vault and open its searchable entry manager."""
        vault_file = filedialog.askopenfilename(
            title="Open Encrypted Vault",
            initialdir=str(VAULT_PATH.parent),
            filetypes=[("Blossom encrypted vault", "*.enc"), ("All files", "*.*")],
        )
        if not vault_file:
            return
        vault_path = Path(vault_file)
        unlocked = self._unlock_vault(vault_path)
        if unlocked is None:
            return
        master, vault = unlocked
        self._show_vault_manager(vault_path, master, vault)

    def _unlock_vault(self, vault_path):
        """Ask for a vault password and migrate old vault data in memory."""
        is_new_vault = not vault_exists(vault_path)
        prompt = "Choose a master password:" if is_new_vault else "Enter your master password:"
        master = simpledialog.askstring(
            "Create Vault" if is_new_vault else "Unlock Vault",
            prompt,
            show="*",
            parent=self,
        )
        if not master:
            return None

        if is_new_vault:
            confirm = simpledialog.askstring(
                "Confirm Master Password",
                "Enter your master password again:",
                show="*",
                parent=self,
            )
            if master != confirm:
                messagebox.showerror("Blossom", "Master passwords did not match. Vault was not created.", parent=self)
                return None

        try:
            vault = empty_vault() if is_new_vault else normalize_vault(load_vault(master, vault_path))
        except InvalidToken:
            messagebox.showerror("Blossom", "Incorrect master password.", parent=self)
            return None
        except (OSError, ValueError, KeyError, TypeError) as err:
            messagebox.showerror("Blossom", f"Could not read this vault:\n{err}", parent=self)
            return None
        return master, vault

    def _show_vault_manager(self, vault_path, master, vault, initial_password=""):
        """Display entries in a classic folder tree and password list."""
        win = tk.Toplevel(self)
        win.title("Blossom Vault")
        win.geometry("900x580")
        win.minsize(680, 440)
        win.resizable(True, True)
        win.transient(self)
        win.grab_set()

        toolbar = ttk.Frame(
            win,
            style="Toolbar.TFrame",
            relief=tk.RAISED,
            borderwidth=1,
            padding=4,
        )
        toolbar.pack(fill="x", padx=4, pady=4)
        ttk.Button(
            toolbar,
            text="New Folder",
            command=lambda: create_folder(),
            style="Blue.TButton",
        ).pack(side="left", padx=2)
        ttk.Button(
            toolbar,
            text="Add Entry",
            command=lambda: add_entry(),
            style="Pink.TButton",
        ).pack(side="left", padx=2)
        delete_folder_button = ttk.Button(
            toolbar,
            text="Delete Folder",
            command=lambda: delete_folder(),
            state="disabled",
            style="Blue.TButton",
        )
        delete_folder_button.pack(side="left", padx=2)
        edit_entry_button = ttk.Button(
            toolbar,
            text="Edit Entry",
            command=lambda: edit_selected_entry(),
            state="disabled",
            style="Blue.TButton",
        )
        edit_entry_button.pack(side="left", padx=2)
        delete_entry_button = ttk.Button(
            toolbar,
            text="Delete Entry",
            command=lambda: delete_selected_entry(),
            state="disabled",
            style="Pink.TButton",
        )
        delete_entry_button.pack(side="left", padx=2)

        body = ttk.Frame(win, padding=4)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        folder_panel = ttk.LabelFrame(body, text="Folders", padding=4)
        folder_panel.grid(row=0, column=0, sticky="ns", padx=(0, 5))
        folder_panel.rowconfigure(0, weight=1)
        folder_tree = ttk.Treeview(
            folder_panel,
            show="tree",
            selectmode="browse",
            height=16,
        )
        folder_tree.grid(row=0, column=0, sticky="nsew")
        folder_scrollbar = ttk.Scrollbar(
            folder_panel,
            orient="vertical",
            command=folder_tree.yview,
        )
        folder_scrollbar.grid(row=0, column=1, sticky="ns")
        folder_tree.configure(yscrollcommand=folder_scrollbar.set)

        entries_panel = ttk.Frame(body)
        entries_panel.grid(row=0, column=1, sticky="nsew")
        entries_panel.columnconfigure(0, weight=1)
        entries_panel.rowconfigure(2, weight=1)

        search_row = ttk.Frame(entries_panel)
        search_row.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Label(search_row, text="Search:").pack(side="left", padx=(0, 4))
        search_var = tk.StringVar(master=win)
        search_entry = ttk.Entry(search_row, textvariable=search_var)
        search_entry.pack(side="left", fill="x", expand=True)

        count_label = ttk.Label(entries_panel, text="")
        count_label.grid(row=1, column=0, sticky="w", pady=(0, 3))

        columns = ("title", "username", "password", "website", "notes")
        entry_tree = ttk.Treeview(
            entries_panel,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for column, heading, width in (
            ("title", "Title", 190),
            ("username", "Username", 150),
            ("password", "Password", 120),
            ("website", "Website", 190),
            ("notes", "Notes", 240),
        ):
            entry_tree.heading(column, text=heading)
            entry_tree.column(column, width=width, minwidth=70, anchor="w")
        entry_tree.grid(row=2, column=0, sticky="nsew")
        entry_scrollbar = ttk.Scrollbar(
            entries_panel,
            orient="vertical",
            command=entry_tree.yview,
        )
        entry_scrollbar.grid(row=2, column=1, sticky="ns")
        entry_tree.configure(yscrollcommand=entry_scrollbar.set)
        horizontal_scrollbar = ttk.Scrollbar(
            entries_panel,
            orient="horizontal",
            command=entry_tree.xview,
        )
        horizontal_scrollbar.grid(row=3, column=0, sticky="ew")
        entry_tree.configure(xscrollcommand=horizontal_scrollbar.set)

        details_frame = ttk.LabelFrame(
            entries_panel, text="Entry Details", padding=6
        )
        details_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        selected_entry_label = ttk.Label(
            details_frame,
            text="Select an entry to view its saved details.",
            anchor="w",
            justify="left",
            wraplength=760,
        )
        selected_entry_label.pack(fill="x")

        selected_folder: dict[str, Optional[str]] = {"name": None}
        selected_entry: dict[str, object] = {"id": None, "data": None}
        folder_ids = {}

        def persist_vault(entries, groups):
            updated_vault = {
                "format_version": vault["format_version"],
                "groups": groups,
                "entries": entries,
            }
            try:
                save_vault(master, updated_vault, vault_path)
            except OSError as err:
                messagebox.showerror(
                    "Blossom", f"Could not save the vault:\n{err}", parent=win
                )
                return False

            vault.update(updated_vault)
            refresh_folder_tree()
            refresh_entries()
            return True

        def persist_entry(updated_entry):
            entries = [dict(item) for item in vault["entries"]]
            for index, item in enumerate(entries):
                if item["id"] == updated_entry["id"]:
                    entries[index] = updated_entry
                    break
            else:
                entries.append(updated_entry)

            groups = list(vault["groups"])
            if not any(
                group.casefold() == updated_entry["group"].casefold()
                for group in groups
            ):
                groups.append(updated_entry["group"])
            selected_entry["id"] = updated_entry["id"]
            return persist_vault(entries, groups)

        def delete_entry(entry):
            if not messagebox.askyesno(
                "Delete Entry",
                f"Delete '{entry['title']}' from this vault?",
                parent=win,
            ):
                return

            entries = [item for item in vault["entries"] if item["id"] != entry["id"]]
            persist_vault(entries, list(vault["groups"]))

        def edit_entry(entry):
            self._open_entry_editor(
                win, entry, persist_entry, "Edit Entry", vault["groups"]
            )

        def add_entry(password=""):
            group = selected_folder["name"] or "General"
            entry = create_vault_entry(password=password, group=group)
            self._open_entry_editor(
                win, entry, persist_entry, "Add Entry", vault["groups"]
            )

        def create_folder():
            folder_name = simpledialog.askstring(
                "Create Folder", "Folder name:", parent=win
            )
            if not folder_name or not folder_name.strip():
                return

            folder_name = folder_name.strip()
            existing = next(
                (
                    group for group in vault["groups"]
                    if group.casefold() == folder_name.casefold()
                ),
                None,
            )
            if existing is not None:
                selected_folder["name"] = existing
                refresh_folder_tree()
                refresh_entries()
                return

            groups = list(vault["groups"])
            groups.append(folder_name)
            if persist_vault([dict(item) for item in vault["entries"]], groups):
                selected_folder["name"] = folder_name
                refresh_folder_tree()
                refresh_entries()

        def delete_folder():
            folder_name = selected_folder["name"]
            if folder_name is None or folder_name.casefold() == "general":
                return

            if any(
                entry["group"].casefold() == folder_name.casefold()
                for entry in vault["entries"]
            ):
                messagebox.showwarning(
                    "Folder Not Empty",
                    "Move or delete this folder's entries before deleting the folder.",
                    parent=win,
                )
                return

            if not messagebox.askyesno(
                "Delete Folder",
                f"Delete the empty folder '{folder_name}'?",
                parent=win,
            ):
                return

            groups = [
                group for group in vault["groups"]
                if group.casefold() != folder_name.casefold()
            ]
            selected_folder["name"] = None
            persist_vault([dict(item) for item in vault["entries"]], groups)

        def select_entry(entry):
            selected_entry["id"] = entry["id"]
            selected_entry["data"] = entry
            details = (
                f"Title: {entry['title'] or 'Untitled Entry'}\n"
                f"Username: {entry['username'] or '—'}    "
                f"Website: {entry['website'] or '—'}    "
                f"Folder: {entry['group'] or 'General'}\n"
                f"Notes: {entry['notes'] or '—'}"
            )
            selected_entry_label.configure(text=details)
            edit_entry_button.configure(state="normal")
            delete_entry_button.configure(state="normal")

        def edit_selected_entry():
            entry = selected_entry.get("data")
            if entry is not None:
                edit_entry(entry)

        def delete_selected_entry():
            entry = selected_entry.get("data")
            if entry is not None:
                delete_entry(entry)

        def refresh_folder_tree():
            existing_folders = folder_tree.get_children()
            if existing_folders:
                folder_tree.delete(*existing_folders)
            folder_ids.clear()
            folder_tree.insert("", "end", iid="all", text="All Folders")
            for group in sorted(vault["groups"], key=str.casefold):
                iid = f"folder:{group}"
                folder_ids[group] = iid
                folder_tree.insert("", "end", iid=iid, text=group)
            iid = (
                "all"
                if selected_folder["name"] is None
                else folder_ids.get(selected_folder["name"], "all")
            )
            folder_tree.selection_set(iid)
            delete_folder_button.configure(
                state=(
                    "normal"
                    if selected_folder["name"]
                    and selected_folder["name"].casefold() != "general"
                    else "disabled"
                )
            )

        def on_folder_selected(event):
            if event.widget is not folder_tree:
                return
            selection = folder_tree.selection()
            if not selection:
                return
            iid = selection[0]
            folder_name = None
            if iid != "all":
                folder_name = next(
                    (name for name, folder_iid in folder_ids.items() if folder_iid == iid),
                    None,
                )
            selected_folder["name"] = folder_name
            delete_folder_button.configure(
                state=(
                    "normal"
                    if folder_name and folder_name.casefold() != "general"
                    else "disabled"
                )
            )
            refresh_entries()

        def on_entry_selected(event):
            if event.widget is not entry_tree:
                return
            selection = entry_tree.selection()
            if not selection:
                return
            entry_id = selection[0]
            entry = next(
                (item for item in vault["entries"] if item["id"] == entry_id),
                None,
            )
            if entry is not None:
                select_entry(entry)

        def refresh_entries(*_):
            existing_entries = entry_tree.get_children()
            if existing_entries:
                entry_tree.delete(*existing_entries)
            query = search_var.get().strip().casefold()
            visible_entries = [
                entry
                for entry in vault["entries"]
                if (
                    selected_folder["name"] is None
                    or entry["group"].casefold() == selected_folder["name"].casefold()
                )
                and (
                    not query
                    or query
                    in " ".join(
                        entry[field]
                        for field in ("title", "username", "website", "group", "notes")
                    ).casefold()
                )
            ]
            visible_entries.sort(key=lambda item: item["title"].casefold())
            count_label.configure(
                text=f"{len(visible_entries)} shown  |  {len(vault['entries'])} total entries"
            )
            visible_ids = {entry["id"] for entry in visible_entries}

            if selected_entry["id"] not in visible_ids:
                selected_entry["id"] = None
                selected_entry["data"] = None
                selected_entry_label.configure(
                    text="Select an entry to view its saved details."
                )
                edit_entry_button.configure(state="disabled")
                delete_entry_button.configure(state="disabled")

            for entry in visible_entries:
                entry_tree.insert(
                    "",
                    "end",
                    iid=entry["id"],
                    values=_vault_entry_row_values(entry),
                )

            if selected_entry["id"] is not None:
                selected = next(
                    (
                        entry for entry in visible_entries
                        if entry["id"] == selected_entry["id"]
                    ),
                    None,
                )
                if selected is not None:
                    entry_tree.selection_set(selected["id"])
                    select_entry(selected)

        def on_entry_double_click(event):
            row_id = entry_tree.identify_row(event.y)
            if not row_id:
                return
            entry_tree.selection_set(row_id)
            edit_selected_entry()

        folder_tree.bind("<<TreeviewSelect>>", on_folder_selected)
        entry_tree.bind("<<TreeviewSelect>>", on_entry_selected)
        entry_tree.bind("<Double-1>", on_entry_double_click)
        search_var.trace_add("write", refresh_entries)
        refresh_folder_tree()
        refresh_entries()
        if initial_password:
            add_entry(initial_password)
        search_entry.focus_set()

    def _open_entry_editor(self, parent, entry, on_save, title, folders):
        """Edit one entry without showing its password by default."""
        win = tk.Toplevel(parent)
        win.title(title)
        win.geometry("460x520")
        win.minsize(400, 440)
        win.resizable(True, True)
        win.transient(parent)
        win.grab_set()

        form = ttk.Frame(win, padding=12)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        fields = {}
        for row, (label, name) in enumerate((
            ("Title", "title"),
            ("Username", "username"),
            ("Password", "password"),
            ("Website", "website"),
            ("Folder", "group"),
        )):
            ttk.Label(form, text=label).grid(
                row=row, column=0, sticky="w", padx=(0, 8), pady=4
            )
            if name == "group":
                current_group = entry.get(name, "General").strip() or "General"
                folder_choices = _vault_folder_choices(folders, current_group)
                field = ttk.Combobox(
                    form,
                    values=folder_choices,
                    state="readonly",
                )
                field.set(
                    next(
                        folder
                        for folder in folder_choices
                        if folder.casefold() == current_group.casefold()
                    )
                )
            else:
                field = ttk.Entry(form)
                field.insert(0, entry.get(name, ""))
            field.grid(row=row, column=1, sticky="ew", pady=4)
            fields[name] = field

        fields["password"].configure(show="*")
        show_password = tk.BooleanVar(master=win, value=False)
        ttk.Checkbutton(
            form,
            text="Show password",
            variable=show_password,
            command=lambda: fields["password"].configure(
                show="" if show_password.get() else "*"
            ),
        ).grid(row=5, column=1, sticky="w", pady=(0, 6))

        ttk.Label(form, text="Notes").grid(
            row=6, column=0, sticky="nw", padx=(0, 8), pady=4
        )
        notes_frame = ttk.Frame(form)
        notes_frame.grid(row=6, column=1, sticky="nsew", pady=4)
        form.rowconfigure(6, weight=1)
        notes = tk.Text(
            notes_frame,
            height=8,
            wrap="word",
            background=CARD_WHITE,
            foreground=TEXT_BERRY,
            font=self.default_font,
            relief=tk.SUNKEN,
            borderwidth=1,
        )
        notes.pack(side="left", fill="both", expand=True)
        notes_scrollbar = ttk.Scrollbar(
            notes_frame, orient="vertical", command=notes.yview
        )
        notes_scrollbar.pack(side="right", fill="y")
        notes.configure(yscrollcommand=notes_scrollbar.set)
        notes.insert("1.0", entry.get("notes", ""))

        def save_changes():
            updated = {
                "id": entry["id"],
                "title": fields["title"].get().strip(),
                "username": fields["username"].get().strip(),
                "password": fields["password"].get(),
                "website": fields["website"].get().strip(),
                "group": fields["group"].get().strip() or "General",
                "notes": notes.get("1.0", "end-1c"),
            }
            if not updated["title"]:
                messagebox.showwarning("Blossom", "Please enter a title for this entry.", parent=win)
                return
            if on_save(updated):
                win.destroy()

        buttons = ttk.Frame(form)
        buttons.grid(row=7, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(
            buttons,
            text="Save Entry",
            command=save_changes,
            style="Pink.TButton",
        ).pack(side="right", padx=(4, 0))
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(
            side="right"
        )
        fields["title"].focus_set()

if __name__ == "__main__":
    # This starts the desktop window when this file is run directly.
    _enable_windows_dpi_awareness()
    app = BlossomApp()
    app.mainloop()