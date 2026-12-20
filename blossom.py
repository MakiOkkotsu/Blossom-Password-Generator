"""The main window for generating passwords and using the vault tools."""

from pathlib import Path
import sys
from tkinter import TclError, filedialog, messagebox, simpledialog

import customtkinter as ctk

from blossom_crypto import InvalidToken, VAULT_PATH, load_vault, save_vault, vault_exists
from blossom_generator import generate_password
from blossom_yubikey import MAX_STATIC_PASSWORD_LENGTH, is_ykman_available, write_static_password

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

        self.title("Blossom — Kawaii Password Vault")
        self.geometry("500x710")
        self.resizable(False, False)
        self.configure(fg_color=BG_PINK)
        if sys.platform == "win32":
            self.iconbitmap(default=str(_resource_path("assets/blossom.ico")))

        self._clipboard_clear_id = None
        self._copied_password = None
        self._clipboard_seconds_left = 0
        self.password_var = ctk.StringVar()
        self.length_var = ctk.IntVar(value=20)
        self.use_upper = ctk.BooleanVar(value=True)
        self.use_lower = ctk.BooleanVar(value=True)
        self.use_digits = ctk.BooleanVar(value=True)
        self.use_symbols = ctk.BooleanVar(value=True)
        self.yubikey_slot_var = ctk.StringVar(value="2")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self.generate_password()

    def _build_ui(self):
        """Create the password generator tab and the strength guide tab."""
        self.tabs = ctk.CTkTabview(self, fg_color=BG_PINK)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=12)
        generator_tab = self.tabs.add("Generator")
        strength_tab = self.tabs.add("Bits & Strength")
        generator_content = ctk.CTkScrollableFrame(generator_tab, fg_color="transparent")
        generator_content.pack(fill="both", expand=True)

        # Header
        header = ctk.CTkFrame(generator_content, fg_color=BABY_BLUE, corner_radius=20, border_width=2, border_color=BORDER_PINK)
        header.pack(fill="x", padx=20, pady=(18, 12))

        ctk.CTkLabel(
            header,
            text="🌸 Blossom Password Generator 🎀",
            font=("Comic Sans MS", 21, "bold"),
            text_color=TEXT_BERRY,
        ).pack(pady=(12, 2))

        ctk.CTkLabel(
            header,
            text="Cute on the outside • Cryptographically strong on the inside",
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

        # Vault & YubiKey Actions Card
        vault_card = ctk.CTkFrame(generator_content, fg_color=CARD_WHITE, corner_radius=18, border_width=2, border_color=BORDER_PINK)
        vault_card.pack(fill="x", padx=20, pady=8)

        ctk.CTkLabel(
            vault_card,
            text="🔐 Encrypted Desktop Vault & YubiKey",
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_BERRY,
        ).pack(pady=(12, 8))

        ctk.CTkButton(
            vault_card,
            text="💾 Create / Save Encrypted Vault File",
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
            text="🎀 Open & Unlock Encrypted Vault File",
            command=self.view_vault,
            fg_color=BABY_BLUE,
            hover_color=HOVER_BLUE,
            text_color=TEXT_BERRY,
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(fill="x", padx=20, pady=4)

        ctk.CTkButton(
            vault_card,
            text="🔑 Write Password to Selected YubiKey Slot",
            command=self.write_to_yubikey,
            fg_color="#FFE0EC",
            hover_color=BORDER_PINK,
            text_color=TEXT_BERRY,
            border_width=1,
            border_color=ACCENT_PINK,
            corner_radius=14,
            font=("Segoe UI", 13, "bold"),
            height=38,
        ).pack(fill="x", padx=20, pady=(4, 6))

        slot_row = ctk.CTkFrame(vault_card, fg_color="transparent")
        slot_row.pack(fill="x", padx=20, pady=(0, 12))
        ctk.CTkLabel(
            slot_row,
            text="YubiKey OTP slot:",
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_BERRY,
        ).pack(side="left", padx=(0, 10))
        ctk.CTkOptionMenu(
            slot_row,
            values=["1", "2"],
            variable=self.yubikey_slot_var,
            fg_color=BABY_BLUE,
            button_color=ACCENT_PINK,
            button_hover_color=HOVER_PINK,
            text_color=TEXT_BERRY,
            width=100,
        ).pack(side="left")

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
            "• Under 60 bits: Soft\n"
            "• 60 to under 80 bits: Strong\n"
            "• 80 to under 100 bits: Very Strong\n"
            "• 100 bits or more: Ultra Blossom\n\n"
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
        ctk.CTkLabel(
            content,
            text=explanation,
            font=("Segoe UI", 13),
            text_color=TEXT_BERRY,
            justify="left",
            anchor="w",
            wraplength=340,
        ).pack(fill="x", padx=16, pady=(0, 18))

    def _on_length_change(self, val):
        """Update the length label and make a password with the new length."""
        self.len_label.configure(text=f"Password Length: {int(val)}")
        self.generate_password()

    def generate_password(self):
        """Make a password and refresh the strength and guessing-time display."""
        # The generator returns the password, estimated strength, and a tier name.
        password, entropy, tier = generate_password(
            length=self.length_var.get(),
            use_upper=self.use_upper.get(),
            use_lower=self.use_lower.get(),
            use_digits=self.use_digits.get(),
            use_symbols=self.use_symbols.get(),
        )
        self.password_var.set(password)

        if entropy < 60:
            label, progress, color = f"Soft ({entropy:.0f} bits)", 0.35, "#FFB3C6"
        elif entropy < 80:
            label, progress, color = f"Strong ({entropy:.0f} bits)", 0.65, "#7CC6FE"
        elif entropy < 100:
            label, progress, color = f"Very Strong ({entropy:.0f} bits)", 0.85, ACCENT_PINK
        else:
            label, progress, color = f"Ultra Blossom ({entropy:.0f} bits) 🌸", 1.0, "#FF4D88"

        self.strength_label.configure(text=f"Strength: {label}")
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

    def save_to_vault(self):
        """Ask where to save, then encrypt and save the current password."""
        pw = self.password_var.get()
        if not pw:
            return

        label = simpledialog.askstring("Save Password", "Account name (e.g., GitHub, Discord):")
        if not label:
            return

        vault_file = filedialog.asksaveasfilename(
            title="Create or Save Encrypted Vault",
            initialdir=str(VAULT_PATH.parent),
            initialfile=VAULT_PATH.name,
            defaultextension=".enc",
            filetypes=[("Blossom encrypted vault", "*.enc"), ("All files", "*.*")],
        )
        if not vault_file:
            return
        vault_path = Path(vault_file)
        is_new_vault = not vault_exists(vault_path)

        master = simpledialog.askstring("Master Password", "Enter your Blossom Master Password:", show="*")
        if not master:
            return

        if is_new_vault:
            confirm = simpledialog.askstring("Confirm Master Password", "Re-enter your Master Password:", show="*")
            if master != confirm:
                messagebox.showerror("Blossom", "Master passwords did not match. Vault was not created.")
                return

        try:
            vault = load_vault(master, vault_path)
        except InvalidToken:
            messagebox.showerror("Blossom", "Incorrect Master Password! Could not unlock existing vault.")
            return

        vault[label] = pw
        save_vault(master, vault, vault_path)
        messagebox.showinfo("Blossom", f"Saved '{label}' securely to:\n{vault_path}")

    def view_vault(self):
        """Open a selected encrypted vault and show its saved passwords."""
        vault_file = filedialog.askopenfilename(
            title="Open Encrypted Vault",
            initialdir=str(VAULT_PATH.parent),
            filetypes=[("Blossom encrypted vault", "*.enc"), ("All files", "*.*")],
        )
        if not vault_file:
            return
        vault_path = Path(vault_file)

        master = simpledialog.askstring("Unlock Vault", "Enter your Blossom Master Password:", show="*")
        if not master:
            return

        try:
            vault = load_vault(master, vault_path)
        except InvalidToken:
            messagebox.showerror("Blossom", "Incorrect Master Password!")
            return

        win = ctk.CTkToplevel(self)
        win.title("🌸 Blossom Vault")
        win.geometry("420x360")
        win.configure(fg_color=BG_PINK)
        win.grab_set()

        box = ctk.CTkTextbox(win, fg_color=CARD_WHITE, text_color=TEXT_BERRY, font=("Consolas", 12), corner_radius=14)
        box.pack(fill="both", expand=True, padx=16, pady=16)

        if not vault:
            box.insert("end", "Your vault is empty.")
        else:
            for account, secret_pw in vault.items():
                box.insert("end", f"🎀 {account}:\n   {secret_pw}\n\n")
        box.configure(state="disabled")

    def write_to_yubikey(self):
        """Confirm the selected slot, then write the current password to it."""
        pw = self.password_var.get()
        slot = int(self.yubikey_slot_var.get())
        if len(pw) > MAX_STATIC_PASSWORD_LENGTH:
            messagebox.showwarning(
                "YubiKey Limit",
                f"YubiKey Static Password slots support a maximum of {MAX_STATIC_PASSWORD_LENGTH} characters.\n"
                f"Slide the length to {MAX_STATIC_PASSWORD_LENGTH} or less and generate again!",
            )
            return

        if not is_ykman_available():
            messagebox.showerror(
                "ykman Not Found",
                "YubiKey Manager CLI (ykman) was not found.\n"
                "Install it with: pip install yubikey-manager",
            )
            return

        confirm = messagebox.askyesno(
            f"Confirm YubiKey Slot {slot}",
            f"This will overwrite Slot {slot} on your plugged-in YubiKey with the current password.\n\n"
            "Choose carefully: this may replace an existing OTP configuration. Continue?",
        )
        if not confirm:
            return

        success, detail = write_static_password(pw, slot=slot)
        if success:
            messagebox.showinfo(
                "Blossom + YubiKey",
                f"Success! 🔑🌸\n{detail}\n"
                f"Use the {('short' if slot == 1 else 'long')} press to auto-type it.",
            )
        else:
            messagebox.showerror(
                "YubiKey Error",
                f"Could not write to YubiKey. Make sure it is plugged in.\n\nDetails:\n{detail}",
            )


if __name__ == "__main__":
    # This starts the desktop window when this file is run directly.
    app = BlossomApp()
    app.mainloop()