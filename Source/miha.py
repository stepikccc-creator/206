"""Миха. Плавное исчезновение силуэта в свете фонарика."""
from door import REVEAL

class Miha:
    def __init__(self,frames):
        self.hall=frames

    def illuminate(self,screen,night):
        elapsed=night.time-night.seen_at
        stage=night.lit_stage if elapsed<REVEAL else 0
        screen.blit(self.hall[stage],(0,0))
        if stage and elapsed>REVEAL*.65:
            # Distant footsteps continue after the silhouette recedes into the dark.
            amount=(elapsed/REVEAL-.65)/.35
            self.hall[0].set_alpha(round(255*amount))
            screen.blit(self.hall[0],(0,0))
            self.hall[0].set_alpha(None)
