import tkinter as tk
from PIL import Image, ImageTk, ImageOps
import random
import os
import json

# ─────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────
TRANSPARENT_COLOR = "#000000"
MOVE_FPS          = 16        # ~120 FPS for buttery smooth cursor tracking
ANIM_FPS          = 50       # Slower frame rate for the sprite walking animation
SPRITE_SIZE       = (64, 64) 
SAVE_FILE         = "pet_save.json"

# ─────────────────────────────────────────
#  PET
# ─────────────────────────────────────────
class Pet:
    def __init__(self):
        os.makedirs("assets", exist_ok=True)

        # ── Window ──────────────────────────────
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.wm_attributes("-topmost", True)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        self.canvas = tk.Canvas(
            self.root,
            width=self.screen_w, height=self.screen_h,
            bg=TRANSPARENT_COLOR, highlightthickness=0
        )
        self.canvas.pack()
        self.root.geometry(f"{self.screen_w}x{self.screen_h}+0+0")

        # ── Sprites ─────────────────────────────
        self.sprites      = {}   
        self.sprites_flip = {}   
        self._load_all_sprites()

        # ── State ───────────────────────────────
        self.state       = "idle"
        self.frame_index = 0
        self.x           = 300
        self.y           = 300
        self.vx          = 0.0
        self.vy          = 0.0
        self.facing_left = False
        self.hunger      = 100.0

        # Cursor Tracking Variables
        self.last_mouse_x = 0
        self.last_mouse_y = 0
        self.idle_timer   = 0

        self._load_save()

        # ── Canvas sprite object ─────────────────
        initial_img = self.sprites["idle"][0] if "idle" in self.sprites else ""
        self.sprite_obj = self.canvas.create_image(
            self.x, self.y, image=initial_img
        )

        # ── Hunger label (speech bubble) ─────────
        self.hunger_label = self.canvas.create_text(
            self.x, self.y - 50,
            text="", fill="white",
            font=("Segoe UI", 10, "bold")
        )

        # ── Bindings ─────────────────────────────
        self.canvas.tag_bind(self.sprite_obj, "<Button-3>", self.show_menu)
        self.canvas.tag_bind(self.sprite_obj, "<Enter>",    self.on_hover)
        self.canvas.tag_bind(self.sprite_obj, "<Leave>",    self.on_leave)

        # ── Start loops ──────────────────────────
        self.decay_hunger()
        self.auto_save()
        
        # We now start TWO separate loops!
        self.animate()          # Handles the image swapping
        self.update_movement()  # Handles the physics and tracking

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    # ─────────────────────────────────────────
    #  SPRITE LOADING
    # ─────────────────────────────────────────
    def _load_all_sprites(self):
        definitions = {
            "walk":  ["assets/walk1.png", "assets/walk2.png", "assets/walk3.png", "assets/walk4.png", "assets/walk5.png", "assets/walk6.png", "assets/walk7.png"],
            "idle":  ["assets/idle.png"],
            "sleep": ["assets/sleep.png"],
        }
        for state, paths in definitions.items():
            frames      = [self._load_img(p)              for p in paths]
            frames_flip = [self._load_img(p, flip=True)   for p in paths]
            self.sprites[state]      = frames
            self.sprites_flip[state] = frames_flip

    def _load_img(self, path, flip=False):
        base      = os.path.dirname(os.path.abspath(__file__))
        full_path = os.path.join(base, path)
        
        if not os.path.exists(full_path):
            img = Image.new("RGBA", SPRITE_SIZE, (238, 130, 238, 255))
        else:
            img = Image.open(full_path).convert("RGBA")
            img = img.resize(SPRITE_SIZE, Image.Resampling.NEAREST)
            
        if flip:
            img = ImageOps.mirror(img)
        return ImageTk.PhotoImage(img)

    # ─────────────────────────────────────────
    #  ANIMATION LOOP (Sprite Swapping Only)
    # ─────────────────────────────────────────
    def animate(self):
        bank = self.sprites_flip if self.facing_left else self.sprites

        frames           = bank[self.state]
        self.frame_index = (self.frame_index + 1) % len(frames)
        self.canvas.itemconfig(self.sprite_obj, image=frames[self.frame_index])

        self.root.after(ANIM_FPS, self.animate)

    # ─────────────────────────────────────────
    #  PHYSICS LOOP (60 FPS Cursor Tracking)
    # ─────────────────────────────────────────
    def update_movement(self):
        self._move()
        self._update_hunger_bubble()
        self.root.after(MOVE_FPS, self.update_movement)

    def _move(self):
        mx = self.root.winfo_pointerx()
        my = self.root.winfo_pointery()

        if mx == self.last_mouse_x and my == self.last_mouse_y:
            self.idle_timer += 1
        else:
            self.idle_timer = 0

        self.last_mouse_x = mx
        self.last_mouse_y = my

        if self.hunger < 30:
            if self.state != "sleep":
                self.set_state("sleep")
            return

        if self.idle_timer > 180:
            if self.state != "sleep":
                self.set_state("sleep")
        else:
            target_x = mx + 20
            target_y = my + 20

            dist_x = target_x - self.x
            dist_y = target_y - self.y

            # Physics Engine: Acceleration & Friction
            if abs(dist_x) > 5 or abs(dist_y) > 5:
                if self.state != "walk":
                    self.set_state("walk")
                
                # 1. Accelerate towards the cursor
                self.vx += dist_x * 0.002
                self.vy += dist_y * 0.002
                
                # 2. Apply friction so it doesn't slide on ice forever
                self.vx *= 0.88
                self.vy *= 0.88
                
                # 3. Actually move the pet
                self.x += self.vx
                self.y += self.vy
                
                self.facing_left = self.vx < 0
            else:
                if self.state != "idle":
                    self.set_state("idle")

        self.canvas.coords(self.sprite_obj,   self.x, self.y)
        self.canvas.coords(self.hunger_label, self.x, self.y - 50)

    # ─────────────────────────────────────────
    #  HUNGER BUBBLE
    # ─────────────────────────────────────────
    def _update_hunger_bubble(self):
        if self.hunger < 30:
            self.canvas.itemconfig(
                self.hunger_label,
                text=f"😿 Hungry! ({int(self.hunger)})"
            )
        else:
            self.canvas.itemconfig(self.hunger_label, text="")

    # ─────────────────────────────────────────
    #  RIGHT-CLICK MENU
    # ─────────────────────────────────────────
    def show_menu(self, event):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(
            label=f"🍖  Feed  (hunger: {int(self.hunger)}/100)",
            command=self.feed
        )
        menu.add_command(
            label="😴  Sleep",
            command=lambda: self.set_state("sleep")
        )
        menu.add_command(
            label="🐾  Wake up",
            command=lambda: self.set_state("idle")
        )
        menu.add_separator()
        menu.add_command(label="❌  Quit", command=self._on_close)
        menu.tk_popup(event.x_root, event.y_root)

    # ─────────────────────────────────────────
    #  INTERACTIONS
    # ─────────────────────────────────────────
    def feed(self):
        self.hunger = min(100.0, self.hunger + 30.0)
        self.idle_timer = 0  
        self.set_state("idle")

    def set_state(self, state):
        self.state       = state
        self.frame_index = 0

    def on_hover(self, event):
        if self.state != "sleep":
            self.set_state("idle")

    def on_leave(self, event):
        pass

    # ─────────────────────────────────────────
    #  HUNGER DECAY
    # ─────────────────────────────────────────
    def decay_hunger(self):
        if self.hunger > 0:
            self.hunger -= 0.5          
        
        self.root.after(5000, self.decay_hunger)

    # ─────────────────────────────────────────
    #  SAVE / LOAD
    # ─────────────────────────────────────────
    def _save(self):
        data = {
            "hunger": round(self.hunger, 2),
            "x":      self.x,
            "y":      self.y,
        }
        base      = os.path.dirname(os.path.abspath(__file__))
        save_path = os.path.join(base, SAVE_FILE)
        with open(save_path, "w") as f:
            json.dump(data, f)

    def _load_save(self):
        base      = os.path.dirname(os.path.abspath(__file__))
        save_path = os.path.join(base, SAVE_FILE)
        if os.path.exists(save_path):
            with open(save_path) as f:
                data       = json.load(f)
            self.hunger = data.get("hunger", 100.0)
            self.x      = data.get("x",      300)
            self.y      = data.get("y",      300)

    def auto_save(self):
        self._save()
        self.root.after(10_000, self.auto_save)

    def _on_close(self):
        self._save()
        self.root.destroy()

if __name__ == "__main__":
    Pet()