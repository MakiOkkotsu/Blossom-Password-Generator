"""The main window for generating passwords and using the vault tools."""

from pathlib import Path
import sys
from tkinter import TclError, filedialog, messagebox, simpledialog
from typing import Optional

import customtkinter as ctk

from blossom_crypto import (
    InvalidToken,
    VAULT_PATH,
    create_vault_entry,
    empty_vault,
    load_vault,
    migrate_legacy_vault,
    normalize_vault,
    save_vault,
    vault_exists,
)
from blossom_generator import generate_password
from blossom_password_checker import assess_password

# --- Kawaii Blossom Color Palette ---
BG_PINK = "#FFF0F5"        # Lavender blush background
CARD_WHITE = "#FFFFFF"     # Clean soft card surface
ACCENT_PINK = "#FF85A2"    # Blossom pink primary buttons
HOVER_PINK = "#FF5C8A"     # Deeper pink hover
BABY_BLUE = "#BCE7FD"      # Pastel light blue accents
HOVER_BLUE = "#8DD6FA"     # Stronger sky blue hover
TEXT_BERRY = "#5C374C"     # High-contrast plum-berry text
BORDER_PINK = "#F9C6D4"    # Soft pink outline
CLIPBOARD_CLEAR_SECONDS = 30


def _resource_path(relative_path: str) -> Path:
    """Find an asset beside the code or inside a bundled desktop app."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return bundle_dir / relative_path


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


class BlossomApp(ctk.CTk):
    """Build the app window and connect its buttons to the other modules."""

    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("light")

        self.title("Blossom")
        self.geometry("610x580")
        self.resizable(True, True)
        self.configure(fg_color=BG_PINK)
        self._zoom_factor = 1.0
        if sys.platform == "win32":
            self.iconbitmap(default=str(_resource_path("assets/blossom.ico")))

        self._clipboard_clear_id = None
        self._copied_password = None
        self._clipboard_seconds_left = 0
        self._prepare_vault_storage()
        self.password_var = ctk.StringVar()
        self.length_var = ctk.IntVar(value=20)
        self.use_upper = ctk.BooleanVar(value=True)
        self.use_lower = ctk.BooleanVar(value=True)
        self.use_digits = ctk.BooleanVar(value=True)
        self.use_symbols = ctk.BooleanVar(value=True)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self.generate_password()

    def _prepare_vault_storage(self):
        """Create Blossom's data folder and migrate the old default vault."""
        try:
            moved_legacy_vault = migrate_legacy_vault()
            VAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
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
        """Create the password generator tab and the strength guide tab."""
        zoom_bar = ctk.CTkFrame(self, fg_color="transparent")
        zoom_bar.pack(fill="x", padx=12, pady=(8, 0))
        ctk.CTkButton(
            zoom_bar,
            text="+",
            width=32,
            height=28,
            command=lambda: self._adjust_zoom(0.1),
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
        ).pack(side="right", padx=(4, 0))
        self.zoom_reset_button = ctk.CTkButton(
            zoom_bar,
            text="100%",
            width=54,
            height=28,
            command=self._reset_zoom,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
        )
        self.zoom_reset_button.pack(side="right")
        ctk.CTkButton(
            zoom_bar,
            text="−",
            width=32,
            height=28,
            command=lambda: self._adjust_zoom(-0.1),
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
        ).pack(side="right", padx=(0, 4))
        ctk.CTkLabel(
            zoom_bar,
            text="Zoom",
            font=("Segoe UI", 11),
            text_color=TEXT_BERRY,
        ).pack(side="right", padx=(0, 6))

        self.tabs = ctk.CTkTabview(self, fg_color=BG_PINK)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        generator_tab = self.tabs.add("Generator")
        strength_tab = self.tabs.add("Bits & Strength")
        generator_content = ctk.CTkScrollableFrame(generator_tab, fg_color="transparent")
        generator_content.pack(fill="both", expand=True)

        # Header
        header = ctk.CTkFrame(generator_content, fg_color=BABY_BLUE, corner_radius=20, border_width=2, border_color=BORDER_PINK)
        header.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(
            header,
            text="🌸 Blossom Password Generator 🎀",
            font=("Comic Sans MS", 21, "bold"),
            text_color=TEXT_BERRY,
        ).pack(pady=(12, 2))

        ctk.CTkLabel(
            header,
            text="Generate strong, random passwords and store them in an encrypted local vault.",
            font=("Segoe UI", 11),
            text_color=TEXT_BERRY,
        ).pack(pady=(0, 12))

        # Password Display Card
        pw_card = ctk.CTkFrame(generator_content, fg_color=CARD_WHITE, corner_radius=18, border_width=2, border_color=BORDER_PINK)
        pw_card.pack(fill="x", padx=20, pady=8)

        self.pw_entry = ctk.CTkEntry(
            pw_card,
            textvariable=self.password_var,
            font=("Consolas", 15, "bold"),
            text_color=TEXT_BERRY,
            fg_color=BG_PINK,
            border_color=BABY_BLUE,
            border_width=2,
            corner_radius=12,
            height=46,
            justify="center",
        )
        self.pw_entry.pack(fill="x", padx=16, pady=(16, 8))

        self.strength_label = ctk.CTkLabel(pw_card, text="", font=("Segoe UI", 12, "bold"), text_color=TEXT_BERRY)
        self.strength_label.pack(pady=(0, 4))

        self.crack_estimate_label = ctk.CTkLabel(
            pw_card,
            text="",
            font=("Segoe UI", 10),
            text_color=TEXT_BERRY,
            justify="center",
            wraplength=340,
        )
        self.crack_estimate_label.pack(fill="x", padx=12, pady=(0, 6))

        self.strength_bar = ctk.CTkProgressBar(
            pw_card, height=10, corner_radius=8, fg_color="#FCE4EC", progress_color=ACCENT_PINK
        )
        self.strength_bar.pack(fill="x", padx=24, pady=(0, 14))

        btn_row = ctk.CTkFrame(pw_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_row,
            text="✨ Generate",
            command=self.generate_password,
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color="white",
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="📋 Copy",
            command=self.copy_password,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(side="left", expand=True, fill="x", padx=(6, 0))

        self.clipboard_status_label = ctk.CTkLabel(
            pw_card,
            text="",
            font=("Segoe UI", 10),
            text_color=TEXT_BERRY,
        )
        self.clipboard_status_label.pack(fill="x", padx=12, pady=(0, 10))

        # Customization Card
        opt_card = ctk.CTkFrame(generator_content, fg_color=CARD_WHITE, corner_radius=18, border_width=2, border_color=BORDER_PINK)
        opt_card.pack(fill="x", padx=20, pady=8)

        self.len_label = ctk.CTkLabel(
            opt_card, text="Password Length: 20", font=("Segoe UI", 13, "bold"), text_color=TEXT_BERRY
        )
        self.len_label.pack(pady=(12, 4))

        self.length_slider = ctk.CTkSlider(
            opt_card,
            from_=12,
            to=64,
            number_of_steps=52,
            variable=self.length_var,
            command=self._on_length_change,
            button_color=ACCENT_PINK,
            button_hover_color=HOVER_PINK,
            progress_color=BABY_BLUE,
            fg_color="#FCE4EC",
        )
        self.length_slider.pack(fill="x", padx=24, pady=(0, 12))

        # These checkboxes choose which character groups can appear.
        self.checks_frame = ctk.CTkFrame(opt_card, fg_color="transparent")
        self.checks_frame.pack(padx=20, pady=(0, 14))

        options = [
            ("Uppercase (A-Z)", self.use_upper, 0, 0),
            ("Lowercase (a-z)", self.use_lower, 0, 1),
            ("Numbers (0-9)", self.use_digits, 1, 0),
            ("Symbols (!@#$)", self.use_symbols, 1, 1),
        ]
        for label, var, row, col in options:
            ctk.CTkCheckBox(
                self.checks_frame,
                text=label,
                variable=var,
                command=self.generate_password,
                fg_color=ACCENT_PINK,
                hover_color=HOVER_PINK,
                border_color=BABY_BLUE,
                text_color=TEXT_BERRY,
                font=("Segoe UI", 12),
            ).grid(row=row, column=col, sticky="w", padx=14, pady=5)

        # Encrypted Vault Actions Card
        vault_card = ctk.CTkFrame(generator_content, fg_color=CARD_WHITE, corner_radius=18, border_width=2, border_color=BORDER_PINK)
        vault_card.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            vault_card,
            text="🔐 Encrypted Local Vault",
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_BERRY,
        ).pack(pady=(12, 8))

        ctk.CTkButton(
            vault_card,
            text="🗄 Create New Vault Database",
            command=self.create_new_vault,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(fill="x", padx=20, pady=4)

        ctk.CTkButton(
            vault_card,
            text="💾 Save Current Password to Vault",
            command=self.save_to_vault,
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color="white",
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(fill="x", padx=20, pady=4)

        ctk.CTkButton(
            vault_card,
            text="🎀 Open & Manage Vault",
            command=self.view_vault,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(fill="x", padx=20, pady=4)

        self._build_strength_tab(strength_tab)

    def _build_strength_tab(self, parent):
        """Show a beginner-friendly explanation of password strength."""
        content = ctk.CTkScrollableFrame(parent, fg_color=CARD_WHITE, corner_radius=18)
        content.pack(fill="both", expand=True, padx=8, pady=8)

        ctk.CTkLabel(
            content,
            text="🌸 Password strength, in bits",
            font=("Segoe UI", 19, "bold"),
            text_color=TEXT_BERRY,
        ).pack(anchor="w", padx=16, pady=(16, 8))

        checker = ctk.CTkFrame(
            content,
            fg_color=BG_PINK,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_PINK,
        )
        checker.pack(fill="x", padx=12, pady=(4, 14))
        ctk.CTkLabel(
            checker,
            text="Check your own password (offline)",
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_BERRY,
        ).pack(anchor="w", padx=12, pady=(10, 4))
        self.password_check_var = ctk.StringVar(master=self)
        self.password_check_entry = ctk.CTkEntry(
            checker,
            textvariable=self.password_check_var,
            show="*",
            placeholder_text="Enter a password to check",
            fg_color=CARD_WHITE,
            text_color=TEXT_BERRY,
            border_color=BORDER_PINK,
        )
        self.password_check_entry.pack(fill="x", padx=12, pady=(0, 6))
        self.password_check_show_var = ctk.BooleanVar(master=self, value=False)
        controls = ctk.CTkFrame(checker, fg_color="transparent")
        controls.pack(fill="x", padx=12, pady=(0, 6))
        ctk.CTkCheckBox(
            controls,
            text="Show password",
            variable=self.password_check_show_var,
            command=lambda: self.password_check_entry.configure(
                show="" if self.password_check_show_var.get() else "*"
            ),
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color=TEXT_BERRY,
        ).pack(side="left")
        ctk.CTkButton(
            controls,
            text="Check",
            command=self.check_entered_password,
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color="white",
            width=78,
            height=30,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            controls,
            text="Clear",
            command=self.clear_password_check,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            width=70,
            height=30,
        ).pack(side="right")
        self.password_assessment_label = ctk.CTkLabel(
            checker,
            text="Checked only on this device; not saved or sent. Clear it when finished.",
            font=("Segoe UI", 11),
            text_color=TEXT_BERRY,
            justify="left",
            anchor="w",
            wraplength=340,
        )
        self.password_assessment_label.pack(fill="x", padx=12, pady=(0, 10))

        explanation = (
            "What is a bit?\n"
            "A bit is one binary choice: 0 or 1. Each additional bit doubles the number "
            "of possible passwords an attacker may need to try.\n\n"
            "How Blossom estimates strength\n"
            "The generator counts the characters available in your selected groups "
            "(uppercase, lowercase, numbers, and symbols). If that gives a pool of N "
            "characters and your password has L characters, its estimated search space "
            "is N^L. In bits, that is:\n\n"
            "    bits = L * log2(N)\n\n"
            "For example, with 82 available characters, a 20-character password has "
            "about 126.8 bits of estimated strength. That represents roughly 2^126.8 "
            "possible strings if each character is chosen randomly from that pool.\n\n"
            "This is an approximation: Blossom also guarantees at least one character "
            "from each selected group, so the exact set and distribution of possible "
            "outputs differ slightly from N^L.\n\n"
            "How to read the time estimate\n"
            "The Generator tab gives two examples of how long guessing could take: "
            "one guess every tenth of a second, and an extremely fast one trillion "
            "guesses every second. It assumes the password was made randomly and "
            "guesses are tried one by one. Real results vary: websites limit login "
            "attempts, while offline guessing speed depends on the system protecting "
            "the password. If the estimate says “longer than the age of the "
            "universe,” it means the number is too large to show as a useful everyday "
            "time—not that cracking is literally impossible.\n\n"
            "Why more bits make guessing harder\n"
            "An attacker guessing randomly would need about half of the possible "
            "passwords on average to find yours. Adding 1 bit doubles that average "
            "work; adding 10 bits multiplies it by about 1,024. So, at the same "
            "guessing speed, a larger search space takes exponentially longer to "
            "search exhaustively.\n\n"
            "Blossom's displayed guide\n"
            "• Under 60 bits: Bud\n"
            "• 60 to under 80 bits: Floret\n"
            "• 80 to under 100 bits: Fluffy Blossom\n"
            "• 100 bits or more: Full Bloom!🌸\n\n"
            "Important limits\n"
            "This is an estimate based on random generation and the selected "
            "character pool, not a promise of crack time. Real attackers may use "
            "common-password lists, leaked passwords, or personal information. "
            "AI can help rank guesses for human-created passwords, but it does not "
            "magically reveal a randomly generated password; there is no single "
            "universal AI cracking speed. "
            "Long, randomly generated, unique passwords help most against guessing; "
            "never reuse passwords. Entropy cannot protect a password stolen by "
            "phishing, malware, or someone looking over your shoulder."
        )
        self.strength_explanation_label = ctk.CTkLabel(
            content,
            text=explanation,
            font=("Segoe UI", 13),
            text_color=TEXT_BERRY,
            justify="left",
            anchor="w",
            wraplength=340,
        )
        self.strength_explanation_label.pack(fill="x", padx=16, pady=(0, 18))
        content.bind("<Configure>", self._on_strength_tab_resize)

    def _adjust_zoom(self, step: float):
        """Adjust the app-wide widget scale between 75% and 150%."""
        self._zoom_factor = min(1.5, max(0.75, round(self._zoom_factor + step, 2)))
        ctk.set_widget_scaling(self._zoom_factor)
        self.zoom_reset_button.configure(text=f"{round(self._zoom_factor * 100)}%")

    def _reset_zoom(self):
        """Restore the app's default widget scale."""
        self._zoom_factor = 1.0
        ctk.set_widget_scaling(self._zoom_factor)
        self.zoom_reset_button.configure(text="100%")

    def _on_strength_tab_resize(self, event):
        """Adjust guide text wrapping to fit the user's window width."""
        widget_scale = ctk.ScalingTracker.get_widget_scaling(self)
        wraplength = max(180, int((event.width - 112) / widget_scale))
        self.strength_explanation_label.configure(wraplength=wraplength)
        self.password_assessment_label.configure(wraplength=wraplength - 24)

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
            text_color=color,
        )

    def clear_password_check(self):
        """Clear the locally entered password and reset the checker."""
        self.password_check_var.set("")
        self.password_check_show_var.set(False)
        self.password_check_entry.configure(show="*")
        self.password_assessment_label.configure(
            text="Password cleared. Checks run locally and are not saved or sent.",
            text_color=TEXT_BERRY,
        )

    def _on_length_change(self, val):
        """Update the length label and make a password with the new length."""
        self.len_label.configure(text=f"Password Length: {int(val)}")
        self.generate_password()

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

        if entropy < 60:
            progress, color = 0.35, "#FFB3C6"
        elif entropy < 80:
            progress, color = 0.65, "#7CC6FE"
        elif entropy < 100:
            progress, color = 0.85, ACCENT_PINK
        else:
            progress, color = 1.0, "#FF4D88"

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
        self.strength_bar.set(progress)
        self.strength_bar.configure(progress_color=color)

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
        """Show searchable vault entries with add, edit, and delete actions."""
        win = ctk.CTkToplevel(self)
        win.title("🌸 Blossom Password Vault")
        win.geometry("800x560")
        win.configure(fg_color=BG_PINK)
        win.transient(self)
        win.grab_set()

        heading = ctk.CTkFrame(win, fg_color="transparent")
        heading.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            heading,
            text="🌸 Your Passwords",
            font=("Segoe UI", 18, "bold"),
            text_color=TEXT_BERRY,
        ).pack(side="left")
        ctk.CTkButton(
            heading,
            text="📁 Create Folder",
            command=lambda: create_folder(),
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            corner_radius=12,
            width=125,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            heading,
            text="＋ Add Entry",
            command=lambda: add_entry(),
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color="white",
            corner_radius=12,
            width=120,
        ).pack(side="right")
        delete_folder_button = ctk.CTkButton(
            heading,
            text="🗑 Delete Folder",
            command=lambda: delete_folder(),
            fg_color="#FFE0EC",
            hover_color=BORDER_PINK,
            text_color=TEXT_BERRY,
            corner_radius=12,
            width=125,
            state="disabled",
        )
        delete_folder_button.pack(side="right", padx=(6, 0))

        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        folder_panel = ctk.CTkFrame(body, fg_color=CARD_WHITE, corner_radius=14, width=170)
        folder_panel.pack(side="left", fill="y", padx=(0, 10))
        folder_panel.pack_propagate(False)
        ctk.CTkLabel(
            folder_panel,
            text="Folders",
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_BERRY,
        ).pack(fill="x", padx=12, pady=(12, 6))
        folder_list = ctk.CTkScrollableFrame(folder_panel, fg_color="transparent")
        folder_list.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        entries_panel = ctk.CTkFrame(body, fg_color="transparent")
        entries_panel.pack(side="left", fill="both", expand=True)
        search_var = ctk.StringVar(master=win)
        ctk.CTkEntry(
            entries_panel,
            textvariable=search_var,
            placeholder_text="Search title, username, website, folder, or notes",
            fg_color=CARD_WHITE,
            text_color=TEXT_BERRY,
            border_color=BORDER_PINK,
            height=36,
        ).pack(fill="x", padx=16, pady=(0, 8))

        count_label = ctk.CTkLabel(
            entries_panel,
            text="",
            font=("Segoe UI", 11),
            text_color=TEXT_BERRY,
            anchor="w",
        )
        count_label.pack(fill="x", padx=18, pady=(0, 4))

        entries_frame = ctk.CTkScrollableFrame(entries_panel, fg_color="transparent")
        entries_frame.pack(fill="both", expand=True, padx=8, pady=(0, 12))

        selected_folder: dict[str, Optional[str]] = {"name": None}

        def persist_vault(entries, groups):
            updated_vault = {
                "format_version": vault["format_version"],
                "groups": groups,
                "entries": entries,
            }
            try:
                save_vault(master, updated_vault, vault_path)
            except OSError as err:
                messagebox.showerror("Blossom", f"Could not save the vault:\n{err}", parent=win)
                return False

            vault.update(updated_vault)
            refresh_folder_buttons()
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
            if not any(group.casefold() == updated_entry["group"].casefold() for group in groups):
                groups.append(updated_entry["group"])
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
            self._open_entry_editor(win, entry, persist_entry, "Edit Entry")

        def add_entry(password=""):
            group = selected_folder["name"]
            if group is None:
                group = "General"
            entry = create_vault_entry(password=password, group=group)
            self._open_entry_editor(win, entry, persist_entry, "Add Entry")

        def create_folder():
            folder_name = simpledialog.askstring("Create Folder", "Folder name:", parent=win)
            if not folder_name or not folder_name.strip():
                return

            folder_name = folder_name.strip()
            existing = next(
                (group for group in vault["groups"] if group.casefold() == folder_name.casefold()),
                None,
            )
            if existing is not None:
                selected_folder["name"] = existing
                refresh_folder_buttons()
                refresh_entries()
                return

            groups = list(vault["groups"])
            groups.append(folder_name)
            if persist_vault([dict(item) for item in vault["entries"]], groups):
                selected_folder["name"] = folder_name
                refresh_folder_buttons()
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

        def select_folder(folder_name):
            selected_folder["name"] = folder_name
            refresh_folder_buttons()
            refresh_entries()

        def refresh_folder_buttons():
            for child in folder_list.winfo_children():
                child.destroy()

            folders = [None] + sorted(vault["groups"], key=str.casefold)
            can_delete_folder = (
                selected_folder["name"] is not None
                and selected_folder["name"].casefold() != "general"
            )
            delete_folder_button.configure(
                state="normal" if can_delete_folder else "disabled"
            )
            for folder_name in folders:
                active = folder_name == selected_folder["name"]
                ctk.CTkButton(
                    folder_list,
                    text=folder_name or "All Folders",
                    command=lambda name=folder_name: select_folder(name),
                    fg_color=ACCENT_PINK if active else "#FFE0EC",
                    hover_color=HOVER_PINK if active else BORDER_PINK,
                    text_color="white" if active else TEXT_BERRY,
                    anchor="w",
                    height=32,
                ).pack(fill="x", pady=2)

        def refresh_entries(*_):
            for child in entries_frame.winfo_children():
                child.destroy()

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
            count_label.configure(
                text=f"{len(visible_entries)} shown · {len(vault['entries'])} total entries"
            )

            if not visible_entries:
                if query:
                    text = "No entries match your search."
                elif selected_folder["name"] is not None:
                    text = f"No entries in {selected_folder['name']}."
                else:
                    text = "Your vault is empty. Choose Add Entry."
                ctk.CTkLabel(
                    entries_frame,
                    text=text,
                    text_color=TEXT_BERRY,
                    font=("Segoe UI", 12),
                ).pack(pady=24)
                return

            for entry in sorted(visible_entries, key=lambda item: item["title"].casefold()):
                card = ctk.CTkFrame(
                    entries_frame,
                    fg_color=CARD_WHITE,
                    corner_radius=14,
                    border_width=1,
                    border_color=BORDER_PINK,
                )
                card.pack(fill="x", padx=8, pady=5)

                details_frame = ctk.CTkFrame(card, fg_color="transparent")
                details_frame.pack(side="left", fill="x", expand=True, padx=12, pady=9)
                ctk.CTkLabel(
                    details_frame,
                    text=entry["title"] or "Untitled Entry",
                    font=("Segoe UI", 13, "bold"),
                    text_color=TEXT_BERRY,
                    anchor="w",
                ).pack(fill="x")

                details = [entry["group"], entry["username"], entry["website"]]
                details_text = "  •  ".join(value for value in details if value) or "No extra details"
                ctk.CTkLabel(
                    details_frame,
                    text=details_text,
                    font=("Segoe UI", 10),
                    text_color=TEXT_BERRY,
                    anchor="w",
                ).pack(fill="x", pady=(2, 0))

                actions = ctk.CTkFrame(card, fg_color="transparent")
                actions.pack(side="right", padx=(4, 10), pady=8)
                ctk.CTkButton(
                    actions,
                    text="Edit",
                    command=lambda item=entry: edit_entry(item),
                    fg_color=BABY_BLUE,
                    hover_color=HOVER_BLUE,
                    text_color=TEXT_BERRY,
                    width=62,
                    height=30,
                ).pack(side="left", padx=3)
                ctk.CTkButton(
                    actions,
                    text="Delete",
                    command=lambda item=entry: delete_entry(item),
                    fg_color="#FFE0EC",
                    hover_color=BORDER_PINK,
                    text_color=TEXT_BERRY,
                    width=68,
                    height=30,
                ).pack(side="left", padx=3)

        search_var.trace_add("write", refresh_entries)
        refresh_folder_buttons()
        refresh_entries()
        if initial_password:
            add_entry(initial_password)

    def _open_entry_editor(self, parent, entry, on_save, title):
        """Edit one entry without displaying its password unless requested."""
        win = ctk.CTkToplevel(parent)
        win.title(title)
        win.geometry("480x600")
        win.configure(fg_color=BG_PINK)
        win.transient(parent)
        win.grab_set()

        form = ctk.CTkScrollableFrame(win, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=10, pady=10)

        fields = {}
        for label, name in (
            ("Title", "title"),
            ("Username", "username"),
            ("Password", "password"),
            ("Website", "website"),
            ("Folder", "group"),
        ):
            ctk.CTkLabel(
                form,
                text=label,
                font=("Segoe UI", 11, "bold"),
                text_color=TEXT_BERRY,
                anchor="w",
            ).pack(fill="x", padx=10, pady=(7, 2))
            field = ctk.CTkEntry(
                form,
                fg_color=CARD_WHITE,
                text_color=TEXT_BERRY,
                border_color=BORDER_PINK,
            )
            field.pack(fill="x", padx=10)
            field.insert(0, entry.get(name, ""))
            fields[name] = field

        fields["password"].configure(show="*")
        show_password = ctk.BooleanVar(master=win, value=False)
        ctk.CTkCheckBox(
            form,
            text="Show password",
            variable=show_password,
            command=lambda: fields["password"].configure(
                show="" if show_password.get() else "*"
            ),
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color=TEXT_BERRY,
        ).pack(anchor="w", padx=10, pady=(5, 2))

        ctk.CTkLabel(
            form,
            text="Notes",
            font=("Segoe UI", 11, "bold"),
            text_color=TEXT_BERRY,
            anchor="w",
        ).pack(fill="x", padx=10, pady=(7, 2))
        notes = ctk.CTkTextbox(
            form,
            height=110,
            fg_color=CARD_WHITE,
            text_color=TEXT_BERRY,
            border_color=BORDER_PINK,
            border_width=1,
        )
        notes.pack(fill="x", padx=10)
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

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=10, pady=14)
        ctk.CTkButton(
            buttons,
            text="Cancel",
            command=win.destroy,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            buttons,
            text="Save Entry",
            command=save_changes,
            fg_color=ACCENT_PINK,
            hover_color=HOVER_PINK,
            text_color="white",
        ).pack(side="right")

if __name__ == "__main__":
    # This starts the desktop window when this file is run directly.
    app = BlossomApp()
    app.mainloop()